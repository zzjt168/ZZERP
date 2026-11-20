"""必做包 Y · 资金与多仓：账户余额 / SKU×仓分布 / 调拨在途。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.cash_accounts import (
    VALID_ACCOUNT_TYPES,
    build_cash_accounts_from_fixture,
    summarize_cash_accounts,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.stock_distribution import build_stock_distribution
from zzgate.services.transfer_in_transit import build_transfer_in_transit_from_fixture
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


# ── 1. 资金账户余额 ──────────────────────────────────────────


def test_cash_accounts_from_fixture() -> None:
    payload = build_cash_accounts_from_fixture()
    by = {i["account_code"]: i for i in payload["items"]}
    assert "CASH-01" in by
    assert by["CASH-01"]["account_type"] == "cash"
    assert by["CASH-01"]["balance_fen"] == 15000
    assert by["BANK-01"]["account_type"] == "bank"
    assert by["BANK-01"]["balance_fen"] == 100000
    # inactive filtered by default
    assert "BANK-03" not in by
    assert payload["summary"]["total_fen"] == 125000
    assert payload["summary"]["cash_fen"] == 15000
    assert payload["summary"]["bank_fen"] == 110000


def test_cash_accounts_include_inactive() -> None:
    payload = build_cash_accounts_from_fixture(active_only=False)
    codes = {i["account_code"] for i in payload["items"]}
    assert "BANK-03" in codes


def test_cash_accounts_filter_type() -> None:
    payload = build_cash_accounts_from_fixture(account_type="cash")
    assert payload["count"] == 1
    assert all(i["account_type"] == "cash" for i in payload["items"])


def test_cash_accounts_invalid_type() -> None:
    with pytest.raises(ValueError, match="account_type"):
        build_cash_accounts_from_fixture(account_type="wallet")
    assert "cash" in VALID_ACCOUNT_TYPES


def test_summarize_cash_accounts_empty() -> None:
    assert summarize_cash_accounts([])["total_fen"] == 0


def test_cash_accounts_api(client: TestClient) -> None:
    path = "/api/v1/finance/accounts?account_type=bank"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["account_type"] == "bank" for i in data["items"])
    assert "total_fen" in data["summary"]

    bad = client.get(
        "/api/v1/finance/accounts?account_type=nope",
        headers=signed_headers("GET", "/api/v1/finance/accounts?account_type=nope"),
    )
    assert bad.status_code == 400


def test_cash_accounts_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/finance/accounts").status_code == 401


def test_cash_accounts_match_finance_snapshot_total() -> None:
    """启用账户合计对齐只读财务快照 cash_fen（演示一致性）。"""
    store = ReadonlyStore()
    cash_fen = int((store.finance() or {}).get("cash_fen") or 0)
    payload = build_cash_accounts_from_fixture(active_only=True)
    assert payload["summary"]["total_fen"] == cash_fen


# ── 2. 多仓库存分布 SKU×仓 ───────────────────────────────────


def test_stock_distribution_flat_rows() -> None:
    store = ReadonlyStore()
    names = {
        str(p.get("sku_code")): p.get("name")
        for p in store.products(limit=500)
        if p.get("sku_code")
    }
    payload = build_stock_distribution(store.stock(), product_names=names)
    keys = {(i["sku_code"], i["warehouse_code"]) for i in payload["items"]}
    assert ("SKU-1001", "WH-MAIN") in keys
    assert ("SKU-1001", "WH-EAST") in keys
    assert ("SKU-1002", "WH-MAIN") in keys
    assert payload["count"] == 4
    by = {(i["sku_code"], i["warehouse_code"]): i for i in payload["items"]}
    assert by[("SKU-1001", "WH-MAIN")]["qty_on_hand"] == 120.0
    assert by[("SKU-1001", "WH-MAIN")]["product_name"]
    assert by[("SKU-1001", "WH-MAIN")]["inventory_cost_fen"] == 1200 * 120


def test_stock_distribution_filter_sku_and_wh() -> None:
    store = ReadonlyStore()
    payload = build_stock_distribution(
        store.stock(),
        sku_code="SKU-1001",
        warehouse_codes=["WH-EAST"],
    )
    assert payload["count"] == 1
    assert payload["items"][0]["warehouse_code"] == "WH-EAST"
    assert payload["items"][0]["sku_code"] == "SKU-1001"


def test_stock_distribution_api(client: TestClient) -> None:
    path = "/api/v1/stock/distribution?sku_code=SKU-1001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] == 2
    assert all(i["sku_code"] == "SKU-1001" for i in data["items"])
    assert "warehouse_code" in data["items"][0]
    assert "summary" in data


def test_stock_distribution_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/distribution").status_code == 401


def test_stock_summary_still_distinct(client: TestClient) -> None:
    """summary 仍为按 SKU 合计；distribution 为扁平行。"""
    dist = client.get(
        "/api/v1/stock/distribution",
        headers=signed_headers("GET", "/api/v1/stock/distribution"),
    ).json()["data"]
    summary = client.get(
        "/api/v1/stock/summary",
        headers=signed_headers("GET", "/api/v1/stock/summary"),
    ).json()["data"]
    assert dist["count"] == 4
    assert summary["count"] == 2  # two SKUs
    assert "warehouses" in summary["items"][0]
    assert "warehouse_code" in dist["items"][0]


# ── 3. 调拨在途 ──────────────────────────────────────────────


def test_transfer_in_transit_from_fixture() -> None:
    payload = build_transfer_in_transit_from_fixture()
    by = {(i["doc_no"], i["sku_code"]): i for i in payload["items"]}
    # fully received DB-20261110 excluded
    assert ("DB-20261110-001", "SKU-1001") not in by
    # full open
    assert by[("DB-20261115-001", "SKU-1001")]["open_qty"] == 20.0
    assert by[("DB-20261115-001", "SKU-1002")]["open_qty"] == 4.0
    # partial
    assert by[("DB-20261118-001", "SKU-1002")]["open_qty"] == 7.0
    assert by[("DB-20261118-001", "SKU-1002")]["qty_shipped"] == 10.0
    assert by[("DB-20261118-001", "SKU-1002")]["qty_received"] == 3.0
    # draft excluded
    assert all(i["doc_no"] != "DB-20261119-DRAFT" for i in payload["items"])
    assert payload["summary"]["line_count"] == 3
    assert payload["summary"]["open_qty"] == 31.0


def test_transfer_in_transit_filters() -> None:
    payload = build_transfer_in_transit_from_fixture(
        warehouse_from="WH-MAIN",
        sku_code="SKU-1001",
    )
    assert payload["count"] == 1
    assert payload["items"][0]["doc_no"] == "DB-20261115-001"


def test_transfer_in_transit_api(client: TestClient) -> None:
    path = "/api/v1/stock/transfers/in-transit?warehouse_to=WH-EAST"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["warehouse_to"] == "WH-EAST" for i in data["items"])
    assert all(i["open_qty"] > 0 for i in data["items"])
    assert all(i["status"] == "in_transit" for i in data["items"])


def test_transfer_in_transit_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/transfers/in-transit").status_code == 401
