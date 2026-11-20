"""业务员销售排行（必做包 AA）：日/月 · 金额与单量。

口径：
- 窗口内已过账 ``sale_out`` − ``sale_return``（赠品不计；软删单据不计）
- 单量 = 窗口内已过账销售出库单数（退货不计入单量，只冲减金额）
- ``period=day``：``as_of`` 当日；``period=month``：``as_of`` 所在自然月 1 日～``as_of``
- 排序：金额降序 → 单量降序 → staff_code 升序

旁路只读；演示字段 ``staff_code`` / ``staff_name`` 来自 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime
from typing import Any, Iterable

VALID_PERIODS = frozenset({"day", "month"})

__all__ = [
    "VALID_PERIODS",
    "build_staff_sales_rank",
    "period_window",
]


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def period_window(*, period: str, as_of: date) -> tuple[date, date]:
    """Return inclusive [start, end] for day/month period."""
    key = (period or "").strip().lower()
    if key not in VALID_PERIODS:
        raise ValueError(f"period must be one of {sorted(VALID_PERIODS)}")
    if key == "day":
        return as_of, as_of
    start = as_of.replace(day=1)
    # end is as_of (YTD within month), not full month end — matches 截止日口径
    _last = monthrange(as_of.year, as_of.month)[1]
    end = as_of if as_of.day <= _last else as_of.replace(day=_last)
    return start, end


def build_staff_sales_rank(
    *,
    orders: Iterable[dict[str, Any]],
    period: str = "day",
    as_of: date | None = None,
    limit: int = 50,
    staff_code: str | None = None,
) -> dict[str, Any]:
    """Build salesperson ranking by net sales amount and sale_out doc count."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    end = as_of or date.today()
    start, end = period_window(period=period, as_of=end)
    key = (period or "").strip().lower()

    # staff_code -> aggregates
    amount: dict[str, int] = {}
    docs: dict[str, int] = {}
    returns: dict[str, int] = {}
    names: dict[str, str | None] = {}

    for order in orders:
        if order.get("deleted_at"):
            continue
        biz = _as_date(order.get("biz_date"))
        if biz is None or biz < start or biz > end:
            continue
        if order.get("status") != "posted":
            continue
        dtype = order.get("doc_type")
        code = str(order.get("staff_code") or "").strip() or "UNASSIGNED"
        if staff_code and code != staff_code:
            continue
        name = order.get("staff_name")
        if name is not None:
            names[code] = str(name)
        elif code not in names:
            names[code] = None

        total = int(order.get("total_amount_fen") or 0)
        if dtype == "sale_out":
            amount[code] = amount.get(code, 0) + total
            docs[code] = docs.get(code, 0) + 1
        elif dtype == "sale_return":
            amount[code] = amount.get(code, 0) - total
            returns[code] = returns.get(code, 0) + 1
        else:
            continue

    rows: list[dict[str, Any]] = []
    for code in sorted(set(amount) | set(docs) | set(returns)):
        rows.append(
            {
                "staff_code": code,
                "staff_name": names.get(code),
                "sales_amount_fen": int(amount.get(code, 0)),
                "doc_count": int(docs.get(code, 0)),
                "return_doc_count": int(returns.get(code, 0)),
            }
        )
    rows.sort(
        key=lambda r: (
            -int(r["sales_amount_fen"]),
            -int(r["doc_count"]),
            str(r["staff_code"]),
        )
    )
    ranked: list[dict[str, Any]] = []
    for i, row in enumerate(rows[:limit], start=1):
        item = dict(row)
        item["rank"] = i
        ranked.append(item)

    return {
        "report": "staff_sales_rank",
        "period": key,
        "as_of_date": end.isoformat(),
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "limit": limit,
        "staff_filter": staff_code,
        "items": ranked,
        "count": len(ranked),
        "amounts_unit": "fen",
        "note": "金额=已过账销售出库−销退；单量=销售出库单数（退货不计单量）",
        "readonly": True,
    }
