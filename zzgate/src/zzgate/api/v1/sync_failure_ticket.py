"""同步失败摘要工单 API（包 L）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.sync_failure_ticket import build_sync_failure_ticket

router = APIRouter(prefix="/ops/sync-failure-ticket", tags=["ops-sync-failure-ticket"])


@router.get("", response_model=None)
def get_sync_failure_ticket(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    status: str = Query(default="open"),
    fmt: str = Query(default="json"),
) -> dict | PlainTextResponse:
    rt = get_ops_runtime()
    ticket = build_sync_failure_ticket(
        rt.dead_letters,
        tenant_id=tenant_id,
        status=status,
    )
    rid = get_request_id(request)
    if (fmt or "json").lower() == "markdown":
        return PlainTextResponse(
            content=ticket.markdown if ticket.markdown.endswith("\n") else ticket.markdown + "\n",
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid, "X-Ticket-Id": ticket.ticket_id},
        )
    return ok_response(request_id=rid, data=ticket.as_dict())


@router.post("/generate", response_model=None)
def generate_sync_failure_ticket(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    status: str = Query(default="open"),
    fmt: str = Query(default="markdown"),
) -> dict | PlainTextResponse:
    """显式生成工单；默认返回 Markdown 便于贴到运维频道。"""
    rt = get_ops_runtime()
    ticket = build_sync_failure_ticket(
        rt.dead_letters,
        tenant_id=tenant_id,
        status=status,
    )
    rid = get_request_id(request)
    if (fmt or "markdown").lower() == "markdown":
        return PlainTextResponse(
            content=ticket.markdown if ticket.markdown.endswith("\n") else ticket.markdown + "\n",
            media_type="text/markdown; charset=utf-8",
            headers={"X-Request-ID": rid, "X-Ticket-Id": ticket.ticket_id},
        )
    return ok_response(request_id=rid, data=ticket.as_dict())
