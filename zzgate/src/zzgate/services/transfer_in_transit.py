"""调拨在途清单（必做包 Y）：发出未收。

口径：
- 以 ``transfer`` 单据行 ``qty_shipped`` 为发出量
- ``qty_received`` 为已收量（可分批）
- ``open_qty`` = shipped − received；仅 ``open_qty > 0`` 且已发出入清单
- 草稿 / 作废 / 软删不入清单
- 演示数据 ``examples/transfer_fixture.json``；旁路只读
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "transfer_fixture.json"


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


def load_transfer_fixture(path: Path | str | None = None) -> dict[str, Any]:
    fixture = Path(path) if path else _DEFAULT_FIXTURE
    return json.loads(fixture.read_text(encoding="utf-8"))


def build_transfer_in_transit_rows(
    transfers: Iterable[dict[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_from: str | None = None,
    warehouse_to: str | None = None,
    doc_no: str | None = None,
    min_open_qty: float = 0.0,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for doc in transfers:
        if doc.get("deleted_at"):
            continue
        status = str(doc.get("status") or "posted").strip()
        if status in {"draft", "void"}:
            continue
        dtype = str(doc.get("doc_type") or "transfer")
        if dtype != "transfer":
            continue
        dno = str(doc.get("doc_no") or "").strip()
        if not dno:
            continue
        if doc_no and dno != doc_no:
            continue
        wh_from = str(doc.get("warehouse_from") or "").strip()
        wh_to = str(doc.get("warehouse_to") or "").strip()
        if warehouse_from and wh_from != warehouse_from:
            continue
        if warehouse_to and wh_to != warehouse_to:
            continue
        ship = _as_date(doc.get("ship_date") or doc.get("biz_date"))
        recv = _as_date(doc.get("receive_date"))
        biz = _as_date(doc.get("biz_date"))
        for line in doc.get("lines") or []:
            sku = str(line.get("sku_code") or "").strip()
            if not sku:
                continue
            if sku_code and sku != sku_code:
                continue
            shipped = _fqty(line.get("qty_shipped", line.get("qty")))
            received = _fqty(line.get("qty_received"))
            if shipped <= 0:
                continue
            open_qty = shipped - received
            if open_qty <= float(min_open_qty):
                continue
            if open_qty <= 0:
                continue
            unit_cost = line.get("unit_cost_fen")
            unit_cost_i = int(unit_cost) if unit_cost is not None else None
            in_transit_cost = (
                int(round(open_qty * float(unit_cost_i)))
                if unit_cost_i is not None
                else None
            )
            rows.append(
                {
                    "doc_no": dno,
                    "doc_id": doc.get("doc_id"),
                    "doc_type": "transfer",
                    "biz_date": biz.isoformat() if biz else None,
                    "ship_date": ship.isoformat() if ship else None,
                    "receive_date": recv.isoformat() if recv else None,
                    "warehouse_from": wh_from or None,
                    "warehouse_to": wh_to or None,
                    "line_no": int(line.get("line_no") or 0),
                    "sku_code": sku,
                    "qty_shipped": shipped,
                    "qty_received": received,
                    "open_qty": open_qty,
                    "unit_cost_fen": unit_cost_i,
                    "in_transit_cost_fen": in_transit_cost,
                    "status": "in_transit",
                }
            )
    rows.sort(
        key=lambda r: (
            str(r.get("ship_date") or r.get("biz_date") or ""),
            str(r.get("doc_no") or ""),
            int(r.get("line_no") or 0),
        )
    )
    return rows


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    docs = {str(r.get("doc_no") or "") for r in rows if r.get("doc_no")}
    skus = {str(r.get("sku_code") or "") for r in rows if r.get("sku_code")}
    return {
        "line_count": len(rows),
        "doc_count": len(docs),
        "sku_count": len(skus),
        "open_qty": sum(float(r.get("open_qty") or 0) for r in rows),
        "in_transit_cost_fen": sum(
            int(r.get("in_transit_cost_fen") or 0) for r in rows
        ),
    }


def build_transfer_in_transit(
    transfers: Iterable[dict[str, Any]],
    *,
    as_of: date | None = None,
    sku_code: str | None = None,
    warehouse_from: str | None = None,
    warehouse_to: str | None = None,
    doc_no: str | None = None,
    min_open_qty: float = 0.0,
    limit: int = 100,
) -> dict[str, Any]:
    rows = build_transfer_in_transit_rows(
        transfers,
        sku_code=sku_code,
        warehouse_from=warehouse_from,
        warehouse_to=warehouse_to,
        doc_no=doc_no,
        min_open_qty=min_open_qty,
    )
    capped = rows[: max(1, min(int(limit), 500))]
    return {
        "as_of_date": as_of.isoformat() if as_of else None,
        "items": capped,
        "count": len(capped),
        "summary": _summarize(capped),
        "filters": {
            "sku_code": sku_code,
            "warehouse_from": warehouse_from,
            "warehouse_to": warehouse_to,
            "doc_no": doc_no,
            "min_open_qty": min_open_qty,
        },
    }


def build_transfer_in_transit_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    sku_code: str | None = None,
    warehouse_from: str | None = None,
    warehouse_to: str | None = None,
    doc_no: str | None = None,
    min_open_qty: float = 0.0,
    limit: int = 100,
) -> dict[str, Any]:
    data = load_transfer_fixture(path)
    effective = as_of or _as_date(data.get("as_of"))
    return build_transfer_in_transit(
        data.get("transfers") or [],
        as_of=effective,
        sku_code=sku_code,
        warehouse_from=warehouse_from,
        warehouse_to=warehouse_to,
        doc_no=doc_no,
        min_open_qty=min_open_qty,
        limit=limit,
    )
