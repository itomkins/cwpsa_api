"""Authentication objects, and the transport asking for them per request.

The Basic header's exact bytes are asserted in ``test_transport.py``; this file
covers what changed when auth stopped being fixed at construction: headers are
fetched for every attempt, and a credential never shows up in a repr.
"""

from __future__ import annotations

from collections.abc import Mapping

import httpx
import pytest
import respx

from cwpsa_api import ConnectWiseClient
from cwpsa_api.auth import Auth, BasicAuth
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL, CREDENTIALS

TICKETS = f"{API_URL}/service/tickets"


class CountingAuth(Auth):
    """Hands out a different token on every call, like an expiring credential."""

    def __init__(self) -> None:
        self.calls = 0

    def headers(self) -> Mapping[str, str]:
        self.calls += 1
        return {"Authorization": f"Bearer token-{self.calls}"}


@respx.mock
def test_auth_headers_are_resolved_on_every_request() -> None:
    """Fixing headers at construction is what made an expiring token
    impossible to express. Two requests must carry two different tokens."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))
    auth = CountingAuth()

    http = HttpTransport(API_URL, auth, max_retries=0)
    http.request("GET", "service/tickets")
    http.request("GET", "service/tickets")
    http.close()

    sent = [call.request.headers["Authorization"] for call in route.calls]
    assert sent == ["Bearer token-1", "Bearer token-2"]


@respx.mock
def test_auth_headers_are_resolved_again_for_a_retry(sleeps: list[float]) -> None:
    """A retry may come seconds later; it must not reuse a stale credential."""

    route = respx.get(TICKETS).mock(side_effect=[httpx.Response(503), httpx.Response(200, json=[])])
    auth = CountingAuth()

    http = HttpTransport(API_URL, auth, max_retries=1)
    http.request("GET", "service/tickets")
    http.close()

    sent = [call.request.headers["Authorization"] for call in route.calls]
    assert sent == ["Bearer token-1", "Bearer token-2"]


@respx.mock
def test_a_custom_auth_sends_no_client_id() -> None:
    """``clientId`` identifies a direct ConnectWise integration; it belongs to
    BasicAuth, not to the transport."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    http = HttpTransport(API_URL, CountingAuth(), max_retries=0)
    http.request("GET", "service/tickets")
    http.close()

    assert "clientId" not in route.calls.last.request.headers


@respx.mock
def test_non_credential_headers_are_still_sent_with_a_custom_auth() -> None:
    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    http = HttpTransport(API_URL, CountingAuth(), max_retries=0)
    http.request("GET", "service/tickets")
    http.close()

    headers = route.calls.last.request.headers
    assert headers["Accept"] == "application/json"
    assert headers["Content-Type"] == "application/json"


def test_basic_auth_repr_names_the_identity_and_never_the_secret() -> None:
    text = repr(BasicAuth(**CREDENTIALS))

    assert "testco" in text
    assert "pub" in text
    assert CREDENTIALS["private_key"] not in text
    assert "Basic " not in text


def test_basic_auth_headers_cannot_be_mutated_by_a_caller() -> None:
    """The mapping is handed out on every request; a caller editing it would
    change every later request too."""

    headers = BasicAuth(**CREDENTIALS).headers()

    with pytest.raises(TypeError):
        headers["Authorization"] = "x"  # type: ignore[index]


@respx.mock
def test_the_client_signature_is_unchanged_and_still_sends_basic_auth() -> None:
    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, api_url=API_URL, max_retries=0) as cw:
        cw.service.tickets.get()

    headers = route.calls.last.request.headers
    assert headers["Authorization"].startswith("Basic ")
    assert headers["clientId"] == CREDENTIALS["client_id"]
