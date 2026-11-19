"""结构化请求日志查询与导出（包 L）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.audit import AUDIT_EXPORT_EVENT
from zzgate.services.request_log import REQUEST_LOG_EXPORT_ACTION, export_request_logs

router = APIRouter(prefix="/ops/request-logs", tags=["ops-request-logs"])


@router.get("")
def query_request_logs(
    request: Request,
    _auth: HmacAuth,
    request_id: str | None = Query(default=None, alias="request_id"),
    tenant_id: str | None = Query(default=None),
    path_prefix: str | None = Query(default=None),
    time_from: str | None = Query(default=None),
    time_to: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict:
    rt = get_ops_runtime()
    rows = rt.request_logs.query(
        request_id=request_id,
        tenant_id=tenant_id,
        path_prefix=path_prefix,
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
                "path_prefix": path_prefix,
                "time_from": time_from,
                "time_to": time_to,
            },
        },
    )


@router.post("/export", response_model=None)
def export_request_logs_endpoint(
    request: Request,
    _auth: HmacAuth,
    fmt: str = Query(default="json"),
    request_id: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    path_prefix: str | None = Query(default=None),
    time_from: str | None = Query(default=None),
    time_to: str | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
    as_attachment: bool = Query(default=False),
) -> dict | PlainTextResponse:
    """按 request_id 等条件导出结构化请求日志；导出动作写 admin.change 审计。"""
    rt = get_ops_runtime()
    rid = get_request_id(request)
    try:
        body, rows = export_request_logs(
            rt.request_logs,
            fmt=fmt,
            request_id=request_id,
            tenant_id=tenant_id,
            path_prefix=path_prefix,
            time_from=time_from,
            time_to=time_to,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    trail = rt.audit.append(
        event_type=AUDIT_EXPORT_EVENT,
        tenant_id=tenant_id,
        actor="ops",
        request_id=rid,
        resource="request_log.export",
        detail={
            "action": REQUEST_LOG_EXPORT_ACTION,
            "format": (fmt or "json").lower(),
            "row_count": len(rows),
            "filters": {
                "request_id": request_id,
                "tenant_id": tenant_id,
                "path_prefix": path_prefix,
                "time_from": time_from,
                "time_to": time_to,
            },
        },
    )

    if as_attachment:
        fmt_l = (fmt or "json").lower()
        media = {
            "csv": "text/csv",
            "ndjson": "application/x-ndjson",
            "jsonl": "application/x-ndjson",
        }.get(fmt_l, "application/json")
        ext = "ndjson" if fmt_l in {"ndjson", "jsonl"} else fmt_l
        return PlainTextResponse(
            content=body,
            media_type=media,
            headers={
                "X-Request-ID": rid,
                "X-Request-Log-Export-Id": trail.audit_id,
                "Content-Disposition": f'attachment; filename="request-logs.{ext}"',
            },
        )

    return ok_response(
        request_id=rid,
        data={
            "format": (fmt or "json").lower(),
            "row_count": len(rows),
            "export_audit_id": trail.audit_id,
            "content": body,
        },
    )
