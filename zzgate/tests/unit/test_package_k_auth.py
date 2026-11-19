"""必做包 K：scopes 收窄 / 配额限流看板 / 密钥轮换双轨。"""

from __future__ import annotations

import json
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
from zzgate.api.rate_limit import DAILY_QUOTA_CODE, RATE_LIMIT_CODE, reset_rate_limiter
from zzgate.core.demo_credentials import (
    DEMO_API_KEY_RO,
    DEMO_API_SECRET_RO,
)
from zzgate.core.key_rotation import get_rotation_store, reset_rotation_store
from zzgate.core.scopes import (
    SCOPE_DENIED_CODE,
    has_scope,
    required_scope_for_request,
    role_scopes,
    scopes_catalog,
)
from zzgate.services.audit import get_audit_sink, reset_audit_sink
from zzgate.services.quota_board import build_quota_board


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
        "X-Request-ID": f"k-{nonce[:8]}",
        "Content-Type": "application/json",
    }


def setup_function() -> None:
    clear_nonce_cache()
    reset_audit_sink()
    reset_rotation_store()
    reset_rate_limiter(default_limit=600, daily_quota=100_000)


# --- scopes -----------------------------------------------------------------


def test_scope_catalog_and_roles() -> None:
    cat = scopes_catalog()
    assert "products:read" in cat["scopes"]
    assert "catalog" in cat["roles"]
    assert has_scope(["*"], "finance:read")
    assert has_scope(role_scopes("catalog"), "products:read")
    assert not has_scope(role_scopes("catalog"), "orders:read")
    assert has_scope(["ops:admin"], "ops:read")
    assert required_scope_for_request("GET", "/api/v1/products") == "products:read"
    assert required_scope_for_request("POST", "/api/v1/ops/credentials/rotate") == "ops:admin"
    assert required_scope_for_request("GET", "/api/v1/ops/quota") == "ops:read"


def test_readonly_key_allows_catalog_denies_orders() -> None:
    client = TestClient(create_app())
    ok_path = "/api/v1/products"
    h = _signed_headers(
        method="GET",
        path_with_query=ok_path,
        api_key=DEMO_API_KEY_RO,
        secret=DEMO_API_SECRET_RO,
    )
    resp = client.get(ok_path, headers=h)
    assert resp.status_code == 200, resp.text
    assert resp.json()["code"] == 0

    deny_path = "/api/v1/orders"
    h2 = _signed_headers(
        method="GET",
        path_with_query=deny_path,
        api_key=DEMO_API_KEY_RO,
        secret=DEMO_API_SECRET_RO,
    )
    bad = client.get(deny_path, headers=h2)
    assert bad.status_code == 403
    body = bad.json()
    assert body["code"] == SCOPE_DENIED_CODE
    assert "scope" in body["message"].lower()
    assert body["request_id"]


def test_scopes_ops_endpoint() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/scopes"
    h = _signed_headers(method="GET", path_with_query=path)
    resp = client.get(path, headers=h)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "roles" in data
    assert data["principal"]["role"] == "full"
    assert "*" in data["principal"]["scopes"]


# --- quota board ------------------------------------------------------------


def test_quota_board_tracks_calls_and_over_limit() -> None:
    reset_rate_limiter(default_limit=2, daily_quota=100)
    client = TestClient(create_app())
    path = "/api/v1/products"
    for i in range(2):
        h = _signed_headers(method="GET", path_with_query=path)
        assert client.get(path, headers=h).status_code == 200, i
    h3 = _signed_headers(method="GET", path_with_query=path)
    over = client.get(path, headers=h3)
    assert over.status_code == 429
    assert over.json()["code"] == RATE_LIMIT_CODE

    board = build_quota_board(tenant_id="00000000-0000-4000-8000-000000000001")
    item = board["items"][0]
    assert item["over_limit_count"] >= 1
    assert item["daily_calls"] >= 2
    assert "qps" in item
    assert item["limit_per_minute"] == 2


def test_daily_quota_exceeded() -> None:
    reset_rate_limiter(default_limit=600, daily_quota=2)
    client = TestClient(create_app())
    path = "/api/v1/stock"
    for _ in range(2):
        h = _signed_headers(method="GET", path_with_query=path)
        assert client.get(path, headers=h).status_code == 200
    h = _signed_headers(method="GET", path_with_query=path)
    resp = client.get(path, headers=h)
    assert resp.status_code == 429
    assert resp.json()["code"] == DAILY_QUOTA_CODE


