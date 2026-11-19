"""HMAC-SHA256 request authentication (tech doc §6) + scopes / rotation（包 K）.

Headers (required on protected routes):
  Api-Key / Timestamp / Nonce / Signature

Canonical string (UTF-8):
  ``{timestamp}\\n{nonce}\\n{METHOD}\\n{path_with_query}\\n{body_sha256_hex}``

Signature = hex(HMAC-SHA256(api_secret, canonical)).

Health (``GET /api/v1/health``) is exempt. Demo credentials are placeholders only —
never commit real keys.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from threading import Lock
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from zzgate.api.middleware import get_request_id
from zzgate.api.rate_limit import (
    DailyQuotaExceeded,
    RateLimitExceeded,
    get_rate_limiter,
)
from zzgate.api.responses import err_response
from zzgate.core.credential_revoke import get_revocation_store
from zzgate.core.demo_credentials import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    DEMO_TENANT_ID,
    lookup_demo_credential,
    resolve_demo_credentials,
)
from zzgate.core.key_rotation import get_rotation_store, lookup_rotation_credential
from zzgate.core.scopes import SCOPE_DENIED_CODE, has_scope, required_scope_for_request
from zzgate.core.tenant_context import set_tenant_id
from zzgate.services.tenant_provision import lookup_provisioned_credential

DEFAULT_SKEW_SECONDS = 300

__all__ = [
    "AuthPrincipal",
    "DEMO_API_KEY",
    "DEMO_API_SECRET",
    "DEMO_TENANT_ID",
    "HmacAuth",
    "auth_exception_handler",
    "build_canonical",
    "clear_nonce_cache",
    "demo_credentials",
    "require_hmac",
    "sign_canonical",
    "verify_signature",
]


_nonce_seen: dict[str, float] = {}
_nonce_lock = Lock()


@dataclass(frozen=True)
class AuthPrincipal:
    api_key: str
    tenant_id: UUID
    tenant_code: str = "demo-tenant"
    scopes: frozenset[str] = frozenset({"*"})
    role: str = "full"


class AuthError(Exception):
    def __init__(self, code: int, message: str, http_status: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def demo_credentials() -> tuple[str, str, UUID]:
    """Resolve demo API key/secret/tenant from env (placeholders only)."""
    return resolve_demo_credentials()



def body_sha256_hex(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def build_canonical(
    *,
    timestamp: str,
    nonce: str,
    method: str,
    path_with_query: str,
    body: bytes,
) -> str:
    return "\n".join(
        [
            timestamp.strip(),
            nonce.strip(),
            method.upper(),
            path_with_query,
            body_sha256_hex(body),
        ]
    )


def sign_canonical(secret: str, canonical: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest


def verify_signature(*, secret: str, canonical: str, signature: str) -> bool:
    expected = sign_canonical(secret, canonical)
    return hmac.compare_digest(expected.lower(), (signature or "").strip().lower())


def _purge_nonces(now: float, ttl: int) -> None:
    stale = [k for k, ts in _nonce_seen.items() if now - ts > ttl]
    for k in stale:
        _nonce_seen.pop(k, None)


def remember_nonce(nonce: str, *, ttl: int = DEFAULT_SKEW_SECONDS * 2) -> None:
    """Record nonce; raise AuthError on replay within TTL."""
    now = time.time()
    with _nonce_lock:
        _purge_nonces(now, ttl)
        if nonce in _nonce_seen:
            raise AuthError(1003, "nonce already used", http_status=401)
        _nonce_seen[nonce] = now


def clear_nonce_cache() -> None:
    with _nonce_lock:
        _nonce_seen.clear()


def _path_with_query(request: Request) -> str:
    path = request.url.path
    query = request.url.query
    if query:
        return f"{path}?{query}"
    return path


def _lookup_credential(api_key: str):
    return (
        lookup_demo_credential(api_key)
        or lookup_provisioned_credential(api_key)
        or lookup_rotation_credential(api_key)
    )


async def authenticate_request(
    request: Request,
    *,
    api_key: str | None,
    timestamp: str | None,
    nonce: str | None,
    signature: str | None,
    skew_seconds: int = DEFAULT_SKEW_SECONDS,
) -> AuthPrincipal:
    if not api_key or not timestamp or not nonce or not signature:
        raise AuthError(1001, "missing Api-Key/Timestamp/Nonce/Signature", http_status=401)

    cred = _lookup_credential(api_key)
    if cred is None:
        raise AuthError(1002, "unknown Api-Key", http_status=401)

    if get_revocation_store().is_revoked(api_key):
        raise AuthError(1007, "Api-Key revoked", http_status=401)

    if get_rotation_store().is_retired(api_key):
        raise AuthError(1009, "Api-Key retired after rotation", http_status=401)

    try:
        ts = int(timestamp)
    except ValueError as exc:
        raise AuthError(1004, "invalid Timestamp", http_status=401) from exc

    now = int(time.time())
    if abs(now - ts) > skew_seconds:
        raise AuthError(1005, "Timestamp outside allowed skew", http_status=401)

    body = await request.body()
    canonical = build_canonical(
        timestamp=timestamp,
        nonce=nonce,
        method=request.method,
        path_with_query=_path_with_query(request),
        body=body,
    )
    if not verify_signature(secret=cred.api_secret, canonical=canonical, signature=signature):
        raise AuthError(1006, "invalid Signature", http_status=401)

    # Scope gate（包 K）：按资源收窄密钥能力
    required = required_scope_for_request(request.method, request.url.path)
    scopes = getattr(cred, "scopes", frozenset({"*"})) or frozenset({"*"})
    role = getattr(cred, "role", "full") or "full"
    if required and not has_scope(scopes, required):
        raise AuthError(
            SCOPE_DENIED_CODE,
            f"scope denied: need {required}",
            http_status=403,
        )

    remember_nonce(f"{api_key}:{nonce}")
    # Per-tenant rate limit + daily quota after signature OK
    get_rate_limiter().check(str(cred.tenant_id))
    set_tenant_id(cred.tenant_id)
    return AuthPrincipal(
        api_key=api_key,
        tenant_id=cred.tenant_id,
        tenant_code=cred.tenant_code,
        scopes=frozenset(scopes),
        role=role,
    )


async def require_hmac(
    request: Request,
    api_key: Annotated[str | None, Header(alias="Api-Key")] = None,
    timestamp: Annotated[str | None, Header(alias="Timestamp")] = None,
    nonce: Annotated[str | None, Header(alias="Nonce")] = None,
    signature: Annotated[str | None, Header(alias="Signature")] = None,
) -> AuthPrincipal:
    try:
        return await authenticate_request(
            request,
            api_key=api_key,
            timestamp=timestamp,
            nonce=nonce,
            signature=signature,
        )
    except RateLimitExceeded as exc:
        rid = get_request_id(request)
        raise HTTPException(
            status_code=exc.http_status,
            detail=err_response(
                request_id=rid,
                code=exc.code,
                message=exc.message,
                data={"limit_per_minute": exc.limit_per_minute},
            ),
        ) from exc
    except DailyQuotaExceeded as exc:
        rid = get_request_id(request)
        raise HTTPException(
            status_code=exc.http_status,
            detail=err_response(
                request_id=rid,
                code=exc.code,
                message=exc.message,
                data={"daily_quota": exc.daily_quota},
            ),
        ) from exc
    except AuthError as exc:
        rid = get_request_id(request)
        # Raise HTTPException with JSON body matching unified envelope.
        raise HTTPException(
            status_code=exc.http_status,
            detail=err_response(
                request_id=rid,
                code=exc.code,
                message=exc.message,
            ),
        ) from exc


HmacAuth = Annotated[AuthPrincipal, Depends(require_hmac)]


def auth_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    """Render HTTPException detail dict as top-level JSON when it is our envelope."""
    if isinstance(exc.detail, dict) and "code" in exc.detail and "request_id" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )
