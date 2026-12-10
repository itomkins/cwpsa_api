"""The generic CRUD endpoint — one class standing in for 136 resources.

Because every resource shares this code, a defect here is a defect everywhere
at once.  The parameter mapping in particular is load-bearing: ConnectWise
ignores a query parameter it does not recognise rather than rejecting it, so a
name that fails to translate produces a successful response over the wrong set
of rows.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from cwpsa_api.endpoint import Endpoint
from cwpsa_api.exceptions import PaginationLimitError, UnexpectedResponseError
from cwpsa_api.transport import HttpTransport
from tests.conftest import API_URL

TICKETS = f"{API_URL}/service/tickets"


@pytest.fixture
def tickets(transport: HttpTransport) -> Endpoint:
    return Endpoint(transport, "service/tickets")


# ----------------------------------------------------------------------
# Reading one
# ----------------------------------------------------------------------


@respx.mock
def test_get_by_id_fetches_that_resource(tickets: Endpoint) -> None:
    respx.get(f"{TICKETS}/12345").mock(
        return_value=httpx.Response(200, json={"id": 12345, "summary": "Printer down"})
    )

    assert tickets.get(12345) == {"id": 12345, "summary": "Printer down"}


@respx.mock
def test_get_by_id_selects_fields_when_asked(tickets: Endpoint) -> None:
    """``fields`` is the difference between a 2KB ticket and a 200-byte one.

    The by-id branch used to build no query string at all, so this argument was
    accepted and silently dropped: the caller got the whole record back and no
    indication that the request they wrote was not the request that was sent.
    """

    route = respx.get(f"{TICKETS}/12345").mock(
        return_value=httpx.Response(200, json={"id": 12345, "summary": "Printer down"})
    )

    tickets.get(12345, fields=["id", "summary"])

    assert route.calls.last.request.url.params["fields"] == "id,summary"


@respx.mock
def test_a_filter_alongside_an_id_is_refused(tickets: Endpoint) -> None:
    """Fetching one resource by id cannot also be filtered.

    ConnectWise ignores the parameter, so the request succeeds and returns the
    ticket whether or not it matched — a caller checking "is this ticket still
    open" would be told yes about a closed one.  A caller that writes this has
    made a mistake, and the mistake belongs in a traceback.
    """

    with pytest.raises(ValueError, match="conditions"):
        tickets.get(12345, conditions="closedFlag=false")


# ----------------------------------------------------------------------
# Reading many
# ----------------------------------------------------------------------


@respx.mock
def test_python_argument_names_are_translated_to_connectwise_ones(tickets: Endpoint) -> None:
    """ConnectWise silently ignores a parameter it does not know.

    So ``child_conditions`` reaching the wire unmapped is not an error: it is a
    200 over every row on the board, which looks exactly like a correct answer.
    """

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    tickets.get(
        conditions="closedFlag=false",
        child_conditions="notes/id>0",
        custom_field_conditions="caption='Region'",
        order_by="dateEntered desc",
        fields=["id", "summary"],
        page=2,
        page_size=50,
    )

    assert dict(route.calls.last.request.url.params) == {
        "conditions": "closedFlag=false",
        "childConditions": "notes/id>0",
        "customFieldConditions": "caption='Region'",
        "orderBy": "dateEntered desc",
        "fields": "id,summary",
        "page": "2",
        "pageSize": "50",
    }


@respx.mock
def test_unsupplied_filters_are_left_off_entirely(tickets: Endpoint) -> None:
    """An empty ``conditions=`` is not the same as no conditions."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[]))

    tickets.get(page_size=10)

    assert dict(route.calls.last.request.url.params) == {"pageSize": "10"}


@respx.mock
def test_get_without_an_id_returns_the_list(tickets: Endpoint) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}, {"id": 2}]))

    assert tickets.get() == [{"id": 1}, {"id": 2}]


# ----------------------------------------------------------------------
# Pagination
# ----------------------------------------------------------------------


@respx.mock
def test_get_all_walks_every_page(tickets: Endpoint) -> None:
    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(200, json=[{"id": 1}, {"id": 2}]),
            httpx.Response(200, json=[{"id": 3}]),
        ]
    )

    assert [row["id"] for row in tickets.get_all(page_size=2)] == [1, 2, 3]


