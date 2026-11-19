"""GET /api/v1/orders — list / detail / attachments 元数据（HMAC）；小程序对接封装入口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.doc_attachments import (
    attachments_from_order,
    list_attachment_index,
)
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


@router.get("/orders/attachments")
def list_order_attachments(
    request: Request,
    _auth: HmacAuth,
    doc_no: str | None = Query(None),
    partner_code: str | None = Query(None),
    has_waybill: bool | None = Query(
        None,
        description="True=仅有运单号；False=仅无运单号",
    ),
    limit: int = Query(100, ge=1, le=500),
    include_deleted: bool = Query(False),
) -> dict:
    """单据附件元数据索引（运单号 / 文件名）；无二进制。"""
    store = get_store()
    payload = list_attachment_index(
        store.orders(limit=500, include_deleted=include_deleted),
        doc_no=doc_no,
        partner_code=partner_code,
        has_waybill=has_waybill,
        limit=limit,
    )
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/orders/{doc_ref}/attachments")
def get_order_attachments(
    request: Request,
    _auth: HmacAuth,
    doc_ref: str,
    include_deleted: bool = Query(False),
) -> dict:
    """单笔单据附件元数据（运单号 / 文件名 / size；无 content）。"""
    store = get_store()
    order = store.order_by_ref(doc_ref, include_deleted=include_deleted)
    if order is None:
        raise HTTPException(status_code=404, detail=f"order not found: {doc_ref}")
    payload = attachments_from_order(order)
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)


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
