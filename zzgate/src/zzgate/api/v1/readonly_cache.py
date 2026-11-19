"""降级只读缓存 ops API（必做包 M）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.services.readonly_cache import (
    SourceOfflineError,
    SourceTimeoutError,
    get_readonly_cache,
    reset_readonly_cache,
)
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/ops/readonly-cache", tags=["ops-readonly-cache"])


class PutBody(BaseModel):
    tenant_id: str = ""
    resource: str = Field(default="products", min_length=1)
    payload: Any = None
    source: str = "manual"


class FetchBody(BaseModel):
    tenant_id: str = ""
    resource: str = Field(default="products", min_length=1)
    simulate: str = Field(
        default="ok",
        description="ok | timeout | offline — 演示源端失败降级",
    )
    allow_expired: bool = True


@router.get("")
def list_cache(
    request: Request,
    _auth: HmacAuth,
) -> dict:
    cache = get_readonly_cache()
    return ok_response(
        request_id=get_request_id(request),
        data={"entries": cache.list_entries(), "count": len(cache.list_entries())},
    )


@router.get("/{resource}")
def read_cache(
    resource: str,
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(""),
    allow_expired: bool = Query(True),
) -> dict:
    tid = tenant_id or str(DEMO_TENANT_ID)
    result = get_readonly_cache().read_cached(
        tid, resource, allow_expired=allow_expired
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())


@router.post("/put")
def put_cache(
    body: PutBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    tid = body.tenant_id or str(DEMO_TENANT_ID)
    payload = body.payload
    if payload is None and body.resource == "products":
        payload = {"items": get_store().products(), "count": None}
        if isinstance(payload["items"], list):
            payload["count"] = len(payload["items"])
    snap = get_readonly_cache().put(
        tenant_id=tid,
        resource=body.resource,
        payload=payload if payload is not None else {},
        source=body.source,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={"snapshot": snap.as_dict()},
    )


@router.post("/fetch")
def fetch_with_fallback(
    body: FetchBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    """演示：源端 ok / timeout / offline → 降级最近成功快照。"""
    tid = body.tenant_id or str(DEMO_TENANT_ID)
    cache = get_readonly_cache()

    def _fetcher() -> Any:
        if body.simulate == "timeout":
            raise SourceTimeoutError("simulated source timeout")
        if body.simulate == "offline":
            raise SourceOfflineError("simulated source offline")
        items = get_store().products() if body.resource == "products" else {"ok": True}
        if body.resource == "products":
            return {"items": items, "count": len(items)}
        return items

    result = cache.get_or_fetch(
        tenant_id=tid,
        resource=body.resource,
        fetcher=_fetcher,
        allow_expired=body.allow_expired,
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())


@router.post("/reset")
def reset_cache(
    request: Request,
    _auth: HmacAuth,
) -> dict:
    reset_readonly_cache()
    return ok_response(
        request_id=get_request_id(request),
        data={"reset": True},
    )
