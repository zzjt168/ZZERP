"""账龄与应收余额计算（Sprint 2.6）。

口径（第四章）：
- 欠款 = 出库含税 − 已核销 − 折让
- 账龄起算：出库日（sale_out.biz_date）
- 金额单位：分（int / NUMERIC）
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable


AGING_BUCKETS = (
    ("b0_30", 0, 30),
    ("b31_60", 31, 60),
    ("b61_90", 61, 90),
    ("b90_plus", 91, None),
)


@dataclass
class OpenDoc:
    doc_no: str
    partner_code: str
    partner_id: str | None
    biz_date: date
    amount_fen: int
    doc_type: str = "sale_out"


@dataclass
class PaymentAlloc:
    partner_code: str
    amount_fen: int
    pay_date: date
    note: str = ""


@dataclass
class PartnerArBalance:
    partner_code: str
    partner_id: str | None
    as_of_date: date
    opening_fen: int
    debit_fen: int
    credit_fen: int
    closing_fen: int
    overdue_fen: int
    buckets: dict[str, int] = field(default_factory=dict)
    balance_side: str = "AR"

    def as_dict(self) -> dict[str, Any]:
        return {
            "partner_code": self.partner_code,
            "partner_id": self.partner_id,
            "as_of_date": self.as_of_date.isoformat(),
            "balance_side": self.balance_side,
            "opening_fen": self.opening_fen,
            "debit_fen": self.debit_fen,
            "credit_fen": self.credit_fen,
            "closing_fen": self.closing_fen,
            "overdue_fen": self.overdue_fen,
            "buckets": dict(self.buckets),
        }


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _bucket_key(age_days: int) -> str:
    for name, lo, hi in AGING_BUCKETS:
        if hi is None:
            if age_days >= lo:
                return name
        elif lo <= age_days <= hi:
            return name
    return "b90_plus"


def mask_phone(raw: str | None) -> str | None:
    """手机号脱敏：保留前 3 后 4；已含 * 则原样返回。"""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if "*" in text:
        return text
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) < 7:
        return text[0] + "***" if text else None
    return f"{digits[:3]}****{digits[-4:]}"


def compute_ar_balances(
    *,
    as_of: date,
    docs: Iterable[OpenDoc],
    payments: Iterable[PaymentAlloc] | None = None,
    opening_by_partner: dict[str, int] | None = None,
    overdue_after_days: int = 30,
) -> list[PartnerArBalance]:
    """按往来单位计算应收余额与账龄桶。

    简化核销：付款按 partner 先进先出冲减未结出库单。
    """
    opening = dict(opening_by_partner or {})
    payments_list = list(payments or [])
    pay_left: dict[str, int] = {}
    for p in payments_list:
        if p.pay_date > as_of:
            continue
        pay_left[p.partner_code] = pay_left.get(p.partner_code, 0) + int(p.amount_fen)

    # 未结单据（按日期升序 FIFO）
    open_by_partner: dict[str, list[tuple[OpenDoc, int]]] = {}
    debit_by: dict[str, int] = {}
    partner_ids: dict[str, str | None] = {}

    for doc in sorted(docs, key=lambda d: (d.partner_code, d.biz_date, d.doc_no)):
        if doc.biz_date > as_of:
            continue
        if doc.doc_type not in {"sale_out", "sale_return"}:
            continue
        partner_ids[doc.partner_code] = doc.partner_id
        signed = int(doc.amount_fen)
        if doc.doc_type == "sale_return":
            signed = -abs(signed)
        else:
            signed = abs(signed)
        debit_by[doc.partner_code] = debit_by.get(doc.partner_code, 0) + max(signed, 0)
        # returns reduce open AR like a payment
        if signed < 0:
            pay_left[doc.partner_code] = pay_left.get(doc.partner_code, 0) + abs(signed)
            continue
        remain = signed
        open_by_partner.setdefault(doc.partner_code, []).append((doc, remain))

    # apply payments FIFO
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
        pay_left[partner] = credit  # unused credit stays as prepaid (ignored in closing)

    partners = sorted(
        set(opening) | set(debit_by) | set(open_by_partner) | set(pay_left)
    )
    results: list[PartnerArBalance] = []
    for code in partners:
        open_items = open_by_partner.get(code, [])
        closing = sum(r for _, r in open_items) + int(opening.get(code, 0))
        # opening already in closing; if opening without open docs, keep it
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
            )
        )
    results.sort(key=lambda r: (-r.closing_fen, r.partner_code))
    return results


def load_ar_fixture(path: Path | str) -> tuple[date, list[OpenDoc], list[PaymentAlloc], list[dict[str, Any]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    as_of = _as_date(data["as_of"])
    docs = [
        OpenDoc(
            doc_no=str(d["doc_no"]),
            partner_code=str(d["partner_code"]),
            partner_id=d.get("partner_id"),
            biz_date=_as_date(d["biz_date"]),
            amount_fen=int(d["amount_fen"]),
            doc_type=str(d.get("doc_type") or "sale_out"),
        )
        for d in data.get("docs") or []
    ]
    payments = [
        PaymentAlloc(
            partner_code=str(p["partner_code"]),
            amount_fen=int(p["amount_fen"]),
            pay_date=_as_date(p["pay_date"]),
            note=str(p.get("note") or ""),
        )
        for p in data.get("payments") or []
    ]
    expected = list(data.get("expected") or [])
    return as_of, docs, payments, expected


def compare_to_expected(
    balances: list[PartnerArBalance], expected: list[dict[str, Any]]
) -> list[str]:
    """返回不一致描述；空列表表示全部匹配。"""
    by_code = {b.partner_code: b for b in balances}
    errors: list[str] = []
    for exp in expected:
        code = str(exp["partner_code"])
        got = by_code.get(code)
        if got is None:
            errors.append(f"missing partner {code}")
            continue
        for field_name in ("closing_fen", "overdue_fen", "debit_fen", "credit_fen"):
            if field_name in exp and int(exp[field_name]) != getattr(got, field_name):
                errors.append(
                    f"{code}.{field_name}: expected {exp[field_name]}, got {getattr(got, field_name)}"
                )
        if "buckets" in exp:
            for k, v in exp["buckets"].items():
                if int(got.buckets.get(k, 0)) != int(v):
                    errors.append(
                        f"{code}.buckets.{k}: expected {v}, got {got.buckets.get(k, 0)}"
                    )
    return errors
