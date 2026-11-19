"""到货验收差异只读（必做包 V）：订量 vs 到货量（含验收量）。

口径：
- ``qty_ordered``：采购订单行订量
- ``qty_received``：关联入库单到货量（按 po_no + sku 汇总）
- ``qty_accepted``：验收合格量（缺省=到货量）
- ``recv_gap_qty`` = received − ordered（负=短到，正=超到）
- ``accept_gap_qty`` = accepted − received（负=验收扣减）
- ``status``：``matched`` / ``short`` / ``over`` / ``accept_reject``
  （到货与订量一致但验收扣减 → ``accept_reject``；到货差异优先 ``short``/``over``）

旁路只读；演示 ``examples/purchase_fixture.json``；无真实密钥。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.purchase_undelivered import (
    _as_date,
    _fqty,
    load_purchase_fixture,
    received_qty_by_po_sku,
)

VarianceStatus = Literal["matched", "short", "over", "accept_reject"]
VALID_VARIANCE_STATUSES = frozenset({"matched", "short", "over", "accept_reject"})

_EPS = 1e-9


def accepted_qty_by_po_sku(
    receipts: Iterable[dict[str, Any]],
) -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    for doc in receipts:
        if doc.get("status") and doc.get("status") != "posted":
            continue
        if doc.get("deleted_at"):
            continue
        if str(doc.get("doc_type") or "purchase_in") != "purchase_in":
            continue
        po_no = str(doc.get("po_no") or "").strip()
        if not po_no:
            continue
        for line in doc.get("lines") or []:
            sku = str(line.get("sku_code") or "").strip()
            if not sku:
                continue
            key = (po_no, sku)
            if "qty_accepted" in line:
                qty = _fqty(line.get("qty_accepted"))
            else:
                qty = _fqty(line.get("qty_received", line.get("qty")))
            out[key] = out.get(key, 0.0) + qty
    return out


def classify_variance_status(
    *,
    ordered: float,
    received: float,
    accepted: float,
) -> VarianceStatus:
    recv_gap = received - ordered
    accept_gap = accepted - received
    if abs(recv_gap) > _EPS:
        return "short" if recv_gap < 0 else "over"
    if accept_gap < -_EPS:
        return "accept_reject"
    return "matched"


def build_variance_rows(
    purchase_orders: Iterable[dict[str, Any]],
    receipts: Iterable[dict[str, Any]],
    *,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    include_matched: bool = False,
) -> list[dict[str, Any]]:
    received_map = received_qty_by_po_sku(receipts)
    accepted_map = accepted_qty_by_po_sku(receipts)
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
            received = float(received_map.get((doc_no, sku), 0.0))
            accepted = float(accepted_map.get((doc_no, sku), received))
            recv_gap = received - ordered
            accept_gap = accepted - received
            status = classify_variance_status(
                ordered=ordered, received=received, accepted=accepted
            )
            if status == "matched" and not include_matched:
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
                    "qty_received": received,
                    "qty_accepted": accepted,
                    "recv_gap_qty": recv_gap,
                    "accept_gap_qty": accept_gap,
                    "open_qty": max(ordered - received, 0.0),
                    "unit_price_fen": unit,
                    "recv_gap_amount_fen": int(round(recv_gap * unit)),
                    "status": status,
                }
            )
    rows.sort(
        key=lambda r: (
            {"short": 0, "over": 1, "accept_reject": 2, "matched": 3}.get(
                str(r.get("status")), 9
            ),
            str(r.get("po_no") or ""),
            int(r.get("line_no") or 0),
        )
    )
    return rows


def filter_variance_rows(
    rows: Iterable[dict[str, Any]],
    *,
    status: str | None = None,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if status is not None and status not in VALID_VARIANCE_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_VARIANCE_STATUSES)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        if status and str(row.get("status")) != status:
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if po_no and str(row.get("po_no")) != po_no:
            continue
        if sku_code and str(row.get("sku_code")) != sku_code:
            continue
        out.append(dict(row))
    return out[: max(1, min(int(limit), 500))]


def summarize_variance(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    totals = {
        "line_count": 0,
        "short_count": 0,
        "over_count": 0,
        "accept_reject_count": 0,
        "matched_count": 0,
        "recv_gap_qty": 0.0,
        "accept_gap_qty": 0.0,
        "open_qty": 0.0,
    }
    for row in rows:
        totals["line_count"] += 1
        st = str(row.get("status") or "")
        key = f"{st}_count"
        if key in totals:
            totals[key] += 1
        totals["recv_gap_qty"] += float(row.get("recv_gap_qty") or 0)
        totals["accept_gap_qty"] += float(row.get("accept_gap_qty") or 0)
        totals["open_qty"] += float(row.get("open_qty") or 0)
    return totals


def build_receipt_variance(
    *,
    purchase_orders: Iterable[dict[str, Any]],
    receipts: Iterable[dict[str, Any]],
    as_of: date | None = None,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    status: str | None = None,
    include_matched: bool = False,
    limit: int = 100,
) -> dict[str, Any]:
    all_rows = build_variance_rows(
        purchase_orders,
        receipts,
        partner_code=None,
        po_no=None,
        sku_code=None,
        include_matched=include_matched,
    )
    items = filter_variance_rows(
        all_rows,
        status=status,
        partner_code=partner_code,
        po_no=po_no,
        sku_code=sku_code,
        limit=limit,
    )
    return {
        "as_of_date": as_of.isoformat() if as_of else None,
        "filters": {
            "partner_code": partner_code,
            "po_no": po_no,
            "sku_code": sku_code,
            "status": status,
            "include_matched": include_matched,
        },
        "summary": summarize_variance(all_rows),
        "items": items,
        "count": len(items),
        "note": "旁路只读；订量 vs 到货量 vs 验收量；短到/超到/验收扣减",
    }


def build_receipt_variance_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    partner_code: str | None = None,
    po_no: str | None = None,
    sku_code: str | None = None,
    status: str | None = None,
    include_matched: bool = False,
    limit: int = 100,
) -> dict[str, Any]:
    data = load_purchase_fixture(path)
    effective = as_of or _as_date(data.get("as_of"))
    return build_receipt_variance(
        purchase_orders=data.get("purchase_orders") or [],
        receipts=data.get("receipts") or [],
        as_of=effective,
        partner_code=partner_code,
        po_no=po_no,
        sku_code=sku_code,
        status=status,
        include_matched=include_matched,
        limit=limit,
    )


__all__ = [
    "VALID_VARIANCE_STATUSES",
    "accepted_qty_by_po_sku",
    "build_receipt_variance",
    "build_receipt_variance_from_fixture",
    "build_variance_rows",
    "classify_variance_status",
    "filter_variance_rows",
    "summarize_variance",
]
