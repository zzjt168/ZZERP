"""商家管理路由"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional, List
from pydantic import BaseModel

from zzgate.api.responses import ok_response, err_response
from zzgate.api.v1.merchants.schemas import (
    MerchantCreateRequest,
    MerchantUpdateRequest,
    MerchantResponse,
    MerchantListResponse,
)
from zzgate.services.direct_conn import DirectConnService, get_global_udm_store

router = APIRouter(prefix="/merchants", tags=["Merchants"])


@router.get("", response_model=MerchantListResponse)
async def list_merchants(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    status: Optional[str] = Query(None, description="状态过滤"),
    category: Optional[str] = Query(None, description="分类过滤"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
):
    """查询商家列表"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        merchants, total = service.list_merchants(
            page=page,
            page_size=page_size,
            status=status,
            category=category,
            keyword=keyword,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": merchants,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1001,
            message=f"查询商家失败: {str(e)}",
        )


@router.get("/{merchant_id}", response_model=MerchantResponse)
async def get_merchant(merchant_id: int):
    """查询单个商家详情"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        merchant = service.get_merchant(merchant_id)
        if not merchant:
            raise HTTPException(status_code=404, detail="商家不存在")
        
        return ok_response(request_id="unknown", data=merchant)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1003,
            message=f"查询商家详情失败: {str(e)}",
        )


@router.post("", response_model=MerchantResponse)
async def create_merchant(request: MerchantCreateRequest = Body(...)):
    """创建商家"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        merchant = service.create_merchant(request)
        return ok_response(request_id="unknown", data=merchant)
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1004,
            message=f"创建商家失败: {str(e)}",
        )


@router.put("/{merchant_id}", response_model=MerchantResponse)
async def update_merchant(merchant_id: int, request: MerchantUpdateRequest = Body(...)):
    """更新商家"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        merchant = service.update_merchant(merchant_id, request)
        if not merchant:
            raise HTTPException(status_code=404, detail="商家不存在")
        
        return ok_response(request_id="unknown", data=merchant)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1005,
            message=f"更新商家失败: {str(e)}",
        )


@router.delete("/{merchant_id}")
async def delete_merchant(merchant_id: int):
    """删除商家"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.delete_merchant(merchant_id)
        if not result:
            raise HTTPException(status_code=404, detail="商家不存在")
        
        return ok_response(request_id="unknown", data={"message": "删除成功"})
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1006,
            message=f"删除商家失败: {str(e)}",
        )


@router.post("/search")
async def search_merchants(
    keyword: str = Body(..., embed=True),
    page: int = Body(1, ge=1),
    page_size: int = Body(20, ge=1, le=100),
):
    """搜索商家"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        merchants, total = service.search_merchants(
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": merchants,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1007,
            message=f"搜索商家失败: {str(e)}",
        )
