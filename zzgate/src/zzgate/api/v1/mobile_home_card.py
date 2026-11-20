"""GET /api/v1/mobile/home-card — 移动端经营首页包（HMAC · 包 AA）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.mobile_home_card import build_mobile_home_card_from_store
from zzgate.services.readonly_data import get_store

router = APIRouter(prefix="/mobile", tags=["mobile-home"])


@router.get("/home-card")
def mobile_home_card(
    request: Request,
    _auth: HmacAuth,
    as_of: date | None = Query(
        None,
        description="经营日 YYYY-MM-DD；默认 finance.as_of_date",
    ),
    alert_limit: int = Query(5, ge=0, le=50),
) -> dict:
    """一张卡：销 / 收 / 欠 / 库存告警。"""
    store = get_store()
    payload = build_mobile_home_card_from_store(
        store,
        as_of=as_of,
        alert_limit=alert_limit,
    )
    return ok_response(request_id=get_request_id(request), data=payload)
