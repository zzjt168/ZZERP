"""必做包 Z · 价目与盘点：客户价目成交价 / 盘点差异 / 临期预警。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.customer_prices import build_customer_prices
from zzgate.services.lot_expiry_alerts import (
    build_lot_expiry_alerts,
    build_lot_expiry_alerts_from_fixture,
    classify_lot_status,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.stocktake_variance import (
    build_stocktake_variance_from_fixture,
    classify_stocktake_status,
)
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


# ── 4. 客户价目 / 最近成交价 ──────────────────────────────────


def test_customer_prices_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_customer_prices(
        products=store.products(limit=500),
        orders=store.orders(limit=500),
        price_lists=store.price_lists(),
        partners=store.partners(limit=500),
        only_with_deal=True,
    )
    by = {(i["partner_code"], i["sku_code"]): i for i in payload["items"]}
    assert ("C-001", "SKU-1001") in by
    assert by[("C-001", "SKU-1001")]["last_deal_price_fen"] == 1980
    assert by[("C-001", "SKU-1001")]["last_deal_doc_no"] == "XS-20261110-001"
    assert by[("C-001", "SKU-1001")]["agreed_price_fen"] == 1900
    assert by[("C-001", "SKU-1001")]["list_price_fen"] == 1980
    assert ("C-002", "SKU-1002") in by
    assert by[("C-002", "SKU-1002")]["last_deal_price_fen"] == 8800
    # soft-deleted / draft / confirmed 不计入最近成交
    assert by[("C-001", "SKU-1001")]["last_deal_date"] == "2026-11-10"


def test_customer_prices_agreed_without_deal_filter() -> None:
    store = ReadonlyStore()
    payload = build_customer_prices(
        products=store.products(limit=500),
        orders=store.orders(limit=500),
        price_lists=store.price_lists(),
        partners=store.partners(limit=500),
        partner_code="C-001",
        only_with_deal=False,
    )
    skus = {i["sku_code"] for i in payload["items"]}
    assert "SKU-1001" in skus
    assert "SKU-1002" in skus  # 有约定价但无成交也可出现


def test_customer_prices_api(client: TestClient) -> None:
    path = "/api/v1/partners/price-list?partner_code=C-001&only_with_deal=true"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["partner_code"] == "C-001" for i in data["items"])
    assert all(i["last_deal_price_fen"] is not None for i in data["items"])

    detail = "/api/v1/partners/C-001/price-list"
    dr = client.get(detail, headers=signed_headers("GET", detail))
    assert dr.status_code == 200
    assert dr.json()["data"]["partner"]["partner_code"] == "C-001"

    missing = "/api/v1/partners/NO-SUCH/price-list"
    assert (
        client.get(missing, headers=signed_headers("GET", missing)).status_code == 404
    )


def test_customer_prices_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/partners/price-list").status_code == 401
    assert client.get("/api/v1/partners/C-001/price-list").status_code == 401


# ── 5. 盘点差异清单 ──────────────────────────────────────────


def test_classify_stocktake_status() -> None:
    assert classify_stocktake_status(10, 10) == "matched"
    assert classify_stocktake_status(10, 8) == "shortage"
    assert classify_stocktake_status(10, 12) == "surplus"


def test_stocktake_variance_from_fixture() -> None:
    payload = build_stocktake_variance_from_fixture()
    by = {(i["sku_code"], i["warehouse_code"]): i for i in payload["items"]}
    assert by[("SKU-1001", "WH-MAIN")]["qty_variance"] == -2.0
    assert by[("SKU-1001", "WH-MAIN")]["status"] == "shortage"
    assert by[("SKU-1001", "WH-MAIN")]["variance_amount_fen"] == -2400
    assert by[("SKU-1002", "WH-MAIN")]["status"] == "surplus"
    assert by[("SKU-1002", "WH-EAST")]["qty_variance"] == -3.0
    # 默认不含 matched
    assert ("SKU-1001", "WH-EAST") not in by
    assert payload["summary"]["line_count"] == 3

    with_matched = build_stocktake_variance_from_fixture(include_matched=True)
    assert with_matched["summary"]["by_status"]["matched"] == 1


def test_stocktake_variance_api(client: TestClient) -> None:
    path = "/api/v1/stock/stocktake-variance?status=shortage"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["status"] == "shortage" for i in data["items"])

    bad = "/api/v1/stock/stocktake-variance?status=nope"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_stocktake_variance_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/stocktake-variance").status_code == 401


# ── 6. 批次 / 效期临期预警 ────────────────────────────────────


def test_classify_lot_status() -> None:
    assert classify_lot_status(-1) == "expired"
    assert classify_lot_status(3) == "critical"
    assert classify_lot_status(15) == "warning"
    assert classify_lot_status(60) == "ok"


def test_lot_expiry_empty_when_no_lots() -> None:
    """无批次时返回空列表，不报错。"""
    payload = build_lot_expiry_alerts(
        None,
        as_of=date(2026, 11, 19),
    )
    assert payload["items"] == []
    assert payload["count"] == 0
    assert payload["has_lot_data"] is False

    store = ReadonlyStore()
    assert store.lots() == []
    empty = build_lot_expiry_alerts(store.lots(), as_of=date(2026, 11, 19))
    assert empty["count"] == 0


def test_lot_expiry_from_fixture() -> None:
    payload = build_lot_expiry_alerts_from_fixture(as_of=date(2026, 11, 19))
    by = {i["batch_no"]: i for i in payload["items"]}
    assert by["LOT-B-202510"]["status"] == "expired"
    assert by["LOT-B-202510"]["days_to_expiry"] == -9
    assert by["LOT-A-202605"]["status"] == "critical"
    assert by["LOT-A-202605"]["days_to_expiry"] == 3
    assert by["LOT-A-202608"]["status"] == "warning"
    assert "LOT-B-202701" not in by  # 未临期默认排除
    assert payload["has_lot_data"] is True

    with_ok = build_lot_expiry_alerts_from_fixture(
        as_of=date(2026, 11, 19),
        include_ok=True,
    )
    assert any(i["batch_no"] == "LOT-B-202701" for i in with_ok["items"])


def test_lot_expiry_api_empty_default(client: TestClient) -> None:
    path = "/api/v1/stock/lot-expiry-alerts"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["items"] == []
    assert data["count"] == 0
    assert data["has_lot_data"] is False


def test_lot_expiry_api_demo_lots(client: TestClient) -> None:
    path = "/api/v1/stock/lot-expiry-alerts?use_demo_lots=true&as_of=2026-11-19"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] >= 3
    assert data["has_lot_data"] is True
    statuses = {i["status"] for i in data["items"]}
    assert "expired" in statuses
    assert "critical" in statuses

    bad = "/api/v1/stock/lot-expiry-alerts?critical_days=40&within_days=30"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_lot_expiry_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/lot-expiry-alerts").status_code == 401
