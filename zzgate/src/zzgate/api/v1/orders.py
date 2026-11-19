"""GET /api/v1/orders — list / detail (HMAC); mini-program对接封装入口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["orders"])


@router.get("/orders")
def list_orders(
    request: Request,
    _auth: HmacAuth,
    doc_type: str | None = Query(None),
    partner_code: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    include_deleted: bool = Query(
        False,
        description="是否包含已软删墓碑单据；默认过滤 deleted_at",
    ),
) -> dict:
    store = get_store()
    items = store.orders(
        doc_type=doc_type,
        partner_code=partner_code,
        status=status,
        limit=limit,
        include_deleted=include_deleted,
    )
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "tenant_id": str(store.tenant_id),
            "include_deleted": include_deleted,
        },
    )


@router.get("/orders/{doc_ref}")
def get_order(
    request: Request,
    _auth: HmacAuth,
    doc_ref: str,
    include_deleted: bool = Query(False),
) -> dict:
    """订单详情：``doc_ref`` 可为 ``doc_no`` 或 ``doc_id``。"""
    store = get_store()
    order = store.order_by_ref(doc_ref, include_deleted=include_deleted)
    if order is None:
        raise HTTPException(status_code=404, detail=f"order not found: {doc_ref}")
    return ok_response(
        request_id=get_request_id(request),
        data={"order": order, "tenant_id": str(store.tenant_id)},
    )
