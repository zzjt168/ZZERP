"""GET /api/v1/factory/kitting-gaps — 齐套缺口只读视图（HMAC · 包 AD）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.kitting_gaps import build_kitting_gaps_from_store
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/factory", tags=["factory-kitting-gaps"])


@router.get("/kitting-gaps")
def factory_kitting_gaps(
    request: Request,
    _auth: HmacAuth,
    wo_no: str | None = Query(None),
    product_sku: str | None = Query(None),
    short_only: bool = Query(False, description="仅返回有缺口的齐套行"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    payload = build_kitting_gaps_from_store(
        get_store(),
        wo_no=wo_no,
        product_sku=product_sku,
        short_only=short_only,
        limit=limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
