"""Sprint 3.1 increments on top of #7 HMAC: rate limit, idempotency, api.call audit."""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Request
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    build_canonical,
    clear_nonce_cache,
    sign_canonical,
)
from zzgate.api.idempotency import IDEMPOTENCY_HEADER, IdempotencyStore
from zzgate.api.middleware import get_request_id
from zzgate.api.rate_limit import RATE_LIMIT_CODE, reset_rate_limiter
from zzgate.api.responses import ok_response
from zzgate.services.audit import reset_audit_sink


def _signed_headers(
    *,
    method: str,
    path_with_query: str,
    body: bytes = b"",
    nonce: str | None = None,
) -> dict[str, str]:
    ts = str(int(time.time()))
    n = nonce if nonce is not None else uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=n,
        method=method,
        path_with_query=path_with_query,
        body=body,
    )
    return {
        "Api-Key": DEMO_API_KEY,
        "Timestamp": ts,
        "Nonce": n,
        "Signature": sign_canonical(DEMO_API_SECRET, canonical),
        "X-Request-ID": f"x-{n[:8]}",
    }


def setup_function() -> None:
    clear_nonce_cache()
    reset_rate_limiter(default_limit=600)
    reset_audit_sink()


def test_rate_limit_per_tenant() -> None:
    reset_rate_limiter(default_limit=2)
    client = TestClient(create_app())
    for i in range(2):
        h = _signed_headers(method="GET", path_with_query="/api/v1/products", nonce=f"rl-{i}")
        assert client.get("/api/v1/products", headers=h).status_code == 200
    h = _signed_headers(method="GET", path_with_query="/api/v1/products", nonce="rl-overflow")
    resp = client.get("/api/v1/products", headers=h)
    assert resp.status_code == 429
    body = resp.json()
    assert body["code"] == RATE_LIMIT_CODE
    assert body["request_id"]


def test_api_call_audit_on_products() -> None:
    app = create_app()
    client = TestClient(app)
    headers = _signed_headers(method="GET", path_with_query="/api/v1/products")
    resp = client.get("/api/v1/products", headers=headers)
    assert resp.status_code == 200
    calls = app.state.audit_sink.of_type("api.call")
    assert calls
    assert calls[-1].request_id == headers["X-Request-ID"]
    assert "GET /api/v1/products" in (calls[-1].resource or "")


def test_health_skips_api_call_audit() -> None:
    app = create_app()
    client = TestClient(app)
    before = len(app.state.audit_sink.of_type("api.call"))
    assert client.get("/api/v1/health").status_code == 200
    assert len(app.state.audit_sink.of_type("api.call")) == before


def test_idempotency_store_unit() -> None:
    store = IdempotencyStore()
    store.put("t1", "k1", status_code=200, body={"code": 0, "data": {"n": 1}})
    hit = store.get("t1", "k1")
    assert hit is not None
    assert hit.body["data"]["n"] == 1


def test_idempotency_key_skeleton() -> None:
    store = IdempotencyStore()
    app = create_app(idempotency_store=store)
    router = APIRouter()

    @router.post("/_test/echo")
    def echo(request: Request) -> dict:
        return ok_response(
            request_id=get_request_id(request),
            data={"once": True, "nonce_echo": request.headers.get("Nonce")},
        )

    app.include_router(router, prefix="/api/v1")
    client = TestClient(app)
    path = "/api/v1/_test/echo"

    h1 = _signed_headers(method="POST", path_with_query=path, nonce="idem-n1")
    h1[IDEMPOTENCY_HEADER] = "idem-demo-1"
    r1 = client.post(path, headers=h1, content=b"")
    assert r1.status_code == 200, r1.text
    body1 = r1.json()
    assert body1["code"] == 0

    h2 = _signed_headers(method="POST", path_with_query=path, nonce="idem-n2")
    h2[IDEMPOTENCY_HEADER] = "idem-demo-1"
    r2 = client.post(path, headers=h2, content=b"")
    assert r2.status_code == 200
    assert r2.json() == body1
