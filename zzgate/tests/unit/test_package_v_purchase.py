"""必做包 V · 采购与供应：未到货清单 / 供应商应付 / 验收差异。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.ap_balance_summary import (
    build_ap_balance_summary_from_fixture,
    classify_ap_status,
    compute_ap_balances,
    load_ap_fixture,
    verify_ap_fixture,
)
from zzgate.services.purchase_undelivered import build_purchase_undelivered_from_fixture
from zzgate.services.receipt_variance import (
    build_receipt_variance_from_fixture,
    classify_variance_status,
)
from zzgate.services.readonly_data import set_store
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


# ── 1. 采购未到货清单 ────────────────────────────────────────


def test_purchase_undelivered_from_fixture() -> None:
    payload = build_purchase_undelivered_from_fixture()
    by = {(i["po_no"], i["sku_code"]): i for i in payload["items"]}
    # PO-20261101 SKU-1001: 100 − 80 = 20
    assert by[("PO-20261101-001", "SKU-1001")]["open_qty"] == 20.0
    assert by[("PO-20261101-001", "SKU-1001")]["open_amount_fen"] == 20000
    # PO-20261101 SKU-1002 fully received → not in undelivered
    assert ("PO-20261101-001", "SKU-1002") not in by
    # PO-20261105 over-received → not undelivered
    assert ("PO-20261105-001", "SKU-1001") not in by
    # PO-20261108 never received
    assert by[("PO-20261108-001", "SKU-1002")]["open_qty"] == 10.0
    assert payload["summary"]["line_count"] == 2
    assert payload["summary"]["open_qty"] == 30.0


def test_purchase_undelivered_api(client: TestClient) -> None:
    path = "/api/v1/purchase/undelivered?partner_code=S-001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["partner_code"] == "S-001" for i in data["items"])
    assert all(i["open_qty"] > 0 for i in data["items"])


def test_purchase_undelivered_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/purchase/undelivered").status_code == 401


# ── 2. 供应商应付余额摘要 ────────────────────────────────────


def test_ap_fixture_matches_expected() -> None:
    assert verify_ap_fixture() == []


def test_classify_ap_status() -> None:
    assert classify_ap_status(0, 0) == "zero"
    assert classify_ap_status(100, 0) == "ok"
    assert classify_ap_status(100, 50) == "overdue"


def test_ap_balance_summary_from_fixture() -> None:
    payload = build_ap_balance_summary_from_fixture()
    by = {i["partner_code"]: i for i in payload["items"]}
    assert by["S-001"]["closing_fen"] == 9000
    assert by["S-001"]["overdue_fen"] == 9000
    assert by["S-001"]["status"] == "overdue"
    assert by["S-001"]["buckets"]["b31_60"] == 5000
    assert by["S-001"]["buckets"]["b61_90"] == 4000
    assert by["S-001"]["name"] == "演示供应商"
    assert by["S-002"]["closing_fen"] == 7000
    assert by["S-002"]["status"] == "ok"
    assert payload["summary"]["closing_fen"] == 16000
    assert payload["summary"]["overdue_count"] == 1


def test_ap_balance_compute_mirrors_ar_math() -> None:
    as_of, docs, payments, expected = load_ap_fixture()
    balances = compute_ap_balances(as_of=as_of, docs=docs, payments=payments)
    by = {b.partner_code: b for b in balances}
    for exp in expected:
        got = by[exp["partner_code"]]
        assert got.closing_fen == exp["closing_fen"]
        assert got.balance_side == "AP"


def test_ap_balance_summary_api(client: TestClient) -> None:
    path = "/api/v1/ap/balance-summary?overdue_only=true"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["overdue_fen"] > 0 for i in data["items"])
    assert data["balance_side"] == "AP"

    bad = client.get(
        "/api/v1/ap/balance-summary?status=nope",
        headers=signed_headers("GET", "/api/v1/ap/balance-summary?status=nope"),
    )
    assert bad.status_code == 400


def test_ap_balance_summary_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ap/balance-summary").status_code == 401


# ── 3. 到货验收差异只读 ──────────────────────────────────────


def test_classify_variance_status() -> None:
    assert classify_variance_status(ordered=10, received=10, accepted=10) == "matched"
    assert classify_variance_status(ordered=10, received=8, accepted=8) == "short"
    assert classify_variance_status(ordered=10, received=12, accepted=12) == "over"
    assert classify_variance_status(ordered=10, received=10, accepted=9) == "accept_reject"


def test_receipt_variance_from_fixture() -> None:
    payload = build_receipt_variance_from_fixture()
    by = {(i["po_no"], i["sku_code"]): i for i in payload["items"]}
    # short: 100 ordered, 80 received
    assert by[("PO-20261101-001", "SKU-1001")]["status"] == "short"
    assert by[("PO-20261101-001", "SKU-1001")]["recv_gap_qty"] == -20.0
    assert by[("PO-20261101-001", "SKU-1001")]["accept_gap_qty"] == -2.0
    # accept_reject: 50/50 received, accepted 48
    assert by[("PO-20261101-001", "SKU-1002")]["status"] == "accept_reject"
    assert by[("PO-20261101-001", "SKU-1002")]["accept_gap_qty"] == -2.0
    # over: 20 ordered, 22 received
    assert by[("PO-20261105-001", "SKU-1001")]["status"] == "over"
    assert by[("PO-20261105-001", "SKU-1001")]["recv_gap_qty"] == 2.0
    # never received
    assert by[("PO-20261108-001", "SKU-1002")]["status"] == "short"
    assert payload["summary"]["short_count"] == 2
    assert payload["summary"]["over_count"] == 1
    assert payload["summary"]["accept_reject_count"] == 1


def test_receipt_variance_api(client: TestClient) -> None:
    path = "/api/v1/purchase/receipt-variance?status=short"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["status"] == "short" for i in data["items"])

    bad = client.get(
        "/api/v1/purchase/receipt-variance?status=nope",
        headers=signed_headers("GET", "/api/v1/purchase/receipt-variance?status=nope"),
    )
    assert bad.status_code == 400


def test_receipt_variance_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/purchase/receipt-variance").status_code == 401
