"""订单管理路由"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional, List
from pydantic import BaseModel

from zzgate.api.responses import ok_response, err_response
from zzgate.api.v1.orders.schemas import (
    OrderCreateRequest,
    OrderUpdateRequest,
    OrderResponse,
    OrderListResponse,
    OrderActionRequest,
    OrderSyncRequest,
)
from zzgate.services.direct_conn import DirectConnService, get_global_udm_store

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=OrderListResponse)
async def list_orders(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    merchant_id: Optional[int] = Query(None, description="商家ID过滤"),
    status: Optional[str] = Query(None, description="订单状态过滤"),
    date_from: Optional[str] = Query(None, description="开始日期（YYYY-MM-DD）"),
    date_to: Optional[str] = Query(None, description="结束日期（YYYY-MM-DD）"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
):
    """查询订单列表"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        orders, total = service.list_orders(
            page=page,
            page_size=page_size,
            merchant_id=merchant_id,
            status=status,
            date_from=date_from,
            date_to=date_to,
            keyword=keyword,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": orders,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1201,
            message=f"查询订单失败: {str(e)}",
        )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: int):
    """查询单个订单详情"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        order = service.get_order(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
        
        return ok_response(request_id="unknown", data=order)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1203,
            message=f"查询订单详情失败: {str(e)}",
        )


@router.post("", response_model=OrderResponse)
async def create_order(request: OrderCreateRequest = Body(...)):
    """创建订单"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        order = service.create_order(request)
        return ok_response(request_id="unknown", data=order)
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1204,
            message=f"创建订单失败: {str(e)}",
        )


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(order_id: int, request: OrderUpdateRequest = Body(...)):
    """更新订单"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        order = service.update_order(order_id, request)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
        
        return ok_response(request_id="unknown", data=order)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1205,
            message=f"更新订单失败: {str(e)}",
        )


@router.delete("/{order_id}")
async def delete_order(order_id: int):
    """删除订单"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.delete_order(order_id)
        if not result:
            raise HTTPException(status_code=404, detail="订单不存在")
        
        return ok_response(request_id="unknown", data={"message": "删除成功"})
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1206,
            message=f"删除订单失败: {str(e)}",
        )


@router.post("/{order_id}/action")
async def order_action(order_id: int, request: OrderActionRequest = Body(...)):
    """订单操作（接单/拒单）"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.handle_order_action(order_id, request.action, request.reason)
        if not result:
            raise HTTPException(status_code=404, detail="订单不存在")
        
        return ok_response(request_id="unknown", data=result)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1209,
            message=f"订单操作失败: {str(e)}",
        )


@router.post("/search")
async def search_orders(
    keyword: str = Body(..., embed=True),
    page: int = Body(1, ge=1),
    page_size: int = Body(20, ge=1, le=100),
):
    """搜索订单"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        orders, total = service.search_orders(
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": orders,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1202,
            message=f"搜索订单失败: {str(e)}",
        )


@router.post("/sync")
async def sync_order(request: OrderSyncRequest = Body(...)):
    """同步订单"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.sync_order(request)
        return ok_response(request_id="unknown", data=result)
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1210,
            message=f"同步订单失败: {str(e)}",
        )
