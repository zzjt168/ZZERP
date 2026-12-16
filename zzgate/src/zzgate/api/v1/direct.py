"""ZZ Direct 商家直连 API v1

商家直连中心 API，支持：
- 商家管理（创建、查询、更新、删除）
- 商品目录管理（查询、搜索、同步）
- 订单管理（创建、查询、更新、接单）
- AI能力（商品描述生成、订单摘要、营销文案）
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Body, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from typing_extensions import Annotated
import uuid
from datetime import datetime

from zzgate.api.middleware import get_request_id
from zzgate.api.responses import (
    ok_response,
    err_response,
    ERROR_CODE_MERCHANT_LIST_ERROR,
    ERROR_CODE_MERCHANT_NOT_FOUND,
    ERROR_CODE_MERCHANT_GET_ERROR,
    ERROR_CODE_MERCHANT_CREATE_ERROR,
    ERROR_CODE_MERCHANT_UPDATE_ERROR,
    ERROR_CODE_MERCHANT_DELETE_ERROR,
    ERROR_CODE_MERCHANT_SEARCH_ERROR,
    ERROR_CODE_PRODUCT_LIST_ERROR,
    ERROR_CODE_PRODUCT_NOT_FOUND,
    ERROR_CODE_PRODUCT_GET_ERROR,
    ERROR_CODE_PRODUCT_CREATE_ERROR,
    ERROR_CODE_PRODUCT_UPDATE_ERROR,
    ERROR_CODE_PRODUCT_DELETE_ERROR,
    ERROR_CODE_PRODUCT_SEARCH_ERROR,
    ERROR_CODE_ORDER_LIST_ERROR,
    ERROR_CODE_ORDER_NOT_FOUND,
    ERROR_CODE_ORDER_GET_ERROR,
    ERROR_CODE_ORDER_CREATE_ERROR,
    ERROR_CODE_ORDER_UPDATE_ERROR,
    ERROR_CODE_ORDER_DELETE_ERROR,
    ERROR_CODE_ORDER_SEARCH_ERROR,
    ERROR_CODE_AI_CONFIG_ERROR,
)
from zzgate.services.direct_conn import (
    DirectConnService,
    Merchant,
    Product,
    Order,
)

router = APIRouter(prefix="/direct/v1", tags=["direct"])

# ========== Pydantic 模型 ==========

class MerchantCreate(BaseModel):
    merchant_name: str = Field(..., description="商家名称")
    category: str = Field("", description="商家分类（餐饮/零售/服务/工业等）")
    contact_person: str = Field("", description="联系人")
    phone: str = Field("", description="联系电话")
    email: str = Field("", description="邮箱")
    address: str = Field("", description="详细地址")
    longitude: Optional[float] = Field(None, description="经度")
    latitude: Optional[float] = Field(None, description="纬度")
    level: str = Field("basic", description="商家等级（basic/pro/enterprise）")
    status: str = Field("active", description="状态（active/suspended/inactive）")
    ai_enabled: bool = Field(False, description="是否启用AI能力")
    ai_model: str = Field("qwen", description="AI模型选择")
    auto_accept_orders: bool = Field(True, description="自动接单")
    auto_reply_enabled: bool = Field(False, description="自动回复")
    payment_methods: List[str] = Field(default_factory=list, description="支付方式")
    wechat_mp_id: str = Field("", description="微信公众号")
    alipay_app_id: str = Field("", description="支付宝应用ID")
    qianwen_api_key: str = Field("", description="千问API密钥")
    ai_config: Dict[str, Any] = Field(default_factory=dict, description="AI配置")


class MerchantUpdate(BaseModel):
    merchant_name: Optional[str] = Field(None, description="商家名称")
    category: Optional[str] = Field(None, description="商家分类")
    contact_person: Optional[str] = Field(None, description="联系人")
    phone: Optional[str] = Field(None, description="联系电话")
    email: Optional[str] = Field(None, description="邮箱")
    address: Optional[str] = Field(None, description="详细地址")
    longitude: Optional[float] = Field(None, description="经度")
    latitude: Optional[float] = Field(None, description="纬度")
    level: Optional[str] = Field(None, description="商家等级")
    status: Optional[str] = Field(None, description="状态")
    ai_enabled: Optional[bool] = Field(None, description="是否启用AI能力")
    ai_model: Optional[str] = Field(None, description="AI模型")
    auto_accept_orders: Optional[bool] = Field(None, description="自动接单")
    auto_reply_enabled: Optional[bool] = Field(None, description="自动回复")
    payment_methods: Optional[List[str]] = Field(None, description="支付方式")
    wechat_mp_id: Optional[str] = Field(None, description="微信公众号")
    alipay_app_id: Optional[str] = Field(None, description="支付宝应用ID")
    qianwen_api_key: Optional[str] = Field(None, description="千问API密钥")
    ai_config: Optional[Dict[str, Any]] = Field(None, description="AI配置")


class ProductCreate(BaseModel):
    merchant_id: int = Field(..., description="商家ID")
    product_code: str = Field(..., description="商品编码")
    product_name: str = Field(..., description="商品名称")
    category_id: int = Field(0, description="商品分类ID")
    category_path: str = Field("", description="商品分类路径")
    description: str = Field("", description="商品描述")
    short_description: str = Field("", description="短描述")
    main_image_url: str = Field("", description="主图URL")
    images: List[str] = Field(default_factory=list, description="多图")
    unit: str = Field("件", description="单位")
    original_price: int = Field(..., description="原价（分）")
    discounted_price: Optional[int] = Field(None, description="折后价（分）")
    min_order_qty: int = Field(1, description="最小起订量")
    stock_qty: int = Field(0, description="库存数量")
    safety_stock: int = Field(10, description="安全库存")
    has_delivery: bool = Field(True, description="是否支持配送")
    delivery_fee: int = Field(0, description="配送费（分）")
    delivery_time: str = Field("", description="配送时间")
    has_pickup: bool = Field(False, description="是否支持自提")
    pickup_location: str = Field("", description="自提点")
    display_order: int = Field(0, description="显示顺序")
    is_popular: bool = Field(False, description="是否热门")
    is_recommend: bool = Field(False, description="是否推荐")
    is_new: bool = Field(False, description="是否新品")
    status: str = Field("active", description="状态")
    approved: bool = Field(False, description="是否审核通过")
    ai_generate_desc: bool = Field(False, description="是否AI生成描述")


class ProductUpdate(BaseModel):
    product_name: Optional[str] = Field(None, description="商品名称")
    category_id: Optional[int] = Field(None, description="商品分类ID")
    category_path: Optional[str] = Field(None, description="商品分类路径")
    description: Optional[str] = Field(None, description="商品描述")
    short_description: Optional[str] = Field(None, description="短描述")
    main_image_url: Optional[str] = Field(None, description="主图URL")
    images: Optional[List[str]] = Field(None, description="多图")
    unit: Optional[str] = Field(None, description="单位")
    original_price: Optional[int] = Field(None, description="原价（分）")
    discounted_price: Optional[int] = Field(None, description="折后价（分）")
    min_order_qty: Optional[int] = Field(None, description="最小起订量")
    stock_qty: Optional[int] = Field(None, description="库存数量")
    safety_stock: Optional[int] = Field(None, description="安全库存")
    has_delivery: Optional[bool] = Field(None, description="是否支持配送")
    delivery_fee: Optional[int] = Field(None, description="配送费（分）")
    delivery_time: Optional[str] = Field(None, description="配送时间")
    has_pickup: Optional[bool] = Field(None, description="是否支持自提")
    pickup_location: Optional[str] = Field(None, description="自提点")
    display_order: Optional[int] = Field(None, description="显示顺序")
    is_popular: Optional[bool] = Field(None, description="是否热门")
    is_recommend: Optional[bool] = Field(None, description="是否推荐")
    is_new: Optional[bool] = Field(None, description="是否新品")
    status: Optional[str] = Field(None, description="状态")
    approved: Optional[bool] = Field(None, description="是否审核通过")


class OrderCreate(BaseModel):
    merchant_id: int = Field(..., description="商家ID")
    customer_id: int = Field(0, description="客户ID")
    order_type: str = Field("online", description="订单类型（online/offline/phone）")
    order_channel: str = Field("wechat", description="订单渠道（wechat/alipay/qianwen/custom）")
    order_source: str = Field("", description="订单来源")
    customer_name: str = Field("", description="客户姓名")
    customer_phone: str = Field("", description="客户电话")
    customer_address: str = Field("", description="收货地址")
    customer_note: str = Field("", description="客户备注")
    items: List[Dict[str, Any]] = Field(default_factory=list, description="商品明细")
    discount_amount: int = Field(0, description="优惠金额（分）")
    delivery_fee: int = Field(0, description="配送费（分）")
    tax_amount: int = Field(0, description="税额（分）")
    total_amount: int = Field(0, description="订单总金额（分）")
    payment_method: str = Field("", description="支付方式")
    logistics_company: str = Field("", description="物流公司")
    logistics_no: str = Field("", description="物流单号")
    ai_enabled: bool = Field(False, description="是否启用AI")
    auto_accept: bool = Field(False, description="自动接单")


class OrderUpdate(BaseModel):
    customer_name: Optional[str] = Field(None, description="客户姓名")
    customer_phone: Optional[str] = Field(None, description="客户电话")
    customer_address: Optional[str] = Field(None, description="收货地址")
    customer_note: Optional[str] = Field(None, description="客户备注")
    items: Optional[List[Dict[str, Any]]] = Field(None, description="商品明细")
    discount_amount: Optional[int] = Field(None, description="优惠金额")
    delivery_fee: Optional[int] = Field(None, description="配送费")
    tax_amount: Optional[int] = Field(None, description="税额")
    total_amount: Optional[int] = Field(None, description="订单总金额")
    payment_method: Optional[str] = Field(None, description="支付方式")
    logistics_company: Optional[str] = Field(None, description="物流公司")
    logistics_no: Optional[str] = Field(None, description="物流单号")


class SearchQuery(BaseModel):
    query: str = Field(..., description="搜索关键词")
    category: str = Field("", description="分类筛选")
    level: str = Field("", description="商家等级筛选")


class ListResponse(BaseModel):
    total: int = Field(0, description="总记录数")
    limit: int = Field(20, description="每页数量")
    offset: int = Field(0, description="偏移量")
    data: List[Dict[str, Any]] = Field(default_factory=list, description="数据列表")


# ========== 商家管理 API ==========

@router.get("/merchants")
async def list_merchants(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    category: str = Query("", description="商家分类"),
    level: str = Query("", description="商家等级"),
    status: str = Query("", description="商家状态"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """商家列表（支持AI自然语言筛选）"""
    try:
        service = DirectConnService()
        merchants = await service.merchant_store.list(
            tenant_id=tenant_id,
            category=category,
            level=level,
            status=status,
            limit=limit,
            offset=offset,
        )
        return ok_response(
            request_id=request_id,
            data={
                "total": len(merchants),
                "limit": limit,
                "offset": offset,
                "data": [m.__dict__ for m in merchants],
            },
        )
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_LIST_ERROR,
            message=str(e),
        )


@router.get("/merchants/{merchant_id}")
async def get_merchant(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Path(..., description="商家ID"),
):
    """商家详情"""
    try:
        service = DirectConnService()
        merchant = await service.merchant_store.get_by_id(tenant_id, merchant_id)
        if not merchant:
            return err_response(
                request_id=request_id,
                code=ERROR_CODE_MERCHANT_NOT_FOUND,
                message="商家不存在",
            )
        return ok_response(request_id=request_id, data=merchant.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_GET_ERROR,
            message=str(e),
        )


@router.post("/merchants")
async def create_merchant(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    data: MerchantCreate = Body(...),
):
    """创建商家（AI建店）"""
    try:
        service = DirectConnService()
        merchant = await service.create_merchant(
            tenant_id=tenant_id,
            data=data.model_dump(),
        )
        return ok_response(request_id=request_id, data=merchant.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_CREATE_ERROR,
            message=str(e),
        )


@router.put("/merchants/{merchant_id}")
async def update_merchant(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Path(..., description="商家ID"),
    data: MerchantUpdate = Body(...),
):
    """更新商家"""
    try:
        service = DirectConnService()
        merchant = await service.merchant_store.update(
            tenant_id=tenant_id,
            merchant_id=merchant_id,
            data=data.model_dump(exclude_unset=True),
        )
        if not merchant:
            return err_response(
                request_id=request_id,
                code=ERROR_CODE_MERCHANT_NOT_FOUND,
                message="商家不存在",
            )
        return ok_response(request_id=request_id, data=merchant.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_UPDATE_ERROR,
            message=str(e),
        )


@router.delete("/merchants/{merchant_id}")
async def delete_merchant(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Path(..., description="商家ID"),
):
    """删除商家（软删）"""
    try:
        service = DirectConnService()
        success = await service.merchant_store.delete(tenant_id, merchant_id)
        if not success:
            return err_response(
                request_id=request_id,
                code=ERROR_CODE_MERCHANT_NOT_FOUND,
                message="商家不存在",
            )
        return ok_response(request_id=request_id, data={"deleted": True})
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_DELETE_ERROR,
            message=str(e),
        )


@router.post("/merchants/search")
async def search_merchants(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    query: SearchQuery = Body(...),
):
    """AI语义搜索商家"""
    try:
        service = DirectConnService()
        merchants = await service.search_merchants(
            tenant_id=tenant_id,
            query=query.query,
            category=query.category,
            level=query.level,
        )
        return ok_response(
            request_id=request_id,
            data={
                "total": len(merchants),
                "data": [m.__dict__ for m in merchants],
            },
        )
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_MERCHANT_SEARCH_ERROR,
            message=str(e),
        )


# ========== 商品目录 API ==========

@router.get("/products", response_model=ListResponse)
async def list_products(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Query(0, description="商家ID"),
    category: str = Query("", description="商品分类"),
    status: str = Query("", description="商品状态"),
    is_recommend: bool = Query(False, description="是否推荐"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """商品列表"""
    try:
        service = DirectConnService()
        products = await service.product_store.list(
            tenant_id=tenant_id,
            merchant_id=merchant_id,
            category=category,
            status=status,
            is_recommend=is_recommend,
            limit=limit,
            offset=offset,
        )
        return ok_response(
            request_id=request_id,
            data={
                "total": len(products),
                "limit": limit,
                "offset": offset,
                "data": [p.__dict__ for p in products],
            },
        )
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_LIST_ERROR,
            message=str(e),
        )


@router.get("/products/{product_id}")
async def get_product(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    product_id: int = Path(..., description="商品ID"),
):
    """商品详情"""
    try:
        service = DirectConnService()
        product = await service.product_store.get_by_id(tenant_id, product_id)
        if not product:
            return err_response(request_id=request_id, code="PRODUCT_NOT_FOUND", message="商品不存在")
        return ok_response(request_id=request_id, data=product.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_GET_ERROR,
            message=str(e),
        )


@router.post("/products")
async def create_product(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    data: ProductCreate = Body(...),
):
    """创建商品（AI生成商品描述）"""
    try:
        service = DirectConnService()
        product = await service.create_product(
            tenant_id=tenant_id,
            data=data.model_dump(),
        )
        return ok_response(request_id=request_id, data=product.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_CREATE_ERROR,
            message=str(e),
        )


@router.put("/products/{product_id}")
async def update_product(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    product_id: int = Path(..., description="商品ID"),
    data: ProductUpdate = Body(...),
):
    """更新商品"""
    try:
        service = DirectConnService()
        product = await service.product_store.update(
            tenant_id=tenant_id,
            product_id=product_id,
            data=data.model_dump(exclude_unset=True),
        )
        if not product:
            return err_response(request_id=request_id, code="PRODUCT_NOT_FOUND", message="商品不存在")
        return ok_response(request_id=request_id, data=product.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_UPDATE_ERROR,
            message=str(e),
        )


@router.delete("/products/{product_id}")
async def delete_product(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    product_id: int = Path(..., description="商品ID"),
):
    """删除商品（软删）"""
    try:
        service = DirectConnService()
        success = await service.product_store.delete(tenant_id, product_id)
        if not success:
            return err_response(request_id=request_id, code="PRODUCT_NOT_FOUND", message="商品不存在")
        return ok_response(request_id=request_id, data={"deleted": True})
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_DELETE_ERROR,
            message=str(e),
        )


@router.post("/products/search")
async def search_products(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Query(..., description="商家ID"),
    query: str = Query(..., description="搜索关键词"),
):
    """AI语义搜索商品"""
    try:
        # TODO: 实现AI语义搜索
        service = DirectConnService()
        products = await service.product_store.list(
            tenant_id=tenant_id,
            merchant_id=merchant_id,
        )
        
        # 简单关键词匹配
        query_lower = query.lower()
        filtered = [
            p for p in products
            if query_lower in p.product_name.lower()
            or query_lower in p.description.lower()
            or query_lower in p.category_path.lower()
        ]
        
        return ok_response(
            request_id=request_id,
            data={
                "total": len(filtered),
                "data": [p.__dict__ for p in filtered],
            },
        )
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_PRODUCT_SEARCH_ERROR,
            message=str(e),
        )


# ========== 订单管理 API ==========

@router.get("/orders", response_model=ListResponse)
async def list_orders(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Query(0, description="商家ID"),
    customer_id: int = Query(0, description="客户ID"),
    status: str = Query("", description="订单状态"),
    order_channel: str = Query("", description="订单渠道"),
    date_from: str = Query("", description="开始日期"),
    date_to: str = Query("", description="结束日期"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """订单列表"""
    try:
        service = DirectConnService()
        orders = await service.order_store.list(
            tenant_id=tenant_id,
            merchant_id=merchant_id,
            customer_id=customer_id,
            status=status,
            order_channel=order_channel,
        )
        return ok_response(
            request_id=request_id,
            data={
                "total": len(orders),
                "limit": limit,
                "offset": offset,
                "data": [o.__dict__ for o in orders],
            },
        )
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_LIST_ERROR,
            message=str(e),
        )


@router.get("/orders/{order_id}")
async def get_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Path(..., description="订单ID"),
):
    """订单详情"""
    try:
        service = DirectConnService()
        order = await service.order_store.get_by_id(tenant_id, order_id)
        if not order:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        return ok_response(request_id=request_id, data=order.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_GET_ERROR,
            message=str(e),
        )


@router.post("/orders")
async def create_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    data: OrderCreate = Body(...),
):
    """创建订单（AI自动下单）"""
    try:
        service = DirectConnService()
        order = await service.create_order(
            tenant_id=tenant_id,
            data=data.model_dump(),
        )
        return ok_response(request_id=request_id, data=order.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_CREATE_ERROR,
            message=str(e),
        )


@router.put("/orders/{order_id}")
async def update_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Path(..., description="订单ID"),
    data: OrderUpdate = Body(...),
):
    """更新订单"""
    try:
        service = DirectConnService()
        order = await service.order_store.update(
            tenant_id=tenant_id,
            order_id=order_id,
            data=data.model_dump(exclude_unset=True),
        )
        if not order:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        return ok_response(request_id=request_id, data=order.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_UPDATE_ERROR,
            message=str(e),
        )


@router.delete("/orders/{order_id}")
async def delete_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Path(..., description="订单ID"),
):
    """删除订单（软删）"""
    try:
        service = DirectConnService()
        success = await service.order_store.delete(tenant_id, order_id)
        if not success:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        return ok_response(request_id=request_id, data={"deleted": True})
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_DELETE_ERROR,
            message=str(e),
        )


@router.post("/orders/{order_id}/confirm")
async def confirm_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Path(..., description="订单ID"),
):
    """确认订单（AI自动接单）"""
    try:
        service = DirectConnService()
        order = await service.order_store.get_by_id(tenant_id, order_id)
        if not order:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        
        # AI自动接单
        order.status = "confirmed"
        order.confirm_at = datetime.now()
        order.confirmed_by = "AI-Agent"
        
        await service.order_store.update(tenant_id, order_id, order.__dict__)
        
        return ok_response(request_id=request_id, data=order.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_DELETE_ERROR,
            message=str(e),
        )


@router.post("/orders/{order_id}/deliver")
async def deliver_order(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Path(..., description="订单ID"),
    data: Dict[str, Any] = Body(...),
):
    """发货"""
    try:
        service = DirectConnService()
        order = await service.order_store.get_by_id(tenant_id, order_id)
        if not order:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        
        # 更新发货信息
        order.status = "delivering"
        order.deliver_at = datetime.now()
        order.completed_by = data.get("delivered_by", "AI-Agent")
        order.logistics_company = data.get("logistics_company", "")
        order.logistics_no = data.get("logistics_no", "")
        order.estimated_delivery_at = data.get("estimated_delivery_at")
        
        await service.order_store.update(tenant_id, order_id, order.__dict__)
        
        return ok_response(request_id=request_id, data=order.__dict__)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_ORDER_DELETE_ERROR,
            message=str(e),
        )


# ========== AI能力 API ==========

@router.post("/ai/generate-product-desc")
async def generate_product_desc(
    request_id: str = "",
    product_name: str = Query(..., description="商品名称"),
    category: str = Query("", description="商品分类"),
    ingredients: str = Query("", description="主要原料"),
    model: str = Query("qwen", description="AI模型"),
):
    """AI生成商品描述"""
    try:
        service = DirectConnService()
        desc = await service._ai_generate_product_desc(product_name, category, ingredients)
        return ok_response(request_id=request_id, data={"description": desc})
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_AI_CONFIG_ERROR,
            message=str(e),
        )


@router.post("/ai/generate-order-summary")
async def generate_order_summary(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    order_id: int = Query(..., description="订单ID"),
):
    """AI生成订单摘要"""
    try:
        service = DirectConnService()
        order = await service.order_store.get_by_id(tenant_id, order_id)
        if not order:
            return err_response(request_id=request_id, code="ORDER_NOT_FOUND", message="订单不存在")
        
        # TODO: 调用AI生成订单摘要
        summary = f"客户 {order.customer_name} 订购 {order.items_count} 件商品，总金额 {order.total_amount / 100} 元..."
        
        order.ai_order_summary = summary
        await service.order_store.update(tenant_id, order_id, order.__dict__)
        
        return ok_response(request_id=request_id, data={"order_summary": summary})
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_AI_CONFIG_ERROR,
            message=str(e),
        )


@router.post("/ai/generate-marketing")
async def generate_marketing_content(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Query(..., description="商家ID"),
    campaign_type: str = Query("promotion", description="营销类型"),
    target_audience: str = Query("", description="目标人群"),
    platform: str = Query("wechat", description="平台"),
):
    """AI营销文案生成"""
    try:
        # TODO: 调用AI生成营销文案
        content = f"【{campaign_type}】针对{target_audience}群体，为您推荐优质商家..."
        
        return ok_response(request_id=request_id, data={
            "marketing_content": content,
            "campaign_type": campaign_type,
            "target_audience": target_audience,
            "platform": platform,
        })
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_AI_CONFIG_ERROR,
            message=str(e),
        )


@router.post("/ai/generate-finance-report")
async def generate_finance_report(
    request_id: str = "",
    tenant_id: str = Query("", description="租户ID"),
    merchant_id: int = Query(..., description="商家ID"),
    date_from: str = Query(..., description="开始日期"),
    date_to: str = Query(..., description="结束日期"),
    report_type: str = Query("daily-sales", description="报表类型"),
):
    """AI财务分析"""
    try:
        # TODO: 调用AI生成财务分析报告
        report = {
            "merchant_id": merchant_id,
            "date_from": date_from,
            "date_to": date_to,
            "report_type": report_type,
            "summary": f"期间 {date_from} 至 {date_to}，商家经营情况分析...",
            "metrics": {
                "total_orders": 0,
                "total_revenue": 0,
                "avg_order_value": 0,
                "growth_rate": 0,
            },
        }
        
        return ok_response(request_id=request_id, data=report)
    except Exception as e:
        return err_response(
            request_id=request_id,
            code=ERROR_CODE_AI_CONFIG_ERROR,
            message=str(e),
        )


@router.get("/health")
async def direct_health(
    request_id: str = "",
):
    """健康检查"""
    return ok_response(request_id=request_id, data={
        "service": "zz-direct",
        "status": "healthy",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
    })
