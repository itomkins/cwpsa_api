"""Optional request serialisation for a client shared across threads.

Two properties matter, and each is tested against a control that shows the
test can tell the difference:

- with ``serialize_requests=True`` no two HTTP sends overlap;
- the backoff sleep happens outside the lock, so a thread waiting out its own
  429 does not stall another thread's request.
"""

from __future__ import annotations

import threading
import time

import httpx
import pytest
import respx

from cwpsa_api.auth import BasicAuth
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL, CREDENTIALS

TICKETS = f"{API_URL}/service/tickets"
MEMBERS = f"{API_URL}/system/members"

# Captured before any test patches ``time.sleep``: the transport's backoff is
# patched through the shared ``time`` module, and the fake server below needs
# a real pause to make overlapping sends observable.
_real_sleep = time.sleep

# Generous: nothing here should come near it. It exists so that a regression
# fails the test instead of hanging the suite.
DEADLINE = 5.0


def _peak_concurrent_sends(serialize: bool) -> int:
    """Fire four requests from four threads; report the most in flight at once."""

    lock = threading.Lock()
    in_flight = 0
    peak = 0

    def slow_server(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak
        with lock:
            in_flight += 1
            peak = max(peak, in_flight)
        _real_sleep(0.05)
        with lock:
            in_flight -= 1
        return httpx.Response(200, json=[])

    http = HttpTransport(
        API_URL, BasicAuth(**CREDENTIALS), max_retries=0, serialize_requests=serialize
    )
    with respx.mock:
        respx.get(TICKETS).mock(side_effect=slow_server)
        threads = [
            threading.Thread(target=http.request, args=("GET", "service/tickets")) for _ in range(4)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(DEADLINE)
            assert not t.is_alive(), "a request thread did not finish"
    http.close()
    return peak


def test_serialised_sends_never_overlap() -> None:
    assert _peak_concurrent_sends(serialize=True) == 1


def test_without_serialisation_sends_do_overlap() -> None:
    """The control: shows the measurement above can see overlap at all."""

    assert _peak_concurrent_sends(serialize=False) > 1


@respx.mock
def test_a_thread_in_backoff_does_not_block_another_threads_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Thread A gets a 429 and goes into its backoff sleep. While it sleeps,
    thread B's request must go through. If the sleep held the send lock, B
    would wait for A, A would wait for B, and the deadline below would expire.
    """

    a_sleeping = threading.Event()
    b_done = threading.Event()
    b_finished_during_a_sleep: list[bool] = []

    def backoff(seconds: float) -> None:
        a_sleeping.set()
        b_finished_during_a_sleep.append(b_done.wait(DEADLINE))

    monkeypatch.setattr("cwpsa_api.transport.time.sleep", backoff)

    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}),
            httpx.Response(200, json=[]),
        ]
    )
    respx.get(MEMBERS).mock(return_value=httpx.Response(200, json=[]))

    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=1, serialize_requests=True)

    def thread_b() -> None:
        assert a_sleeping.wait(DEADLINE), "thread A never reached its backoff"
        http.request("GET", "system/members")
        b_done.set()

    a = threading.Thread(target=http.request, args=("GET", "service/tickets"))
    b = threading.Thread(target=thread_b)
    a.start()
    b.start()
    a.join(DEADLINE)
    b.join(DEADLINE)
    http.close()

    assert not a.is_alive() and not b.is_alive(), "a request thread did not finish"
    assert b_finished_during_a_sleep == [True]


def test_serialisation_is_off_by_default() -> None:
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS))
    try:
        assert not isinstance(http._send_lock, type(threading.Lock()))
    finally:
        http.close()
