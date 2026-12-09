"""Client construction — how a set of credentials becomes a base URL.

Getting this wrong is not subtle at runtime, but it is subtle in review: every
wrong answer here is a plausible-looking URL, and the failure it produces is a
404 on the first call rather than anything that names the real cause.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from cwpsa_api import ConnectWiseClient
from cwpsa_api.exceptions import ServerError
from cwpsa_api.modules.company import CompanyModule
from cwpsa_api.modules.service import ServiceModule
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL, CREDENTIALS

COMPANYINFO = "https://api-eu.myconnectwise.net/login/companyinfo/testco"


# ----------------------------------------------------------------------
# Base URL
# ----------------------------------------------------------------------


@respx.mock
def test_an_explicit_api_url_is_used_as_given() -> None:
    """The on-premise case, and the one that lets a caller point at a proxy."""

    route = respx.get(f"{API_URL}/service/tickets").mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, api_url=API_URL) as cw:
        cw.service.tickets.get()

    assert route.called


@respx.mock
def test_an_explicit_api_url_skips_discovery_entirely() -> None:
    """Discovery is an unauthenticated call to a third host.  A caller who has
    told us the URL should not have one made on their behalf."""

    discovery = respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={}))
    respx.get(f"{API_URL}/service/tickets").mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, api_url=API_URL, host="api-eu.myconnectwise.net") as cw:
        cw.service.tickets.get()

    assert not discovery.called


@respx.mock
def test_a_known_codebase_skips_discovery_and_builds_the_url() -> None:
    discovery = respx.get(COMPANYINFO).mock(return_value=httpx.Response(200, json={}))
    route = respx.get(f"{API_URL}/service/tickets").mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(
        **CREDENTIALS, host="api-eu.myconnectwise.net", codebase="v4_6_release"
    ) as cw:
        cw.service.tickets.get()

    assert not discovery.called
    assert route.called


@respx.mock
def test_an_unknown_codebase_is_discovered_once() -> None:
    """Discovery costs a round trip to an unauthenticated endpoint, so it
    happens at construction and not per request."""

    discovery = respx.get(COMPANYINFO).mock(
        return_value=httpx.Response(200, json={"Codebase": "v4_6_release"})
    )
    tickets = respx.get(f"{API_URL}/service/tickets").mock(
        return_value=httpx.Response(200, json=[])
    )
    boards = respx.get(f"{API_URL}/service/boards").mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, host="api-eu.myconnectwise.net") as cw:
        cw.service.tickets.get()
        cw.service.boards.get()

    assert discovery.call_count == 1
    assert tickets.called and boards.called


@respx.mock
def test_a_trailing_slash_on_the_api_url_does_not_double_up() -> None:
    route = respx.get(f"{API_URL}/service/tickets").mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, api_url=f"{API_URL}/") as cw:
        cw.service.tickets.get()

    assert str(route.calls.last.request.url) == f"{API_URL}/service/tickets"


# ----------------------------------------------------------------------
# Transport settings
# ----------------------------------------------------------------------


@respx.mock
def test_retry_settings_reach_the_transport(sleeps: list[float]) -> None:
    """A caller turning retries down is usually inside their own retry loop.
    Silently keeping three would multiply the two together."""

    route = respx.get(f"{API_URL}/service/tickets").mock(return_value=httpx.Response(500))

    cw = ConnectWiseClient(**CREDENTIALS, api_url=API_URL, max_retries=1, backoff_factor=0.25)
    with pytest.raises(ServerError):
        cw.service.tickets.get()
    cw.close()

    assert route.call_count == 2
    assert sleeps == [0.25]


# ----------------------------------------------------------------------
# Modules
# ----------------------------------------------------------------------


def test_modules_are_built_once_and_reused(client: ConnectWiseClient) -> None:
    """Each module holds ``cached_property`` endpoints.  Rebuilding the module
    on every access would throw that cache away each time."""

    assert client.service is client.service
    assert client.company is client.company


def test_modules_are_the_types_they_claim(client: ConnectWiseClient) -> None:
    assert isinstance(client.service, ServiceModule)
    assert isinstance(client.company, CompanyModule)


def test_every_module_shares_the_one_transport(client: ConnectWiseClient) -> None:
    """One ``httpx.Client`` means one connection pool.  A transport per module
    would open twelve, and close only whichever one the caller touched last."""

    assert client.service._transport is client.company._transport
    assert client.service._transport is client.transport


def test_the_transport_is_reachable_for_unlisted_endpoints(client: ConnectWiseClient) -> None:
    """The library covers 144 endpoints and ConnectWise has more.  Without this
    the answer to "that one is not wrapped yet" is a fork."""

    assert isinstance(client.transport, HttpTransport)


# ----------------------------------------------------------------------
# Lifecycle
# ----------------------------------------------------------------------


@respx.mock
def test_leaving_the_context_manager_closes_the_connection_pool() -> None:
    with ConnectWiseClient(**CREDENTIALS, api_url=API_URL) as cw:
        transport = cw.transport
        assert not transport._client.is_closed

    assert transport._client.is_closed


@respx.mock
def test_the_context_manager_closes_even_when_the_body_raises() -> None:
    """A leaked pool holds sockets open until the process exits, which for a
    long-running collector means until the next deploy."""

    cw = ConnectWiseClient(**CREDENTIALS, api_url=API_URL)
    try:
        with cw:
            raise RuntimeError("boom")
    except RuntimeError:
        pass

    assert cw.transport._client.is_closed
