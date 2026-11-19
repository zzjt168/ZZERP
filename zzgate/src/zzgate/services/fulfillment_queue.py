"""当日待发货 / 待开单队列（履约工作台 · 必做包 W）。

队列类型：
- ``pending_bill``（待开单）：``sale_out`` 且 status∈{draft, pending_bill}
  或 ``fulfillment_status=pending_bill``
- ``pending_ship``（待发货）：``sale_out`` 且已确认未发运
  （status∈{confirmed, to_ship}，或 fulfillment_status=pending_ship，
  或 posted 且无 waybill_no）

默认按业务日 = ``as_of``（当日）过滤；旁路只读。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable, Literal

QueueKind = Literal["pending_bill", "pending_ship"]
VALID_QUEUE_KINDS = frozenset({"pending_bill", "pending_ship"})

_PENDING_BILL_STATUSES = frozenset({"draft", "pending_bill"})
_PENDING_SHIP_STATUSES = frozenset({"confirmed", "to_ship"})


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def classify_fulfillment(order: dict[str, Any]) -> QueueKind | None:
    """Return queue kind for a sale_out order, or None if not queued."""
    if order.get("doc_type") != "sale_out":
        return None
    if order.get("deleted_at"):
        return None
    explicit = str(order.get("fulfillment_status") or "").strip()
    if explicit in VALID_QUEUE_KINDS:
        return explicit  # type: ignore[return-value]
    status = str(order.get("status") or "").strip()
    if status in _PENDING_BILL_STATUSES:
        return "pending_bill"
    if status in _PENDING_SHIP_STATUSES:
        return "pending_ship"
    if status == "posted":
        waybill = order.get("waybill_no")
        if waybill is None or str(waybill).strip() == "":
            return "pending_ship"
    return None


def _row_from_order(order: dict[str, Any], kind: QueueKind) -> dict[str, Any]:
    biz = _as_date(order.get("biz_date"))
    return {
        "doc_id": order.get("doc_id"),
        "doc_no": order.get("doc_no"),
        "doc_type": order.get("doc_type"),
        "biz_date": biz.isoformat() if biz else order.get("biz_date"),
        "partner_code": order.get("partner_code"),
        "status": order.get("status"),
        "fulfillment_status": kind,
        "total_qty": float(order.get("total_qty") or 0),
        "total_amount_fen": int(order.get("total_amount_fen") or 0),
        "waybill_no": order.get("waybill_no") or None,
        "ship_address_id": order.get("ship_address_id"),
        "line_count": len(order.get("lines") or []),
    }


def build_fulfillment_queue(
    orders: Iterable[dict[str, Any]],
    *,
    as_of: date,
    queue: str | None = None,
    partner_code: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    if queue is not None and queue not in VALID_QUEUE_KINDS:
        raise ValueError(
            f"invalid queue={queue!r}; expected one of {sorted(VALID_QUEUE_KINDS)}"
        )
    pending_bill: list[dict[str, Any]] = []
    pending_ship: list[dict[str, Any]] = []
    for order in orders:
        kind = classify_fulfillment(order)
        if kind is None:
            continue
        biz = _as_date(order.get("biz_date"))
        if biz != as_of:
            continue
        if partner_code and str(order.get("partner_code") or "") != partner_code:
            continue
        row = _row_from_order(order, kind)
        if kind == "pending_bill":
            pending_bill.append(row)
        else:
            pending_ship.append(row)

    def _sort(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows.sort(key=lambda r: (str(r.get("doc_no") or ""),))
        return rows

    pending_bill = _sort(pending_bill)
    pending_ship = _sort(pending_ship)

    if queue == "pending_bill":
        items = pending_bill
    elif queue == "pending_ship":
        items = pending_ship
    else:
        items = pending_bill + pending_ship

    clipped = items[: max(1, min(int(limit), 500))]
    return {
        "as_of_date": as_of.isoformat(),
        "filters": {"queue": queue, "partner_code": partner_code},
        "summary": {
            "pending_bill_count": len(pending_bill),
            "pending_ship_count": len(pending_ship),
            "pending_bill_amount_fen": sum(
                int(r["total_amount_fen"]) for r in pending_bill
            ),
            "pending_ship_amount_fen": sum(
                int(r["total_amount_fen"]) for r in pending_ship
            ),
            "total_count": len(pending_bill) + len(pending_ship),
        },
        "pending_bill": pending_bill if queue in (None, "pending_bill") else [],
        "pending_ship": pending_ship if queue in (None, "pending_ship") else [],
        "items": clipped,
        "count": len(clipped),
        "note": "旁路只读；当日履约工作台；待开单=draft/pending_bill；待发货=confirmed/to_ship或已过账无运单",
    }


__all__ = [
    "VALID_QUEUE_KINDS",
    "build_fulfillment_queue",
    "classify_fulfillment",
]
