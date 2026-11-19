"""安全库存缺口清单（必做包 S）。

口径与 ``zz.v_ai_stock_low`` / ``find_low_stock`` 一致：
``qty_on_hand < safety_qty``；``qty_short = safety_qty - qty_on_hand``。

只读清单（不推 webhook）；可按仓明细或按 SKU 汇总。
旁路只读；演示数据来自 ``api_readonly_fixture.json``。
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from zzgate.services.stock_low import DEFAULT_SAFETY_QTY, find_low_stock, row_from_mapping


def build_safety_stock_gaps(
    rows: Iterable[Mapping[str, Any]],
    *,
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
    sku_code: str | None = None,
    warehouse_codes: list[str] | None = None,
    aggregate: str = "warehouse",
    product_names: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """Return SKUs below safety line with gap qty (read-only list)."""
    if aggregate not in {"warehouse", "sku"}:
        raise ValueError("aggregate must be 'warehouse' or 'sku'")
    if default_safety_qty < 0:
        raise ValueError("default_safety_qty must be >= 0")

    wh_filter = set(warehouse_codes) if warehouse_codes else None
    filtered: list[Mapping[str, Any]] = []
    for raw in rows:
        sku = str(raw.get("sku_code") or "")
        if not sku:
            continue
        if sku_code and sku != sku_code:
            continue
        if wh_filter is not None and raw.get("warehouse_code") not in wh_filter:
            continue
        filtered.append(raw)

    low = find_low_stock(filtered, default_safety_qty=default_safety_qty)
    names = product_names or {}

    if aggregate == "warehouse":
        items: list[dict[str, Any]] = []
        for row in low:
            payload = row.as_payload()
            payload["name"] = names.get(row.sku_code)
            payload["gap_fen_cost"] = int(
                round(float(row.qty_short) * float(row.unit_cost_fen or 0))
            )
            items.append(payload)
        return {
            "aggregate": "warehouse",
            "default_safety_qty": float(default_safety_qty),
            "rule": "qty_on_hand < safety_qty",
            "sql_ref": "zz.v_ai_stock_low",
            "items": items,
            "count": len(items),
            "total_qty_short": sum(float(i["qty_short"]) for i in items),
            "sku_filter": sku_code,
            "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
        }

    # aggregate by SKU across warehouses
    by_sku: dict[str, dict[str, Any]] = {}
    for row in low:
        entry = by_sku.setdefault(
            row.sku_code,
            {
                "sku_code": row.sku_code,
                "name": names.get(row.sku_code),
                "qty_on_hand": 0.0,
                "qty_available": 0.0,
                "safety_qty": 0.0,
                "qty_short": 0.0,
                "unit_cost_fen": int(row.unit_cost_fen or 0),
                "warehouse_count": 0,
                "warehouses": [],
            },
        )
        # For SKU rollup: sum on_hand; safety = max of per-wh safety (conservative)
        # qty_short = sum of per-wh shorts (gaps that already failed the line)
        entry["qty_on_hand"] += float(row.qty_on_hand)
        if row.qty_available is not None:
            entry["qty_available"] += float(row.qty_available)
        entry["safety_qty"] = max(float(entry["safety_qty"]), float(row.safety_qty))
        entry["qty_short"] += float(row.qty_short)
        entry["warehouse_count"] += 1
        entry["warehouses"].append(
            {
                "warehouse_code": row.warehouse_code,
                "qty_on_hand": float(row.qty_on_hand),
                "safety_qty": float(row.safety_qty),
                "qty_short": float(row.qty_short),
            }
        )
        if row.unit_cost_fen:
            entry["unit_cost_fen"] = int(row.unit_cost_fen)

    items = sorted(
        by_sku.values(),
        key=lambda r: (-float(r["qty_short"]), str(r["sku_code"])),
    )
    for item in items:
        item["gap_fen_cost"] = int(
            round(float(item["qty_short"]) * float(item["unit_cost_fen"] or 0))
        )
        item["warehouses"].sort(key=lambda w: str(w.get("warehouse_code") or ""))

    return {
        "aggregate": "sku",
        "default_safety_qty": float(default_safety_qty),
        "rule": "qty_on_hand < safety_qty",
        "sql_ref": "zz.v_ai_stock_low",
        "items": items,
        "count": len(items),
        "total_qty_short": sum(float(i["qty_short"]) for i in items),
        "sku_filter": sku_code,
        "warehouse_filter": list(warehouse_codes) if warehouse_codes else None,
    }


def annotate_safety_qty(
    rows: Iterable[Mapping[str, Any]],
    *,
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
) -> list[dict[str, Any]]:
    """Copy rows and fill missing safety_qty (for fixture-backed demos)."""
    out: list[dict[str, Any]] = []
    for raw in rows:
        row = dict(raw)
        if row.get("safety_qty") is None:
            row["safety_qty"] = float(default_safety_qty)
        # normalize via StockSafetyRow for consistent types
        parsed = row_from_mapping(row, default_safety_qty=default_safety_qty)
        payload = parsed.as_payload()
        # keep other fields (name etc.) if present
        for k, v in row.items():
            if k not in payload:
                payload[k] = v
        out.append(payload)
    return out


__all__ = [
    "annotate_safety_qty",
    "build_safety_stock_gaps",
]
