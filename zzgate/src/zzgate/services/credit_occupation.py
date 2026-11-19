"""客户信用占用视图（必做包 T）：余额 / 账龄合成。

- ``occupation_fen``：当前欠款（closing）
- ``credit_limit_fen``：信用额度（来自主数据；0=未设额度）
- ``available_fen``：剩余可用（limit−occupation，未设额度时为 null）
- ``occupation_ratio_bps``：占用率（万分比；未设额度 null）
- ``buckets``：账龄桶合成（复用 §4）
- ``status``：``ok`` / ``near_limit`` / ``over_limit`` / ``unlimited``

演示：``ar_aging_fixture.json`` + ``api_readonly_fixture.json`` 往来额度；旁路只读。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.ar_aging import (
    AGING_BUCKETS,
    PartnerArBalance,
    _as_date,
    compute_ar_balances,
    load_ar_fixture,
)

CreditStatus = Literal["ok", "near_limit", "over_limit", "unlimited"]
VALID_CREDIT_STATUSES = frozenset({"ok", "near_limit", "over_limit", "unlimited"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_AR_FIXTURE = _ROOT / "examples" / "ar_aging_fixture.json"
_DEFAULT_API_FIXTURE = _ROOT / "examples" / "api_readonly_fixture.json"

# 占用 ≥ 额度的该比例（万分比）视为接近额度告警，默认 80%
DEFAULT_NEAR_LIMIT_BPS = 8000


def classify_credit_status(
    occupation_fen: int,
    credit_limit_fen: int,
    *,
    near_limit_bps: int = DEFAULT_NEAR_LIMIT_BPS,
) -> CreditStatus:
    if credit_limit_fen <= 0:
        return "unlimited"
    if occupation_fen > credit_limit_fen:
        return "over_limit"
    if occupation_fen * 10000 >= credit_limit_fen * int(near_limit_bps):
        return "near_limit"
    return "ok"


def load_partner_credit_limits(path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Load partner_code → {credit_limit_fen, name, partner_id, phone_masked}."""
    fixture = Path(path) if path else _DEFAULT_API_FIXTURE
    data = json.loads(fixture.read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for p in data.get("partners") or []:
        role = str(p.get("partner_role") or "")
        if role and role != "customer":
            continue
        code = str(p.get("partner_code") or "")
        if not code:
            continue
        out[code] = {
            "partner_code": code,
            "partner_id": p.get("partner_id"),
            "name": p.get("name"),
            "phone_masked": p.get("phone_masked"),
            "credit_limit_fen": int(p.get("credit_limit_fen") or 0),
            "is_active": bool(p.get("is_active", True)),
        }
    return out


def balances_to_credit_rows(
    balances: Iterable[PartnerArBalance],
    limits: dict[str, dict[str, Any]],
    *,
    near_limit_bps: int = DEFAULT_NEAR_LIMIT_BPS,
    include_zero_balance: bool = False,
) -> list[dict[str, Any]]:
    # union of AR partners and known credit customers
    codes = sorted(set(b.partner_code for b in balances) | set(limits))
    by_bal = {b.partner_code: b for b in balances}
    rows: list[dict[str, Any]] = []
    for code in codes:
        bal = by_bal.get(code)
        meta = limits.get(code) or {}
        occupation = int(bal.closing_fen) if bal else 0
        overdue = int(bal.overdue_fen) if bal else 0
        buckets = (
            dict(bal.buckets)
            if bal
            else {name: 0 for name, _, _ in AGING_BUCKETS}
        )
        if not include_zero_balance and occupation <= 0 and overdue <= 0:
            # still show customers with limit but zero AR if they appear only in limits? skip
            if code not in by_bal:
                continue
            if occupation <= 0:
                continue
        limit_fen = int(meta.get("credit_limit_fen") or 0)
        status = classify_credit_status(
            occupation, limit_fen, near_limit_bps=near_limit_bps
        )
        if limit_fen > 0:
            available = limit_fen - occupation
            ratio_bps = int(round(occupation * 10000 / limit_fen))
        else:
            available = None
            ratio_bps = None
        rows.append(
            {
                "partner_code": code,
                "partner_id": (bal.partner_id if bal else None) or meta.get("partner_id"),
                "name": meta.get("name"),
                "phone_masked": meta.get("phone_masked"),
                "as_of_date": bal.as_of_date.isoformat() if bal else None,
                "occupation_fen": occupation,
                "overdue_fen": overdue,
                "credit_limit_fen": limit_fen,
                "available_fen": available,
                "occupation_ratio_bps": ratio_bps,
                "buckets": buckets,
                "status": status,
            }
        )
    return rows


def filter_credit_rows(
    rows: Iterable[dict[str, Any]],
    *,
    status: str | None = None,
    partner_code: str | None = None,
    over_limit_only: bool = False,
    min_occupation_fen: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if status is not None and status not in VALID_CREDIT_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_CREDIT_STATUSES)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        st = str(row.get("status") or "")
        if over_limit_only and st != "over_limit":
            continue
        if status and st != status:
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if int(row.get("occupation_fen") or 0) < int(min_occupation_fen):
            continue
        out.append(dict(row))
    order = {"over_limit": 0, "near_limit": 1, "ok": 2, "unlimited": 3}
    out.sort(
        key=lambda r: (
            order.get(str(r.get("status")), 9),
            -int(r.get("occupation_fen") or 0),
            str(r.get("partner_code") or ""),
        )
    )
    return out[: max(1, min(int(limit), 500))]


def summarize_credit(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    totals = {
        "partner_count": 0,
        "occupation_fen": 0,
        "overdue_fen": 0,
        "credit_limit_fen": 0,
        "over_limit_count": 0,
        "near_limit_count": 0,
        "ok_count": 0,
        "unlimited_count": 0,
    }
    for row in rows:
        totals["partner_count"] += 1
        totals["occupation_fen"] += int(row.get("occupation_fen") or 0)
        totals["overdue_fen"] += int(row.get("overdue_fen") or 0)
        totals["credit_limit_fen"] += int(row.get("credit_limit_fen") or 0)
        st = str(row.get("status") or "")
        key = f"{st}_count"
        if key in totals:
            totals[key] += 1
    return totals


def build_credit_occupation(
    *,
    as_of: date,
    docs: Iterable[Any],
    payments: Iterable[Any] | None = None,
    limits: dict[str, dict[str, Any]] | None = None,
    overdue_after_days: int = 30,
    near_limit_bps: int = DEFAULT_NEAR_LIMIT_BPS,
    status: str | None = None,
    partner_code: str | None = None,
    over_limit_only: bool = False,
    min_occupation_fen: int = 0,
    include_zero_balance: bool = False,
    limit: int = 100,
) -> dict[str, Any]:
    if near_limit_bps < 1 or near_limit_bps > 10000:
        raise ValueError("near_limit_bps must be in 1..10000")
    balances = compute_ar_balances(
        as_of=as_of,
        docs=docs,
        payments=payments,
        overdue_after_days=overdue_after_days,
    )
    limit_map = limits if limits is not None else load_partner_credit_limits()
    all_rows = balances_to_credit_rows(
        balances,
        limit_map,
        near_limit_bps=near_limit_bps,
        include_zero_balance=include_zero_balance,
    )
    items = filter_credit_rows(
        all_rows,
        status=status,
        partner_code=partner_code,
        over_limit_only=over_limit_only,
        min_occupation_fen=min_occupation_fen,
        limit=limit,
    )
    return {
        "as_of_date": as_of.isoformat(),
        "near_limit_bps": near_limit_bps,
        "overdue_after_days": overdue_after_days,
        "filters": {
            "status": status,
            "partner_code": partner_code,
            "over_limit_only": over_limit_only,
            "min_occupation_fen": min_occupation_fen,
        },
        "summary": summarize_credit(all_rows),
        "items": items,
        "count": len(items),
        "note": "旁路只读；占用=欠款closing；额度来自主数据；账龄桶合成；金额单位分",
    }


def build_credit_occupation_from_fixture(
    ar_path: Path | str | None = None,
    partners_path: Path | str | None = None,
    *,
    as_of: date | None = None,
    overdue_after_days: int = 30,
    near_limit_bps: int = DEFAULT_NEAR_LIMIT_BPS,
    status: str | None = None,
    partner_code: str | None = None,
    over_limit_only: bool = False,
    min_occupation_fen: int = 0,
    include_zero_balance: bool = False,
    limit: int = 100,
) -> dict[str, Any]:
    as_of_f, docs, payments, _ = load_ar_fixture(
        Path(ar_path) if ar_path else _DEFAULT_AR_FIXTURE
    )
    limits = load_partner_credit_limits(
        Path(partners_path) if partners_path else _DEFAULT_API_FIXTURE
    )
    return build_credit_occupation(
        as_of=as_of or as_of_f,
        docs=docs,
        payments=payments,
        limits=limits,
        overdue_after_days=overdue_after_days,
        near_limit_bps=near_limit_bps,
        status=status,
        partner_code=partner_code,
        over_limit_only=over_limit_only,
        min_occupation_fen=min_occupation_fen,
        include_zero_balance=include_zero_balance,
        limit=limit,
    )


def parse_as_of(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return _as_date(value)


__all__ = [
    "DEFAULT_NEAR_LIMIT_BPS",
    "VALID_CREDIT_STATUSES",
    "balances_to_credit_rows",
    "build_credit_occupation",
    "build_credit_occupation_from_fixture",
    "classify_credit_status",
    "filter_credit_rows",
    "load_partner_credit_limits",
    "parse_as_of",
    "summarize_credit",
]
