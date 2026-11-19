"""GET /api/v1/finance/monthly-gross-profit — 月度毛利粗算（HMAC）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.tenant_context import get_tenant_id
from zzgate.services.monthly_gross_profit import build_monthly_gross_profit_from_store

router = APIRouter(tags=["finance-monthly-gross-profit"])


@router.get("/finance/monthly-gross-profit")
def monthly_gross_profit(
    request: Request,
    _auth: HmacAuth,
    year: int | None = Query(None, ge=1970, le=2100, description="按年过滤"),
    month: int | None = Query(None, ge=1, le=12, description="按月过滤 1..12"),
    limit: int = Query(24, ge=1, le=120, description="最多返回月数"),
) -> dict:
    try:
        payload = build_monthly_gross_profit_from_store(
            year=year, month=month, limit=limit
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tid = get_tenant_id()
    payload["tenant_id"] = str(tid) if tid else None
    return ok_response(request_id=get_request_id(request), data=payload)
