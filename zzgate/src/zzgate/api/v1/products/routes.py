"""商品管理路由"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional, List
from pydantic import BaseModel

from zzgate.api.responses import ok_response, err_response
from zzgate.api.v1.products.schemas import (
    ProductCreateRequest,
    ProductUpdateRequest,
    ProductResponse,
    ProductListResponse,
    ProductSyncRequest,
    ProductSyncResponse,
)
from zzgate.services.direct_conn import DirectConnService, get_global_udm_store

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=ProductListResponse)
async def list_products(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    merchant_id: Optional[int] = Query(None, description="商家ID过滤"),
    category_id: Optional[int] = Query(None, description="分类ID过滤"),
    stock_status: Optional[str] = Query(None, description="库存状态：all/low/normal"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
):
    """查询商品列表"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        products, total = service.list_products(
            page=page,
            page_size=page_size,
            merchant_id=merchant_id,
            category_id=category_id,
            stock_status=stock_status,
            keyword=keyword,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": products,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1101,
            message=f"查询商品失败: {str(e)}",
        )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: int):
    """查询单个商品详情"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        product = service.get_product(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")
        
        return ok_response(request_id="unknown", data=product)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1103,
            message=f"查询商品详情失败: {str(e)}",
        )


@router.post("", response_model=ProductResponse)
async def create_product(request: ProductCreateRequest = Body(...)):
    """创建商品"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        product = service.create_product(request)
        return ok_response(request_id="unknown", data=product)
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1104,
            message=f"创建商品失败: {str(e)}",
        )


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(product_id: int, request: ProductUpdateRequest = Body(...)):
    """更新商品"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        product = service.update_product(product_id, request)
        if not product:
            raise HTTPException(status_code=404, detail="商品不存在")
        
        return ok_response(request_id="unknown", data=product)
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1105,
            message=f"更新商品失败: {str(e)}",
        )


@router.delete("/{product_id}")
async def delete_product(product_id: int):
    """删除商品"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.delete_product(product_id)
        if not result:
            raise HTTPException(status_code=404, detail="商品不存在")
        
        return ok_response(request_id="unknown", data={"message": "删除成功"})
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1106,
            message=f"删除商品失败: {str(e)}",
        )


@router.post("/search")
async def search_products(
    keyword: str = Body(..., embed=True),
    page: int = Body(1, ge=1),
    page_size: int = Body(20, ge=1, le=100),
):
    """搜索商品"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        products, total = service.search_products(
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
        
        return ok_response(
            request_id="unknown",
            data={
                "items": products,
                "total": total,
                "page": page,
                "page_size": page_size,
            }
        )
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1107,
            message=f"搜索商品失败: {str(e)}",
        )


@router.post("/sync")
async def sync_product(request: ProductSyncRequest = Body(...)):
    """同步商品"""
    try:
        store = get_global_udm_store()
        service = DirectConnService(store)
        
        result = service.sync_product(request)
        return ok_response(request_id="unknown", data=result)
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=1108,
            message=f"同步商品失败: {str(e)}",
        )
