"""GET /api/v1/ops/usage-daily — API 用量日报（HMAC · 包 AA）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.usage_daily import (
    DEFAULT_CRITICAL_BPS,
    DEFAULT_WARN_BPS,
    build_usage_daily,
)

router = APIRouter(prefix="/ops", tags=["ops-usage-daily"])


@router.get("/usage-daily")
def usage_daily(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户。传 all 看进程内全部",
    ),
    warn_bps: int = Query(DEFAULT_WARN_BPS, ge=1, le=10000),
    critical_bps: int = Query(DEFAULT_CRITICAL_BPS, ge=1, le=10000),
) -> dict:
    """按租户日调用量 + 配额预警（ok/warn/critical）。"""
    if tenant_id and tenant_id.strip().lower() == "all":
        tid: str | None = None
    else:
        tid = (tenant_id or "").strip() or str(auth.tenant_id)
    report = build_usage_daily(
        tenant_id=tid,
        warn_bps=warn_bps,
        critical_bps=critical_bps,
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
