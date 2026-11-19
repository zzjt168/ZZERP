"""GET /api/v1/fulfillment/today-queue — 当日待发货/待开单队列（HMAC · 包 W）。"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.fulfillment_queue import (
    VALID_QUEUE_KINDS,
    build_fulfillment_queue,
)
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["fulfillment-queue"])


@router.get("/fulfillment/today-queue")
def today_fulfillment_queue(
    request: Request,
    _auth: HmacAuth,
    as_of: date | None = Query(
        None,
        description="业务日 YYYY-MM-DD；默认取 fixture finance.as_of_date",
    ),
    queue: str | None = Query(
        None,
        description="pending_bill | pending_ship；默认两者",
    ),
    partner_code: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    if queue is not None and queue not in VALID_QUEUE_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"invalid queue; expected one of {sorted(VALID_QUEUE_KINDS)}",
        )
    store = get_store()
    effective = as_of
    if effective is None:
        raw = (store.finance() or {}).get("as_of_date")
        if raw:
            effective = date.fromisoformat(str(raw)[:10])
        else:
            effective = date.today()
    try:
        payload = build_fulfillment_queue(
            store.orders(limit=500),
            as_of=effective,
            queue=queue,
            partner_code=partner_code,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)
