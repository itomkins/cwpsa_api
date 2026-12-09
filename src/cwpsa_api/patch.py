"""Convert plain dicts to JSON Patch (RFC 6902) arrays for ConnectWise PATCH endpoints."""

from __future__ import annotations

from typing import Any


def dict_to_json_patch(
    data: dict[str, Any] | list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert a flat or nested dict into a JSON Patch operation array.

    ConnectWise PATCH endpoints expect:
        [{"op": "replace", "path": "fieldName", "value": <value>}, ...]

    Nested dicts are kept as-is (not flattened to slash-separated paths),
    matching ConnectWise's native format.

    If *data* is already a list (caller pre-built patch ops), it passes through unchanged.

    Examples:
        >>> dict_to_json_patch({"status": {"name": "Closed"}, "priority": {"id": 3}})
        [
            {"op": "replace", "path": "status", "value": {"name": "Closed"}},
            {"op": "replace", "path": "priority", "value": {"id": 3}},
        ]
    """
    if isinstance(data, list):
        return data

    return [{"op": "replace", "path": key, "value": value} for key, value in data.items()]
