"""API 凭证一键吊销：吊销后拒绝签名。"""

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
from zzgate.core.credential_revoke import (
    REVOCATION_PROPAGATION_SECONDS,
    get_revocation_store,
)
from zzgate.core.demo_credentials import DEMO_API_KEY_B, DEMO_API_SECRET_B
from zzgate.services.audit import get_audit_sink, reset_audit_sink


def _signed_headers(
    *,
    method: str,
    path_with_query: str,
    body: bytes = b"",
    api_key: str = DEMO_API_KEY,
    secret: str = DEMO_API_SECRET,
) -> dict[str, str]:
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method=method,
        path_with_query=path_with_query,
        body=body,
    )
    return {
        "Api-Key": api_key,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(secret, canonical),
        "X-Request-ID": f"rev-{nonce[:8]}",
        "Content-Type": "application/json",
    }


def setup_function() -> None:
    clear_nonce_cache()
    reset_audit_sink()


def test_propagation_sla_is_60s() -> None:
    assert REVOCATION_PROPAGATION_SECONDS == 60


def test_revoke_then_signature_rejected() -> None:
    client = TestClient(create_app())
    # still ok
    h = _signed_headers(method="GET", path_with_query="/api/v1/products")
    assert client.get("/api/v1/products", headers=h).status_code == 200

    # revoke via store (simulates ops)
    get_revocation_store().revoke(DEMO_API_KEY, reason="unit_test")
    h2 = _signed_headers(method="GET", path_with_query="/api/v1/products")
    resp = client.get("/api/v1/products", headers=h2)
    assert resp.status_code == 401
    assert resp.json()["code"] == 1007
    assert "revoked" in resp.json()["message"].lower()


def test_revoke_api_endpoint() -> None:
    client = TestClient(create_app())
    # Use tenant B key to revoke tenant A key
    body = b'{"api_key":"demo_api_key_not_real","reason":"rotate"}'
    path = "/api/v1/ops/credentials/revoke"
    headers = _signed_headers(
        method="POST",
        path_with_query=path,
        body=body,
        api_key=DEMO_API_KEY_B,
        secret=DEMO_API_SECRET_B,
    )
    resp = client.post(path, headers=headers, content=body)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["api_key"] == DEMO_API_KEY
    assert data["propagation_sla_seconds"] == 60

    # A key now rejected
    h = _signed_headers(method="GET", path_with_query="/api/v1/stock")
    bad = client.get("/api/v1/stock", headers=h)
    assert bad.status_code == 401
    assert bad.json()["code"] == 1007

    # audit trail
    events = get_audit_sink().of_type("secret.rotate")
    assert any(e.detail.get("action") == "revoke" for e in events)


def test_list_revoked() -> None:
    client = TestClient(create_app())
    get_revocation_store().revoke(DEMO_API_KEY_B, reason="list_test")
    path = "/api/v1/ops/credentials/revoked"
    headers = _signed_headers(method="GET", path_with_query=path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert any(i["api_key"] == DEMO_API_KEY_B for i in items)
