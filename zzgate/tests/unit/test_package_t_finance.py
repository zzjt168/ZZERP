"""必做包 T · 财务可见性：收款核对 / 信用占用 / 月度毛利粗算。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.credit_occupation import (
    build_credit_occupation,
    build_credit_occupation_from_fixture,
    classify_credit_status,
    load_partner_credit_limits,
)
from zzgate.services.monthly_gross_profit import (
    build_monthly_gross_profit,
    build_monthly_gross_profit_from_store,
)
from zzgate.services.payment_reconcile import (
    build_payment_reconcile_from_fixture,
    classify_reconcile_status,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.ar_aging import PaymentAlloc, load_ar_fixture
from tests.unit.ops_hmac import reset_auth, signed_headers


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    set_store(None)
    yield
    set_store(None)
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


# ── 4. 收款到账核对摘要 ──────────────────────────────────────


def test_classify_reconcile_status() -> None:
    assert classify_reconcile_status(0) == "matched"
    assert classify_reconcile_status(100) == "shortfall"
    assert classify_reconcile_status(-50) == "overpay"


def test_payment_reconcile_from_ar_fixture() -> None:
    payload = build_payment_reconcile_from_fixture()
    by = {i["partner_code"]: i for i in payload["items"]}
    # C-001: debit 15000 − credit 6000 = gap 9000
    assert by["C-001"]["receivable_fen"] == 15000
    assert by["C-001"]["received_fen"] == 6000
    assert by["C-001"]["gap_fen"] == 9000
    assert by["C-001"]["status"] == "shortfall"
    # C-002: 8000 − 1000 = 7000
    assert by["C-002"]["gap_fen"] == 7000
    assert payload["summary"]["shortfall_count"] == 2
    assert payload["summary"]["gap_fen"] == 16000


def test_payment_reconcile_matched_when_fully_paid() -> None:
    as_of, docs, _payments, _ = load_ar_fixture(
        __import__("pathlib").Path(__file__).resolve().parents[2]
        / "examples"
        / "ar_aging_fixture.json"
    )
    # Pay off C-002 remaining 7000
    payments = [
        PaymentAlloc(partner_code="C-001", amount_fen=15000, pay_date=as_of),
        PaymentAlloc(partner_code="C-002", amount_fen=8000, pay_date=as_of),
    ]
    from zzgate.services.payment_reconcile import build_payment_reconcile

    payload = build_payment_reconcile(as_of=as_of, docs=docs, payments=payments)
    assert payload["summary"]["matched_count"] == 2
    assert payload["summary"]["gap_fen"] == 0
    assert all(i["status"] == "matched" for i in payload["items"])


def test_payment_reconcile_api(client: TestClient) -> None:
    path = "/api/v1/finance/payment-reconcile?unmatched_only=true"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["status"] != "matched" for i in data["items"])
    assert "gap_fen" in data["items"][0]

    bad = client.get(
        "/api/v1/finance/payment-reconcile?status=nope",
        headers=signed_headers("GET", "/api/v1/finance/payment-reconcile?status=nope"),
    )
    assert bad.status_code == 400


def test_payment_reconcile_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/finance/payment-reconcile").status_code == 401


# ── 5. 客户信用占用视图 ──────────────────────────────────────


def test_classify_credit_status() -> None:
    assert classify_credit_status(0, 0) == "unlimited"
    assert classify_credit_status(100, 1000) == "ok"
    assert classify_credit_status(800, 1000) == "near_limit"  # 80%
    assert classify_credit_status(1001, 1000) == "over_limit"


def test_credit_occupation_from_fixture() -> None:
    payload = build_credit_occupation_from_fixture()
    by = {i["partner_code"]: i for i in payload["items"]}
    assert by["C-001"]["occupation_fen"] == 9000
    assert by["C-001"]["credit_limit_fen"] == 500000
    assert by["C-001"]["available_fen"] == 500000 - 9000
    assert by["C-001"]["status"] == "ok"
    assert "buckets" in by["C-001"]
    assert by["C-001"]["buckets"]["b31_60"] == 5000
    assert by["C-002"]["occupation_fen"] == 7000
    assert payload["summary"]["partner_count"] == 2


def test_credit_occupation_over_limit_with_custom_limits() -> None:
    as_of, docs, payments, _ = load_ar_fixture(
        __import__("pathlib").Path(__file__).resolve().parents[2]
        / "examples"
        / "ar_aging_fixture.json"
    )
    limits = {
        "C-001": {"credit_limit_fen": 5000, "name": "甲"},
        "C-002": {"credit_limit_fen": 100000, "name": "乙"},
    }
    payload = build_credit_occupation(
        as_of=as_of, docs=docs, payments=payments, limits=limits
    )
    by = {i["partner_code"]: i for i in payload["items"]}
    assert by["C-001"]["status"] == "over_limit"  # 9000 > 5000
    assert by["C-001"]["available_fen"] == 5000 - 9000


def test_credit_occupation_api(client: TestClient) -> None:
    path = "/api/v1/finance/credit-occupation?partner_code=C-001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] == 1
    assert data["items"][0]["partner_code"] == "C-001"
    assert "occupation_ratio_bps" in data["items"][0]

    bad = client.get(
        "/api/v1/finance/credit-occupation?status=nope",
        headers=signed_headers("GET", "/api/v1/finance/credit-occupation?status=nope"),
    )
    assert bad.status_code == 400


def test_credit_occupation_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/finance/credit-occupation").status_code == 401


def test_partner_limits_skip_supplier() -> None:
    limits = load_partner_credit_limits()
    assert "S-001" not in limits
    assert "C-001" in limits


# ── 6. 月度毛利粗算 ──────────────────────────────────────────


def test_monthly_gross_profit_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_monthly_gross_profit_from_store(store)
    by = {i["year_month"]: i for i in payload["items"]}
    nov = by["2026-11"]
    # sale 19800+17600 − return 8800 = 28600; cogs 12000+10000−5000 = 17000
    assert nov["sales_fen"] == 28600
    assert nov["cogs_fen"] == 17000
    assert nov["gross_profit_fen"] == 11600
    assert nov["gross_profit_rough_fen"] == 11600
    assert nov["cost_complete"] is True
    assert nov["cost_missing_lines"] == 0
    # soft-deleted XS-20261101-DEL excluded
    assert nov["doc_count"] == 3


def test_monthly_gross_profit_allows_missing_cost() -> None:
    orders = [
        {
            "doc_type": "sale_out",
            "biz_date": "2026-10-05",
            "total_amount_fen": 10000,
            "lines": [
                {"amount_fen": 10000, "cost_fen": None, "line_type": "normal"},
            ],
        },
        {
            "doc_type": "sale_out",
            "biz_date": "2026-10-06",
            "lines": [
                {"amount_fen": 5000, "cost_fen": 2000, "line_type": "normal"},
            ],
        },
    ]
    payload = build_monthly_gross_profit(orders)
    oct_row = payload["items"][0]
    assert oct_row["year_month"] == "2026-10"
    assert oct_row["sales_fen"] == 15000
    assert oct_row["cogs_known_fen"] == 2000
    assert oct_row["cogs_fen"] is None
    assert oct_row["gross_profit_fen"] is None
    assert oct_row["gross_profit_rough_fen"] == 13000
    assert oct_row["cost_complete"] is False
    assert oct_row["cost_missing_lines"] == 1


def test_monthly_gross_profit_api(client: TestClient) -> None:
    path = "/api/v1/finance/monthly-gross-profit?year=2026&month=11"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] == 1
    assert data["items"][0]["year_month"] == "2026-11"
    assert data["items"][0]["gross_profit_rough_fen"] == 11600


def test_monthly_gross_profit_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/finance/monthly-gross-profit").status_code == 401


def test_finance_snapshot_still_works(client: TestClient) -> None:
    path = "/api/v1/finance"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
    assert "ar_fen" in resp.json()["data"]
