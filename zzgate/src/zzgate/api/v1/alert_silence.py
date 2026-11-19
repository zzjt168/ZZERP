"""告警静默窗口 API（必做包 R）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.alert_silence import parse_iso_utc, utc_now

router = APIRouter(prefix="/ops/alert-silence", tags=["ops-alert-silence"])


class SilenceSetBody(BaseModel):
    starts_at: str
    ends_at: str
    reason: str = Field(default="maintenance")
    tenant_id: str | None = None
    window_id: str | None = None


class SilenceClearBody(BaseModel):
    window_id: str = ""
    clear_all: bool = False


@router.get("")
def list_silence(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    active_only: bool = Query(default=True),
) -> dict:
    store = get_ops_runtime().silence
    items = store.list_windows(
        tenant_id=tenant_id,
        include_inactive=not active_only,
    )
    hit = store.is_silenced(tenant_id=tenant_id)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": [w.as_dict() for w in items],
            "count": len(items),
            "silenced_now": hit.as_dict() if hit else None,
            "now": utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )


@router.post("/set")
def set_silence(body: SilenceSetBody, request: Request, _auth: HmacAuth) -> dict:
    store = get_ops_runtime().silence
    try:
        win = store.add(
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            reason=body.reason,
            tenant_id=body.tenant_id,
            window_id=body.window_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=win.as_dict())


@router.post("/clear")
def clear_silence(body: SilenceClearBody, request: Request, _auth: HmacAuth) -> dict:
    store = get_ops_runtime().silence
    if body.clear_all:
        n = store.clear_all()
        return ok_response(
            request_id=get_request_id(request),
            data={"cleared": n, "clear_all": True},
        )
    if not body.window_id:
        raise HTTPException(status_code=400, detail="window_id or clear_all required")
    win = store.clear(body.window_id)
    if win is None:
        raise HTTPException(status_code=404, detail="window not found")
    return ok_response(request_id=get_request_id(request), data=win.as_dict())


@router.get("/check")
def check_silence(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    at: str | None = Query(default=None),
) -> dict:
    store = get_ops_runtime().silence
    when = parse_iso_utc(at) if at else utc_now()
    hit = store.is_silenced(tenant_id=tenant_id, when=when)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "silenced": hit is not None,
            "window": hit.as_dict() if hit else None,
            "at": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )
