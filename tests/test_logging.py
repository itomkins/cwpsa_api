"""Logging: retries and give-ups are visible, credentials never are.

A retry storm against a degraded ConnectWise used to be invisible: the caller
saw only a slow call. The library now emits WARNING records under the
``cwpsa_api`` logger, and configures nothing about how they are handled.
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Mapping

import httpx
import pytest
import respx

from cwpsa_api.auth import Auth, BasicAuth
from cwpsa_api.exceptions import ConnectWiseError, ServerError
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL, CREDENTIALS

TICKETS = f"{API_URL}/service/tickets"
SECRET_TOKEN = base64.b64encode(b"testco+pub:priv").decode()


def _records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith("cwpsa_api")]


@respx.mock
def test_each_retry_is_logged_with_what_is_needed_to_diagnose_it(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    respx.get(TICKETS).mock(
        side_effect=[httpx.Response(503), httpx.Response(429), httpx.Response(200, json=[])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    with caplog.at_level(logging.WARNING, logger="cwpsa_api"):
        http.request("GET", "service/tickets")
    http.close()

    messages = [r.getMessage() for r in _records(caplog)]
    assert messages == [
        "GET service/tickets: attempt 1 of 4 failed (HTTP 503); retrying in 1.0s",
        "GET service/tickets: attempt 2 of 4 failed (HTTP 429); retrying in 2.0s",
    ]
    assert all(r.levelno == logging.WARNING for r in _records(caplog))


@respx.mock
def test_exhausted_retries_are_logged(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(500))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=1)

    with caplog.at_level(logging.WARNING, logger="cwpsa_api"), pytest.raises(ServerError):
        http.request("GET", "service/tickets")
    http.close()

    assert _records(caplog)[-1].getMessage() == (
        "GET service/tickets: giving up after 2 attempts (HTTP 500)"
    )


@respx.mock
def test_network_failures_are_logged_by_type_and_message(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    respx.get(TICKETS).mock(side_effect=httpx.ConnectError("connection refused"))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=1)

    with caplog.at_level(logging.WARNING, logger="cwpsa_api"), pytest.raises(ConnectWiseError):
        http.request("GET", "service/tickets")
    http.close()

    assert [r.getMessage() for r in _records(caplog)] == [
        "GET service/tickets: attempt 1 of 2 failed (ConnectError: connection refused); "
        "retrying in 1.0s",
        "GET service/tickets: giving up after 2 attempts (ConnectError: connection refused)",
    ]


@respx.mock
def test_nothing_is_logged_on_the_success_path(caplog: pytest.LogCaptureFixture) -> None:
    """A collector making thousands of requests must not emit a line for each."""

    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    with caplog.at_level(logging.DEBUG, logger="cwpsa_api"):
        http.request("GET", "service/tickets")
    http.close()

    assert _records(caplog) == []


@respx.mock
def test_a_non_retryable_error_is_raised_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    """The caller gets the exception; logging it too would report it twice."""

    respx.get(TICKETS).mock(return_value=httpx.Response(404))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    with caplog.at_level(logging.DEBUG, logger="cwpsa_api"), pytest.raises(ConnectWiseError):
        http.request("GET", "service/tickets")
    http.close()

    assert _records(caplog) == []


@respx.mock
def test_no_credential_reaches_a_log_record(
    sleeps: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    """Covers every record the transport emits on a bad day: retries on status
    codes, network failures, exhaustion, and a 401 refresh."""

    class Refreshing(Auth):
        def headers(self) -> Mapping[str, str]:
            return {"Authorization": "Bearer sk-live-secret"}

        def refresh(self) -> bool:
            return True

    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(503),
            httpx.ConnectError("refused"),
            httpx.Response(429),
        ]
    )
    respx.get(f"{API_URL}/system/members").mock(
        side_effect=[httpx.Response(401), httpx.Response(200, json=[])]
    )

    basic = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=2)
    bearer = HttpTransport(API_URL, Refreshing(), max_retries=0)
    with caplog.at_level(logging.DEBUG, logger="cwpsa_api"):
        with pytest.raises(ConnectWiseError):
            basic.request("GET", "service/tickets")
        bearer.request("GET", "system/members")
    basic.close()
    bearer.close()

    records = _records(caplog)
    assert len(records) >= 4
    for record in records:
        text = " ".join([record.getMessage(), repr(record.args), str(record.exc_info)])
        for secret in (CREDENTIALS["private_key"], SECRET_TOKEN, "sk-live-secret", "Authorization"):
            assert secret not in text, f"{secret!r} leaked into: {record.getMessage()}"


def test_the_library_configures_no_handler_or_level() -> None:
    for name in ("cwpsa_api", "cwpsa_api.transport"):
        log = logging.getLogger(name)
        assert log.handlers == []
        assert log.level == logging.NOTSET
