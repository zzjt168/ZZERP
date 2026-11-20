"""GET /api/v1/stock/stocktake-variance — 盘点差异清单只读（HMAC · 包 Z）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.stocktake_variance import (
    VALID_STOCKTAKE_STATUSES,
    build_stocktake_variance_from_fixture,
)

router = APIRouter(tags=["stocktake-variance"])


@router.get("/stock/stocktake-variance")
def stock_stocktake_variance(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_code: str | None = Query(None),
    count_doc_no: str | None = Query(None, description="盘点单号"),
    status: str | None = Query(
        None,
        description="matched / shortage / surplus",
    ),
    include_matched: bool = Query(False, description="是否包含账实相符行"),
    limit: int = Query(200, ge=1, le=500),
) -> dict:
    if status is not None and status not in VALID_STOCKTAKE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"invalid status; expected one of {sorted(VALID_STOCKTAKE_STATUSES)}",
        )
    try:
        payload = build_stocktake_variance_from_fixture(
            sku_code=sku_code,
            warehouse_code=warehouse_code,
            count_doc_no=count_doc_no,
            include_matched=include_matched,
            status=status,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store = get_store()
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)
