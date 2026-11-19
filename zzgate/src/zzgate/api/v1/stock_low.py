"""库存低于安全线扫描 + stock.low 推送（HMAC）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store
from zzgate.services.stock_low import (
    DEFAULT_SAFETY_QTY,
    STOCK_LOW_SELECT_SQL,
    scan_and_push,
)

router = APIRouter(prefix="/ops/stock-low", tags=["ops-stock-low"])


class StockLowScanBody(BaseModel):
    tenant_id: str
    rows: list[dict[str, Any]] | None = None
    default_safety_qty: float = Field(default=DEFAULT_SAFETY_QTY, ge=0)
    push: bool = True
    batch: bool = True
    endpoint_id: str | None = None
    use_fixture: bool = False


@router.get("/sql")
def stock_low_sql_ref(request: Request, _auth: HmacAuth) -> dict:
    return ok_response(
        request_id=get_request_id(request),
        data={
            "sql": STOCK_LOW_SELECT_SQL,
            "view": "zz.v_ai_stock_low",
            "rule": "qty_on_hand < safety_qty",
        },
    )


@router.post("/scan")
def scan_stock_low(body: StockLowScanBody, request: Request, _auth: HmacAuth) -> dict:
    rt = get_ops_runtime()
    rows = body.rows
    if rows is None:
        if body.use_fixture:
            store = get_store()
            # fixture 默认无 safety_qty → 用 default_safety_qty
            rows = list(store.stock())
            # 演示：给 fixture 行补安全线（高于部分库存以便可测）
            for r in rows:
                r.setdefault("safety_qty", body.default_safety_qty)
        else:
            raise HTTPException(
                status_code=400,
                detail="rows required unless use_fixture=true",
            )
    result = scan_and_push(
        tenant_id=body.tenant_id,
        rows=rows,
        dispatcher=rt.webhooks if body.push else None,
        default_safety_qty=body.default_safety_qty,
        endpoint_id=body.endpoint_id,
        push=body.push,
        batch=body.batch,
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())


@router.get("/scan")
def scan_stock_low_get(
    request: Request,
    _auth: HmacAuth,
    tenant_id: str = Query(...),
    default_safety_qty: float = Query(default=DEFAULT_SAFETY_QTY, ge=0),
    push: bool = Query(default=False),
) -> dict:
    """只读扫描 fixture（默认不推送，避免误触）。"""
    rt = get_ops_runtime()
    store = get_store()
    rows = list(store.stock())
    for r in rows:
        r.setdefault("safety_qty", default_safety_qty)
    result = scan_and_push(
        tenant_id=tenant_id,
        rows=rows,
        dispatcher=rt.webhooks if push else None,
        default_safety_qty=default_safety_qty,
        push=push,
    )
    return ok_response(request_id=get_request_id(request), data=result.as_dict())
