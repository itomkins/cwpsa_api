"""HTTP transport — authentication, error mapping, retry and backoff.

Everything the library does reaches ConnectWise through
:meth:`HttpTransport.request`, so this is where a mistake is most expensive:
a wrong auth header locks the integration key out, a retry on a non-idempotent
verb duplicates a ticket, and a swallowed 4xx turns a rejected write into a
silent no-op.
"""

from __future__ import annotations

import base64
import json

import httpx
import pytest
import respx

from cwpsa_api import ConnectWiseClient
from cwpsa_api.auth import BasicAuth
from cwpsa_api.exceptions import (
    AuthenticationError,
    ConnectWiseError,
    ForbiddenError,
    NotFoundError,
    RateLimitError,
    ServerError,
    ValidationError,
)
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL, CREDENTIALS

TICKETS = f"{API_URL}/service/tickets"


# ----------------------------------------------------------------------
# Authentication and request shape
# ----------------------------------------------------------------------


@respx.mock
def test_credentials_are_sent_as_connectwise_basic_auth(transport: HttpTransport) -> None:
    """ConnectWise wants ``company+publicKey`` as the username, not ``company``.

    This is the single most consequential line in the library: getting it
    wrong is indistinguishable from a revoked key, and repeated failures lock
    the integration key out at the ConnectWise end.
    """

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    transport.request("GET", "service/tickets")

    sent = route.calls.last.request.headers["Authorization"]
    assert sent == "Basic " + base64.b64encode(b"testco+pub:priv").decode()


@respx.mock
def test_the_client_id_header_is_sent(transport: HttpTransport) -> None:
    """ConnectWise rejects a request with no ``clientId``, whatever the auth."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    transport.request("GET", "service/tickets")

    assert route.calls.last.request.headers["clientId"] == "client-uuid"
    assert route.calls.last.request.headers["Accept"] == "application/json"


@respx.mock
def test_a_path_is_resolved_the_same_way_with_or_without_a_leading_slash() -> None:
    """Modules build ``service/tickets``; callers using the escape hatch often
    write ``/service/tickets``.  Both have to land on the same URL rather than
    one of them eating the codebase segment out of the base URL."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=0)

    http.request("GET", "service/tickets")
    http.request("GET", "/service/tickets")
    http.close()

    assert [str(call.request.url) for call in route.calls] == [TICKETS, TICKETS]


@respx.mock
def test_a_trailing_slash_on_the_base_url_does_not_double_up() -> None:
    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))
    http = HttpTransport(f"{API_URL}/", BasicAuth(**CREDENTIALS), max_retries=0)

    http.request("GET", "service/tickets")
    http.close()

    assert str(route.calls.last.request.url) == TICKETS


@respx.mock
def test_query_parameters_and_body_are_forwarded(transport: HttpTransport) -> None:
    route = respx.post(TICKETS).mock(return_value=httpx.Response(201, json={"id": 1}))

    transport.request("POST", "service/tickets", params={"pageSize": 25}, json={"summary": "hi"})

    request = route.calls.last.request
    assert request.url.params["pageSize"] == "25"
    assert json.loads(request.read()) == {"summary": "hi"}


@respx.mock
def test_a_successful_response_is_returned_unread(transport: HttpTransport) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}]))

    response = transport.request("GET", "service/tickets")

    assert response.status_code == 200
    assert response.json() == [{"id": 1}]


# ----------------------------------------------------------------------
# Error mapping
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, AuthenticationError),
        (403, ForbiddenError),
        (404, NotFoundError),
        (400, ValidationError),
        (422, ValidationError),
        (409, ValidationError),
    ],
)
@respx.mock
def test_client_errors_map_to_their_own_exception_types(
    transport: HttpTransport, status: int, expected: type[ConnectWiseError]
) -> None:
    """Callers branch on these.  A ticket that does not exist and a key that is
    not permitted to read it are different problems with different fixes, and
    collapsing both into ``ConnectWiseError`` hides that."""

    respx.get(TICKETS).mock(return_value=httpx.Response(status, json={"message": "nope"}))

    with pytest.raises(expected) as caught:
        transport.request("GET", "service/tickets")

    assert caught.value.status_code == status
    assert caught.value.message == "nope"


@respx.mock
def test_a_server_error_is_a_server_error(transport: HttpTransport) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(503, json={"message": "down"}))

    with pytest.raises(ServerError) as caught:
        transport.request("GET", "service/tickets")

    assert caught.value.status_code == 503


