"""Phase 1 tools: read-only lookups against an in-memory fake store.

The data mirrors the running example from the learning guide: order 4521 is in transit
and was charged twice. Phase 3 replaces this store with Orders and Payments MCP servers.
"""

from typing import Any

from app.tools.registry import Tool, ToolError, ToolRegistry

ORDERS: dict[str, dict[str, Any]] = {
    "4521": {
        "order_id": "4521",
        "customer_id": "cust_001",
        "status": "in_transit",
        "carrier": "FastShip",
        "tracking_number": "FS123456789",
        "estimated_delivery": "2026-12-22",
        "total": "49.00",
        "currency": "USD",
    },
    "4522": {
        "order_id": "4522",
        "customer_id": "cust_002",
        "status": "delivered",
        "carrier": "FastShip",
        "tracking_number": "FS987654321",
        "estimated_delivery": "2026-12-15",
        "total": "18.50",
        "currency": "USD",
    },
}

PAYMENTS: dict[str, list[dict[str, Any]]] = {
    "4521": [
        {"payment_id": "pay_9001", "amount": "49.00", "currency": "USD", "status": "captured", "created_at": "2026-12-10T09:14:03Z"},
        {"payment_id": "pay_9002", "amount": "49.00", "currency": "USD", "status": "captured", "created_at": "2026-12-10T09:14:41Z"},
    ],
    "4522": [
        {"payment_id": "pay_9010", "amount": "18.50", "currency": "USD", "status": "captured", "created_at": "2026-12-11T17:02:00Z"},
    ],
}

_ORDER_ID_SCHEMA = {
    "type": "object",
    "properties": {
        "order_id": {"type": "string", "description": "The order number, digits only, e.g. '4521'."}
    },
    "required": ["order_id"],
    "additionalProperties": False,
}


def get_order(order_id: str) -> dict[str, Any]:
    order = ORDERS.get(order_id.lstrip("#"))
    if order is None:
        raise ToolError(f"Order {order_id} not found.")
    return order


def list_payments(order_id: str) -> dict[str, Any]:
    key = order_id.lstrip("#")
    if key not in ORDERS:
        raise ToolError(f"Order {order_id} not found.")
    return {"order_id": key, "payments": PAYMENTS.get(key, [])}


def build_registry() -> ToolRegistry:
    return ToolRegistry(
        [
            Tool(
                name="get_order",
                description=(
                    "Look up one order: status, carrier, tracking number, estimated "
                    "delivery date and total. Use it for any question about where an order is."
                ),
                input_schema=_ORDER_ID_SCHEMA,
                handler=get_order,
            ),
            Tool(
                name="list_payments",
                description=(
                    "List every payment recorded for an order, with amount, status and time. "
                    "Use it for billing questions such as a suspected double charge."
                ),
                input_schema=_ORDER_ID_SCHEMA,
                handler=list_payments,
            ),
        ]
    )
