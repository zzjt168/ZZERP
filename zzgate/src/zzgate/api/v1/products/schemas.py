"""商品数据模型和 Pydantic Schema"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ProductBase(BaseModel):
    """商品基础模型"""
    tenant_id: str = Field("", description="租户ID")
    merchant_id: int = Field(0, description="商家ID")
    product_code: str = Field("", description="商品编码")
    product_name: str = Field("", description="商品名称")
    category_id: int = Field(0, description="分类ID")
    category_path: str = Field("", description="分类路径")
    description: str = Field("", description="商品描述")
    short_description: str = Field("", description="短描述")
    main_image_url: str = Field("", description="主图URL")
    images: List[str] = Field(default_factory=list, description="图片列表")
    unit: str = Field("件", description="单位")
    original_price: int = Field(0, description="原价")
    discounted_price: int = Field(0, description="折扣价")
    min_order_qty: int = Field(1, description="最小订购量")
    stock_qty: int = Field(0, description="库存数量")
    safety_stock: int = Field(10, description="安全库存")
    has_delivery: bool = Field(True, description="是否有配送")
    delivery_fee: int = Field(0, description="配送费")


class ProductCreateRequest(ProductBase):
    """创建商品请求"""
    pass


class ProductUpdateRequest(ProductBase):
    """更新商品请求"""
    id: int = Field(..., description="商品ID")


class ProductResponse(ProductBase):
    """商品响应模型"""
    id: int
    creator_id: int = Field(0, description="创建人ID")
    created_at: Optional[datetime] = Field(None, description="创建时间")
    updated_at: Optional[datetime] = Field(None, description="更新时间")
    deleted_at: Optional[datetime] = Field(None, description="删除时间")
    sync_status: str = Field("pending", description="同步状态：pending/success/failed")
    sync_error: Optional[str] = Field(None, description="同步错误信息")
    extra_data: Dict[str, Any] = Field(default_factory=dict, description="扩展数据")

    class Config:
        from_attributes = True


class ProductListResponse(BaseModel):
    """商品列表响应"""
    items: List[ProductResponse] = Field(default_factory=list, description="商品列表")
    total: int = Field(0, description="总数")
    page: int = Field(1, description="页码")
    page_size: int = Field(20, description="每页数量")


class ProductSyncRequest(BaseModel):
    """商品同步请求"""
    merchant_id: int = Field(..., description="商家ID")
    product_code: str = Field(..., description="商品编码")
    sync_type: str = Field("full", description="同步类型：full/partial")


class ProductSyncResponse(BaseModel):
    """商品同步响应"""
    success: bool = Field(False, description="是否成功")
    product_id: Optional[int] = Field(None, description="商品ID")
    sync_log: str = Field("", description="同步日志")
