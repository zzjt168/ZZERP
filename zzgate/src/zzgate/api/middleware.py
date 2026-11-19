"""Request-scoped middleware: request_id, api.call audit, Idempotency-Key skeleton.

HMAC lives in ``zzgate.api.auth`` (Depends) — do not re-implement here.
包 L：结构化请求日志写入 ``MemoryRequestLogStore``（按 request_id 可导出）。
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from zzgate.api.deprecation import deprecation_headers, find_deprecation
from zzgate.api.idempotency import IDEMPOTENCY_HEADER, IdempotencyStore
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.audit import emit_api_call, get_audit_sink
from zzgate.services.metrics import get_metrics_registry
from zzgate.services.request_log import get_request_log_store

REQUEST_ID_HEADER = "X-Request-ID"

PUBLIC_PATH_PREFIXES = (
    "/api/v1/health",
    "/api/v1/metrics",
    "/api/v1/meta/error-codes",
    "/api/v1/meta/deprecations",
    "/api/v1/legacy",
    "/docs",
    "/redoc",
    "/openapi.json",
)

# Exact public paths (do not prefix-match /data-health/auth which requires HMAC)
PUBLIC_EXACT_PATHS = frozenset(
    {
        "/api/v1/data-health",
        "/api/v1/legacy/health",
        "/api/v1/legacy/data-health",
    }
)


def get_request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if rid:
        return str(rid)
    return str(uuid.uuid4())


def _is_public(path: str) -> bool:
    if path in PUBLIC_EXACT_PATHS:
        return True
    return any(path == p or path.startswith(p + "/") for p in PUBLIC_PATH_PREFIXES) or path in {
        "/docs",
        "/redoc",
        "/openapi.json",
    }


async def _materialize_response(response: Response) -> tuple[Response, bytes]:
    """BaseHTTPMiddleware wraps downstream as streaming — buffer for audit/idempotency."""
    raw = getattr(response, "body", None)
    if isinstance(raw, (bytes, bytearray)):
        return response, bytes(raw)
    chunks: list[bytes] = []
    iterator = getattr(response, "body_iterator", None)
    if iterator is not None:
        async for chunk in iterator:
            if isinstance(chunk, bytes):
                chunks.append(chunk)
            elif isinstance(chunk, bytearray):
                chunks.append(bytes(chunk))
            elif isinstance(chunk, str):
                chunks.append(chunk.encode("utf-8"))
            elif chunk is not None:
                chunks.append(bytes(chunk))
    body = b"".join(chunks)
    rebuilt = Response(
        content=body,
        status_code=response.status_code,
        headers=dict(response.headers),
        media_type=getattr(response, "media_type", None),
        background=getattr(response, "background", None),
    )
    return rebuilt, body


def _envelope_dict(body: bytes) -> dict[str, Any] | None:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _envelope_code(body: bytes) -> int:
    payload = _envelope_dict(body)
    if payload is None or "code" not in payload:
        return 0
    try:
        return int(payload["code"])
    except (TypeError, ValueError):
        return 0


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a request_id to every request/response (header + state)."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        rid = (request.headers.get(REQUEST_ID_HEADER) or "").strip() or str(uuid.uuid4())
        request.state.request_id = rid
        started = time.perf_counter()
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = rid
        # 包 H：全量请求计数（含 /health /metrics）；鉴权失败一并计入
        # 包 L：结构化请求日志（按 request_id 可检索导出）
        try:
            response, raw_body = await _materialize_response(response)
            code = _envelope_code(raw_body)
            duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
            get_metrics_registry().observe_request(
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                business_code=code or None,
            )
            if request.url.path.startswith("/api/v1"):
                api_key = (
                    request.headers.get("Api-Key") or request.headers.get("api-key") or ""
                ).strip()
                tenant = get_tenant_id()
                get_request_log_store().record(
                    request_id=rid,
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    business_code=code or None,
                    tenant_id=str(tenant) if tenant else None,
                    actor=api_key or None,
                    duration_ms=duration_ms,
                    query=request.url.query or None,
                )
            response.headers[REQUEST_ID_HEADER] = rid
            # 包 O：弃用路径补 Deprecation / Sunset（路由已写头时不覆盖）
            dep = find_deprecation(request.url.path)
            if dep is not None:
                for hk, hv in deprecation_headers(dep).items():
                    if hk not in response.headers:
                        response.headers[hk] = hv
        except Exception:  # noqa: BLE001 — 指标/日志失败不影响业务
            pass
        return response


class AuditIdempotencyMiddleware(BaseHTTPMiddleware):
    """Emit ``api.call`` audit; cache write responses by Idempotency-Key (skeleton)."""

    def __init__(
        self,
        app: Any,
        *,
        idempotency_store: IdempotencyStore | None = None,
    ) -> None:
        super().__init__(app)
        self.idempotency_store = idempotency_store or IdempotencyStore()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        rid = get_request_id(request)
        path = request.url.path
        method = request.method.upper()

        if not path.startswith("/api/v1") or _is_public(path):
            return await call_next(request)

        api_key = (request.headers.get("Api-Key") or request.headers.get("api-key") or "").strip()
        idem = (request.headers.get(IDEMPOTENCY_HEADER) or "").strip()
        tenant_hint = api_key or "anonymous"

        if method in {"POST", "PUT", "PATCH", "DELETE"} and idem:
            cached = self.idempotency_store.get(tenant_hint, idem)
            if cached is not None:
                emit_api_call(
                    tenant_id=None,
                    actor=api_key or None,
                    request_id=rid,
                    method=method,
                    path=path,
                    status_code=cached.status_code,
                    code=int(cached.body.get("code", 0)),
                    sink=get_audit_sink(),
                )
                return JSONResponse(
                    content=cached.body,
                    status_code=cached.status_code,
                    headers={REQUEST_ID_HEADER: rid},
                )
            request.state.idempotency_key = idem
            request.state.idempotency_tenant_hint = tenant_hint

        response = await call_next(request)
        response, raw_body = await _materialize_response(response)

        idem_key = getattr(request.state, "idempotency_key", None)
        hint = getattr(request.state, "idempotency_tenant_hint", tenant_hint)
        if idem_key and method in {"POST", "PUT", "PATCH", "DELETE"}:
            payload = _envelope_dict(raw_body)
            if payload is not None:
                self.idempotency_store.put(
                    hint,
                    idem_key,
                    status_code=response.status_code,
                    body=payload,
                )

        tenant = get_tenant_id()
        emit_api_call(
            tenant_id=str(tenant) if tenant else None,
            actor=api_key or None,
            request_id=rid,
            method=method,
            path=path,
            status_code=response.status_code,
            code=_envelope_code(raw_body),
            sink=get_audit_sink(),
        )
        response.headers[REQUEST_ID_HEADER] = rid
        return response
