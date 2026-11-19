"""审计查询与导出 API（包 B + 包 U 按人过滤）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.audit import export_audit

router = APIRouter(prefix="/ops/audit", tags=["ops-audit"])


@router.get("")
def query_audit(
    request: Request,
    _auth: HmacAuth,
    request_id: str | None = Query(default=None, alias="request_id"),
    tenant_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    actor: str | None = Query(default=None, description="按操作人过滤（包 U）"),
    time_from: str | None = Query(default=None),
    time_to: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict:
    rt = get_ops_runtime()
    rows = rt.audit.query(
        request_id=request_id,
        tenant_id=tenant_id,
        event_type=event_type,
        actor=actor,
        time_from=time_from,
        time_to=time_to,
        limit=limit,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": [r.as_dict() for r in rows],
            "count": len(rows),
            "filters": {
                "request_id": request_id,
                "tenant_id": tenant_id,
                "event_type": event_type,
                "actor": actor,
                "time_from": time_from,
                "time_to": time_to,
            },
        },
    )


@router.post("/export", response_model=None)
def export_audit_endpoint(
    request: Request,
    _auth: HmacAuth,
    fmt: str = Query(default="json"),
    request_id: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    actor: str | None = Query(default=None, description="按操作人过滤导出（包 U）"),
    time_from: str | None = Query(default=None),
    time_to: str | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
    as_attachment: bool = Query(default=False),
) -> dict | PlainTextResponse:
    """导出审计；支持按 actor 过滤；导出动作本身写入 admin.change 审计。"""
    rt = get_ops_runtime()
    rid = get_request_id(request)
    try:
        body, trail, rows = export_audit(
            rt.audit,
            fmt=fmt,
            request_id=request_id,
            tenant_id=tenant_id,
            event_type=event_type,
            filter_actor=actor,
            time_from=time_from,
            time_to=time_to,
            limit=limit,
            actor="ops",
            export_request_id=rid,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    if as_attachment:
        media = "text/csv" if fmt.lower() == "csv" else "application/json"
        return PlainTextResponse(
            content=body,
            media_type=media,
            headers={
                "X-Request-ID": rid,
                "X-Audit-Export-Id": trail.audit_id,
                "Content-Disposition": f'attachment; filename="audit-export.{fmt.lower()}"',
            },
        )

    return ok_response(
        request_id=rid,
        data={
            "format": fmt.lower(),
            "row_count": len(rows),
            "export_audit_id": trail.audit_id,
            "filter_actor": actor,
            "content": body,
        },
    )
