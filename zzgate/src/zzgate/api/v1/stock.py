"""GET /api/v1/stock — on-hand / available；``/stock/summary`` 多仓汇总（HMAC）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["stock"])


@router.get("/stock/summary")
def stock_summary(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_code: list[str] | None = Query(
        None,
        description="可重复；限定参与汇总的仓库编码",
    ),
) -> dict:
    """多仓库存汇总：按 SKU 合计各仓 on-hand / available / reserved。"""
    store = get_store()
    items = store.stock_summary(sku_code=sku_code, warehouse_codes=warehouse_code)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "tenant_id": str(store.tenant_id),
            "sku_filter": sku_code,
            "warehouse_filter": list(warehouse_code) if warehouse_code else None,
        },
    )


@router.get("/stock")
def list_stock(
    request: Request,
    _auth: HmacAuth,
    sku_code: str | None = Query(None),
    warehouse_code: str | None = Query(None),
) -> dict:
    store = get_store()
    items = store.stock(sku_code=sku_code, warehouse_code=warehouse_code)
    return ok_response(
        request_id=get_request_id(request),
        data={"items": items, "count": len(items), "tenant_id": str(store.tenant_id)},
    )
