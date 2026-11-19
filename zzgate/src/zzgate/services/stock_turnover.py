"""库存周转简易指标：销量 / 库存天数（必做包 Q）。

口径：
- ``sold_qty``：窗口内已过账 ``sale_out`` 行 qty 合计 − ``sale_return``（赠品不计）
- ``qty_on_hand``：当前库存快照跨仓合计
- ``avg_daily_sold`` = sold_qty / window_days
- ``days_of_inventory`` = qty_on_hand / avg_daily_sold（无销量则为 null）
- ``turnover_rate`` = sold_qty / qty_on_hand（无库存则为 null）

旁路只读；演示数据来自 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def sold_qty_by_sku(
    orders: Iterable[dict[str, Any]],
    *,
    window_start: date,
    window_end: date,
    sku_code: str | None = None,
) -> dict[str, float]:
    """Net sold qty per SKU in [window_start, window_end] inclusive."""
    qty: dict[str, float] = {}
    for order in orders:
        biz = _as_date(order.get("biz_date"))
        if biz is None or biz < window_start or biz > window_end:
            continue
        if order.get("status") != "posted":
            continue
        dtype = order.get("doc_type")
        sign = 1
        if dtype == "sale_return":
            sign = -1
        elif dtype != "sale_out":
            continue
        for line in order.get("lines") or []:
            if line.get("line_type") == "gift":
                continue
            sku = str(line.get("sku_code") or "")
            if not sku:
                continue
            if sku_code and sku != sku_code:
                continue
            qty[sku] = qty.get(sku, 0.0) + sign * float(line.get("qty") or 0)
    return qty


def qty_on_hand_by_sku(
    stock_rows: Iterable[dict[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
) -> dict[str, float]:
    wh_filter = set(warehouse_codes) if warehouse_codes else None
    totals: dict[str, float] = {}
    for row in stock_rows:
        sku = str(row.get("sku_code") or "")
        if not sku:
            continue
        if sku_code and sku != sku_code:
            continue
        if wh_filter is not None and row.get("warehouse_code") not in wh_filter:
            continue
        totals[sku] = totals.get(sku, 0.0) + float(row.get("qty_on_hand") or 0)
    return totals


def compute_turnover_rows(
    *,
    sold: dict[str, float],
    on_hand: dict[str, float],
    window_days: int,
    product_names: dict[str, str | None] | None = None,
) -> list[dict[str, Any]]:
    if window_days < 1:
        raise ValueError("window_days must be >= 1")
    names = product_names or {}
    skus = sorted(set(sold) | set(on_hand))
    rows: list[dict[str, Any]] = []
    for sku in skus:
        sold_qty = float(sold.get(sku, 0.0))
        hand = float(on_hand.get(sku, 0.0))
        avg_daily = sold_qty / float(window_days)
        if avg_daily > 0:
            days = round(hand / avg_daily, 4)
        else:
            days = None
        if hand > 0:
            turnover = round(sold_qty / hand, 6)
        else:
            turnover = None
        rows.append(
            {
                "sku_code": sku,
                "name": names.get(sku),
                "qty_on_hand": hand,
                "sold_qty": sold_qty,
                "window_days": window_days,
                "avg_daily_sold": round(avg_daily, 6),
                "days_of_inventory": days,
                "turnover_rate": turnover,
            }
        )
    rows.sort(
        key=lambda r: (
            -(r["turnover_rate"] if r["turnover_rate"] is not None else -1.0),
            str(r["sku_code"]),
        )
    )
    return rows


def build_stock_turnover(
    *,
    orders: Iterable[dict[str, Any]],
    stock_rows: Iterable[dict[str, Any]],
    products: Iterable[dict[str, Any]] | None = None,
    as_of: date | None = None,
    window_days: int = 30,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
) -> dict[str, Any]:
    """Build per-SKU turnover metrics for a rolling window ending at as_of."""
    if window_days < 1:
        raise ValueError("window_days must be >= 1")
    end = as_of or date.today()
    start = end - timedelta(days=window_days - 1)
    sold = sold_qty_by_sku(
        orders, window_start=start, window_end=end, sku_code=sku_code
    )
    on_hand = qty_on_hand_by_sku(
        stock_rows, sku_code=sku_code, warehouse_codes=warehouse_codes
    )
    names = {
        str(p.get("sku_code")): p.get("name")
        for p in (products or [])
        if p.get("sku_code")
    }
    items = compute_turnover_rows(
        sold=sold,
        on_hand=on_hand,
        window_days=window_days,
        product_names=names,
    )
    return {
        "as_of_date": end.isoformat(),
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "window_days": window_days,
        "sku_filter": sku_code,
        "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
        "items": items,
        "count": len(items),
        "total_sold_qty": sum(float(i["sold_qty"]) for i in items),
        "total_qty_on_hand": sum(float(i["qty_on_hand"]) for i in items),
    }


__all__ = [
    "build_stock_turnover",
    "compute_turnover_rows",
    "qty_on_hand_by_sku",
    "sold_qty_by_sku",
]
