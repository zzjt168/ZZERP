"""必做包 Q · 查询与体验：逾期分级 / 库存周转 / 附件元数据。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.services.ar_overdue_grades import (
    build_overdue_grades_from_fixture,
    classify_grade,
)
from zzgate.services.doc_attachments import (
    attachments_from_order,
    sanitize_attachment_meta,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.stock_turnover import build_stock_turnover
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


# ── 4. 应收逾期分级 ──────────────────────────────────────────


def test_classify_grade_buckets() -> None:
    assert classify_grade(40, overdue_after_days=30, due_soon_days=7) == "overdue"
    assert classify_grade(28, overdue_after_days=30, due_soon_days=7) == "due_soon"
    assert classify_grade(20, overdue_after_days=30, due_soon_days=7) == "current"
    assert classify_grade(30, overdue_after_days=30, due_soon_days=7) == "due_soon"
    assert classify_grade(23, overdue_after_days=30, due_soon_days=7) == "current"


def test_overdue_grades_service_due_soon_and_overdue() -> None:
    # as_of 2026-11-19; tighten terms so C-002 (age 9) lands in due_soon
    payload = build_overdue_grades_from_fixture(
        overdue_after_days=10,
        due_soon_days=5,
    )
    grades = {i["doc_no"]: i["grade"] for i in payload["items"]}
    assert grades.get("XS-20261110-001") == "due_soon"  # C-002 open after return
    assert any(i["grade"] == "overdue" for i in payload["items"])
    assert payload["buckets"]["due_soon"]["count"] >= 1
    assert payload["buckets"]["overdue"]["count"] >= 1
    assert all(i["grade"] != "current" for i in payload["items"])


def test_overdue_grades_api_filter(client: TestClient) -> None:
    path = "/api/v1/ar/overdue-grades?overdue_after_days=10&due_soon_days=5&grade=due_soon"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["count"] >= 1
    assert all(i["grade"] == "due_soon" for i in data["items"])
    assert "remain_fen" in data["items"][0]

    overdue_path = "/api/v1/ar/overdue-grades?grade=overdue"
    overdue = client.get(overdue_path, headers=signed_headers("GET", overdue_path))
    assert overdue.status_code == 200
    assert all(i["grade"] == "overdue" for i in overdue.json()["data"]["items"])

    bad = client.get(
        "/api/v1/ar/overdue-grades?grade=nope",
        headers=signed_headers("GET", "/api/v1/ar/overdue-grades?grade=nope"),
    )
    assert bad.status_code == 400


def test_overdue_grades_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ar/overdue-grades").status_code == 401


# ── 5. 库存周转 ──────────────────────────────────────────────


def test_stock_turnover_math_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_stock_turnover(
        orders=store.orders(limit=500),
        stock_rows=store.stock(),
        products=store.products(limit=500),
        as_of=date(2026, 11, 19),
        window_days=30,
    )
    by_sku = {i["sku_code"]: i for i in payload["items"]}
    # SKU-1001: sold 10, on_hand 150 → days = 150 / (10/30) = 450
    assert by_sku["SKU-1001"]["sold_qty"] == 10.0
    assert by_sku["SKU-1001"]["qty_on_hand"] == 150.0
    assert by_sku["SKU-1001"]["days_of_inventory"] == 450.0
    assert by_sku["SKU-1001"]["turnover_rate"] == pytest.approx(10.0 / 150.0, abs=1e-6)
    # SKU-1002: sold 2-1=1, on_hand 50 → days = 1500
    assert by_sku["SKU-1002"]["sold_qty"] == 1.0
    assert by_sku["SKU-1002"]["qty_on_hand"] == 50.0
    assert by_sku["SKU-1002"]["days_of_inventory"] == 1500.0


def test_stock_turnover_api(client: TestClient) -> None:
    path = "/api/v1/stock/turnover?window_days=30&as_of=2026-11-19"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["window_days"] == 30
    assert data["count"] >= 2
    skus = {i["sku_code"] for i in data["items"]}
    assert "SKU-1001" in skus

    filtered = "/api/v1/stock/turnover?sku_code=SKU-1001&as_of=2026-11-19"
    fr = client.get(filtered, headers=signed_headers("GET", filtered))
    assert fr.status_code == 200
    assert fr.json()["data"]["count"] == 1
    assert fr.json()["data"]["items"][0]["sku_code"] == "SKU-1001"


def test_stock_turnover_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/stock/turnover").status_code == 401


# ── 6. 单据附件元数据 ────────────────────────────────────────


def test_sanitize_strips_binary_fields() -> None:
    dirty = {
        "attachment_id": "a1",
        "filename": "scan.pdf",
        "content_type": "application/pdf",
        "size_bytes": 10,
        "content": b"SECRET",
        "content_base64": "U0VDUkVU",
        "path": "/tmp/secret.pdf",
        "download_url": "https://evil.example/x",
    }
    clean = sanitize_attachment_meta(dirty)
    assert clean is not None
    assert clean["filename"] == "scan.pdf"
    assert "content" not in clean
    assert "content_base64" not in clean
    assert "path" not in clean
    assert "download_url" not in clean


def test_attachments_from_fixture_order() -> None:
    store = ReadonlyStore()
    order = store.order_by_ref("XS-20261110-001")
    assert order is not None
    # inject binary to prove strip
    order["attachments"][0]["content_base64"] = "deadbeef"
    meta = attachments_from_order(order)
    assert meta["waybill_no"] == "YTDEMO0001001"
    assert meta["count"] == 2
    assert meta["has_binary"] is False
    assert all("content" not in a and "content_base64" not in a for a in meta["attachments"])
    assert meta["attachments"][0]["filename"] == "waybill-YTDEMO0001001.pdf"


def test_order_attachments_api(client: TestClient) -> None:
    detail = "/api/v1/orders/XS-20261110-001/attachments"
    resp = client.get(detail, headers=signed_headers("GET", detail))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["waybill_no"] == "YTDEMO0001001"
    assert data["count"] == 2
    assert data["has_binary"] is False
    for att in data["attachments"]:
        assert "content" not in att
        assert "content_base64" not in att
        assert "path" not in att
        assert "download_url" not in att
        assert "content_type" in att  # mime type metadata only

    index = "/api/v1/orders/attachments?has_waybill=true"
    idx = client.get(index, headers=signed_headers("GET", index))
    assert idx.status_code == 200
    items = idx.json()["data"]["items"]
    assert items
    assert all(i["waybill_no"] for i in items)
    assert all("filenames" in i for i in items)

    missing = client.get(
        "/api/v1/orders/NO-SUCH/attachments",
        headers=signed_headers("GET", "/api/v1/orders/NO-SUCH/attachments"),
    )
    assert missing.status_code == 404


def test_order_attachments_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/orders/attachments").status_code == 401
    assert client.get("/api/v1/orders/XS-20261110-001/attachments").status_code == 401
