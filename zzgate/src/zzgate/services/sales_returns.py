"""销售退货列表与金额汇总（必做包 W）。

口径：``doc_type=sale_return``；默认过滤软删；金额单位分。
旁路只读；演示数据 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _order_amount_fen(order: dict[str, Any]) -> int:
    if order.get("total_amount_fen") is not None:
        return int(order["total_amount_fen"])
    return sum(int(line.get("amount_fen") or 0) for line in (order.get("lines") or []))


def summarize_returns(items: Iterable[dict[str, Any]]) -> dict[str, Any]:
    doc_count = 0
    qty = 0.0
    amount = 0
    by_partner: dict[str, dict[str, Any]] = {}
    for row in items:
        doc_count += 1
        q = float(row.get("total_qty") or 0)
        a = int(row.get("total_amount_fen") or 0)
        qty += q
        amount += a
        code = str(row.get("partner_code") or "") or "(unknown)"
        bucket = by_partner.setdefault(
            code,
            {"partner_code": code, "doc_count": 0, "total_qty": 0.0, "total_amount_fen": 0},
        )
        bucket["doc_count"] += 1
        bucket["total_qty"] = float(bucket["total_qty"]) + q
        bucket["total_amount_fen"] = int(bucket["total_amount_fen"]) + a
    return {
        "doc_count": doc_count,
        "total_qty": qty,
        "total_amount_fen": amount,
        "partner_count": len(by_partner),
        "by_partner": sorted(
            by_partner.values(),
            key=lambda r: (-int(r["total_amount_fen"]), str(r["partner_code"])),
        ),
    }


def build_sales_returns(
    orders: Iterable[dict[str, Any]],
    *,
    partner_code: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    for order in orders:
        if order.get("doc_type") != "sale_return":
            continue
        if partner_code and str(order.get("partner_code") or "") != partner_code:
            continue
        if status and str(order.get("status") or "") != status:
            continue
        biz = _as_date(order.get("biz_date"))
        if date_from and (biz is None or biz < date_from):
            continue
        if date_to and (biz is None or biz > date_to):
            continue
        items.append(
            {
                "doc_id": order.get("doc_id"),
                "doc_no": order.get("doc_no"),
                "doc_type": "sale_return",
                "biz_date": biz.isoformat() if biz else order.get("biz_date"),
                "partner_code": order.get("partner_code"),
                "status": order.get("status"),
                "total_qty": float(order.get("total_qty") or 0),
                "total_amount_fen": _order_amount_fen(order),
                "tax_amount_fen": int(order.get("tax_amount_fen") or 0),
                "line_count": len(order.get("lines") or []),
            }
        )
    items.sort(
        key=lambda r: (str(r.get("biz_date") or ""), str(r.get("doc_no") or "")),
        reverse=True,
    )
    summary = summarize_returns(items)
    clipped = items[: max(1, min(int(limit), 500))]
    return {
        "filters": {
            "partner_code": partner_code,
            "status": status,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        },
        "summary": summary,
        "items": clipped,
        "count": len(clipped),
        "note": "旁路只读；doc_type=sale_return；金额单位分；summary 按全量过滤结果汇总",
    }


__all__ = [
    "build_sales_returns",
    "summarize_returns",
]