@respx.mock
def test_every_mapped_exception_descends_from_connectwiseerror(
    transport: HttpTransport,
) -> None:
    """A caller that wants to treat all API failures alike writes one except
    clause; this is the promise that makes that safe."""

    respx.get(TICKETS).mock(return_value=httpx.Response(404, json={"message": "gone"}))

    with pytest.raises(ConnectWiseError):
        transport.request("GET", "service/tickets")


@respx.mock
def test_a_redirect_is_an_error_not_a_silent_success(transport: HttpTransport) -> None:
    """httpx does not follow redirects by default.  Returning the 302 as if it
    were data would hand the caller an empty body and no indication why."""

    respx.get(TICKETS).mock(return_value=httpx.Response(302, headers={"Location": "/elsewhere"}))

    with pytest.raises(ConnectWiseError) as caught:
        transport.request("GET", "service/tickets")

    assert caught.value.status_code == 302


@respx.mock
def test_the_response_is_attached_to_the_exception(transport: HttpTransport) -> None:
    """Enough to debug with: the caller can read headers and the raw body."""

    respx.get(TICKETS).mock(return_value=httpx.Response(400, json={"message": "bad"}))

    with pytest.raises(ValidationError) as caught:
        transport.request("GET", "service/tickets")

    assert caught.value.response is not None
    assert caught.value.response.status_code == 400


# ----------------------------------------------------------------------
# Error messages
# ----------------------------------------------------------------------


@respx.mock
def test_the_capitalised_message_field_is_read_too(transport: HttpTransport) -> None:
    """ConnectWise is inconsistent about this between endpoints."""

    respx.get(TICKETS).mock(return_value=httpx.Response(400, json={"Message": "Invalid board"}))

    with pytest.raises(ValidationError, match="Invalid board"):
        transport.request("GET", "service/tickets")


@respx.mock
def test_a_non_json_body_is_reported_verbatim(transport: HttpTransport) -> None:
    """A gateway between us and ConnectWise returns HTML, not JSON.  Its text is
    the only clue about which hop failed, so it must survive."""

    respx.get(TICKETS).mock(
        return_value=httpx.Response(502, text="<html>Bad Gateway: upstream timed out</html>")
    )

    with pytest.raises(ServerError, match="upstream timed out"):
        transport.request("GET", "service/tickets")


@respx.mock
def test_an_empty_body_still_names_the_status(transport: HttpTransport) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(403, text=""))

    with pytest.raises(ForbiddenError, match="HTTP 403"):
        transport.request("GET", "service/tickets")


@respx.mock
def test_an_error_body_that_is_a_json_array_is_still_reported(
    transport: HttpTransport,
) -> None:
    """ConnectWise answers some validation failures with a bare array of error
    objects rather than a ``{"message": ...}`` envelope.  The transport must
    surface that as a ``ValidationError`` like any other, not fail while trying
    to describe it."""

    respx.get(TICKETS).mock(
        return_value=httpx.Response(400, json=[{"code": "InvalidObject", "message": "Bad board"}])
    )

    with pytest.raises(ValidationError) as caught:
        transport.request("GET", "service/tickets")

    assert "Bad board" in caught.value.message


# ----------------------------------------------------------------------
# Retry and backoff
# ----------------------------------------------------------------------


@respx.mock
def test_a_rate_limit_is_retried_and_the_retry_succeeds(sleeps: list[float]) -> None:
    route = respx.get(TICKETS).mock(
        side_effect=[httpx.Response(429), httpx.Response(200, json=[{"id": 1}])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    assert http.request("GET", "service/tickets").json() == [{"id": 1}]
    http.close()

    assert route.call_count == 2
    assert sleeps == [1.0]


@respx.mock
def test_a_server_error_is_retried(sleeps: list[float]) -> None:
    route = respx.get(TICKETS).mock(
        side_effect=[httpx.Response(500), httpx.Response(502), httpx.Response(200, json=[])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    http.request("GET", "service/tickets")
    http.close()

    assert route.call_count == 3
    assert sleeps == [1.0, 2.0]


@respx.mock
def test_backoff_doubles_and_respects_the_factor(sleeps: list[float]) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(500))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3, backoff_factor=0.5)

    with pytest.raises(ServerError):
        http.request("GET", "service/tickets")
    http.close()

    assert sleeps == [0.5, 1.0, 2.0]


@respx.mock
def test_retries_are_bounded_and_end_in_the_real_error(sleeps: list[float]) -> None:
    """Retrying forever turns a ConnectWise outage into a hung collector.  The
    bound is the point, and the last error reaches the caller."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(429, json={"message": "slow down"}))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=2)

    with pytest.raises(RateLimitError, match="slow down"):
        http.request("GET", "service/tickets")
    http.close()

    assert route.call_count == 3
    assert len(sleeps) == 2


@respx.mock
def test_a_client_error_is_not_retried(sleeps: list[float]) -> None:
    """A 404 will still be a 404 in two seconds.  Retrying it wastes the rate
    limit that the real work needs."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(404, json={"message": "no"}))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    with pytest.raises(NotFoundError):
        http.request("GET", "service/tickets")
    http.close()

    assert route.call_count == 1
    assert sleeps == []


@respx.mock
def test_retry_after_is_preferred_over_the_backoff_schedule(sleeps: list[float]) -> None:
    """ConnectWise tells us when the window reopens.  Ignoring it and using the
    local schedule means either waiting too long or being refused again."""

    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, json=[]),
        ]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    http.request("GET", "service/tickets")
    http.close()

    assert sleeps == [7.0]


