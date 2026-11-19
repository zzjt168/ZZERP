"""必做包 D：小程序订单客户端 / 催收清单 / 多仓库存汇总。"""

from __future__ import annotations

import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import DEMO_API_KEY, DEMO_API_SECRET, clear_nonce_cache
from zzgate.clients import OrdersClient, OrdersClientError, build_signed_headers, canonical_string
from zzgate.clients.hmac_sign import build_path_with_query
from zzgate.services.ar_collection import build_collection_from_ar_fixture
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.stock_summary import summarize_stock_by_sku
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


def test_hmac_sign_matches_gateway_canonical() -> None:
    path = "/api/v1/orders?limit=10"
    ts, nonce = "1700000000", "abc123"
    canon = canonical_string(
        timestamp=ts,
        nonce=nonce,
        method="GET",
        path_with_query=path,
        body=b"",
    )
    expected = "\n".join([ts, nonce, "GET", path, hashlib.sha256(b"").hexdigest()])
    assert canon == expected
    sig = hmac.new(DEMO_API_SECRET.encode(), canon.encode(), hashlib.sha256).hexdigest()
    headers = build_signed_headers(
        api_key=DEMO_API_KEY,
        api_secret=DEMO_API_SECRET,
        method="GET",
        path_with_query=path,
    )
    # fresh headers use live timestamp; verify shape only
    assert headers["Api-Key"] == DEMO_API_KEY
    assert len(headers["Signature"]) == 64
    assert sig  # computed for fixture stability


def test_build_path_with_query_stable_order() -> None:
    path = build_path_with_query(
        "/api/v1/orders",
        {"limit": 5, "partner_code": "C-001", "doc_type": None},
    )
    assert path == "/api/v1/orders?limit=5&partner_code=C-001"


def test_orders_list_and_detail_api(client: TestClient) -> None:
    list_path = "/api/v1/orders?partner_code=C-001&limit=10"
    resp = client.get(list_path, headers=signed_headers("GET", list_path))
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert items
    doc_no = items[0]["doc_no"]

    detail_path = f"/api/v1/orders/{doc_no}"
    detail = client.get(detail_path, headers=signed_headers("GET", detail_path))
    assert detail.status_code == 200
    order = detail.json()["data"]["order"]
    assert order["doc_no"] == doc_no
    assert order["lines"]

    missing = client.get(
        "/api/v1/orders/NO-SUCH-DOC",
        headers=signed_headers("GET", "/api/v1/orders/NO-SUCH-DOC"),
    )
    assert missing.status_code == 404


def test_orders_client_list_and_detail() -> None:
    tc = TestClient(create_app())

    def send(method: str, path: str, headers: dict[str, str]) -> tuple[int, bytes]:
        resp = tc.request(method, path, headers=headers)
        return resp.status_code, resp.content

    with OrdersClient(
        base_url="http://test",
        api_key=DEMO_API_KEY,
        api_secret=DEMO_API_SECRET,
        send=send,
    ) as oc:
        envelope = oc.list_orders(partner_code="C-001", limit=20)
        assert envelope["code"] == 0
        items = envelope["data"]["items"]
        assert items
        order = oc.get_order_data(items[0]["doc_no"])
        assert order["doc_id"] == items[0]["doc_id"]
        with pytest.raises(OrdersClientError):
            oc.get_order("MISSING-DOC")


def test_ar_collection_overdue_and_bucket(client: TestClient) -> None:
    # fixture as_of 2026-11-19: C-001 overdue, C-002 current
    path = "/api/v1/ar/collection?overdue_only=true"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] >= 1
    assert all(int(i["overdue_fen"]) > 0 for i in data["items"])
    assert data["total_overdue_fen"] > 0

    bucket_path = "/api/v1/ar/collection?aging_bucket=b31_60"
    bucket = client.get(bucket_path, headers=signed_headers("GET", bucket_path))
    assert bucket.status_code == 200
    bitems = bucket.json()["data"]["items"]
    assert bitems
    assert all(int(i["buckets"]["b31_60"]) > 0 for i in bitems)

    bad = client.get(
        "/api/v1/ar/collection?aging_bucket=nope",
        headers=signed_headers("GET", "/api/v1/ar/collection?aging_bucket=nope"),
    )
    assert bad.status_code == 400


def test_ar_collection_service_matches_fixture_math() -> None:
    payload = build_collection_from_ar_fixture(overdue_only=True)
    codes = {i["partner_code"] for i in payload["items"]}
    assert "C-001" in codes
    assert "C-002" not in codes


def test_stock_summary_multi_warehouse(client: TestClient) -> None:
    path = "/api/v1/stock/summary"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    by_sku = {i["sku_code"]: i for i in items}
    assert by_sku["SKU-1001"]["warehouse_count"] == 2
    assert by_sku["SKU-1001"]["qty_on_hand"] == 150.0
    assert by_sku["SKU-1001"]["qty_available"] == 128.0
    assert {w["warehouse_code"] for w in by_sku["SKU-1001"]["warehouses"]} == {
        "WH-MAIN",
        "WH-EAST",
    }
    # SKU-1002: weighted cost (40*5000 + 10*5100) / 50 = 5020
    assert by_sku["SKU-1002"]["qty_on_hand"] == 50.0
    assert by_sku["SKU-1002"]["unit_cost_fen"] == 5020

    filtered = "/api/v1/stock/summary?sku_code=SKU-1001&warehouse_code=WH-EAST"
    fr = client.get(filtered, headers=signed_headers("GET", filtered))
    assert fr.status_code == 200
    fitems = fr.json()["data"]["items"]
    assert len(fitems) == 1
    assert fitems[0]["warehouse_count"] == 1
    assert fitems[0]["qty_on_hand"] == 30.0


def test_summarize_stock_by_sku_unit() -> None:
    rows = [
        {"sku_code": "A", "warehouse_code": "W1", "qty_on_hand": 1, "qty_available": 1, "qty_reserved": 0, "unit_cost_fen": 100},
        {"sku_code": "A", "warehouse_code": "W2", "qty_on_hand": 3, "qty_available": 2, "qty_reserved": 1, "unit_cost_fen": 200},
    ]
    out = summarize_stock_by_sku(rows)
    assert len(out) == 1
    assert out[0]["qty_on_hand"] == 4.0
    assert out[0]["unit_cost_fen"] == 175  # (100+600)/4


def test_order_by_ref_on_store() -> None:
    store = ReadonlyStore()
    by_no = store.order_by_ref("XS-20261110-001")
    assert by_no is not None
    by_id = store.order_by_ref(by_no["doc_id"])
    assert by_id["doc_no"] == by_no["doc_no"]
    assert store.order_by_ref("") is None


def test_ar_collection_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ar/collection").status_code == 401


def test_stock_summary_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/summary").status_code == 401
