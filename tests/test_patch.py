"""JSON Patch conversion — the shape ConnectWise PATCH endpoints demand."""

from __future__ import annotations

from cwpsa_api.patch import dict_to_json_patch


def test_flat_dict_becomes_one_replace_op_per_key() -> None:
    assert dict_to_json_patch({"summary": "New title", "budgetHours": 4}) == [
        {"op": "replace", "path": "summary", "value": "New title"},
        {"op": "replace", "path": "budgetHours", "value": 4},
    ]


def test_nested_values_are_kept_whole() -> None:
    """ConnectWise wants ``{"path": "status", "value": {...}}``.

    Flattening this to ``status/name`` is the obvious-looking alternative and
    it is wrong: ConnectWise rejects the slash form on reference fields.
    """

    assert dict_to_json_patch({"status": {"name": "Closed"}}) == [
        {"op": "replace", "path": "status", "value": {"name": "Closed"}},
    ]


def test_key_order_is_preserved() -> None:
    """Order is observable: ConnectWise applies the ops in sequence.

    Setting a board and then a status on that board only works one way round,
    so the caller's ordering has to survive the conversion.
    """

    data = {"board": {"id": 3}, "status": {"id": 42}, "priority": {"id": 1}}
    assert [op["path"] for op in dict_to_json_patch(data)] == ["board", "status", "priority"]


def test_a_prebuilt_patch_list_passes_through_unchanged() -> None:
    """The escape hatch for ops this helper cannot express — ``add``, ``remove``."""

    ops = [
        {"op": "remove", "path": "resources"},
        {"op": "add", "path": "customFields/-", "value": {"id": 7, "value": "x"}},
    ]
    assert dict_to_json_patch(ops) is ops  # type: ignore[arg-type]


def test_empty_dict_yields_no_ops() -> None:
    assert dict_to_json_patch({}) == []


def test_none_is_carried_through_as_a_value() -> None:
    """Clearing a field is ``value: null``, not an absent key.

    A conversion that dropped ``None`` would turn "unassign this ticket" into
    a no-op that reports success.
    """

    assert dict_to_json_patch({"owner": None}) == [
        {"op": "replace", "path": "owner", "value": None},
    ]
