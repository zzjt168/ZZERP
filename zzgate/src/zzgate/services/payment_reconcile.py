"""收款到账核对摘要（必做包 T）：应收 vs 已收差异。

口径复用 §4 欠款（出库含税 − 已核销 − 折让 / 退货冲减）。
- ``receivable_fen``：本期出库发生额（debit）
- ``received_fen``：已核销/已冲（credit，含付款与销退）
- ``gap_fen``：未核销差额（closing；正数=仍欠，负数=溢收）
- ``status``：``matched`` / ``shortfall`` / ``overpay``

演示数据默认读 ``examples/ar_aging_fixture.json``；旁路只读；无真实客户。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.ar_aging import (
    PartnerArBalance,
    _as_date,
    compute_ar_balances,
    load_ar_fixture,
)

ReconcileStatus = Literal["matched", "shortfall", "overpay"]
VALID_STATUSES = frozenset({"matched", "shortfall", "overpay"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_AR_FIXTURE = _ROOT / "examples" / "ar_aging_fixture.json"


def classify_reconcile_status(gap_fen: int) -> ReconcileStatus:
    if gap_fen == 0:
        return "matched"
    if gap_fen > 0:
        return "shortfall"
    return "overpay"


def balances_to_reconcile_rows(
    balances: Iterable[PartnerArBalance],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for b in balances:
        gap = int(b.closing_fen)
        status = classify_reconcile_status(gap)
        rows.append(
            {
                "partner_code": b.partner_code,
                "partner_id": b.partner_id,
                "as_of_date": b.as_of_date.isoformat(),
                "opening_fen": int(b.opening_fen),
                "receivable_fen": int(b.debit_fen),
                "received_fen": int(b.credit_fen),
                "gap_fen": gap,
                "status": status,
                "is_matched": status == "matched",
            }
        )
    return rows


def filter_reconcile_rows(
    rows: Iterable[dict[str, Any]],
    *,
    status: str | None = None,
    partner_code: str | None = None,
    unmatched_only: bool = False,
    min_gap_abs_fen: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if status is not None and status not in VALID_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_STATUSES)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        st = str(row.get("status") or "")
        gap = int(row.get("gap_fen") or 0)
        if unmatched_only and st == "matched":
            continue
        if status and st != status:
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if abs(gap) < int(min_gap_abs_fen):
            continue
        out.append(dict(row))
    # shortfall first (largest gap), then overpay, then matched
    order = {"shortfall": 0, "overpay": 1, "matched": 2}
    out.sort(
        key=lambda r: (
            order.get(str(r.get("status")), 9),
            -abs(int(r.get("gap_fen") or 0)),
            str(r.get("partner_code") or ""),
        )
    )
    return out[: max(1, min(int(limit), 500))]


def summarize_reconcile(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    totals = {
        "partner_count": 0,
        "receivable_fen": 0,
        "received_fen": 0,
        "gap_fen": 0,
        "matched_count": 0,
        "shortfall_count": 0,
        "overpay_count": 0,
        "shortfall_fen": 0,
        "overpay_fen": 0,
    }
    for row in rows:
        totals["partner_count"] += 1
        totals["receivable_fen"] += int(row.get("receivable_fen") or 0)
        totals["received_fen"] += int(row.get("received_fen") or 0)
        gap = int(row.get("gap_fen") or 0)
        totals["gap_fen"] += gap
        st = str(row.get("status") or "")
        if st == "matched":
            totals["matched_count"] += 1
        elif st == "shortfall":
            totals["shortfall_count"] += 1
            totals["shortfall_fen"] += gap
        elif st == "overpay":
            totals["overpay_count"] += 1
            totals["overpay_fen"] += abs(gap)
    return totals


def build_payment_reconcile(
    *,
    as_of: date,
    docs: Iterable[Any],
    payments: Iterable[Any] | None = None,
    opening_by_partner: dict[str, int] | None = None,
    overdue_after_days: int = 30,
    status: str | None = None,
    partner_code: str | None = None,
    unmatched_only: bool = False,
    min_gap_abs_fen: int = 0,
    limit: int = 100,
) -> dict[str, Any]:
    balances = compute_ar_balances(
        as_of=as_of,
        docs=docs,
        payments=payments,
        opening_by_partner=opening_by_partner,
        overdue_after_days=overdue_after_days,
    )
    all_rows = balances_to_reconcile_rows(balances)
    items = filter_reconcile_rows(
        all_rows,
        status=status,
        partner_code=partner_code,
        unmatched_only=unmatched_only,
        min_gap_abs_fen=min_gap_abs_fen,
        limit=limit,
    )
    return {
        "as_of_date": as_of.isoformat(),
        "filters": {
            "status": status,
            "partner_code": partner_code,
            "unmatched_only": unmatched_only,
            "min_gap_abs_fen": min_gap_abs_fen,
        },
        "summary": summarize_reconcile(all_rows),
        "items": items,
        "count": len(items),
        "note": "旁路只读；金额单位分；应收=出库发生，已收=核销+销退冲减，差额=未核销",
    }


def build_payment_reconcile_from_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    overdue_after_days: int = 30,
    status: str | None = None,
    partner_code: str | None = None,
    unmatched_only: bool = False,
    min_gap_abs_fen: int = 0,
    limit: int = 100,
) -> dict[str, Any]:
    fixture_path = Path(path) if path else _DEFAULT_AR_FIXTURE
    as_of_f, docs, payments, _expected = load_ar_fixture(fixture_path)
    effective = as_of or as_of_f
    return build_payment_reconcile(
        as_of=effective,
        docs=docs,
        payments=payments,
        overdue_after_days=overdue_after_days,
        status=status,
        partner_code=partner_code,
        unmatched_only=unmatched_only,
        min_gap_abs_fen=min_gap_abs_fen,
        limit=limit,
    )


def parse_as_of(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return _as_date(value)


__all__ = [
    "VALID_STATUSES",
    "balances_to_reconcile_rows",
    "build_payment_reconcile",
    "build_payment_reconcile_from_fixture",
    "classify_reconcile_status",
    "filter_reconcile_rows",
    "parse_as_of",
    "summarize_reconcile",
]
