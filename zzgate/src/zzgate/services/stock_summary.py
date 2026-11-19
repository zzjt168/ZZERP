"""多仓库存汇总：按 SKU 跨仓合计 on-hand / available / reserved。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable


def summarize_stock_by_sku(
    rows: Iterable[dict[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Aggregate stock snapshot rows into per-SKU multi-warehouse summaries."""
    filtered: list[dict[str, Any]] = []
    wh_filter = set(warehouse_codes) if warehouse_codes else None
    for row in rows:
        if sku_code and row.get("sku_code") != sku_code:
            continue
        if wh_filter is not None and row.get("warehouse_code") not in wh_filter:
            continue
        filtered.append(deepcopy(row))

    by_sku: dict[str, dict[str, Any]] = {}
    for row in filtered:
        sku = str(row.get("sku_code") or "")
        if not sku:
            continue
        entry = by_sku.setdefault(
            sku,
            {
                "sku_code": sku,
                "warehouses": [],
                "qty_on_hand": 0.0,
                "qty_available": 0.0,
                "qty_reserved": 0.0,
                "warehouse_count": 0,
                "unit_cost_fen": None,
            },
        )
        wh = {
            "warehouse_code": row.get("warehouse_code"),
            "qty_on_hand": float(row.get("qty_on_hand") or 0),
            "qty_available": float(row.get("qty_available") or 0),
            "qty_reserved": float(row.get("qty_reserved") or 0),
            "unit_cost_fen": row.get("unit_cost_fen"),
        }
        entry["warehouses"].append(wh)
        entry["qty_on_hand"] += wh["qty_on_hand"]
        entry["qty_available"] += wh["qty_available"]
        entry["qty_reserved"] += wh["qty_reserved"]
        entry["warehouse_count"] = len(entry["warehouses"])
        # weighted cost later; keep last non-null as simple display fallback
        if row.get("unit_cost_fen") is not None:
            entry["unit_cost_fen"] = int(row["unit_cost_fen"])

    # weighted average unit cost by on-hand qty
    for entry in by_sku.values():
        cost_num = 0.0
        cost_den = 0.0
        for wh in entry["warehouses"]:
            q = float(wh.get("qty_on_hand") or 0)
            c = wh.get("unit_cost_fen")
            if c is None or q <= 0:
                continue
            cost_num += float(c) * q
            cost_den += q
        if cost_den > 0:
            entry["unit_cost_fen"] = int(round(cost_num / cost_den))
        entry["inventory_cost_fen"] = int(
            round(float(entry["unit_cost_fen"] or 0) * float(entry["qty_on_hand"]))
        )
        entry["warehouses"].sort(key=lambda w: str(w.get("warehouse_code") or ""))

    result = sorted(by_sku.values(), key=lambda r: str(r["sku_code"]))
    return result
