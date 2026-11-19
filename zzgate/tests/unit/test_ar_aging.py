"""账龄 / 应收余额 vs fixture。"""

from __future__ import annotations

from pathlib import Path

from zzgate.services.ar_aging import (
    compare_to_expected,
    compute_ar_balances,
    load_ar_fixture,
    mask_phone,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "ar_aging_fixture.json"


def test_mask_phone() -> None:
    assert mask_phone("13812345678") == "138****5678"
    assert mask_phone("138****0001") == "138****0001"
    assert mask_phone("") is None
    assert mask_phone(None) is None


def test_ar_aging_matches_fixture() -> None:
    as_of, docs, payments, expected = load_ar_fixture(FIXTURE)
    balances = compute_ar_balances(
        as_of=as_of, docs=docs, payments=payments, overdue_after_days=30
    )
    errors = compare_to_expected(balances, expected)
    assert errors == [], errors
    # TOP 排序：欠款多的在前
    assert balances[0].partner_code == "C-001"
    assert balances[0].closing_fen == 9000
    assert balances[1].partner_code == "C-002"
