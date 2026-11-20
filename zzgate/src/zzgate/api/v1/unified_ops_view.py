"""GET /api/v1/ops/unified-view — 双源汇合统一口径（HMAC · 包 AE）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.unified_ops_view import build_unified_ops_view_from_store

router = APIRouter(prefix="/ops", tags=["ops-unified-view"])


@router.get("/unified-view")
def unified_ops_view(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户",
    ),
    source: str | None = Query(
        None,
        description="erp_copy | zezong_native（或 erp / native）",
    ),
    kind: str | None = Query(None, description="sale_out / attendance / payroll …"),
    biz_date: str | None = Query(None, description="YYYY-MM-DD"),
    limit: int = Query(200, ge=1, le=1000),
) -> dict:
    """ERP 副本 + 泽众自有录入一张表（找数据 · 精髓 #3）。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = build_unified_ops_view_from_store(
        get_store(),
        tenant_id=tid,
        source=source,
        kind=kind,
        biz_date=biz_date,
        limit=limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
