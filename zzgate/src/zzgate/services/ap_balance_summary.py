"""供应商应付余额摘要（必做包 V）：余额 / 账龄桶，只读。

口径（镜像应收 §4，侧向 AP）：
- 应付发生 = 已入库含税 ``purchase_in``
- 冲减 = 付款核销 + ``purchase_return``
- 账龄起算：入库日（purchase_in.biz_date）
- ``closing_fen`` / ``buckets`` / ``overdue_fen``

演示：``examples/ap_aging_fixture.json``；旁路只读；无真实密钥。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.ar_aging import (
    AGING_BUCKETS,
    OpenDoc,
    PartnerArBalance,
    PaymentAlloc,
    _as_date,
    _bucket_key,
    compare_to_expected,
    load_ar_fixture,
)

ApStatus = Literal["ok", "overdue", "zero"]
VALID_AP_STATUSES = frozenset({"ok", "overdue", "zero"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_AP_FIXTURE = _ROOT / "examples" / "ap_aging_fixture.json"
_DEFAULT_API_FIXTURE = _ROOT / "examples" / "api_readonly_fixture.json"


def compute_ap_balances(
    *,
    as_of: date,
    docs: Iterable[OpenDoc],
    payments: Iterable[PaymentAlloc] | None = None,
    opening_by_partner: dict[str, int] | None = None,
    overdue_after_days: int = 30,
) -> list[PartnerArBalance]:
    """按供应商计算应付余额与账龄桶（FIFO 核销）。"""
    opening = dict(opening_by_partner or {})
    payments_list = list(payments or [])
    pay_left: dict[str, int] = {}
    for p in payments_list:
        if p.pay_date > as_of:
            continue
        pay_left[p.partner_code] = pay_left.get(p.partner_code, 0) + int(p.amount_fen)

    open_by_partner: dict[str, list[tuple[OpenDoc, int]]] = {}
    debit_by: dict[str, int] = {}
    partner_ids: dict[str, str | None] = {}

    for doc in sorted(docs, key=lambda d: (d.partner_code, d.biz_date, d.doc_no)):
        if doc.biz_date > as_of:
            continue
        if doc.doc_type not in {"purchase_in", "purchase_return"}:
            continue
        partner_ids[doc.partner_code] = doc.partner_id
        signed = int(doc.amount_fen)
        if doc.doc_type == "purchase_return":
            signed = -abs(signed)
        else:
            signed = abs(signed)
        debit_by[doc.partner_code] = debit_by.get(doc.partner_code, 0) + max(signed, 0)
        if signed < 0:
            pay_left[doc.partner_code] = pay_left.get(doc.partner_code, 0) + abs(signed)
            continue
        open_by_partner.setdefault(doc.partner_code, []).append((doc, signed))

    for partner, items in open_by_partner.items():
        credit = pay_left.get(partner, 0)
        new_items: list[tuple[OpenDoc, int]] = []
        for doc, remain in items:
            if credit <= 0:
                new_items.append((doc, remain))
                continue
            take = min(credit, remain)
            credit -= take
            left = remain - take
            if left > 0:
                new_items.append((doc, left))
        open_by_partner[partner] = new_items
        pay_left[partner] = credit

    partners = sorted(
        set(opening) | set(debit_by) | set(open_by_partner) | set(pay_left)
    )
    results: list[PartnerArBalance] = []
    for code in partners:
        open_items = open_by_partner.get(code, [])
        closing = sum(r for _, r in open_items) + int(opening.get(code, 0))
        if not open_items and code in opening:
            closing = int(opening[code])
        credit_used = int(debit_by.get(code, 0)) + int(opening.get(code, 0)) - closing
        if credit_used < 0:
            credit_used = 0
        buckets = {name: 0 for name, _, _ in AGING_BUCKETS}
        overdue = 0
        for doc, remain in open_items:
            age = (as_of - doc.biz_date).days
            buckets[_bucket_key(age)] += remain
            if age > overdue_after_days:
                overdue += remain
        results.append(
            PartnerArBalance(
                partner_code=code,
                partner_id=partner_ids.get(code),
                as_of_date=as_of,
                opening_fen=int(opening.get(code, 0)),
                debit_fen=int(debit_by.get(code, 0)),
                credit_fen=credit_used,
                closing_fen=closing,
                overdue_fen=overdue,
                buckets=buckets,
                balance_side="AP",
            )
        )
    results.sort(key=lambda r: (-r.closing_fen, r.partner_code))
    return results


def load_ap_fixture(
    path: Path | str | None = None,
) -> tuple[date, list[OpenDoc], list[PaymentAlloc], list[dict[str, Any]]]:
    return load_ar_fixture(Path(path) if path else _DEFAULT_AP_FIXTURE)


def load_supplier_meta(path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    fixture = Path(path) if path else _DEFAULT_API_FIXTURE
    data = json.loads(fixture.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for p in data.get("partners") or []:
        role = str(p.get("partner_role") or "")
        if role and role != "supplier":
            continue
        code = str(p.get("partner_code") or "")
        if not code:
            continue
        out[code] = {
            "partner_code": code,
            "partner_id": p.get("partner_id"),
            "name": p.get("name"),
            "phone_masked": p.get("phone_masked"),
            "is_active": bool(p.get("is_active", True)),
        }
    return out


def classify_ap_status(closing_fen: int, overdue_fen: int) -> ApStatus:
    if closing_fen <= 0:
        return "zero"
    if overdue_fen > 0:
        return "overdue"
    return "ok"


def balances_to_ap_rows(
    balances: Iterable[PartnerArBalance],
    suppliers: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    meta = suppliers or {}
    rows: list[dict[str, Any]] = []
    for b in balances:
        st = classify_ap_status(int(b.closing_fen), int(b.overdue_fen))
        info = meta.get(b.partner_code) or {}
        rows.append(
            {
                "partner_code": b.partner_code,
                "partner_id": b.partner_id or info.get("partner_id"),
                "name": info.get("name"),
                "phone_masked": info.get("phone_masked"),
                "as_of_date": b.as_of_date.isoformat(),
                "balance_side": "AP",
                "opening_fen": int(b.opening_fen),
                "payable_fen": int(b.debit_fen),
                "paid_fen": int(b.credit_fen),
                "closing_fen": int(b.closing_fen),
                "overdue_fen": int(b.overdue_fen),
                "buckets": dict(b.buckets),
                "status": st,
            }
        )
    return rows


def filter_ap_rows(
    rows: Iterable[dict[str, Any]],
    *,
    status: str | None = None,
    partner_code: str | None = None,
    overdue_only: bool = False,
    min_closing_fen: int = 0,
    aging_bucket: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    bucket_names = {name for name, _, _ in AGING_BUCKETS}
    if status is not None and status not in VALID_AP_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_AP_STATUSES)}"
        )
    if aging_bucket is not None and aging_bucket not in bucket_names:
        raise ValueError(
            f"invalid aging_bucket={aging_bucket!r}; expected one of {sorted(bucket_names)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        st = str(row.get("status") or "")
        if overdue_only and int(row.get("overdue_fen") or 0) <= 0:
            continue
        if status and st != status:
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if int(row.get("closing_fen") or 0) < int(min_closing_fen):
            continue
        if aging_bucket:
            buckets = row.get("buckets") or {}
            if int(buckets.get(aging_bucket) or 0) <= 0:
                continue
        out.append(dict(row))
    order = {"overdue": 0, "ok": 1, "zero": 2}
    out.sort(
        key=lambda r: (
            order.get(str(r.get("status")), 9),
            -int(r.get("closing_fen") or 0),
            str(r.get("partner_code") or ""),
        )
    )
    return out[: max(1, min(int(limit), 500))]


def summarize_ap(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    totals = {
        "partner_count": 0,
        "payable_fen": 0,
        "paid_fen": 0,
        "closing_fen": 0,
        "overdue_fen": 0,
        "overdue_count": 0,
        "ok_count": 0,
        "zero_count": 0,
        "buckets": {name: 0 for name, _, _ in AGING_BUCKETS},
    }
    for row in rows:
        totals["partner_count"] += 1
        totals["payable_fen"] += int(row.get("payable_fen") or 0)
        totals["paid_fen"] += int(row.get("paid_fen") or 0)
        totals["closing_fen"] += int(row.get("closing_fen") or 0)
        totals["overdue_fen"] += int(row.get("overdue_fen") or 0)
        st = str(row.get("status") or "")
        if st == "overdue":
            totals["overdue_count"] += 1
        elif st == "ok":
            totals["ok_count"] += 1
        elif st == "zero":
            totals["zero_count"] += 1
        for name, _, _ in AGING_BUCKETS:
            totals["buckets"][name] += int((row.get("buckets") or {}).get(name) or 0)
    return totals


def build_ap_balance_summary(
    *,
    as_of: date,
    docs: Iterable[OpenDoc],
    payments: Iterable[PaymentAlloc] | None = None,
    suppliers: dict[str, dict[str, Any]] | None = None,
    overdue_after_days: int = 30,
    status: str | None = None,
    partner_code: str | None = None,
    overdue_only: bool = False,
    min_closing_fen: int = 0,
    aging_bucket: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    balances = compute_ap_balances(
        as_of=as_of,
        docs=docs,
        payments=payments,
        overdue_after_days=overdue_after_days,
    )
    all_rows = balances_to_ap_rows(balances, suppliers)
    items = filter_ap_rows(
        all_rows,
        status=status,
        partner_code=partner_code,
        overdue_only=overdue_only,
        min_closing_fen=min_closing_fen,
        aging_bucket=aging_bucket,
        limit=limit,
    )
    return {
        "as_of_date": as_of.isoformat(),
        "balance_side": "AP",
        "overdue_after_days": overdue_after_days,
        "filters": {
            "status": status,
            "partner_code": partner_code,
            "overdue_only": overdue_only,
            "min_closing_fen": min_closing_fen,
            "aging_bucket": aging_bucket,
        },
        "summary": summarize_ap(all_rows),
        "items": items,
        "count": len(items),
        "note": "旁路只读；应付=入库发生−付款−采退；账龄自入库日起算；金额单位分",
    }


def build_ap_balance_summary_from_fixture(
    path: Path | str | None = None,
    partners_path: Path | str | None = None,
    *,
    as_of: date | None = None,
    overdue_after_days: int = 30,
    status: str | None = None,
    partner_code: str | None = None,
    overdue_only: bool = False,
    min_closing_fen: int = 0,
    aging_bucket: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    as_of_f, docs, payments, _ = load_ap_fixture(path)
    suppliers = load_supplier_meta(partners_path)
    return build_ap_balance_summary(
        as_of=as_of or as_of_f,
        docs=docs,
        payments=payments,
        suppliers=suppliers,
        overdue_after_days=overdue_after_days,
        status=status,
        partner_code=partner_code,
        overdue_only=overdue_only,
        min_closing_fen=min_closing_fen,
        aging_bucket=aging_bucket,
        limit=limit,
    )


def parse_as_of(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return _as_date(value)


def verify_ap_fixture(path: Path | str | None = None) -> list[str]:
    as_of, docs, payments, expected = load_ap_fixture(path)
    balances = compute_ap_balances(as_of=as_of, docs=docs, payments=payments)
    return compare_to_expected(balances, expected)


__all__ = [
    "VALID_AP_STATUSES",
    "balances_to_ap_rows",
    "build_ap_balance_summary",
    "build_ap_balance_summary_from_fixture",
    "classify_ap_status",
    "compute_ap_balances",
    "filter_ap_rows",
    "load_ap_fixture",
    "load_supplier_meta",
    "parse_as_of",
    "summarize_ap",
    "verify_ap_fixture",
]
