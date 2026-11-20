"""多仓库存分布（必做包 Y）：SKU × 仓结存明细。

与 ``/stock/summary``（按 SKU 跨仓合计 + 嵌套 warehouses）不同：
本视图输出扁平行「一 SKU 一仓一行」，对齐管家婆「库存分布表」口径。

``qty_on_hand`` = 结存（已过账出入库后的账面）；旁路只读。
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable


def build_stock_distribution(
    stock_rows: Iterable[dict[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    warehouse_codes: list[str] | None = None,
    product_names: dict[str, Any] | None = None,
    min_qty_on_hand: float | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    wh_filter: set[str] | None = None
    if warehouse_codes:
        wh_filter = set(warehouse_codes)
    if warehouse_code:
        wh_filter = (wh_filter or set()) | {warehouse_code}

    names = product_names or {}
    items: list[dict[str, Any]] = []
    for raw in stock_rows:
        row = deepcopy(raw)
        sku = str(row.get("sku_code") or "").strip()
        wh = str(row.get("warehouse_code") or "").strip()
        if not sku or not wh:
            continue
        if sku_code and sku != sku_code:
            continue
        if wh_filter is not None and wh not in wh_filter:
            continue
        qty = float(row.get("qty_on_hand") or 0)
        if min_qty_on_hand is not None and qty < float(min_qty_on_hand):
            continue
        unit_cost = row.get("unit_cost_fen")
        unit_cost_i = int(unit_cost) if unit_cost is not None else None
        inv_cost = (
            int(round(float(unit_cost_i) * qty)) if unit_cost_i is not None else None
        )
        items.append(
            {
                "sku_code": sku,
                "product_name": names.get(sku),
                "warehouse_code": wh,
                "qty_on_hand": qty,
                "qty_available": float(row.get("qty_available") or 0),
                "qty_reserved": float(row.get("qty_reserved") or 0),
                "unit_cost_fen": unit_cost_i,
                "inventory_cost_fen": inv_cost,
                "safety_qty": (
                    float(row["safety_qty"])
                    if row.get("safety_qty") is not None
                    else None
                ),
            }
        )

    items.sort(key=lambda r: (str(r["sku_code"]), str(r["warehouse_code"])))
    capped = items[: max(1, min(int(limit), 1000))]

    sku_set = {str(i["sku_code"]) for i in capped}
    wh_set = {str(i["warehouse_code"]) for i in capped}
    return {
        "items": capped,
        "count": len(capped),
        "summary": {
            "row_count": len(capped),
            "sku_count": len(sku_set),
            "warehouse_count": len(wh_set),
            "qty_on_hand": sum(float(i.get("qty_on_hand") or 0) for i in capped),
            "inventory_cost_fen": sum(
                int(i.get("inventory_cost_fen") or 0) for i in capped
            ),
        },
        "filters": {
            "sku_code": sku_code,
            "warehouse_code": warehouse_code,
            "warehouse_codes": list(warehouse_codes) if warehouse_codes else None,
            "min_qty_on_hand": min_qty_on_hand,
        },
    }
