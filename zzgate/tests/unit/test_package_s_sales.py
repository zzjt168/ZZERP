"""必做包 S · 销售与库存决策：畅销滞销 / 安全库存缺口 / 可售预估。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.available_stock import (
    build_available_stock_estimate,
    estimate_sellable_row,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.safety_stock_gaps import build_safety_stock_gaps
from zzgate.services.sales_rank import build_sales_rank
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


# ── 1. 近 N 日畅销 / 滞销榜 ──────────────────────────────────


def test_sales_rank_hot_and_slow_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_sales_rank(
        orders=store.orders(limit=500),
        stock_rows=store.stock(),
        products=store.products(limit=500),
        as_of=date(2026, 11, 19),
        window_days=30,
        limit=10,
    )
    assert payload["window_days"] == 30
    assert payload["window_start"] == "2026-10-21"
    assert payload["window_end"] == "2026-11-19"
    hot_by = {i["sku_code"]: i for i in payload["hot"]}
    # SKU-1001 sold 10 > SKU-1002 sold 1 → 畅销第一
    assert payload["hot"][0]["sku_code"] == "SKU-1001"
    assert hot_by["SKU-1001"]["sold_qty"] == 10.0
    assert hot_by["SKU-1001"]["sales_amount_fen"] == 19800
    assert hot_by["SKU-1002"]["sold_qty"] == 1.0
    # 滞销：销量升序 → 1002 先于 1001
    assert payload["slow"][0]["sku_code"] == "SKU-1002"
    assert payload["slow"][0]["list"] == "slow"
    assert payload["hot"][0]["rank"] == 1


def test_sales_rank_api(client: TestClient) -> None:
    path = "/api/v1/sales/rank?window_days=30&as_of=2026-11-19&limit=5"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["hot_count"] >= 1
    assert data["slow_count"] >= 1
    assert data["hot"][0]["sku_code"] == "SKU-1001"

    filtered = "/api/v1/sales/rank?sku_code=SKU-1001&as_of=2026-11-19"
    fr = client.get(filtered, headers=signed_headers("GET", filtered))
    assert fr.status_code == 200
    assert fr.json()["data"]["hot_count"] == 1
    assert fr.json()["data"]["hot"][0]["sku_code"] == "SKU-1001"


def test_sales_rank_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sales/rank").status_code == 401


# ── 2. 安全库存缺口清单 ─────────────────────────────────────


def test_safety_gaps_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_safety_stock_gaps(
        store.stock(),
        default_safety_qty=50.0,
        aggregate="warehouse",
        product_names={p["sku_code"]: p.get("name") for p in store.products()},
    )
    # WH-EAST SKU-1001: 30 < 50 → short 20
    # WH-MAIN SKU-1002: 40 < 60 → short 20
    # WH-EAST SKU-1002: 10 < 40 → short 30
    # WH-MAIN SKU-1001: 120 >= 80 → ok
    codes = {(i["sku_code"], i["warehouse_code"]) for i in payload["items"]}
    assert ("SKU-1001", "WH-EAST") in codes
    assert ("SKU-1002", "WH-MAIN") in codes
    assert ("SKU-1002", "WH-EAST") in codes
    assert ("SKU-1001", "WH-MAIN") not in codes
    assert payload["count"] == 3
    # sorted by qty_short desc → EAST/1002 first (30)
    assert payload["items"][0]["qty_short"] == 30.0
    assert payload["sql_ref"] == "zz.v_ai_stock_low"


def test_safety_gaps_sku_aggregate() -> None:
    store = ReadonlyStore()
    payload = build_safety_stock_gaps(
        store.stock(),
        aggregate="sku",
        product_names={p["sku_code"]: p.get("name") for p in store.products()},
    )
    by = {i["sku_code"]: i for i in payload["items"]}
    assert "SKU-1002" in by
    # 1002 shorts: 20 + 30 = 50
    assert by["SKU-1002"]["qty_short"] == 50.0
    assert by["SKU-1002"]["warehouse_count"] == 2


def test_safety_gaps_api(client: TestClient) -> None:
    path = "/api/v1/stock/safety-gaps?aggregate=warehouse"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] >= 2
    assert all(float(i["qty_short"]) > 0 for i in data["items"])
    assert all(float(i["qty_on_hand"]) < float(i["safety_qty"]) for i in data["items"])

    bad = client.get(
        "/api/v1/stock/safety-gaps?aggregate=nope",
        headers=signed_headers("GET", "/api/v1/stock/safety-gaps?aggregate=nope"),
    )
    assert bad.status_code == 400


def test_safety_gaps_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/safety-gaps").status_code == 401


# ── 3. 可售库存预估（在库 − 占用）────────────────────────────


def test_available_estimate_math() -> None:
    row = estimate_sellable_row(
        {
            "sku_code": "X",
            "warehouse_code": "W",
            "qty_on_hand": 100,
            "qty_reserved": 15,
            "qty_available": 85,
        }
    )
    assert row["qty_sellable"] == 85.0
    assert row["drift"] == 0.0

    drifted = estimate_sellable_row(
        {
            "sku_code": "Y",
            "warehouse_code": "W",
            "qty_on_hand": 50,
            "qty_reserved": 10,
            "qty_available": 45,  # source says 45, formula 40
        }
    )
    assert drifted["qty_sellable"] == 40.0
    assert drifted["drift"] == 5.0


def test_available_estimate_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_available_stock_estimate(
        store.stock(),
        aggregate="warehouse",
        product_names={p["sku_code"]: p.get("name") for p in store.products()},
    )
    by = {(i["sku_code"], i["warehouse_code"]): i for i in payload["items"]}
    # 120-20=100, 30-2=28, 40-0=40, 10-0=10
    assert by[("SKU-1001", "WH-MAIN")]["qty_sellable"] == 100.0
    assert by[("SKU-1001", "WH-EAST")]["qty_sellable"] == 28.0
    assert payload["total_qty_sellable"] == 178.0
    assert all(i["drift"] == 0.0 for i in payload["items"])

    sku_agg = build_available_stock_estimate(store.stock(), aggregate="sku")
    by_sku = {i["sku_code"]: i for i in sku_agg["items"]}
    assert by_sku["SKU-1001"]["qty_sellable"] == 128.0  # 100+28
    assert by_sku["SKU-1001"]["qty_reserved"] == 22.0


def test_available_estimate_api(client: TestClient) -> None:
    path = "/api/v1/stock/available-estimate?aggregate=sku&sku_code=SKU-1001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] == 1
    assert data["items"][0]["sku_code"] == "SKU-1001"
    assert data["items"][0]["qty_sellable"] == 128.0
    assert data["formula"] == "qty_on_hand - qty_reserved"


def test_available_estimate_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/available-estimate").status_code == 401
