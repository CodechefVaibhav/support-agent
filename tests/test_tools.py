import json

import pytest

from app.tools.registry import Tool, ToolError, ToolRegistry
from app.tools.support_tools import build_registry


def test_specs_are_sorted_and_strict():
    specs = build_registry().specs()
    assert [s["name"] for s in specs] == ["get_order", "list_payments"]
    for spec in specs:
        assert spec["strict"] is True
        assert spec["input_schema"]["additionalProperties"] is False


def test_get_order_returns_json():
    out = json.loads(build_registry().execute("get_order", {"order_id": "4521"}))
    assert out["status"] == "in_transit"
    assert out["carrier"] == "FastShip"


def test_order_id_with_hash_prefix_is_accepted():
    out = json.loads(build_registry().execute("get_order", {"order_id": "#4521"}))
    assert out["order_id"] == "4521"


def test_list_payments_shows_duplicate_charge():
    out = json.loads(build_registry().execute("list_payments", {"order_id": "4521"}))
    assert [p["amount"] for p in out["payments"]] == ["49.00", "49.00"]


@pytest.mark.parametrize(
    ("name", "args", "message"),
    [
        ("get_order", {"order_id": "9999"}, "not found"),
        ("get_order", {}, "Missing required"),
        ("get_order", {"order_id": "4521", "extra": 1}, "Unexpected"),
        ("delete_everything", {}, "Unknown tool"),
    ],
)
def test_bad_calls_raise_tool_error(name, args, message):
    with pytest.raises(ToolError, match=message):
        build_registry().execute(name, args)


def test_duplicate_tool_names_rejected():
    tool = Tool("t", "d", {"type": "object", "properties": {}}, lambda: None)
    with pytest.raises(ValueError):
        ToolRegistry([tool, tool])
