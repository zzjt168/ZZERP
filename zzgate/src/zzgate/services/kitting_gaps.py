"""齐套缺口只读视图（必做包 AD）：物料齐套。

对比工单/BOM 需求与复制库库存；缺口 = max(0, required − on_hand)。
旁路只读；fixture / 复制库扩展表，不写原 ERP。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

__all__ = [
    "build_kitting_gaps",
    "build_kitting_gaps_from_store",
    "compute_material_gap",
]


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_material_gap(
    *,
    qty_required: float,
    qty_on_hand: float,
) -> dict[str, Any]:
    req = float(qty_required)
    on_hand = float(qty_on_hand)
    short = max(0.0, req - on_hand)
    return {
        "qty_required": req,
        "qty_on_hand": on_hand,
        "qty_short": short,
        "is_short": short > 0,
        "kit_ok": short <= 0,
    }


def _stock_map(stock_rows: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    for row in stock_rows:
        sku = str(row.get("sku_code") or "")
        if not sku:
            continue
        wh = str(row.get("warehouse_code") or "MAIN")
        # prefer qty_available when present
        qty = row.get("qty_available")
        if qty is None:
            qty = row.get("qty_on_hand") or 0
        key = (sku, wh)
        out[key] = out.get(key, 0.0) + float(qty)
    return out


def _stock_sku_total(stock: dict[tuple[str, str], float], sku: str) -> float:
    return sum(v for (s, _w), v in stock.items() if s == sku)


def build_kitting_gaps(
    requirements: Iterable[Mapping[str, Any]],
    stock_rows: Iterable[Mapping[str, Any]],
    *,
    wo_no: str | None = None,
    product_sku: str | None = None,
    short_only: bool = False,
    limit: int = 100,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build kitting gap list from BOM/requirements vs stock."""
    stock = _stock_map(stock_rows)
    items: list[dict[str, Any]] = []
    kits_ok = 0
    kits_short = 0

    for req in requirements:
        r_wo = str(req.get("wo_no") or "")
        r_sku = str(req.get("product_sku") or "")
        if wo_no and r_wo != wo_no:
            continue
        if product_sku and r_sku != product_sku:
            continue
        materials_out: list[dict[str, Any]] = []
        kit_short = False
        for mat in list(req.get("materials") or []):
            m_sku = str(mat.get("sku_code") or "")
            if not m_sku:
                continue
            wh = str(mat.get("warehouse_code") or "")
            qty_req = float(mat.get("qty_required") or 0)
            if wh:
                on_hand = stock.get((m_sku, wh), 0.0)
            else:
                on_hand = _stock_sku_total(stock, m_sku)
            # allow fixture override of on_hand
            if mat.get("qty_on_hand") is not None and not stock:
                on_hand = float(mat["qty_on_hand"])
            elif mat.get("qty_on_hand") is not None and (m_sku, wh or "MAIN") not in stock and not any(
                s == m_sku for s, _ in stock
            ):
                on_hand = float(mat["qty_on_hand"])
            gap = compute_material_gap(qty_required=qty_req, qty_on_hand=on_hand)
            if gap["is_short"]:
                kit_short = True
            materials_out.append(
                {
                    "sku_code": m_sku,
                    "name": mat.get("name"),
                    "warehouse_code": wh or None,
                    "uom": mat.get("uom") or "pcs",
                    **gap,
                }
            )
        if short_only and not kit_short:
            continue
        if kit_short:
            kits_short += 1
        else:
            kits_ok += 1
        items.append(
            {
                "wo_no": r_wo or None,
                "product_sku": r_sku,
                "product_name": req.get("product_name"),
                "qty_plan": float(req.get("qty_plan") or 0),
                "kit_ok": not kit_short,
                "short_material_count": sum(1 for m in materials_out if m["is_short"]),
                "materials": materials_out,
            }
        )

    items.sort(key=lambda i: (0 if not i["kit_ok"] else 1, i.get("wo_no") or "", i["product_sku"]))
    capped = items[: max(1, min(int(limit), 500))]
    return {
        "report": "factory_kitting_gaps",
        "items": capped,
        "count": len(capped),
        "kits_ok": kits_ok,
        "kits_short": kits_short,
        "short_only": bool(short_only),
        "filters": {"wo_no": wo_no, "product_sku": product_sku},
        "generated_at": utc_now_iso(now),
        "note": "齐套缺口只读视图；旁路只读，不写原 ERP",
        "readonly": True,
    }


def build_kitting_gaps_from_store(
    store: Any,
    *,
    wo_no: str | None = None,
    product_sku: str | None = None,
    short_only: bool = False,
    limit: int = 100,
    now: datetime | None = None,
) -> dict[str, Any]:
    reqs = store.kitting_requirements() if hasattr(store, "kitting_requirements") else []
    stock = store.stock() if hasattr(store, "stock") else []
    payload = build_kitting_gaps(
        reqs,
        stock,
        wo_no=wo_no,
        product_sku=product_sku,
        short_only=short_only,
        limit=limit,
        now=now,
    )
    payload["tenant_id"] = str(getattr(store, "tenant_id", "") or "")
    return payload
