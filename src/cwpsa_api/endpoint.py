"""Generic CRUD endpoint — the core abstraction for every ConnectWise resource."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, overload

from cwpsa_api.exceptions import PaginationLimitError, UnexpectedResponseError
from cwpsa_api.patch import dict_to_json_patch
from cwpsa_api.transport import HttpTransport

_PARAM_MAPPING: dict[str, str] = {
    "conditions": "conditions",
    "child_conditions": "childConditions",
    "custom_field_conditions": "customFieldConditions",
    "order_by": "orderBy",
    "fields": "fields",
    "page": "page",
    "page_size": "pageSize",
}


class Endpoint:
    """Represents a single REST resource (e.g. ``/service/tickets``).

    Every ConnectWise resource follows identical CRUD semantics, so this
    single class handles them all.  Module classes expose named instances
    of ``Endpoint`` as cached properties.
    """

    def __init__(self, transport: HttpTransport, path: str) -> None:
        self._transport = transport
        self._path = path.strip("/")

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    @overload
    def get(self, id: int, *, fields: list[str] | None = None) -> dict[str, Any]: ...

    @overload
    def get(
        self,
        id: None = None,
        *,
        conditions: str | None = None,
        child_conditions: str | None = None,
        custom_field_conditions: str | None = None,
        order_by: str | None = None,
        fields: list[str] | None = None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> list[dict[str, Any]]: ...

    def get(
        self,
        id: int | None = None,
        *,
        conditions: str | None = None,
        child_conditions: str | None = None,
        custom_field_conditions: str | None = None,
        order_by: str | None = None,
        fields: list[str] | None = None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """Fetch a single resource by *id*, or a list with optional filters.

        When *id* is provided the return type is a single ``dict``, and
        ``fields`` is the only other argument that means anything: ConnectWise
        ignores list filters on a single-resource fetch, so passing one raises
        rather than returning the resource as though it had matched.
        Otherwise a ``list[dict]`` is returned (one page of results).
        """
        if id is not None:
            ignored = {
                "conditions": conditions,
                "child_conditions": child_conditions,
                "custom_field_conditions": custom_field_conditions,
                "order_by": order_by,
                "page": page,
                "page_size": page_size,
            }
            supplied = sorted(name for name, value in ignored.items() if value is not None)
            if supplied:
                raise ValueError(
                    f"{', '.join(supplied)} cannot be combined with an id: ConnectWise "
                    f"ignores list filters on a single-resource fetch, so the request "
                    f"would succeed and return {self._path}/{id} regardless of the filter"
                )
            resp = self._transport.request(
                "GET", f"{self._path}/{id}", params=self._build_params(fields=fields)
            )
            return resp.json()  # type: ignore[no-any-return]

        params = self._build_params(
            conditions=conditions,
            child_conditions=child_conditions,
            custom_field_conditions=custom_field_conditions,
            order_by=order_by,
            fields=fields,
            page=page,
            page_size=page_size,
        )
        resp = self._transport.request("GET", self._path, params=params)
        return resp.json()  # type: ignore[no-any-return]

    def get_all(
        self,
        *,
        conditions: str | None = None,
        child_conditions: str | None = None,
        custom_field_conditions: str | None = None,
        order_by: str | None = None,
        fields: list[str] | None = None,
        page_size: int = 1000,
        max_pages: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        """Auto-paginate through *all* matching resources.

        Yields one ``dict`` at a time.  Fetches page-by-page with
        *page_size* items per request (max 1000).  Stops when a page
        returns fewer items than *page_size*.

        Raises :class:`~cwpsa_api.exceptions.PaginationLimitError` if
        *max_pages* pages have all come back full: either the result set
        really is that large (raise *max_pages*), or something between here
        and ConnectWise is ignoring the ``page`` parameter and would otherwise
        repeat page 1 forever.  Raises
        :class:`~cwpsa_api.exceptions.UnexpectedResponseError` if a page is not
        a list of objects.
        """
        if max_pages < 1:
            raise ValueError(f"max_pages must be at least 1, got {max_pages}")

        for page in range(1, max_pages + 1):
            params = self._build_params(
                conditions=conditions,
                child_conditions=child_conditions,
                custom_field_conditions=custom_field_conditions,
                order_by=order_by,
                fields=fields,
                page=page,
                page_size=page_size,
            )
            resp = self._transport.request("GET", self._path, params=params)
            items = self._page_rows(resp.json(), page)
            yield from items
            if len(items) < page_size:
                return

        raise PaginationLimitError(
            f"{self._path}: still receiving full pages of {page_size} after "
            f"{max_pages} pages. Pass a larger max_pages if the result set really "
            f"is that large; otherwise the server may be ignoring the page parameter"
        )

    def _page_rows(self, body: Any, page: int) -> list[dict[str, Any]]:
        """Check that a page is a list of objects, as ConnectWise promises."""
        if not isinstance(body, list):
            raise UnexpectedResponseError(
                f"{self._path} page {page}: expected a JSON array, got {type(body).__name__}"
            )
        for index, row in enumerate(body):
            if not isinstance(row, dict):
                raise UnexpectedResponseError(
                    f"{self._path} page {page}, row {index}: expected a JSON object, "
                    f"got {type(row).__name__}"
                )
        return body

    def count(
        self,
        *,
        conditions: str | None = None,
        child_conditions: str | None = None,
        custom_field_conditions: str | None = None,
    ) -> int:
        """Return the total count of matching resources."""
        params = self._build_params(
            conditions=conditions,
            child_conditions=child_conditions,
            custom_field_conditions=custom_field_conditions,
        )
        resp = self._transport.request("GET", f"{self._path}/count", params=params)
        data = resp.json()
        if isinstance(data, dict):
            for key in ("count", "Count"):
                if key in data:
                    return int(data[key])
        raise ValueError(f"{self._path}/count returned no count field: {data!r}")

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        """POST — create a new resource."""
        resp = self._transport.request("POST", self._path, json=data)
        return resp.json()  # type: ignore[no-any-return]

    def update(self, id: int, data: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
        """PATCH — partial update via JSON Patch.

        Accepts either a plain ``dict`` (auto-converted to JSON Patch
        ``[{"op": "replace", ...}]`` array) or a pre-built patch list.
        """
        resp = self._transport.request("PATCH", f"{self._path}/{id}", json=dict_to_json_patch(data))
        return resp.json()  # type: ignore[no-any-return]

    def replace(self, id: int, data: dict[str, Any]) -> dict[str, Any]:
        """PUT — full resource replacement."""
        resp = self._transport.request("PUT", f"{self._path}/{id}", json=data)
        return resp.json()  # type: ignore[no-any-return]

    def delete(self, id: int) -> None:
        """DELETE — remove a resource by ID."""
        self._transport.request("DELETE", f"{self._path}/{id}")

    # ------------------------------------------------------------------
    # Nested resources
    # ------------------------------------------------------------------

    def child(self, parent_id: int, child_path: str) -> Endpoint:
        """Return a new ``Endpoint`` scoped to a nested resource.

        Example::

            sites = client.company.companies.child(250, "sites").get()
        """
        return Endpoint(self._transport, f"{self._path}/{parent_id}/{child_path}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_params(**kwargs: Any) -> dict[str, Any]:
        """Build query-parameter dict, omitting ``None`` values and
        mapping Python names to ConnectWise parameter names."""
        params: dict[str, Any] = {}
        for py_name, cw_name in _PARAM_MAPPING.items():
            value = kwargs.get(py_name)
            if value is None:
                continue
            if py_name == "fields" and isinstance(value, list):
                value = ",".join(value)
            params[cw_name] = value
        return params

    def __repr__(self) -> str:
        return f"Endpoint({self._path!r})"
