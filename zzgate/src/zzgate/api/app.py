"""FastAPI application factory for ZZGate API gateway."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from zzgate import __version__
from zzgate.api.auth import auth_exception_handler
from zzgate.api.idempotency import IdempotencyStore
from zzgate.api.middleware import AuditIdempotencyMiddleware, RequestIdMiddleware
from zzgate.api.v1 import api_v1_router
from zzgate.services.audit import get_audit_sink


def create_app(
    *,
    idempotency_store: IdempotencyStore | None = None,
) -> FastAPI:
    """Build the gateway app with /api/v1, HMAC deps, rate limit, audit."""
    app = FastAPI(
        title="ZZGate",
        description="泽众智管 AI 数据网关",
        version=__version__,
    )
    store = idempotency_store or IdempotencyStore()
    app.state.idempotency_store = store
    app.state.audit_sink = get_audit_sink()

    # Last added = outermost. RequestId outer; audit/idempotency inside it.
    app.add_middleware(AuditIdempotencyMiddleware, idempotency_store=store)
    app.add_middleware(RequestIdMiddleware)
    app.add_exception_handler(HTTPException, auth_exception_handler)
    app.include_router(api_v1_router)
    return app
