"""月度毛利粗算（必做包 T）：销售额 − 成本；成本可空。

口径对齐 §4 毛利（含税销售额 − 行 cost_fen）；``sale_return`` 冲减。
- 行缺 ``cost_fen`` / 为空：不捏造成本；计入 ``cost_missing_lines``
- ``gross_profit_fen``：成本齐全时 = sales − cogs；否则 null
- ``gross_profit_rough_fen``：粗算 = sales − known_cogs（缺成本当 0）
- ``cost_complete``：该月是否全部行有成本

演示数据默认 ``examples/api_readonly_fixture.json``；旁路只读；软删单不计。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any, Iterable


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    return date.fromisoformat(text[:10])


def _month_key(biz: date) -> str:
    return f"{biz.year:04d}-{biz.month:02d}"


def _line_cost_fen(line: dict[str, Any]) -> tuple[int | None, bool]:
    """Return (cost_fen, missing). missing=True when cost absent/null/blank."""
    if "cost_fen" not in line:
        return None, True
    raw = line.get("cost_fen")
    if raw is None:
        return None, True
    if isinstance(raw, str) and not raw.strip():
        return None, True
    try:
        return int(raw), False
    except (TypeError, ValueError):
        return None, True


def accumulate_order_month(
    order: dict[str, Any],
    *,
    buckets: dict[str, dict[str, Any]],
) -> None:
    if order.get("deleted_at"):
        return
    # 口径：仅过账单计入销售额/毛利（草稿/待发货不进月度汇总；缺 status 视为已过账）
    status = str(order.get("status") or "posted").strip() or "posted"
    if status != "posted":
        return
    doc_type = str(order.get("doc_type") or "")
    if doc_type not in {"sale_out", "sale_return"}:
        return
    biz = _as_date(order.get("biz_date"))
    if biz is None:
        return
    month = _month_key(biz)
    slot = buckets[month]
    sign = 1 if doc_type == "sale_out" else -1

    lines = list(order.get("lines") or [])
    if not lines:
        # header-only: use total_amount_fen; cost unknown
        amt = int(order.get("total_amount_fen") or 0)
        slot["sales_fen"] += sign * abs(amt)
        slot["cost_missing_lines"] += 1
        slot["line_count"] += 1
        slot["doc_count"] += 1
        return

    slot["doc_count"] += 1
    for line in lines:
        if str(line.get("line_type") or "") == "gift":
            # 赠品金额可为 0；有金额则计入销售，成本仍可空
            pass
        amt = int(line.get("amount_fen") or 0)
        slot["sales_fen"] += sign * abs(amt)
        slot["line_count"] += 1
        cost, missing = _line_cost_fen(line)
        if missing:
            slot["cost_missing_lines"] += 1
        else:
            assert cost is not None
            slot["cogs_known_fen"] += sign * abs(cost)


def finalize_month_rows(
    buckets: dict[str, dict[str, Any]],
    *,
    year: int | None = None,
    month: int | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key in sorted(buckets.keys(), reverse=True):
        y_str, m_str = key.split("-", 1)
        y, m = int(y_str), int(m_str)
        if year is not None and y != year:
            continue
        if month is not None and m != month:
            continue
        b = buckets[key]
        sales = int(b["sales_fen"])
        known = int(b["cogs_known_fen"])
        missing = int(b["cost_missing_lines"])
        complete = missing == 0 and int(b["line_count"]) > 0
        cogs_fen: int | None = known if complete else None
        gross: int | None = (sales - known) if complete else None
        rows.append(
            {
                "year_month": key,
                "year": y,
                "month": m,
                "sales_fen": sales,
                "cogs_fen": cogs_fen,
                "cogs_known_fen": known,
                "gross_profit_fen": gross,
                "gross_profit_rough_fen": sales - known,
                "cost_complete": complete,
                "cost_missing_lines": missing,
                "line_count": int(b["line_count"]),
                "doc_count": int(b["doc_count"]),
            }
        )
    return rows


def build_monthly_gross_profit(
    orders: Iterable[dict[str, Any]],
    *,
    year: int | None = None,
    month: int | None = None,
    limit: int = 24,
) -> dict[str, Any]:
    if month is not None and (month < 1 or month > 12):
        raise ValueError("month must be 1..12")
    if year is not None and (year < 1970 or year > 2100):
        raise ValueError("year out of range")
    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "sales_fen": 0,
            "cogs_known_fen": 0,
            "cost_missing_lines": 0,
            "line_count": 0,
            "doc_count": 0,
        }
    )
    for order in orders:
        accumulate_order_month(order, buckets=buckets)
    items = finalize_month_rows(buckets, year=year, month=month)
    items = items[: max(1, min(int(limit), 120))]
    total_sales = sum(int(i["sales_fen"]) for i in items)
    total_known = sum(int(i["cogs_known_fen"]) for i in items)
    any_incomplete = any(not i["cost_complete"] for i in items)
    return {
        "filters": {"year": year, "month": month},
        "summary": {
            "month_count": len(items),
            "sales_fen": total_sales,
            "cogs_known_fen": total_known,
            "gross_profit_rough_fen": total_sales - total_known,
            "all_cost_complete": (not any_incomplete) and len(items) > 0,
            "cost_missing_lines": sum(int(i["cost_missing_lines"]) for i in items),
        },
        "items": items,
        "count": len(items),
        "note": "旁路只读；毛利粗算=销售额−已知成本；缺成本不捏造，gross_profit_fen 为 null",
    }


def build_monthly_gross_profit_from_store(
    store: Any | None = None,
    *,
    year: int | None = None,
    month: int | None = None,
    limit: int = 24,
) -> dict[str, Any]:
    from zzgate.services.readonly_data import get_store

    s = store if store is not None else get_store()
    # include soft-deleted so accumulate can skip by deleted_at
    orders = s.orders(limit=500, include_deleted=True)
    return build_monthly_gross_profit(
        orders, year=year, month=month, limit=limit
    )


__all__ = [
    "accumulate_order_month",
    "build_monthly_gross_profit",
    "build_monthly_gross_profit_from_store",
    "finalize_month_rows",
]
