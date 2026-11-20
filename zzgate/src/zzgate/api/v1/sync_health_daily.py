"""GET /api/v1/sync/health-daily — 同步健康日报（HMAC · 包 AH · 精髓 #4）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.sync_health_daily import build_sync_health_daily

router = APIRouter(prefix="/sync", tags=["sync-health-daily"])


@router.get("/health-daily")
def sync_health_daily(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(None, description="可选；默认鉴权租户"),
    lag_seconds: float | None = Query(
        None, description="显式延迟秒数；空则从水位推导"
    ),
    gap_count: int | None = Query(None, ge=0, description="缺号/失败类数"),
    dead_letter_open: int = Query(0, ge=0),
    lag_threshold_seconds: int = Query(3600, ge=0, le=86400 * 7),
) -> dict:
    """同步健康日报：白话复制结果 + 失败可见 + 一键补跑入口。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    report = build_sync_health_daily(
        tenant_id=tid,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
        dead_letter_open=dead_letter_open,
        lag_threshold_seconds=lag_threshold_seconds,
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
