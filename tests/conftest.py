"""Shared fixtures.

Every test in this suite runs against ``respx``, which intercepts at httpx's
transport layer.  That means the real :class:`~cwpsa_api.transport.HttpTransport`
is exercised — its ``httpx.Client``, its headers, its retry loop — and only the
socket is replaced.  Nothing here stubs a ``cwpsa_api`` object, so a test that
passes is evidence about the shipped code rather than about a mock.

No test may reach the network.  ``respx`` raises on an unmatched request, so a
route that is not declared fails loudly instead of quietly reaching ConnectWise
with whatever credentials happen to be in the environment.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from cwpsa_api import ConnectWiseClient
from cwpsa_api.auth import BasicAuth
from cwpsa_api.transport import HttpTransport

API_URL = "https://api-eu.myconnectwise.net/v4_6_release/apis/3.0"

CREDENTIALS = {
    "company_id": "testco",
    "public_key": "pub",
    "private_key": "priv",
    "client_id": "client-uuid",
}


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record retry delays instead of serving them.

    The backoff schedule is behaviour worth asserting, not an obstacle to route
    around: a test that patched ``sleep`` into a no-op and looked away would
    still pass if the backoff were deleted outright.  The recorded list is
    asserted on directly, so the schedule stays under test.
    """

    recorded: list[float] = []

    def record(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr("cwpsa_api.transport.time.sleep", record)
    return recorded


@pytest.fixture
def transport() -> Iterator[HttpTransport]:
    """A transport pointed at :data:`API_URL`, retries off.

    Retries are disabled by default so a test that does not care about them
    sees exactly one request per call; the retry tests opt back in explicitly.
    """

    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=0)
    yield http
    http.close()


@pytest.fixture
def client() -> Iterator[ConnectWiseClient]:
    """A client built from an explicit ``api_url``, so no discovery runs."""

    cw = ConnectWiseClient(**CREDENTIALS, api_url=API_URL, max_retries=0)
    yield cw
    cw.close()
