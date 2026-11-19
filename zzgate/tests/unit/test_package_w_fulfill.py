"""必做包 W · 客户与履约：档案联系人地址 / 销退汇总 / 当日履约队列。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.fulfillment_queue import (
    build_fulfillment_queue,
    classify_fulfillment,
)
from zzgate.services.partner_profile import (
    build_partner_profile,
    build_partner_profiles,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.sales_returns import build_sales_returns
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


# ── 4. 客户档案联系人 / 收货地址 ──────────────────────────────


def test_partner_profiles_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_partner_profiles(store.partners(limit=500))
    by = {i["partner_code"]: i for i in payload["items"]}
    assert "C-001" in by
    assert "S-001" not in by  # 默认仅客户
    assert by["C-001"]["contact_count"] == 2
    assert by["C-001"]["ship_address_count"] == 2
    assert by["C-001"]["contacts"][0]["is_primary"] is True
    assert by["C-001"]["ship_addresses"][0]["is_default"] is True
    assert "****" in (by["C-001"]["contacts"][0]["phone_masked"] or "")


def test_partner_profile_detail_by_code() -> None:
    store = ReadonlyStore()
    profile = build_partner_profile(store.partners(limit=500), "C-002")
    assert profile is not None
    assert profile["name"] == "演示客户乙"
    assert profile["contact_count"] == 1
    assert profile["ship_addresses"][0]["city"] == "襄阳市"


def test_partner_profiles_api(client: TestClient) -> None:
    path = "/api/v1/partners/profiles?partner_code=C-001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] == 1
    assert data["items"][0]["partner_code"] == "C-001"
    assert data["items"][0]["contact_count"] >= 1

    detail = "/api/v1/partners/C-001/profile"
    dr = client.get(detail, headers=signed_headers("GET", detail))
    assert dr.status_code == 200
    assert dr.json()["data"]["profile"]["ship_address_count"] == 2

    missing = "/api/v1/partners/NO-SUCH/profile"
    assert (
        client.get(missing, headers=signed_headers("GET", missing)).status_code == 404
    )


def test_partner_profiles_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/partners/profiles").status_code == 401
    assert client.get("/api/v1/partners/C-001/profile").status_code == 401


# ── 5. 销售退货列表与金额汇总 ────────────────────────────────


def test_sales_returns_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_sales_returns(store.orders(limit=500))
    assert payload["summary"]["doc_count"] == 2
    # XT-20261112-001 (8800) + XT-20261015-001 (1980)
    assert payload["summary"]["total_amount_fen"] == 10780
    nos = {i["doc_no"] for i in payload["items"]}
    assert "XT-20261112-001" in nos
    assert "XT-20261015-001" in nos


def test_sales_returns_date_filter() -> None:
    store = ReadonlyStore()
    payload = build_sales_returns(
        store.orders(limit=500),
        date_from=date(2026, 11, 1),
        date_to=date(2026, 11, 30),
    )
    assert payload["summary"]["doc_count"] == 1
    assert payload["summary"]["total_amount_fen"] == 8800
    assert payload["items"][0]["partner_code"] == "C-002"


def test_sales_returns_api(client: TestClient) -> None:
    path = "/api/v1/sales/returns?partner_code=C-001"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["count"] == 1
    assert data["summary"]["total_amount_fen"] == 1980
    assert "by_partner" in data["summary"]

    bad = "/api/v1/sales/returns?date_from=2026-12-01&date_to=2026-11-01"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_sales_returns_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sales/returns").status_code == 401


# ── 6. 当日待发货 / 待开单队列 ────────────────────────────────


def test_classify_fulfillment() -> None:
    assert classify_fulfillment({"doc_type": "sale_return", "status": "draft"}) is None
    assert (
        classify_fulfillment({"doc_type": "sale_out", "status": "draft"})
        == "pending_bill"
    )
    assert (
        classify_fulfillment({"doc_type": "sale_out", "status": "confirmed"})
        == "pending_ship"
    )
    assert (
        classify_fulfillment(
            {"doc_type": "sale_out", "status": "posted", "waybill_no": "YT1"}
        )
        is None
    )
    assert (
        classify_fulfillment(
            {"doc_type": "sale_out", "status": "posted", "waybill_no": None}
        )
        == "pending_ship"
    )


def test_fulfillment_queue_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_fulfillment_queue(
        store.orders(limit=500), as_of=date(2026, 11, 19)
    )
    assert payload["summary"]["pending_bill_count"] == 1
    assert payload["summary"]["pending_ship_count"] == 1
    assert payload["summary"]["pending_bill_amount_fen"] == 5940
    assert payload["summary"]["pending_ship_amount_fen"] == 8800
    assert payload["pending_bill"][0]["doc_no"] == "XS-20261119-DRAFT"
    assert payload["pending_ship"][0]["doc_no"] == "XS-20261119-SHIP"


def test_fulfillment_queue_api(client: TestClient) -> None:
    path = "/api/v1/fulfillment/today-queue?as_of=2026-11-19"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["summary"]["total_count"] == 2
    assert data["as_of_date"] == "2026-11-19"

    bill = "/api/v1/fulfillment/today-queue?as_of=2026-11-19&queue=pending_bill"
    br = client.get(bill, headers=signed_headers("GET", bill))
    assert br.status_code == 200
    assert br.json()["data"]["count"] == 1
    assert br.json()["data"]["items"][0]["fulfillment_status"] == "pending_bill"

    bad = "/api/v1/fulfillment/today-queue?queue=nope"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_fulfillment_queue_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/fulfillment/today-queue").status_code == 401


def test_existing_partners_and_orders_still_work(client: TestClient) -> None:
    p = "/api/v1/partners"
    pr = client.get(p, headers=signed_headers("GET", p))
    assert pr.status_code == 200
    assert pr.json()["data"]["count"] >= 2

    o = "/api/v1/orders?doc_type=sale_return"
    or_ = client.get(o, headers=signed_headers("GET", o))
    assert or_.status_code == 200
    assert or_.json()["data"]["count"] >= 1
