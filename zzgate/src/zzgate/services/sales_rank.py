"""近 N 日畅销 / 滞销榜（必做包 S）。

口径：
- 窗口 ``[as_of - (window_days-1), as_of]`` 内已过账 ``sale_out`` − ``sale_return``（赠品不计）
- 畅销：按净销量降序；同分按销售额降序、sku 升序
- 滞销：按净销量升序（含 0）；同分按在库量降序（压货优先）、sku 升序
- 滞销候选 = 有库存或窗口内有销量的 SKU（避免空目录噪音）

旁路只读；演示数据来自 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable

from zzgate.services.stock_turnover import qty_on_hand_by_sku, sold_qty_by_sku


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def sales_amount_by_sku(
    orders: Iterable[dict[str, Any]],
    *,
    window_start: date,
    window_end: date,
    sku_code: str | None = None,
) -> dict[str, int]:
    """Net sales amount_fen per SKU in [window_start, window_end] inclusive."""
    amount: dict[str, int] = {}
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
            amount[sku] = amount.get(sku, 0) + sign * int(line.get("amount_fen") or 0)
    return amount


def _rank_rows(
    *,
    sold: dict[str, float],
    amounts: dict[str, int],
    on_hand: dict[str, float],
    product_names: dict[str, str | None],
    include_zero_sales: bool,
) -> list[dict[str, Any]]:
    if include_zero_sales:
        skus = sorted(set(sold) | set(on_hand) | set(amounts))
    else:
        skus = sorted(set(sold) | set(amounts))
    rows: list[dict[str, Any]] = []
    for sku in skus:
        sold_qty = float(sold.get(sku, 0.0))
        amt = int(amounts.get(sku, 0))
        hand = float(on_hand.get(sku, 0.0))
        if include_zero_sales and sold_qty == 0.0 and hand <= 0.0 and amt == 0:
            continue
        rows.append(
            {
                "sku_code": sku,
                "name": product_names.get(sku),
                "sold_qty": sold_qty,
                "sales_amount_fen": amt,
                "qty_on_hand": hand,
            }
        )
    return rows


def build_sales_rank(
    *,
    orders: Iterable[dict[str, Any]],
    stock_rows: Iterable[dict[str, Any]],
    products: Iterable[dict[str, Any]] | None = None,
    as_of: date | None = None,
    window_days: int = 30,
    limit: int = 10,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
) -> dict[str, Any]:
    """Build hot (畅销) and slow (滞销) rankings for a rolling window."""
    if window_days < 1:
        raise ValueError("window_days must be >= 1")
    if limit < 1:
        raise ValueError("limit must be >= 1")
    end = as_of or date.today()
    start = end - timedelta(days=window_days - 1)
    sold = sold_qty_by_sku(
        orders, window_start=start, window_end=end, sku_code=sku_code
    )
    amounts = sales_amount_by_sku(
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

    hot_pool = _rank_rows(
        sold=sold,
        amounts=amounts,
        on_hand=on_hand,
        product_names=names,
        include_zero_sales=False,
    )
    hot_pool.sort(
        key=lambda r: (-float(r["sold_qty"]), -int(r["sales_amount_fen"]), str(r["sku_code"]))
    )
    hot = []
    for i, row in enumerate(hot_pool[:limit], start=1):
        item = dict(row)
        item["rank"] = i
        item["list"] = "hot"
        hot.append(item)

    slow_pool = _rank_rows(
        sold=sold,
        amounts=amounts,
        on_hand=on_hand,
        product_names=names,
        include_zero_sales=True,
    )
    slow_pool.sort(
        key=lambda r: (float(r["sold_qty"]), -float(r["qty_on_hand"]), str(r["sku_code"]))
    )
    slow = []
    for i, row in enumerate(slow_pool[:limit], start=1):
        item = dict(row)
        item["rank"] = i
        item["list"] = "slow"
        slow.append(item)

    return {
        "as_of_date": end.isoformat(),
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "window_days": window_days,
        "limit": limit,
        "sku_filter": sku_code,
        "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
        "hot": hot,
        "slow": slow,
        "hot_count": len(hot),
        "slow_count": len(slow),
        "note": "畅销按净销量降序；滞销按净销量升序（含零销有库存）",
    }


__all__ = [
    "build_sales_rank",
    "sales_amount_by_sku",
]
