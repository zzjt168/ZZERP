"""12 core read-only APIs + meta/schema metric version."""

from __future__ import annotations

import time
import uuid

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    build_canonical,
    clear_nonce_cache,
    sign_canonical,
)
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION, ENDPOINTS


CORE_GET_PATHS = [
    "/api/v1/products",
    "/api/v1/stock",
    "/api/v1/orders",
    "/api/v1/partners",
    "/api/v1/balance",
    "/api/v1/finance",
    "/api/v1/summary",
    "/api/v1/top-selling",
    "/api/v1/movements",
    "/api/v1/sale-preview?sku_code=SKU-1001&qty=1",
    "/api/v1/meta",
    "/api/v1/meta/schema",
]


def _signed_headers(method: str, path_with_query: str) -> dict[str, str]:
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method=method,
        path_with_query=path_with_query,
        body=b"",
    )
    return {
        "Api-Key": DEMO_API_KEY,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(DEMO_API_SECRET, canonical),
        "X-Request-ID": f"core-{nonce[:8]}",
    }


@pytest.fixture(autouse=True)
def _clear_nonces() -> None:
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


@pytest.mark.parametrize("path", CORE_GET_PATHS)
def test_core_endpoint_ok(client: TestClient, path: str) -> None:
    headers = _signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"] == headers["X-Request-ID"]
    assert body["data"] is not None


def test_twelve_core_endpoints_listed() -> None:
    assert len(ENDPOINTS) == 12
    assert len(CORE_GET_PATHS) == 12


def test_meta_schema_has_metric_version(client: TestClient) -> None:
    path = "/api/v1/meta/schema"
    headers = _signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["metric_schema_version"] == METRIC_SCHEMA_VERSION
    assert data["口径版本"] == METRIC_SCHEMA_VERSION
    assert data["schema_format"] == "zzgate.metric_schema.v1"
    assert any(m["metric_id"] == "sales_amount" for m in data["metrics"])
    assert any(m["metric_id"] == "gross_profit" for m in data["metrics"])
    assert any(m["metric_id"] == "ar_balance" for m in data["metrics"])
    assert len(data["endpoints"]) == 12


def test_sale_preview_insufficient(client: TestClient) -> None:
    path = "/api/v1/sale-preview?sku_code=SKU-1001&qty=99999"
    headers = _signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["ok"] is False
    assert data["reason"] == "insufficient_stock"


def test_top_selling_ranks_sku(client: TestClient) -> None:
    path = "/api/v1/top-selling?limit=5"
    headers = _signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert items
    assert items[0]["sales_amount_fen"] >= items[-1]["sales_amount_fen"]


def test_summary_includes_metric_version(client: TestClient) -> None:
    path = "/api/v1/summary"
    headers = _signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.json()["data"]["metric_schema_version"] == METRIC_SCHEMA_VERSION


def test_no_real_secrets_in_fixture() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parents[2] / "examples" / "api_readonly_fixture.json").read_text(
        encoding="utf-8"
    )
    lowered = text.lower()
    for banned in ("begin rsa", "akia", "private_key", "master_key"):
        assert banned not in lowered
    assert "演示" in text
