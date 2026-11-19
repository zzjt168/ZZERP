"""采购未到货清单（必做包 V）：订购未收齐 PO/行。

口径：
- 以 ``purchase_order`` 行 ``qty_ordered`` 为订量
- 按 ``po_no`` + ``sku_code`` 汇总 ``purchase_in`` 行 ``qty_received``
- ``open_qty`` = ordered − received；仅 ``open_qty > 0`` 入清单
- 旁路只读；演示数据 ``examples/purchase_fixture.json``；无真实密钥
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "purchase_fixture.json"


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _fqty(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def load_purchase_fixture(path: Path | str | None = None) -> dict[str, Any]:
    fixture = Path(path) if path else _DEFAULT_FIXTURE
    return json.loads(fixture.read_text(encoding="utf-8"))


def received_qty_by_po_sku(
    receipts: Iterable[dict[str, Any]],
) -> dict[tuple[str, str], float]:
    """Aggregate qty_received keyed by (po_no, sku_code)."""
    out: dict[tuple[str, str], float] = {}
    for doc in receipts:
        if doc.get("status") and doc.get("status") != "posted":
            continue
        if doc.get("deleted_at"):
            continue
        dtype = str(doc.get("doc_type") or "purchase_in")
        if dtype != "purchase_in":
            continue
        po_no = str(doc.get("po_no") or "").strip()
        if not po_no:
            continue
        for line in doc.get("lines") or []:
            sku = str(line.get("sku_code") or "").strip()
            if not sku:
                continue
            key = (po_no, sku)
            out[key] = out.get(key, 0.0) + _fqty(
                line.get("qty_received", line.get("qty"))
            )
    return out


def build_undelivered_rows(
    purchase_orders: Iterable[dict[str, Any]],
    receipts: Iterable[dict[str, Any]],
    *,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    min_open_qty: float = 0.0,
) -> list[dict[str, Any]]:
    received = received_qty_by_po_sku(receipts)
    rows: list[dict[str, Any]] = []
    for po in purchase_orders:
        if po.get("deleted_at"):
            continue
        if po.get("status") and po.get("status") != "posted":
            continue
        doc_no = str(po.get("doc_no") or "").strip()
        if not doc_no:
            continue
        if po_no and doc_no != po_no:
            continue
        pcode = str(po.get("partner_code") or "")
        if partner_code and pcode != partner_code:
            continue
        biz = _as_date(po.get("biz_date"))
        for line in po.get("lines") or []:
            if line.get("line_type") == "gift":
                continue
            sku = str(line.get("sku_code") or "").strip()
            if not sku:
                continue
            if sku_code and sku != sku_code:
                continue
            ordered = _fqty(line.get("qty_ordered", line.get("qty")))
            got = float(received.get((doc_no, sku), 0.0))
            open_qty = ordered - got
            if open_qty <= float(min_open_qty):
                continue
            if open_qty <= 0:
                continue
            unit = int(line.get("unit_price_fen") or 0)
            rows.append(
                {
                    "po_no": doc_no,
                    "po_doc_id": po.get("doc_id"),
                    "line_no": int(line.get("line_no") or 0),
                    "partner_code": pcode,
                    "partner_id": po.get("partner_id"),
                    "biz_date": biz.isoformat() if biz else None,
                    "sku_code": sku,
                    "qty_ordered": ordered,
                    "qty_received": got,
                    "open_qty": open_qty,
                    "unit_price_fen": unit,
                    "open_amount_fen": int(round(open_qty * unit)),
                    "status": "undelivered",
                }
            )
    rows.sort(
        key=lambda r: (
            str(r.get("biz_date") or ""),
            str(r.get("po_no") or ""),
            int(r.get("line_no") or 0),
        )
    )
    return rows


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    po_nos = {str(r.get("po_no") or "") for r in rows if r.get("po_no")}
    partners = {str(r.get("partner_code") or "") for r in rows if r.get("partner_code")}
    return {
        "line_count": len(rows),
        "po_count": len(po_nos),
        "partner_count": len(partners),
        "open_qty": sum(float(r.get("open_qty") or 0) for r in rows),
        "open_amount_fen": sum(int(r.get("open_amount_fen") or 0) for r in rows),
    }


def build_purchase_undelivered(
    *,
    purchase_orders: Iterable[dict[str, Any]],
    receipts: Iterable[dict[str, Any]],
    as_of: date | None = None,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    min_open_qty: float = 0.0,
    limit: int = 100,
) -> dict[str, Any]:
    all_rows = build_undelivered_rows(
        purchase_orders,
        receipts,
        partner_code=partner_code,
        po_no=po_no,
        sku_code=sku_code,
        min_open_qty=min_open_qty,
    )
    lim = max(1, min(int(limit), 500))
    items = all_rows[:lim]
    return {
        "as_of_date": as_of.isoformat() if as_of else None,
        "filters": {
            "partner_code": partner_code,
            "po_no": po_no,
            "sku_code": sku_code,
            "min_open_qty": min_open_qty,
        },
        "summary": _summarize(all_rows),
        "items": items,
        "count": len(items),
        "note": "旁路只读；open_qty=订量−到货量；仅未收齐行；金额单位分",
    }


def build_purchase_undelivered_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    min_open_qty: float = 0.0,
    limit: int = 100,
) -> dict[str, Any]:
    data = load_purchase_fixture(path)
    effective = as_of or _as_date(data.get("as_of"))
    return build_purchase_undelivered(
        purchase_orders=data.get("purchase_orders") or [],
        receipts=data.get("receipts") or [],
        as_of=effective,
        partner_code=partner_code,
        po_no=po_no,
        sku_code=sku_code,
        min_open_qty=min_open_qty,
        limit=limit,
    )


__all__ = [
    "build_purchase_undelivered",
    "build_purchase_undelivered_from_fixture",
    "build_undelivered_rows",
    "load_purchase_fixture",
    "received_qty_by_po_sku",
]
