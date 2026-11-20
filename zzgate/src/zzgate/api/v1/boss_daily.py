"""GET /api/v1/reports/boss-daily — 老板一页经营日报（HMAC · 包 AD）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.boss_daily import (
    DEFAULT_ERP_ENTRY_SEATS_AFTER,
    DEFAULT_ERP_SEATS_BEFORE,
    DEFAULT_SEAT_PRICE_FEN_PER_YEAR,
    build_boss_daily_from_store,
)
from zzgate.services.readonly_data import get_store
from zzgate.services.seat_savings import DEFAULT_ZZ_ANNUAL_FEE_FEN

router = APIRouter(prefix="/reports", tags=["reports-boss-daily"])


@router.get("/boss-daily")
def boss_daily(
    request: Request,
    _auth: HmacAuth,
    as_of: date | None = Query(None, description="经营日 YYYY-MM-DD"),
    alert_limit: int = Query(5, ge=0, le=50),
    erp_seats_before: int = Query(DEFAULT_ERP_SEATS_BEFORE, ge=1, le=10000),
    erp_entry_seats_after: int = Query(DEFAULT_ERP_ENTRY_SEATS_AFTER, ge=1, le=100),
    seat_price_fen_per_year: int = Query(
        DEFAULT_SEAT_PRICE_FEN_PER_YEAR, ge=0, le=100_000_000
    ),
    zz_annual_fee_fen: int = Query(DEFAULT_ZZ_ANNUAL_FEE_FEN, ge=0, le=100_000_000),
) -> dict:
    payload = build_boss_daily_from_store(
        get_store(),
        as_of=as_of,
        alert_limit=alert_limit,
        erp_seats_before=erp_seats_before,
        erp_entry_seats_after=erp_entry_seats_after,
        seat_price_fen_per_year=seat_price_fen_per_year,
        zz_annual_fee_fen=zz_annual_fee_fen,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
