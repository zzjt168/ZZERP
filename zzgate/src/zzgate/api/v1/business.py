"""ZZAPI Business API - 核心业务接口

提供10个核心业务 API：
1. 客户查询
2. 沉睡客户查询
3. 历史订单查询
4. 商品查询
5. 库存查询
6. 价格查询
7. 利润查询
8. 经营报表查询
9. 供应商查询
10. 分类商品查询
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
import uuid

from zzgate.api.responses import ok_response, err_response, ERROR_CODE_INTERNAL_ERROR
from zzgate.repo.udm_store import MemoryUdmStore

# 创建路由器
router = APIRouter(prefix="/business", tags=["business"])


# ==================== 客户 API ====================

@router.get("/customers", summary="客户查询")
async def query_customers(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    name: Optional[str] = Query(None, description="客户名称（模糊匹配）"),
    code: Optional[str] = Query(None, description="客户编码"),
    level: Optional[str] = Query(None, description="客户等级"),
    category: Optional[str] = Query(None, description="客户分类"),
    phone: Optional[str] = Query(None, description="联系电话"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    客户查询接口
    
    支持多条件模糊查询：
    - 按名称模糊匹配
    - 按编码精确查询
    - 按等级筛选
    - 按分类筛选
    - 按电话筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if name:
            # 模糊匹配
            filters["partner_name"] = "%{name}%"
        if code:
            filters["partner_code"] = code
        if level:
            filters["level"] = level
        if category:
            filters["category"] = category
        if phone:
            filters["phone"] = phone
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchants",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_partner", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("partner_id", ""),
                "name": row.get("name", ""),
                "code": row.get("partner_code", ""),
                "level": row.get("level", ""),
                "category": row.get("category", ""),
                "contact": row.get("contact", ""),
                "phone": row.get("phone", ""),
                "email": row.get("email", ""),
                "address": row.get("address", ""),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", ""),
                "balance": row.get("balance", 0.0)
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询客户失败: {str(e)}"
        )


@router.get("/customers/sleeping", summary="沉睡客户查询")
async def query_sleeping_customers(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    days: int = Query(90, ge=30, le=365, description="超过多少天未联系视为沉睡"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    沉睡客户查询接口
    
    筛选超过指定天数未联系的客户
    - 默认90天
    - 支持30-365天范围
    """
    try:
        from datetime import datetime, timedelta
        
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        # 计算沉睡日期
        cutoff_date = datetime.now() - timedelta(days=days)
        cutoff_str = cutoff_date.strftime("%Y-%m-%d")
        
        # 查询条件：最后联系日期小于等于 cutoff_date
        filters = {
            "tenant_id": tenant_id,
            "last_contact_date": {"$lte": cutoff_str}
        }
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = MemoryUdmStore().fetch(
            entity="merchants",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = MemoryUdmStore().count(entity="md_partner", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("partner_id", ""),
                "name": row.get("name", ""),
                "code": row.get("partner_code", ""),
                "level": row.get("level", ""),
                "category": row.get("category", ""),
                "contact": row.get("contact", ""),
                "phone": row.get("phone", ""),
                "email": row.get("email", ""),
                "address": row.get("address", ""),
                "last_contact_date": row.get("last_contact_date", ""),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询沉睡客户失败: {str(e)}"
        )


# ==================== 商品 API ====================

@router.get("/products", summary="商品查询")
async def query_products(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    name: Optional[str] = Query(None, description="商品名称（模糊匹配）"),
    code: Optional[str] = Query(None, description="商品编码"),
    category: Optional[str] = Query(None, description="商品分类"),
    spec: Optional[str] = Query(None, description="规格"),
    min_price: Optional[float] = Query(None, description="最低价格"),
    max_price: Optional[float] = Query(None, description="最高价格"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    商品查询接口
    
    支持多条件模糊查询：
    - 按名称模糊匹配
    - 按编码精确查询
    - 按分类筛选
    - 按规格筛选
    - 按价格区间筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if name:
            filters["partner_name"] = "%{name}"
        if code:
            filters["partner_code"] = code
        if category:
            filters["category"] = category
        if spec:
            filters["spec"] = spec
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_products",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_product", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("product_id", ""),
                "name": row.get("name", ""),
                "code": row.get("sku_code", ""),
                "category": row.get("category", ""),
                "unit": row.get("uom", ""),
                "spec": row.get("spec", ""),
                "cost": row.get("unit_cost_fen", 0) / 100.0,  # 分转元
                "price": row.get("list_price_fen", 0) / 100.0,  # 分转元
                "stock": row.get("stock_qty", 0),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询商品失败: {str(e)}"
        )


@router.get("/products/categories", summary="分类商品查询")
async def query_products_by_category(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    category: str = Query(..., description="商品分类"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    分类商品查询接口
    
    按商品分类查询商品列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id, "category": category}
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_products",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_product", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("product_id", ""),
                "name": row.get("name", ""),
                "code": row.get("sku_code", ""),
                "category": row.get("category", ""),
                "unit": row.get("uom", ""),
                "spec": row.get("spec", ""),
                "cost": row.get("unit_cost_fen", 0) / 100.0,
                "price": row.get("list_price_fen", 0) / 100.0,
                "stock": row.get("stock_qty", 0),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询分类商品失败: {str(e)}"
        )


# ==================== 订单 API ====================

@router.get("/orders", summary="历史订单查询")
async def query_orders(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    customer_id: Optional[str] = Query(None, description="客户ID"),
    customer_name: Optional[str] = Query(None, description="客户名称"),
    status: Optional[str] = Query(None, description="订单状态"),
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    历史订单查询接口
    
    支持多条件查询：
    - 按客户ID查询
    - 按客户名称模糊查询
    - 按订单状态筛选
    - 按日期范围筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if customer_id:
            filters["customer_id"] = customer_id
        if customer_name:
            filters["customer_name"] = "%{customer_name}%"
        if status:
            filters["status"] = status
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_orders",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="doc_header", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("doc_no", ""),
                "no": row.get("doc_no", ""),
                "customer_id": row.get("partner_id", ""),
                "customer_name": row.get("partner_name", ""),
                "status": row.get("status", ""),
                "total_amount": row.get("total_amount_fen", 0) / 100.0,  # 分转元
                "discount": row.get("discount_fen", 0) / 100.0,  # 分转元
                "paid_amount": row.get("paid_amount_fen", 0) / 100.0,  # 分转元
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", ""),
                "items": row.get("items", [])
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询订单失败: {str(e)}"
        )


# ==================== 库存 API ====================

@router.get("/stocks", summary="库存查询")
async def query_stocks(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    product_id: Optional[str] = Query(None, description="商品ID"),
    product_name: Optional[str] = Query(None, description="商品名称"),
    product_code: Optional[str] = Query(None, description="商品编码"),
    warehouse_id: Optional[str] = Query(None, description="仓库ID"),
    warehouse_name: Optional[str] = Query(None, description="仓库名称"),
    min_quantity: Optional[int] = Query(None, description="最小库存"),
    max_quantity: Optional[int] = Query(None, description="最大库存"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    库存查询接口
    
    支持多条件查询：
    - 按商品ID查询
    - 按商品名称模糊查询
    - 按仓库ID查询
    - 按库存数量范围筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if product_id:
            filters["product_id"] = product_id
        if product_name:
            filters["product_name"] = "%{product_name}%"
        if product_code:
            filters["product_code"] = product_code
        if warehouse_id:
            filters["warehouse_id"] = warehouse_id
        if warehouse_name:
            filters["warehouse_name"] = "%{warehouse_name}%"
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_products",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_product", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("product_id", ""),
                "product_id": row.get("product_id", ""),
                "product_name": row.get("name", ""),
                "product_code": row.get("sku_code", ""),
                "warehouse_id": row.get("warehouse_id", ""),
                "warehouse_name": row.get("warehouse_name", ""),
                "quantity": row.get("stock_qty", 0),
                "unit": row.get("uom", ""),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询库存失败: {str(e)}"
        )


# ==================== 价格 API ====================

@router.get("/prices", summary="价格查询")
async def query_prices(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    product_id: Optional[str] = Query(None, description="商品ID"),
    product_name: Optional[str] = Query(None, description="商品名称"),
    customer_id: Optional[str] = Query(None, description="客户ID"),
    customer_name: Optional[str] = Query(None, description="客户名称"),
    min_price: Optional[float] = Query(None, description="最低价格"),
    max_price: Optional[float] = Query(None, description="最高价格"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    价格查询接口
    
    支持多条件查询：
    - 按商品ID查询
    - 按客户ID查询
    - 按价格范围筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if product_id:
            filters["product_id"] = product_id
        if product_name:
            filters["product_name"] = "%{product_name}%"
        if customer_id:
            filters["customer_id"] = customer_id
        if customer_name:
            filters["customer_name"] = "%{customer_name}%"
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_products",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_product", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("id", ""),
                "product_id": row.get("product_id", ""),
                "product_name": row.get("product_name", ""),
                "product_code": row.get("product_code", ""),
                "customer_id": row.get("customer_id", ""),
                "customer_name": row.get("customer_name", ""),
                "price": row.get("price", 0),
                "unit": row.get("unit", ""),
                "valid_from": row.get("valid_from", ""),
                "valid_to": row.get("valid_to", ""),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询价格失败: {str(e)}"
        )


# ==================== 利润 API ====================

@router.get("/profits", summary="利润查询")
async def query_profits(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    customer_id: Optional[str] = Query(None, description="客户ID"),
    customer_name: Optional[str] = Query(None, description="客户名称"),
    product_id: Optional[str] = Query(None, description="商品ID"),
    product_name: Optional[str] = Query(None, description="商品名称"),
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    利润查询接口
    
    支持多条件查询：
    - 按客户ID查询
    - 按商品ID查询
    - 按日期范围筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if customer_id:
            filters["customer_id"] = customer_id
        if customer_name:
            filters["customer_name"] = "%{customer_name}%"
        if product_id:
            filters["product_id"] = product_id
        if product_name:
            filters["product_name"] = "%{product_name}%"
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchant_orders",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="doc_header", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("id", ""),
                "order_id": row.get("order_id", ""),
                "order_no": row.get("order_no", ""),
                "customer_id": row.get("customer_id", ""),
                "customer_name": row.get("customer_name", ""),
                "product_id": row.get("product_id", ""),
                "product_name": row.get("product_name", ""),
                "product_code": row.get("product_code", ""),
                "quantity": row.get("quantity", 0),
                "cost_price": row.get("cost_price", 0),
                "sell_price": row.get("sell_price", 0),
                "total_cost": row.get("total_cost", 0),
                "total_revenue": row.get("total_revenue", 0),
                "profit": row.get("profit", 0),
                "profit_margin": row.get("profit_margin", 0),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询利润失败: {str(e)}"
        )


# ==================== 经营报表 API ====================

@router.get("/reports", summary="经营报表查询")
async def query_reports(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    category: Optional[str] = Query(None, description="报表类型"),
    title: Optional[str] = Query(None, description="报表标题"),
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    经营报表查询接口
    
    支持多条件查询：
    - 按报表类型筛选
    - 按报表标题模糊查询
    - 按日期范围筛选
    
    返回分页列表
    
    注意：内存存储不支持biz_daily实体，返回空列表
    """
    return ok_response(
        request_id=request_id or str(uuid.uuid4()),
        data={
            "total": 0,
            "page": page,
            "page_size": page_size,
            "items": []
        }
    )


@router.get("/suppliers", summary="供应商查询")
async def query_suppliers(
    request_id: str = Query("", description="请求ID"),
    tenant_id: str = Query("", description="租户ID"),
    name: Optional[str] = Query(None, description="供应商名称（模糊匹配）"),
    code: Optional[str] = Query(None, description="供应商编码"),
    category: Optional[str] = Query(None, description="供应商分类"),
    phone: Optional[str] = Query(None, description="联系电话"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数")
):
    """
    供应商查询接口
    
    支持多条件模糊查询：
    - 按名称模糊匹配
    - 按编码精确查询
    - 按分类筛选
    - 按电话筛选
    
    返回分页列表
    """
    try:
        # 生成 request_id 如果没有提供
        if not request_id:
            request_id = str(uuid.uuid4())
        
        store = MemoryUdmStore()
        
        # 构建查询条件
        filters = {"tenant_id": tenant_id}
        
        if name:
            filters["partner_name"] = "%{name}"
        if code:
            filters["partner_code"] = code
        if category:
            filters["category"] = category
        if phone:
            filters["phone"] = phone
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        # 查询数据
        data = store.fetch(
            entity="merchants",
            tenant_id=tenant_id,
            filters=filters,
            limit=page_size,
            offset=offset
        )
        
        # 计算总数
        total = store.count(entity="md_partner", tenant_id=tenant_id)
        
        # 格式化数据
        items = []
        for row in data:
            item = {
                "id": row.get("partner_id", ""),
                "name": row.get("name", ""),
                "code": row.get("partner_code", ""),
                "contact": row.get("contact", ""),
                "phone": row.get("phone", ""),
                "email": row.get("email", ""),
                "address": row.get("address", ""),
                "category": row.get("category", ""),
                "level": row.get("level", ""),
                "created_at": row.get("created_at", ""),
                "updated_at": row.get("updated_at", "")
            }
            items.append(item)
        
        return ok_response(
            request_id=request_id,
            data={
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        )
    except Exception as e:
        return err_response(
            request_id=request_id or str(uuid.uuid4()),
            code=ERROR_CODE_INTERNAL_ERROR,
            message=f"查询供应商失败: {str(e)}"
        )
