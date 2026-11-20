"""GET /api/v1/ops/seat-savings — ERP 席位降本估算报告（HMAC · 包 AB）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.seat_savings import (
    DEFAULT_FRONTLINE_SEATS,
    DEFAULT_ORIGINAL_SEATS,
    DEFAULT_SEAT_ANNUAL_FEN,
    DEFAULT_ZZ_ANNUAL_FEE_FEN,
    build_seat_savings,
)

router = APIRouter(prefix="/ops", tags=["ops-seat-savings"])


@router.get("/seat-savings")
def seat_savings(
    request: Request,
    auth: HmacAuth,
    original_seats: int = Query(
        DEFAULT_ORIGINAL_SEATS,
        ge=1,
        le=10000,
        description="原方案 ERP 席位数（估算）",
    ),
    frontline_seats: int = Query(
        DEFAULT_FRONTLINE_SEATS,
        ge=1,
        le=100,
        description="一线录入席位数（建议 1–3）",
    ),
    seat_annual_price_fen: int = Query(
        DEFAULT_SEAT_ANNUAL_FEN,
        ge=0,
        description="单席年单价（分）",
    ),
    zz_annual_fee_fen: int = Query(
        DEFAULT_ZZ_ANNUAL_FEE_FEN,
        ge=0,
        description="泽众年费（分）",
    ),
) -> dict:
    """原 N 席 vs 一线少量录入 + 泽众监管 · 降本估算（非计费 API）。"""
    try:
        report = build_seat_savings(
            original_seats=original_seats,
            frontline_seats=frontline_seats,
            seat_annual_price_fen=seat_annual_price_fen,
            zz_annual_fee_fen=zz_annual_fee_fen,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = report.as_dict()
    data["tenant_id"] = str(auth.tenant_id)
    return ok_response(request_id=get_request_id(request), data=data)
