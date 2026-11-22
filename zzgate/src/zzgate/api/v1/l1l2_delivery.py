"""GET/POST /api/v1/delivery/l1l2 — L1+L2 开工交付面（HMAC）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.config import RetentionConfig
from zzgate.services.l1l2_delivery import build_l1l2_delivery, report_to_markdown

router = APIRouter(prefix="/delivery", tags=["delivery-l1l2"])


@router.get("/l1l2")
def get_l1l2_delivery(
    request: Request,
    auth: HmacAuth,
    format: str = Query("json", pattern="^(json|markdown)$"),
    run_demo: bool = Query(False, description="附带进程内演示自检步骤"),
) -> dict:
    """七项对齐 + L1/L2 能力自检；``writes_source_erp=false``。"""
    _ = auth  # tenant from HMAC; no client override
    report = build_l1l2_delivery(retention=RetentionConfig(), run_demo=run_demo)
    if format == "markdown":
        return ok_response(
            request_id=get_request_id(request),
            data={
                "format": "markdown",
                "markdown": report_to_markdown(report),
                "writes_source_erp": False,
                "ok": report.ok,
            },
        )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())


@router.post("/l1l2/demo")
def post_l1l2_demo(
    request: Request,
    auth: HmacAuth,
) -> dict:
    """跑 L1+L2 可演示路径骨架（不写原 ERP、不连真实管家婆）。"""
    _ = auth
    report = build_l1l2_delivery(retention=RetentionConfig(), run_demo=True)
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
