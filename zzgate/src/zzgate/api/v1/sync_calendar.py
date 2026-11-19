"""同步窗口日历 API（必做包 M）。"""

from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.config import load_settings
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.services.sync_window_calendar import (
    SKIP_REASONS,
    build_sync_window_calendar,
    calendar_to_markdown,
    record_skip,
)

router = APIRouter(prefix="/ops/sync/calendar", tags=["ops-sync-calendar"])


class SkipBody(BaseModel):
    tenant_id: str = ""
    reason: str = Field(default="manual_skip")
    biz_date: str = Field(default="", description="YYYY-MM-DD；默认今天（业务时区）")


@router.get("")
def get_calendar(
    request: Request,
    _auth: HmacAuth,
    from_date: str = Query(..., description="YYYY-MM-DD"),
    to_date: str = Query("", description="YYYY-MM-DD；默认=from_date"),
    tenant_id: str = Query(""),
    format: str = Query("json", pattern="^(json|markdown)$"),
) -> dict:
    tid = tenant_id or str(DEMO_TENANT_ID)
    rt = get_ops_runtime()
    settings = load_settings()
    cal = build_sync_window_calendar(
        tenant_id=tid,
        from_date=from_date,
        to_date=to_date or from_date,
        sync_log=rt.sync_log,
        settings=settings,
    )
    data = cal.as_dict()
    if format == "markdown":
        data = {**data, "markdown": calendar_to_markdown(cal)}
    return ok_response(request_id=get_request_id(request), data=data)


@router.post("/skip")
def post_skip(
    body: SkipBody,
    request: Request,
    _auth: HmacAuth,
) -> dict:
    tid = body.tenant_id or str(DEMO_TENANT_ID)
    rt = get_ops_runtime()
    settings = load_settings()
    tz_name = settings.sync.timezone
    now = datetime.now(timezone.utc)
    if body.biz_date:
        # 把 started_at 锚到该业务日计划时刻附近，便于日历归日
        from zzgate.services.sync_window_calendar import planned_local_datetime

        planned = planned_local_datetime(
            body.biz_date,
            timezone_name=tz_name,
            schedule_cron=settings.sync.schedule_cron,
        )
        now = planned.astimezone(timezone.utc)
    reason = body.reason if body.reason in SKIP_REASONS else (
        body.reason if body.reason.startswith("custom:") else f"custom:{body.reason}"
    )
    rec = record_skip(
        rt.sync_log,
        tenant_id=tid,
        reason=reason,
        now=now,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "sync_id": rec.sync_id,
            "status": rec.status,
            "skip_reason": reason,
            "tenant_id": tid,
            "biz_date": body.biz_date or date.today().isoformat(),
        },
    )
