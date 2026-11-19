"""应收催收清单：按逾期 / 账龄桶筛选（tech doc §4 账龄口径）。

复用 ``compute_ar_balances``；金额单位分；演示数据默认读
``examples/ar_aging_fixture.json``（无真实客户）。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterable, Literal

from zzgate.services.ar_aging import (
    AGING_BUCKETS,
    PartnerArBalance,
    compute_ar_balances,
    load_ar_fixture,
)

AgingBucket = Literal["b0_30", "b31_60", "b61_90", "b90_plus"]
VALID_BUCKETS = frozenset(name for name, _, _ in AGING_BUCKETS)

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_AR_FIXTURE = _ROOT / "examples" / "ar_aging_fixture.json"


def balances_to_collection_rows(
    balances: Iterable[PartnerArBalance],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for b in balances:
        row = b.as_dict()
        row["is_overdue"] = int(b.overdue_fen) > 0
        row["primary_bucket"] = _primary_bucket(b.buckets)
        rows.append(row)
    return rows


def _primary_bucket(buckets: dict[str, int]) -> str | None:
    """Largest non-zero aging bucket (priority: older first when tied)."""
    best: str | None = None
    best_amt = 0
    # prefer older buckets when amounts equal
    for name, _, _ in reversed(AGING_BUCKETS):
        amt = int(buckets.get(name, 0) or 0)
        if amt > best_amt:
            best_amt = amt
            best = name
    return best


def filter_collection(
    rows: Iterable[dict[str, Any]],
    *,
    overdue_only: bool = False,
    aging_bucket: str | None = None,
    min_overdue_fen: int = 0,
    min_closing_fen: int = 0,
    partner_code: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if aging_bucket is not None and aging_bucket not in VALID_BUCKETS:
        raise ValueError(
            f"invalid aging_bucket={aging_bucket!r}; expected one of {sorted(VALID_BUCKETS)}"
        )
    out: list[dict[str, Any]] = []
    for row in rows:
        closing = int(row.get("closing_fen") or 0)
        overdue = int(row.get("overdue_fen") or 0)
        if closing <= 0 and overdue <= 0:
            continue
        if overdue_only and overdue <= 0:
            continue
        if overdue < int(min_overdue_fen):
            continue
        if closing < int(min_closing_fen):
            continue
        if partner_code and str(row.get("partner_code")) != partner_code:
            continue
        if aging_bucket:
            buckets = row.get("buckets") or {}
            if int(buckets.get(aging_bucket, 0) or 0) <= 0:
                continue
        out.append(dict(row))
    out.sort(key=lambda r: (-int(r.get("overdue_fen") or 0), -int(r.get("closing_fen") or 0), str(r.get("partner_code"))))
    return out[: max(1, min(int(limit), 500))]


def build_collection_from_ar_fixture(
    path: Path | str | None = None,
    *,
    as_of: date | None = None,
    overdue_after_days: int = 30,
    overdue_only: bool = False,
    aging_bucket: str | None = None,
    min_overdue_fen: int = 0,
    min_closing_fen: int = 0,
    partner_code: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Build filtered催收清单 from aging fixture (deterministic demo)."""
    fixture_path = Path(path) if path else _DEFAULT_AR_FIXTURE
    as_of_f, docs, payments, _expected = load_ar_fixture(fixture_path)
    effective_as_of = as_of or as_of_f
    balances = compute_ar_balances(
        as_of=effective_as_of,
        docs=docs,
        payments=payments,
        overdue_after_days=overdue_after_days,
    )
    rows = balances_to_collection_rows(balances)
    items = filter_collection(
        rows,
        overdue_only=overdue_only,
        aging_bucket=aging_bucket,
        min_overdue_fen=min_overdue_fen,
        min_closing_fen=min_closing_fen,
        partner_code=partner_code,
        limit=limit,
    )
    return {
        "as_of_date": effective_as_of.isoformat(),
        "overdue_after_days": overdue_after_days,
        "filters": {
            "overdue_only": overdue_only,
            "aging_bucket": aging_bucket,
            "min_overdue_fen": min_overdue_fen,
            "min_closing_fen": min_closing_fen,
            "partner_code": partner_code,
        },
        "aging_buckets": [name for name, _, _ in AGING_BUCKETS],
        "items": items,
        "count": len(items),
        "total_closing_fen": sum(int(i.get("closing_fen") or 0) for i in items),
        "total_overdue_fen": sum(int(i.get("overdue_fen") or 0) for i in items),
    }
