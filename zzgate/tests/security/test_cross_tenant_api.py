"""跨租户越权：A 凭证读 B 应空（HMAC + 租户隔离 store）。"""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.core.demo_credentials import (
    DEMO_API_KEY,
    DEMO_API_KEY_B,
    DEMO_API_SECRET,
    DEMO_API_SECRET_B,
)
from zzgate.services.readonly_data import set_store


def _signed_headers(
    *,
    method: str,
    path_with_query: str,
    api_key: str,
    secret: str,
    body: bytes = b"",
) -> dict[str, str]:
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canon = "\n".join(
        [ts, nonce, method.upper(), path_with_query, hashlib.sha256(body).hexdigest()]
    )
    sig = hmac.new(secret.encode(), canon.encode(), hashlib.sha256).hexdigest()
    return {
        "Api-Key": api_key,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sig,
        "X-Request-ID": f"xtenant-{nonce[:8]}",
    }


def setup_function() -> None:
    clear_nonce_cache()
    set_store(None)


def test_tenant_a_key_cannot_see_tenant_b_sku() -> None:
    client = TestClient(create_app())
    path = "/api/v1/products"
    resp_a = client.get(
        path,
        headers=_signed_headers(
            method="GET",
            path_with_query=path,
            api_key=DEMO_API_KEY,
            secret=DEMO_API_SECRET,
        ),
    )
    assert resp_a.status_code == 200
    skus_a = {item["sku_code"] for item in resp_a.json()["data"]["items"]}
    assert "OTHER-SKU-999" not in skus_a
    assert "SKU-1001" in skus_a

    resp_b = client.get(
        path,
        headers=_signed_headers(
            method="GET",
            path_with_query=path,
            api_key=DEMO_API_KEY_B,
            secret=DEMO_API_SECRET_B,
        ),
    )
    assert resp_b.status_code == 200
    skus_b = {item["sku_code"] for item in resp_b.json()["data"]["items"]}
    assert skus_b == {"OTHER-SKU-999"}
    assert "SKU-1001" not in skus_b


def test_query_tenant_id_ignored() -> None:
    """禁止前端传 tenant_id 切换租户。"""
    client = TestClient(create_app())
    path = "/api/v1/products?tenant_id=00000000-0000-4000-8000-0000000000bf"
    resp = client.get(
        path,
        headers=_signed_headers(
            method="GET",
            path_with_query=path,
            api_key=DEMO_API_KEY,
            secret=DEMO_API_SECRET,
        ),
    )
    assert resp.status_code == 200
    skus = {item["sku_code"] for item in resp.json()["data"]["items"]}
    assert "OTHER-SKU-999" not in skus
    assert "SKU-1001" in skus


def test_tenant_b_key_with_a_secret_rejected() -> None:
    client = TestClient(create_app())
    path = "/api/v1/products"
    resp = client.get(
        path,
        headers=_signed_headers(
            method="GET",
            path_with_query=path,
            api_key=DEMO_API_KEY_B,
            secret=DEMO_API_SECRET,  # wrong secret
        ),
    )
    assert resp.status_code == 401
