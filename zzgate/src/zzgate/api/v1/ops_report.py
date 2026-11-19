"""运维日报 API：聚合指标 + 阈值告警。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.ops_report import (
    DEFAULT_THRESHOLDS,
    build_daily_report,
    write_report,
)

router = APIRouter(prefix="/ops", tags=["ops-report"])


@router.get("/daily-report", response_model=None)
def daily_report(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str | None = Query(default=None),
    report_date: str | None = Query(default=None),
    fmt: str = Query(default="json"),
) -> dict | PlainTextResponse:
    rt = get_ops_runtime()
    report = build_daily_report(
        sync_stats=rt.sync_stats,
        dead_letters=rt.dead_letters,
        webhook_dispatcher=rt.webhooks,
        tenant_id=tenant_id,
        report_date=report_date,
        thresholds=DEFAULT_THRESHOLDS,
    )
    rid = get_request_id(request)
    if fmt.lower() == "text":
        body = write_report(report, path=None, fmt="text")
        return PlainTextResponse(
            content=body,
            media_type="text/plain; charset=utf-8",
            headers={"X-Request-ID": rid},
        )
    return ok_response(request_id=rid, data=report.as_dict())


@router.get("/thresholds")
def thresholds(request: Request, _auth: HmacAuth) -> dict:
    return ok_response(
        request_id=get_request_id(request),
        data=DEFAULT_THRESHOLDS.as_dict(),
    )