@respx.mock
def test_get_all_asks_for_successive_pages(tickets: Endpoint) -> None:
    route = respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(200, json=[{"id": 1}]),
            httpx.Response(200, json=[{"id": 2}]),
            httpx.Response(200, json=[]),
        ]
    )

    list(tickets.get_all(page_size=1))

    assert [call.request.url.params["page"] for call in route.calls] == ["1", "2", "3"]


@respx.mock
def test_get_all_stops_when_the_total_is_an_exact_multiple(tickets: Endpoint) -> None:
    """A full last page is indistinguishable from a page with more behind it,
    so one empty page is the cost of knowing the walk is finished."""

    route = respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(200, json=[{"id": 1}, {"id": 2}]),
            httpx.Response(200, json=[]),
        ]
    )

    assert len(list(tickets.get_all(page_size=2))) == 2
    assert route.call_count == 2


@respx.mock
def test_get_all_carries_its_filters_onto_every_page(tickets: Endpoint) -> None:
    """Dropping the filter after page one silently widens the result set."""

    route = respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(200, json=[{"id": 1}]),
            httpx.Response(200, json=[]),
        ]
    )

    list(tickets.get_all(conditions="board/id=3", page_size=1))

    assert all(call.request.url.params["conditions"] == "board/id=3" for call in route.calls)


