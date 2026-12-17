"""订单数据模型和 Pydantic Schema"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class OrderItem(BaseModel):
    """订单项"""
    id: int = Field(0, description="订单项ID")
    product_id: int = Field(0, description="商品ID")
    product_code: str = Field("", description="商品编码")
    product_name: str = Field("", description="商品名称")
    quantity: int = Field(1, description="数量")
    unit_price: int = Field(0, description="单价")
    total_price: int = Field(0, description="总价")
    extra_data: Dict[str, Any] = Field(default_factory=dict, description="扩展数据")


class OrderBase(BaseModel):
    """订单基础模型"""
    tenant_id: str = Field("", description="租户ID")
    merchant_id: int = Field(0, description="商家ID")
    order_no: str = Field("", description="订单编号")
    customer_name: str = Field("", description="客户名称")
    customer_phone: str = Field("", description="客户电话")
    customer_address: str = Field("", description="客户地址")
    total_amount: int = Field(0, description="订单总金额")
    discount_amount: int = Field(0, description="折扣金额")
    final_amount: int = Field(0, description="实付金额")
    payment_method: str = Field("", description="支付方式")
    status: str = Field("pending", description="订单状态：pending/confirmed/rejected/completed/cancelled")
    items: List[OrderItem] = Field(default_factory=list, description="订单项列表")
    delivery_address: str = Field("", description="配送地址")
    delivery_time: Optional[datetime] = Field(None, description="配送时间")
    special_request: str = Field("", description="特殊要求")


class OrderCreateRequest(OrderBase):
    """创建订单请求"""
    pass


class OrderUpdateRequest(OrderBase):
    """更新订单请求"""
    id: int = Field(..., description="订单ID")


class OrderResponse(OrderBase):
    """订单响应模型"""
    id: int
    creator_id: int = Field(0, description="创建人ID")
    created_at: Optional[datetime] = Field(None, description="创建时间")
    updated_at: Optional[datetime] = Field(None, description="更新时间")
    confirmed_at: Optional[datetime] = Field(None, description="确认时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    cancelled_at: Optional[datetime] = Field(None, description="取消时间")
    sync_status: str = Field("pending", description="同步状态：pending/success/failed")
    sync_error: Optional[str] = Field(None, description="同步错误信息")
    extra_data: Dict[str, Any] = Field(default_factory=dict, description="扩展数据")

    class Config:
        from_attributes = True


class OrderListResponse(BaseModel):
    """订单列表响应"""
    items: List[OrderResponse] = Field(default_factory=list, description="订单列表")
    total: int = Field(0, description="总数")
    page: int = Field(1, description="页码")
    page_size: int = Field(20, description="每页数量")


class OrderActionRequest(BaseModel):
    """订单操作请求"""
    action: str = Field(..., description="操作类型：confirm/reject")
    reason: Optional[str] = Field(None, description="操作原因")


class OrderSyncRequest(BaseModel):
    """订单同步请求"""
    merchant_id: int = Field(..., description="商家ID")
    order_no: str = Field(..., description="订单编号")
    sync_type: str = Field("full", description="同步类型：full/partial")
