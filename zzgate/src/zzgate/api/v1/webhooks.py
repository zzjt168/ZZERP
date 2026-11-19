"""Webhook 运维 API：登记 endpoint、入队投递、恢复暂停（演示/单测）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.webhook import WEBHOOK_EVENTS, DeliveryStatus, WebhookEndpoint

router = APIRouter(prefix="/ops/webhooks", tags=["ops-webhooks"])

_FAILURE_STATUSES = frozenset(
    {
        DeliveryStatus.FAILED,
        DeliveryStatus.DEAD,
        DeliveryStatus.PAUSED,
    }
)


class RegisterEndpointBody(BaseModel):
    tenant_id: str
    url: str
    secret: str = Field(default="demo-webhook-secret-not-real")
    api_key: str = Field(default="demo-api-key")
    endpoint_id: str | None = None
    events: list[str] | None = None


class EnqueueBody(BaseModel):
    tenant_id: str
    event: str
    payload: dict[str, Any] = Field(default_factory=dict)
    endpoint_id: str | None = None


@router.get("/endpoints")
def list_endpoints(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
) -> dict:
    rt = get_ops_runtime()
    items = []
    for ep in rt.webhooks.list_endpoints(tenant_id):
        items.append(
            {
                "endpoint_id": ep.endpoint_id,
                "tenant_id": ep.tenant_id,
                "url": ep.url,
                "events": sorted(ep.events),
                "paused": ep.paused,
                "consecutive_failures": ep.consecutive_failures,
                "pause_reason": ep.pause_reason,
                # 故意不回传 secret
            }
        )
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items)},
    )


@router.post("/endpoints")
def register_endpoint(body: RegisterEndpointBody, request: Request, _auth: HmacAuth) -> dict:
    import uuid

    events = frozenset(body.events) if body.events else WEBHOOK_EVENTS
    unknown = events - WEBHOOK_EVENTS
    if unknown:
        raise HTTPException(status_code=400, detail=f"unknown events: {sorted(unknown)}")
    ep = WebhookEndpoint(
        endpoint_id=body.endpoint_id or str(uuid.uuid4()),
        tenant_id=body.tenant_id,
        url=body.url,
        secret=body.secret,
        api_key=body.api_key,
        events=events,
    )
    get_ops_runtime().webhooks.register(ep)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "endpoint_id": ep.endpoint_id,
            "tenant_id": ep.tenant_id,
            "url": ep.url,
            "events": sorted(ep.events),
            "paused": ep.paused,
        },
    )


@router.post("/enqueue")
def enqueue_event(body: EnqueueBody, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    try:
        deliveries = rt.webhooks.enqueue(
            tenant_id=body.tenant_id,
            event=body.event,
            payload=body.payload,
            endpoint_id=body.endpoint_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return ok_response(
        request_id=get_request_id(request),
        data={
            "deliveries": [d.as_dict() for d in deliveries],
            "count": len(deliveries),
        },
    )


@router.post("/endpoints/{endpoint_id}/resume")
def resume_endpoint(endpoint_id: str, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    if endpoint_id not in rt.webhooks.endpoints:
        raise HTTPException(status_code=404, detail="endpoint not found")
    ep = rt.webhooks.resume(endpoint_id)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "endpoint_id": ep.endpoint_id,
            "paused": ep.paused,
            "consecutive_failures": ep.consecutive_failures,
        },
    )


@router.get("/failures")
def list_webhook_failures(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    """Webhook 失败回放队列：失败/死信/暂停列表（包 X）。"""
    rt = get_ops_runtime()
    items = rt.webhooks.list_failures(
        tenant_id=tenant_id, statuses=_FAILURE_STATUSES, limit=limit
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": [d.as_dict() for d in items],
            "count": len(items),
            "statuses": sorted(s.value for s in _FAILURE_STATUSES),
        },
    )


@router.post("/deliveries/{delivery_id}/replay")
def replay_webhook_delivery(
    delivery_id: str,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    """手动重放失败投递（旁路；默认先 resume 暂停 endpoint）。"""
    rt = get_ops_runtime()
    try:
        rec = rt.webhooks.replay(delivery_id, resume_endpoint=True)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return ok_response(
        request_id=get_request_id(request),
        data={
            "replayed_from": delivery_id,
            "delivery": rec.as_dict(),
        },
    )
