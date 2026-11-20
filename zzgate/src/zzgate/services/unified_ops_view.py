"""双源汇合统一口径（必做包 AE · 精髓 #3）。

ERP 副本（旁路只读）+ 泽众自有录入（考勤/薪资）合成一张经营视图。
每行带 ``source`` / ``source_bucket``，不串口径；金额分；不写原 ERP。
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Mapping, Sequence

from zzgate.services.native_entries import (
    get_native_store,
    list_attendance,
    list_payroll,
)
from zzgate.services.readonly_data import ReadonlyStore, get_store

__all__ = [
    "SOURCE_ERP_COPY",
    "SOURCE_NATIVE",
    "build_unified_ops_view",
    "build_unified_ops_view_from_store",
]

SOURCE_ERP_COPY = "erp_copy"
SOURCE_NATIVE = "zezong_native"


def _utc_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_date_str(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def _erp_rows_from_store(store: ReadonlyStore) -> list[dict[str, Any]]:
    """Map readonly fixture docs/orders into unified rows."""
    rows: list[dict[str, Any]] = []
    orders = list(store.orders(limit=500))
    for o in orders:
        if not isinstance(o, Mapping):
            continue
        doc_no = str(o.get("doc_no") or o.get("order_no") or o.get("id") or "").strip()
        biz = _as_date_str(o.get("biz_date") or o.get("doc_date") or o.get("date"))
        amount = o.get("amount_fen")
        if amount is None:
            amount = (
                o.get("total_amount_fen")
                or o.get("total_fen")
                or o.get("amount")
                or 0
            )
        qty = o.get("qty")
        if qty is None:
            qty = o.get("total_qty")
        rows.append(
            {
                "row_id": f"erp:{doc_no or biz or 'row'}",
                "source": SOURCE_ERP_COPY,
                "source_bucket": "erp_copy",
                "kind": str(o.get("doc_type") or o.get("kind") or "sale_out"),
                "biz_date": biz,
                "ref": doc_no or None,
                "partner_name": o.get("partner_name") or o.get("customer_name"),
                "partner_code": o.get("partner_code"),
                "staff_code": o.get("staff_code"),
                "staff_name": o.get("staff_name") or o.get("salesperson"),
                "amount_fen": int(amount or 0),
                "qty": qty,
                "status": o.get("status"),
                "writes_source_erp": False,
                "caliber": "erp_copy_readonly",
            }
        )
    return rows


def _demo_erp_rows() -> list[dict[str, Any]]:
    return [
        {
            "row_id": "erp:SO-20261110-001",
            "source": SOURCE_ERP_COPY,
            "source_bucket": "erp_copy",
            "kind": "sale_out",
            "biz_date": "2026-11-10",
            "ref": "SO-20261110-001",
            "partner_name": "演示客户甲",
            "staff_code": "S001",
            "staff_name": "王销售",
            "amount_fen": 19800,
            "qty": 2,
            "status": "posted",
            "writes_source_erp": False,
            "caliber": "erp_copy_readonly",
        },
        {
            "row_id": "erp:RC-20261110-001",
            "source": SOURCE_ERP_COPY,
            "source_bucket": "erp_copy",
            "kind": "payment_in",
            "biz_date": "2026-11-10",
            "ref": "RC-20261110-001",
            "partner_name": "演示客户甲",
            "staff_code": "S001",
            "staff_name": "王销售",
            "amount_fen": 13800,
            "qty": None,
            "status": "posted",
            "writes_source_erp": False,
            "caliber": "erp_copy_readonly",
        },
    ]


def _native_rows(
    *,
    tenant_id: str,
    biz_date: str | None = None,
    period: str | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    att = list_attendance(tenant_id=tenant_id, biz_date=biz_date)
    for item in att["items"]:
        rows.append(
            {
                "row_id": f"native:{item['entry_id']}",
                "source": SOURCE_NATIVE,
                "source_bucket": "native_attendance",
                "kind": "attendance",
                "biz_date": item.get("biz_date"),
                "ref": item.get("entry_id"),
                "partner_name": None,
                "staff_code": item.get("staff_code"),
                "staff_name": item.get("staff_name"),
                "amount_fen": 0,
                "hours": item.get("hours"),
                "status": item.get("status"),
                "writes_source_erp": False,
                "caliber": "zezong_native_attendance",
            }
        )
    pay = list_payroll(tenant_id=tenant_id, period=period)
    for item in pay["items"]:
        if biz_date and item.get("biz_date") and not str(item["biz_date"]).startswith(
            str(biz_date)[:7] if period is None and biz_date else (period or "")
        ):
            # if filtering by exact biz_date, keep payroll whose period matches month
            if period is None and biz_date:
                if not str(item.get("period") or "").startswith(str(biz_date)[:7]):
                    if item.get("biz_date") != biz_date:
                        continue
        rows.append(
            {
                "row_id": f"native:{item['entry_id']}",
                "source": SOURCE_NATIVE,
                "source_bucket": "native_payroll",
                "kind": "payroll",
                "biz_date": item.get("biz_date"),
                "ref": item.get("entry_id"),
                "partner_name": None,
                "staff_code": item.get("staff_code"),
                "staff_name": item.get("staff_name"),
                "amount_fen": int(item.get("amount_fen") or 0),
                "period": item.get("period"),
                "status": "recorded",
                "writes_source_erp": False,
                "caliber": "zezong_native_payroll",
            }
        )
    return rows


def build_unified_ops_view(
    *,
    tenant_id: str,
    erp_rows: Sequence[Mapping[str, Any]] | None = None,
    native_rows: Sequence[Mapping[str, Any]] | None = None,
    source: str | None = None,
    kind: str | None = None,
    biz_date: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """Merge ERP copy + native entries into one caliber-tagged table."""
    tid = str(tenant_id)
    erp: list[dict[str, Any]]
    if erp_rows is not None:
        erp = []
        for r in erp_rows:
            row = dict(r)
            row.setdefault("source", SOURCE_ERP_COPY)
            row.setdefault("source_bucket", "erp_copy")
            row.setdefault("caliber", "erp_copy_readonly")
            row.setdefault("writes_source_erp", False)
            row.setdefault(
                "row_id",
                f"erp:{row.get('ref') or row.get('doc_no') or row.get('row_id') or len(erp)}",
            )
            erp.append(row)
    else:
        erp = _demo_erp_rows()

    if native_rows is not None:
        nat = [dict(r) for r in native_rows]
        for i, row in enumerate(nat):
            row.setdefault("source", SOURCE_NATIVE)
            row.setdefault("source_bucket", row.get("kind") or "native")
            row.setdefault("writes_source_erp", False)
            row.setdefault("row_id", f"native:{row.get('ref') or i}")
    else:
        period = biz_date[:7] if biz_date else None
        nat = _native_rows(tenant_id=tid, biz_date=biz_date, period=period)

    merged: list[dict[str, Any]] = []
    for row in list(erp) + list(nat):
        if source:
            src = str(source).strip().lower()
            row_src = str(row.get("source") or "").lower()
            if src in {"erp", "erp_copy"} and row_src != SOURCE_ERP_COPY:
                continue
            if src in {"native", "zezong", "zezong_native"} and row_src != SOURCE_NATIVE:
                continue
        if kind and str(row.get("kind") or "") != str(kind):
            continue
        if biz_date and str(row.get("biz_date") or "") != str(biz_date):
            # payroll: allow period match
            if row.get("kind") == "payroll" and str(row.get("period") or "").startswith(
                str(biz_date)[:7]
            ):
                pass
            else:
                continue
        merged.append(row)

    merged.sort(
        key=lambda r: (
            str(r.get("biz_date") or ""),
            str(r.get("source") or ""),
            str(r.get("kind") or ""),
            str(r.get("row_id") or ""),
        )
    )
    if limit > 0:
        merged = merged[: int(limit)]

    by_source = {
        SOURCE_ERP_COPY: sum(1 for r in merged if r.get("source") == SOURCE_ERP_COPY),
        SOURCE_NATIVE: sum(1 for r in merged if r.get("source") == SOURCE_NATIVE),
    }
    return {
        "report": "unified_ops_view",
        "tenant_id": tid,
        "generated_at": _utc_iso(),
        "count": len(merged),
        "by_source": by_source,
        "items": merged,
        "calibers": {
            SOURCE_ERP_COPY: "旁路只读复制；不改原账",
            SOURCE_NATIVE: "泽众自有录入（考勤/薪资）；不写原 ERP",
        },
        "readonly_erp": True,
        "writes_source_erp": False,
        "note": "ERP 副本 + 泽众自有录入一张表；source/caliber 分列不串口径",
    }


def build_unified_ops_view_from_store(
    store: ReadonlyStore | None = None,
    *,
    tenant_id: str = "t1",
    biz_date: str | None = None,
    source: str | None = None,
    kind: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    st = store if store is not None else get_store()
    erp = _erp_rows_from_store(st) if st is not None else None
    if not erp:
        erp = None  # fall through to demo inside build
    # ensure native store exists (may be empty)
    get_native_store()
    return build_unified_ops_view(
        tenant_id=tenant_id,
        erp_rows=erp,
        source=source,
        kind=kind,
        biz_date=biz_date,
        limit=limit,
    )
