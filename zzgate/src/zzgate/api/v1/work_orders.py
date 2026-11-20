"""GET /api/v1/factory/work-orders — 工厂工序卡只读清单（HMAC · 包 AD）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.work_orders import VALID_WO_STATUSES, build_work_orders_from_store

router = APIRouter(prefix="/factory", tags=["factory-work-orders"])


@router.get("/work-orders")
def factory_work_orders(
    request: Request,
    _auth: HmacAuth,
    status: str | None = Query(None, description="planned|in_progress|done|hold"),
    workshop: str | None = Query(None),
    product_sku: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_WO_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of {sorted(VALID_WO_STATUSES)}",
        )
    payload = build_work_orders_from_store(
        get_store(),
        status=status,
        workshop=workshop,
        product_sku=product_sku,
        limit=limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
