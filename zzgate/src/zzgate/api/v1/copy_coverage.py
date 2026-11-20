"""GET /api/v1/sync/copy-coverage — 全量复制同步覆盖率（HMAC · 包 AB）。"""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.copy_coverage import build_copy_coverage

router = APIRouter(prefix="/sync", tags=["sync-copy-coverage"])


@router.get("/copy-coverage")
def copy_coverage(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户",
    ),
    window_start: date | None = Query(
        None,
        description="窗口起 YYYY-MM-DD；默认 end-6 天",
    ),
    window_end: date | None = Query(
        None,
        description="窗口止 YYYY-MM-DD；默认 2026-11-07（演示）或今日",
    ),
    include_watermark: bool = Query(
        False,
        description="包 AE：同时返回实体水位 + 失败可补跑",
    ),
) -> dict:
    """单据类型 × 业务日覆盖率与缺口清单。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    end = window_end or date(2026, 11, 7)
    start = window_start or (end - timedelta(days=6))
    try:
        report = build_copy_coverage(
            tenant_id=tid,
            window_start=start,
            window_end=end,
            include_watermark=include_watermark,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
