"""GET /api/v1/auth/supervise-templates — 监管端权限模板（HMAC · 包 AD）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.supervise_templates import (
    SUPERVISE_TEMPLATE_IDS,
    list_supervise_templates,
)

router = APIRouter(prefix="/auth", tags=["auth-supervise-templates"])


@router.get("/supervise-templates")
def supervise_templates(
    request: Request,
    _auth: HmacAuth,
    template_id: str | None = Query(
        None, description="boss | ops | warehouse；缺省返回全部"
    ),
) -> dict:
    if template_id is not None and template_id.strip().lower() not in SUPERVISE_TEMPLATE_IDS:
        raise HTTPException(
            status_code=400,
            detail=f"template_id must be one of {list(SUPERVISE_TEMPLATE_IDS)}",
        )
    payload = list_supervise_templates(template_id=template_id)
    if template_id and payload["count"] == 0:
        raise HTTPException(status_code=404, detail="template not found")
    return ok_response(request_id=get_request_id(request), data=payload)