@respx.mock
def test_get_all_is_lazy(tickets: Endpoint) -> None:
    """It returns a generator: building the request list eagerly would pull the
    whole board into memory before the caller saw the first row."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}]))

    rows = tickets.get_all(page_size=1)

    assert route.call_count == 0
    assert next(rows)["id"] == 1
    assert route.call_count == 1


@respx.mock
def test_get_all_raises_rather_than_walking_full_pages_forever(tickets: Endpoint) -> None:
    """A proxy that ignores ``page`` answers page 1 every time. Without a bound
    the generator never ends; with a silent ``break`` the caller gets a
    truncated set that looks complete. It has to be an error."""

    route = respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}]))

    with pytest.raises(PaginationLimitError, match=r"service/tickets.*after 3 pages"):
        list(tickets.get_all(page_size=1, max_pages=3))

    assert route.call_count == 3


@respx.mock
def test_get_all_yields_every_row_before_reaching_the_bound(tickets: Endpoint) -> None:
    """The rows already fetched are delivered; the error comes after them."""

    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}]))
    seen: list[int] = []

    with pytest.raises(PaginationLimitError):
        for row in tickets.get_all(page_size=1, max_pages=2):
            seen.append(row["id"])

    assert seen == [1, 1]


@respx.mock
def test_get_all_finishing_on_its_last_allowed_page_is_not_an_error(tickets: Endpoint) -> None:
    respx.get(TICKETS).mock(
        side_effect=[
            httpx.Response(200, json=[{"id": 1}]),
            httpx.Response(200, json=[]),
        ]
    )

    assert [row["id"] for row in tickets.get_all(page_size=1, max_pages=2)] == [1]


def test_get_all_refuses_a_max_pages_below_one(tickets: Endpoint) -> None:
    with pytest.raises(ValueError, match="max_pages"):
        list(tickets.get_all(max_pages=0))


@respx.mock
def test_get_all_refuses_a_page_that_is_not_a_list(tickets: Endpoint) -> None:
    """Iterating an object yields its keys, so ``{"message": ...}`` would come
    back as one row called "message" rather than as an error."""

    respx.get(TICKETS).mock(return_value=httpx.Response(200, json={"message": "proxy says no"}))

    with pytest.raises(UnexpectedResponseError, match=r"service/tickets page 1.*array.*dict"):
        list(tickets.get_all())


@respx.mock
def test_get_all_refuses_a_row_that_is_not_an_object(tickets: Endpoint) -> None:
    respx.get(TICKETS).mock(return_value=httpx.Response(200, json=[{"id": 1}, 7]))

    with pytest.raises(UnexpectedResponseError, match=r"page 1, row 1.*object.*int"):
        list(tickets.get_all())


# ----------------------------------------------------------------------
# Counting
# ----------------------------------------------------------------------


@respx.mock
def test_count_hits_the_count_sub_resource(tickets: Endpoint) -> None:
    route = respx.get(f"{TICKETS}/count").mock(return_value=httpx.Response(200, json={"count": 42}))

    assert tickets.count(conditions="closedFlag=false") == 42
    assert route.calls.last.request.url.params["conditions"] == "closedFlag=false"


@respx.mock
def test_count_accepts_the_capitalised_spelling(tickets: Endpoint) -> None:
    respx.get(f"{TICKETS}/count").mock(return_value=httpx.Response(200, json={"Count": 7}))

    assert tickets.count() == 7


@respx.mock
def test_a_response_with_no_count_is_an_error_not_a_zero(tickets: Endpoint) -> None:
    """Zero is a legitimate answer to "how many tickets breached SLA".

    Returning it for "the response did not contain a count" makes an outage
    read as a clean board, which is the most dangerous possible way to be
    wrong about this number.
    """

    respx.get(f"{TICKETS}/count").mock(return_value=httpx.Response(200, json={"total": 5}))

    with pytest.raises(ValueError, match="count"):
        tickets.count()


@respx.mock
def test_a_genuine_zero_is_returned(tickets: Endpoint) -> None:
    respx.get(f"{TICKETS}/count").mock(return_value=httpx.Response(200, json={"count": 0}))

    assert tickets.count() == 0


# ----------------------------------------------------------------------
# Writing
# ----------------------------------------------------------------------


@respx.mock
def test_create_posts_the_body(tickets: Endpoint) -> None:
    route = respx.post(TICKETS).mock(return_value=httpx.Response(201, json={"id": 5}))

    assert tickets.create({"summary": "New"}) == {"id": 5}
    assert route.calls.last.request.read() == b'{"summary":"New"}'


@respx.mock
def test_update_sends_a_json_patch_array(tickets: Endpoint) -> None:
    route = respx.patch(f"{TICKETS}/5").mock(return_value=httpx.Response(200, json={"id": 5}))

    tickets.update(5, {"status": {"name": "Closed"}})

    assert route.calls.last.request.read() == (
        b'[{"op":"replace","path":"status","value":{"name":"Closed"}}]'
    )


@respx.mock
def test_update_passes_a_prebuilt_patch_through(tickets: Endpoint) -> None:
    route = respx.patch(f"{TICKETS}/5").mock(return_value=httpx.Response(200, json={"id": 5}))

    tickets.update(5, [{"op": "remove", "path": "owner"}])

    assert route.calls.last.request.read() == b'[{"op":"remove","path":"owner"}]'


@respx.mock
def test_replace_puts_the_whole_resource(tickets: Endpoint) -> None:
    route = respx.put(f"{TICKETS}/5").mock(return_value=httpx.Response(200, json={"id": 5}))

    tickets.replace(5, {"summary": "Replaced"})

    assert route.calls.last.request.method == "PUT"


@respx.mock
def test_delete_removes_by_id(tickets: Endpoint) -> None:
    route = respx.delete(f"{TICKETS}/5").mock(return_value=httpx.Response(204))

    assert tickets.delete(5) is None
    assert route.called


# ----------------------------------------------------------------------
# Nesting and identity
# ----------------------------------------------------------------------


@respx.mock
def test_child_scopes_a_new_endpoint_under_a_parent(tickets: Endpoint) -> None:
    route = respx.get(f"{TICKETS}/5/notes").mock(return_value=httpx.Response(200, json=[]))

    tickets.child(5, "notes").get()

    assert route.called


def test_child_returns_a_new_endpoint_leaving_the_parent_alone(tickets: Endpoint) -> None:
    notes = tickets.child(5, "notes")

    assert isinstance(notes, Endpoint)
    assert repr(notes) == "Endpoint('service/tickets/5/notes')"
    assert repr(tickets) == "Endpoint('service/tickets')"


def test_surrounding_slashes_are_normalised_away(transport: HttpTransport) -> None:
    assert repr(Endpoint(transport, "/service/tickets/")) == "Endpoint('service/tickets')"