def test_quota_ops_endpoint() -> None:
    client = TestClient(create_app())
    # warm one call
    p = "/api/v1/products"
    client.get(p, headers=_signed_headers(method="GET", path_with_query=p))
    path = "/api/v1/ops/quota"
    h = _signed_headers(method="GET", path_with_query=path)
    resp = client.get(path, headers=h)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] >= 1
    assert data["readonly"] is True
    assert "daily_calls" in data["items"][0]


# --- key rotation dual-track ------------------------------------------------


def test_rotation_dual_track_and_complete() -> None:
    client = TestClient(create_app())
    body = json.dumps({"grace_hours": 24, "reason": "unit_rotate"}).encode()
    path = "/api/v1/ops/credentials/rotate"
    h = _signed_headers(method="POST", path_with_query=path, body=body)
    resp = client.post(path, headers=h, content=body)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["status"] == "dual_track"
    assert data["old_api_key"] == DEMO_API_KEY
    assert data["new_api_key"].startswith("zzg_demo_")
    assert data["new_api_secret"].startswith("zzg_hmac_")
    assert data["tip_level"] in {"info", "warning", "critical"}
    assert "tip" in data
    new_key = data["new_api_key"]
    new_secret = data["new_api_secret"]
    rid = data["rotation_id"]

    # both keys work during window
    prod = "/api/v1/products"
    assert (
        client.get(
            prod,
            headers=_signed_headers(method="GET", path_with_query=prod),
        ).status_code
        == 200
    )
    assert (
        client.get(
            prod,
            headers=_signed_headers(
                method="GET",
                path_with_query=prod,
                api_key=new_key,
                secret=new_secret,
            ),
        ).status_code
        == 200
    )

    # list rotations with tip
    list_path = "/api/v1/ops/credentials/rotations"
    lr = client.get(list_path, headers=_signed_headers(method="GET", path_with_query=list_path))
    assert lr.status_code == 200
    items = lr.json()["data"]["items"]
    assert any(i["rotation_id"] == rid for i in items)

    # complete → old retired
    cbody = json.dumps({"rotation_id": rid}).encode()
    cpath = "/api/v1/ops/credentials/rotate/complete"
    # use NEW key to complete (old still works too until complete returns)
    ch = _signed_headers(
        method="POST",
        path_with_query=cpath,
        body=cbody,
        api_key=new_key,
        secret=new_secret,
    )
    cr = client.post(cpath, headers=ch, content=cbody)
    assert cr.status_code == 200, cr.text
    assert cr.json()["data"]["status"] == "completed"

    old_resp = client.get(
        prod,
        headers=_signed_headers(method="GET", path_with_query=prod),
    )
    assert old_resp.status_code == 401
    assert old_resp.json()["code"] == 1009

    new_ok = client.get(
        prod,
        headers=_signed_headers(
            method="GET",
            path_with_query=prod,
            api_key=new_key,
            secret=new_secret,
        ),
    )
    assert new_ok.status_code == 200

    events = get_audit_sink().of_type("secret.rotate")
    assert any(e.detail.get("action") == "rotate_start" for e in events)
    assert any(e.detail.get("action") == "rotate_complete" for e in events)


def test_rotation_grace_expiry_retires_old() -> None:
    store = get_rotation_store()
    from zzgate.core.demo_credentials import DEMO_TENANT_CODE, DEMO_TENANT_ID

    now = time.time()
    window, new_secret = store.start(
        old_api_key=DEMO_API_KEY,
        tenant_id=DEMO_TENANT_ID,
        tenant_code=DEMO_TENANT_CODE,
        grace_hours=0.01,  # 36s floor
        now=now - 120,  # started 2min ago → already past grace
        new_api_key="zzg_demo_expired_window_not_real",
        new_api_secret="zzg_hmac_expired_window_not_real",
    )
    assert store.is_retired(DEMO_API_KEY, now=now)
    tip = store.get(window.rotation_id, now=now)
    assert tip is not None
    assert tip["tip_level"] == "expired"
    assert tip["new_api_key"] == "zzg_demo_expired_window_not_real"
    _ = new_secret


def test_error_catalog_covers_package_k_codes() -> None:
    from zzgate.api.error_catalog import (
        assert_catalog_covers_runtime_auth_codes,
        get_error_code,
        reload_error_catalog,
    )

    reload_error_catalog()
    assert assert_catalog_covers_runtime_auth_codes() == []
    assert get_error_code(1008)["name"] == "AUTH_SCOPE_DENIED"
    assert get_error_code(1009)["name"] == "AUTH_KEY_RETIRED"
    assert get_error_code(42901)["name"] == "DAILY_QUOTA_EXCEEDED"
