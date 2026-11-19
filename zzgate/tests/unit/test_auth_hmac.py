"""HMAC auth — sign / reject / health exempt."""

from __future__ import annotations

import time
import uuid

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    build_canonical,
    clear_nonce_cache,
    sign_canonical,
)


def _signed_headers(
    *,
    method: str,
    path_with_query: str,
    body: bytes = b"",
    api_key: str = DEMO_API_KEY,
    secret: str = DEMO_API_SECRET,
    timestamp: str | None = None,
    nonce: str | None = None,
) -> dict[str, str]:
    ts = timestamp if timestamp is not None else str(int(time.time()))
    n = nonce if nonce is not None else uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=n,
        method=method,
        path_with_query=path_with_query,
        body=body,
    )
    return {
        "Api-Key": api_key,
        "Timestamp": ts,
        "Nonce": n,
        "Signature": sign_canonical(secret, canonical),
        "X-Request-ID": f"test-{n[:8]}",
    }


def setup_function() -> None:
    clear_nonce_cache()


def test_products_requires_auth() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/products")
    assert resp.status_code == 401
    body = resp.json()
    assert body["code"] == 1001
    assert body["request_id"]


def test_products_ok_with_hmac() -> None:
    client = TestClient(create_app())
    headers = _signed_headers(method="GET", path_with_query="/api/v1/products")
    resp = client.get("/api/v1/products", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"] == headers["X-Request-ID"]
    assert body["data"]["count"] >= 1
    assert body["data"]["items"][0]["sku_code"]


def test_bad_signature() -> None:
    client = TestClient(create_app())
    headers = _signed_headers(method="GET", path_with_query="/api/v1/products")
    headers["Signature"] = "0" * 64
    resp = client.get("/api/v1/products", headers=headers)
    assert resp.status_code == 401
    assert resp.json()["code"] == 1006


def test_nonce_replay_rejected() -> None:
    client = TestClient(create_app())
    headers = _signed_headers(
        method="GET",
        path_with_query="/api/v1/stock",
        nonce="fixed-nonce-for-replay-test",
    )
    assert client.get("/api/v1/stock", headers=headers).status_code == 200
    # Re-sign with same nonce → replay
    headers2 = _signed_headers(
        method="GET",
        path_with_query="/api/v1/stock",
        nonce="fixed-nonce-for-replay-test",
        timestamp=headers["Timestamp"],
    )
    resp = client.get("/api/v1/stock", headers=headers2)
    assert resp.status_code == 401
    assert resp.json()["code"] == 1003


def test_health_exempt() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
