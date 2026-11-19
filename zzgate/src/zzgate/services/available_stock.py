"""可售库存预估：在库 − 占用（必做包 S）。

口径：
- ``qty_sellable = qty_on_hand - qty_reserved``（确定性计算，只读）
- 同时回传源端 ``qty_available``（若有）便于对拍漂移
- ``drift = qty_available - qty_sellable``（源端可售与推算差）

旁路只读；演示数据来自 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def estimate_sellable_row(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Compute sellable qty for one warehouse snapshot row."""
    sku = str(raw.get("sku_code") or "")
    on_hand = float(raw.get("qty_on_hand") or 0)
    reserved = float(raw.get("qty_reserved") or 0)
    sellable = on_hand - reserved
    source_available = raw.get("qty_available")
    source_f = None if source_available is None else float(source_available)
    drift = None if source_f is None else round(source_f - sellable, 6)
    return {
        "sku_code": sku,
        "warehouse_code": raw.get("warehouse_code"),
        "qty_on_hand": on_hand,
        "qty_reserved": reserved,
        "qty_sellable": sellable,
        "qty_available_source": source_f,
        "drift": drift,
        "unit_cost_fen": (
            None if raw.get("unit_cost_fen") is None else int(raw["unit_cost_fen"])
        ),
        "formula": "qty_on_hand - qty_reserved",
    }


def build_available_stock_estimate(
    rows: Iterable[Mapping[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
    aggregate: str = "warehouse",
    product_names: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """Build sellable inventory estimate (on-hand − reserved)."""
    if aggregate not in {"warehouse", "sku"}:
        raise ValueError("aggregate must be 'warehouse' or 'sku'")

    wh_filter = set(warehouse_codes) if warehouse_codes else None
    names = product_names or {}
    detail: list[dict[str, Any]] = []
    for raw in rows:
        sku = str(raw.get("sku_code") or "")
        if not sku:
            continue
        if sku_code and sku != sku_code:
            continue
        if wh_filter is not None and raw.get("warehouse_code") not in wh_filter:
            continue
        item = estimate_sellable_row(raw)
        item["name"] = names.get(sku)
        detail.append(item)

    detail.sort(
        key=lambda r: (str(r.get("sku_code") or ""), str(r.get("warehouse_code") or ""))
    )

    if aggregate == "warehouse":
        return {
            "aggregate": "warehouse",
            "formula": "qty_on_hand - qty_reserved",
            "items": detail,
            "count": len(detail),
            "total_qty_on_hand": sum(float(i["qty_on_hand"]) for i in detail),
            "total_qty_reserved": sum(float(i["qty_reserved"]) for i in detail),
            "total_qty_sellable": sum(float(i["qty_sellable"]) for i in detail),
            "sku_filter": sku_code,
            "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
            "note": "旁路只读预估；不写原 ERP",
        }

    by_sku: dict[str, dict[str, Any]] = {}
    for row in detail:
        sku = str(row["sku_code"])
        entry = by_sku.setdefault(
            sku,
            {
                "sku_code": sku,
                "name": row.get("name"),
                "qty_on_hand": 0.0,
                "qty_reserved": 0.0,
                "qty_sellable": 0.0,
                "qty_available_source": 0.0,
                "has_source_available": False,
                "warehouse_count": 0,
                "warehouses": [],
                "formula": "qty_on_hand - qty_reserved",
            },
        )
        entry["qty_on_hand"] += float(row["qty_on_hand"])
        entry["qty_reserved"] += float(row["qty_reserved"])
        entry["qty_sellable"] += float(row["qty_sellable"])
        if row.get("qty_available_source") is not None:
            entry["qty_available_source"] += float(row["qty_available_source"])
            entry["has_source_available"] = True
        entry["warehouse_count"] += 1
        entry["warehouses"].append(
            {
                "warehouse_code": row.get("warehouse_code"),
                "qty_on_hand": row["qty_on_hand"],
                "qty_reserved": row["qty_reserved"],
                "qty_sellable": row["qty_sellable"],
            }
        )

    items = sorted(by_sku.values(), key=lambda r: str(r["sku_code"]))
    for item in items:
        if item["has_source_available"]:
            item["drift"] = round(
                float(item["qty_available_source"]) - float(item["qty_sellable"]), 6
            )
        else:
            item["qty_available_source"] = None
            item["drift"] = None
        del item["has_source_available"]
        item["warehouses"].sort(key=lambda w: str(w.get("warehouse_code") or ""))

    return {
        "aggregate": "sku",
        "formula": "qty_on_hand - qty_reserved",
        "items": items,
        "count": len(items),
        "total_qty_on_hand": sum(float(i["qty_on_hand"]) for i in items),
        "total_qty_reserved": sum(float(i["qty_reserved"]) for i in items),
        "total_qty_sellable": sum(float(i["qty_sellable"]) for i in items),
        "sku_filter": sku_code,
        "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
        "note": "旁路只读预估；不写原 ERP",
    }


__all__ = [
    "build_available_stock_estimate",
    "estimate_sellable_row",
]
