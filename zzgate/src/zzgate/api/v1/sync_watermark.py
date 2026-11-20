"""GET /api/v1/sync/watermark — 实体水位 + 失败可补跑（HMAC · 包 AE）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.sync_watermark import build_sync_watermark

router = APIRouter(prefix="/sync", tags=["sync-watermark"])


@router.get("/watermark")
def sync_watermark(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户",
    ),
    lag_threshold_seconds: int = Query(3600, ge=0, le=86400 * 7),
) -> dict:
    """实体复制水位与失败可补跑状态（找数据 · 精髓 #1）。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    report = build_sync_watermark(
        tenant_id=tid,
        lag_threshold_seconds=lag_threshold_seconds,
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