@respx.mock
def test_a_retry_after_http_date_falls_back_to_the_schedule(sleeps: list[float]) -> None:
    """``Retry-After`` may legally be an HTTP date.  This library reads only the
    seconds form, so the date form must degrade to the backoff schedule rather
    than crash on ``float("Wed, 21 Oct 2026 07:28:00 GMT")``."""

    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}),
            httpx.Response(200, json=[]),
        ]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    http.request("GET", "service/tickets")
    http.close()

    assert sleeps == [1.0]


@respx.mock
def test_the_rate_limit_error_carries_retry_after(sleeps: list[float]) -> None:
    """A caller scheduling its next poll needs the number, not just the type."""

    respx.get(TICKETS).mock(return_value=httpx.Response(429, headers={"Retry-After": "30"}))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=0)

    with pytest.raises(RateLimitError) as caught:
        http.request("GET", "service/tickets")
    http.close()

    assert caught.value.retry_after == 30.0


@respx.mock
def test_a_connection_failure_is_retried_then_wrapped(sleeps: list[float]) -> None:
    route = respx.get(TICKETS).mock(side_effect=httpx.ConnectError("connection refused"))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=2)

    with pytest.raises(ConnectWiseError, match="HTTP request failed"):
        http.request("GET", "service/tickets")
    http.close()

    assert route.call_count == 3
    assert len(sleeps) == 2


@respx.mock
def test_a_transient_connection_failure_recovers(sleeps: list[float]) -> None:
    route = respx.get(TICKETS).mock(
        side_effect=[httpx.ConnectError("reset"), httpx.Response(200, json=[{"id": 9}])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    assert http.request("GET", "service/tickets").json() == [{"id": 9}]
    http.close()

    assert route.call_count == 2


@respx.mock
def test_max_retries_zero_means_exactly_one_attempt(sleeps: list[float]) -> None:
    route = respx.get(TICKETS).mock(return_value=httpx.Response(500))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=0)

    with pytest.raises(ServerError):
        http.request("GET", "service/tickets")
    http.close()

    assert route.call_count == 1
    assert sleeps == []


# ----------------------------------------------------------------------
# Request counting
# ----------------------------------------------------------------------


@respx.mock
def test_every_attempt_is_counted_retries_included(sleeps: list[float]) -> None:
    """A retry spends the rate budget exactly as the first attempt did, and the
    caller cannot see it happen, so the transport has to count it."""

    respx.get(TICKETS).mock(
        side_effect=[httpx.Response(503), httpx.Response(429), httpx.Response(200, json=[])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=3)

    http.request("GET", "service/tickets")

    assert http.request_count == 3
    http.close()


@respx.mock
def test_attempts_that_fail_at_the_network_are_counted(sleeps: list[float]) -> None:
    respx.get(TICKETS).mock(
        side_effect=[httpx.ConnectError("refused"), httpx.Response(200, json=[])]
    )
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=1)

    http.request("GET", "service/tickets")

    assert http.request_count == 2
    http.close()


@respx.mock
def test_a_failed_request_still_counts_what_it_spent(sleeps: list[float]) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(500))
    http = HttpTransport(API_URL, BasicAuth(**CREDENTIALS), max_retries=2)

    with pytest.raises(ServerError):
        http.request("GET", "service/tickets")

    assert http.request_count == 3
    http.close()


@respx.mock
def test_the_count_is_readable_from_the_client() -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    with ConnectWiseClient(**CREDENTIALS, api_url=API_URL, max_retries=0) as cw:
        assert cw.request_count == 0
        cw.service.tickets.get()
        cw.service.tickets.get()
        assert cw.request_count == 2
