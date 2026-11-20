"""GET /api/v1/sync/sample-reconcile — 复制库抽样对拍一键报告（HMAC · 包 AB）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.copy_sample_reconcile import (
    build_copy_sample_reconcile,
    report_to_markdown,
)

router = APIRouter(prefix="/sync", tags=["sync-sample-reconcile"])


@router.get("/sample-reconcile")
def sample_reconcile(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户",
    ),
    sample_size: int = Query(5, ge=1, le=100),
    seed: int = Query(42, description="抽样随机种子（可复现）"),
    format: str = Query("json", pattern="^(json|markdown)$"),
) -> dict:
    """复制库 vs 源端：单号 + 金额（分）一键对拍。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    try:
        report = build_copy_sample_reconcile(
            tenant_id=tid,
            sample_size=sample_size,
            seed=seed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = report.as_dict()
    if format == "markdown":
        data = {**data, "markdown": report_to_markdown(report)}
    return ok_response(request_id=get_request_id(request), data=data)
