"""应收逾期分级：即将到期 / 已逾期桶（必做包 Q）。

口径复用 §4 账龄（出库日起算；欠款 = 出库 − 核销 − 折让，FIFO）。
- ``overdue``：账龄 > ``overdue_after_days``
- ``due_soon``：``overdue_after_days - due_soon_days < 账龄 ≤ overdue_after_days``
- ``current``：账龄 ≤ ``overdue_after_days - due_soon_days``（默认列表不返回）

演示数据默认读 ``examples/ar_aging_fixture.json``；无真实客户。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.ar_aging import (
    OpenDoc,
    PaymentAlloc,
    _as_date,
    compute_ar_balances,
    load_ar_fixture,
)

Grade = Literal["due_soon", "overdue", "current"]
VALID_GRADES = frozenset({"due_soon", "overdue", "current"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_AR_FIXTURE = _ROOT / "examples" / "ar_aging_fixture.json"


def classify_grade(
    age_days: int,
    *,
    overdue_after_days: int = 30,
    due_soon_days: int = 7,
) -> Grade:
    """Map age_days to due_soon / overdue / current."""
    if overdue_after_days < 1:
        raise ValueError("overdue_after_days must be >= 1")
    if due_soon_days < 0:
        raise ValueError("due_soon_days must be >= 0")
    if due_soon_days > overdue_after_days:
        raise ValueError(
            f"due_soon_days ({due_soon_days}) cannot exceed overdue_after_days ({overdue_after_days})"
        )
    if age_days > overdue_after_days:
        return "overdue"
    threshold = overdue_after_days - due_soon_days
    if age_days > threshold:
        return "due_soon"
    return "current"


def open_docs_after_fifo(
    *,
    as_of: date,
    docs: Iterable[OpenDoc],
    payments: Iterable[PaymentAlloc] | None = None,
) -> list[tuple[OpenDoc, int]]:
    """Return remaining open sale_out docs after FIFO payment / return allocation."""
    pay_left: dict[str, int] = {}
    for p in payments or []:
        if p.pay_date > as_of:
            continue
        pay_left[p.partner_code] = pay_left.get(p.partner_code, 0) + int(p.amount_fen)

    open_by_partner: dict[str, list[tuple[OpenDoc, int]]] = {}
    for doc in sorted(docs, key=lambda d: (d.partner_code, d.biz_date, d.doc_no)):
        if doc.biz_date > as_of:
            continue
        if doc.doc_type not in {"sale_out", "sale_return"}:
            continue
        signed = int(doc.amount_fen)
        if doc.doc_type == "sale_return":
            pay_left[doc.partner_code] = pay_left.get(doc.partner_code, 0) + abs(signed)
            continue
        remain = abs(signed)
        open_by_partner.setdefault(doc.partner_code, []).append((doc, remain))

    remaining: list[tuple[OpenDoc, int]] = []
    for partner, items in open_by_partner.items():
        credit = pay_left.get(partner, 0)
        for doc, remain in items:
            if credit <= 0:
                remaining.append((doc, remain))
                continue
            take = min(credit, remain)
            credit -= take
            left = remain - take
            if left > 0:
                remaining.append((doc, left))
        pay_left[partner] = credit
    remaining.sort(key=lambda t: (t[0].partner_code, t[0].biz_date, t[0].doc_no))
    return remaining


def grade_open_docs(
    open_items: Iterable[tuple[OpenDoc, int]],
    *,
    as_of: date,
    overdue_after_days: int = 30,
    due_soon_days: int = 7,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for doc, remain in open_items:
        age = (as_of - doc.biz_date).days
        grade = classify_grade(
            age,
            overdue_after_days=overdue_after_days,
            due_soon_days=due_soon_days,
        )
        due_date = date.fromordinal(doc.biz_date.toordinal() + overdue_after_days)
        rows.append(
            {
                "doc_no": doc.doc_no,
                "doc_type": doc.doc_type,
                "partner_code": doc.partner_code,
                "partner_id": doc.partner_id,
                "biz_date": doc.biz_date.isoformat(),
                "due_date": due_date.isoformat(),
                "age_days": age,
                "days_until_due": (due_date - as_of).days,
                "remain_fen": int(remain),
                "grade": grade,
            }
        )
    return rows


def filter_grade_rows(
    rows: Iterable[dict[str, Any]],
    *,
    grade: str | None = None,
    partner_code: str | None = None,
    include_current: bool = False,
    min_remain_fen: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if grade is not None and grade not in VALID_GRADES:
        raise ValueError(f"invalid grade={grade!r}; expected one of {sorted(VALID_GRADES)}")
    out: list[dict[str, Any]] = []
    for row in rows:
        g = str(row.get("grade") or "")
        if grade:
            if g != grade:
                continue
        elif not include_current and g == "current":
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if int(row.get("remain_fen") or 0) < int(min_remain_fen):
            continue
        out.append(dict(row))
    # overdue first, then due_soon, then current; within grade by age desc
    order = {"overdue": 0, "due_soon": 1, "current": 2}
    out.sort(
        key=lambda r: (
            order.get(str(r.get("grade")), 9),
            -int(r.get("age_days") or 0),
            -int(r.get("remain_fen") or 0),
            str(r.get("doc_no") or ""),
        )
    )
    return out[: max(1, min(int(limit), 500))]


def summarize_buckets(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    buckets = {
        "due_soon": {"count": 0, "remain_fen": 0},
        "overdue": {"count": 0, "remain_fen": 0},
        "current": {"count": 0, "remain_fen": 0},
    }
    for row in rows:
        g = str(row.get("grade") or "")
        if g not in buckets:
            continue
        buckets[g]["count"] += 1
        buckets[g]["remain_fen"] += int(row.get("remain_fen") or 0)
    return buckets


def build_overdue_grades_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    overdue_after_days: int = 30,
    due_soon_days: int = 7,
    grade: str | None = None,
    partner_code: str | None = None,
    include_current: bool = False,
    min_remain_fen: int = 0,
    limit: int = 100,
) -> dict[str, Any]:
    """Build graded AR open-doc list from aging fixture (deterministic demo)."""
    fixture_path = Path(path) if path else _DEFAULT_AR_FIXTURE
    as_of_f, docs, payments, _expected = load_ar_fixture(fixture_path)
    effective_as_of = as_of or as_of_f
    open_items = open_docs_after_fifo(
        as_of=effective_as_of, docs=docs, payments=payments
    )
    graded = grade_open_docs(
        open_items,
        as_of=effective_as_of,
        overdue_after_days=overdue_after_days,
        due_soon_days=due_soon_days,
    )
    # partner totals stay consistent with compute_ar_balances overdue math
    balances = compute_ar_balances(
        as_of=effective_as_of,
        docs=docs,
        payments=payments,
        overdue_after_days=overdue_after_days,
    )
    balance_by = {b.partner_code: b.as_dict() for b in balances}

    items = filter_grade_rows(
        graded,
        grade=grade,
        partner_code=partner_code,
        include_current=include_current,
        min_remain_fen=min_remain_fen,
        limit=limit,
    )
    all_for_buckets = graded if include_current else [r for r in graded if r["grade"] != "current"]
    if grade:
        bucket_src = [r for r in graded if r["grade"] == grade]
    else:
        bucket_src = all_for_buckets

    return {
        "as_of_date": effective_as_of.isoformat(),
        "overdue_after_days": overdue_after_days,
        "due_soon_days": due_soon_days,
        "due_soon_from_age": overdue_after_days - due_soon_days + 1,
        "filters": {
            "grade": grade,
            "partner_code": partner_code,
            "include_current": include_current,
            "min_remain_fen": min_remain_fen,
        },
        "grades": ["due_soon", "overdue"] + (["current"] if include_current else []),
        "buckets": summarize_buckets(bucket_src if grade else graded),
        "items": items,
        "count": len(items),
        "total_remain_fen": sum(int(i.get("remain_fen") or 0) for i in items),
        "partner_balances": balance_by,
    }


def parse_as_of(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return _as_date(value)


__all__ = [
    "VALID_GRADES",
    "build_overdue_grades_from_fixture",
    "classify_grade",
    "filter_grade_rows",
    "grade_open_docs",
    "open_docs_after_fifo",
    "parse_as_of",
    "summarize_buckets",
]
