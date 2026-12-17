"""商家数据模型和 Pydantic Schema"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class MerchantBase(BaseModel):
    """商家基础模型"""
    tenant_id: str = Field("", description="租户ID")
    merchant_code: str = Field("", description="商家编码")
    merchant_name: str = Field("", description="商家名称")
    category: str = Field("", description="商家分类")
    contact_person: str = Field("", description="联系人")
    phone: str = Field("", description="联系电话")
    email: str = Field("", description="邮箱")
    address: str = Field("", description="地址")
    level: str = Field("basic", description="商家等级")
    status: str = Field("active", description="状态：active/inactive")
    ai_enabled: bool = Field(False, description="是否启用AI")
    ai_model: str = Field("qwen", description="AI模型名称")
    auto_accept_orders: bool = Field(True, description="自动接单")
    auto_reply_enabled: bool = Field(False, description="自动回复")
    subscription_plan: str = Field("", description="订阅计划")


class MerchantCreateRequest(MerchantBase):
    """创建商家请求"""
    pass


class MerchantUpdateRequest(MerchantBase):
    """更新商家请求"""
    id: int = Field(..., description="商家ID")


class MerchantResponse(MerchantBase):
    """商家响应模型"""
    id: int
    longitude: float = Field(0.0, description="经度")
    latitude: float = Field(0.0, description="纬度")
    distance_to_center: float = Field(0.0, description="距离中心距离")
    payment_methods: List[str] = Field(default_factory=list, description="支付方式")
    wechat_mp_id: str = Field("", description="微信公众号ID")
    alipay_app_id: str = Field("", description="支付宝_APP ID")
    qianwen_api_key: str = Field("", description="千问API密钥")
    ai_config: Dict[str, Any] = Field(default_factory=dict, description="AI配置")
    subscription_starts_at: Optional[datetime] = Field(None, description="订阅开始时间")
    subscription_ends_at: Optional[datetime] = Field(None, description="订阅结束时间")
    monthly_fee: int = Field(0, description="月费")
    per_order_fee: int = Field(0, description="单笔手续费")
    total_orders: int = Field(0, description="总订单数")
    total_revenue: int = Field(0, description="总收入")
    active_days: int = Field(0, description="活跃天数")
    last_order_at: Optional[datetime] = Field(None, description="最后订单时间")
    created_at: Optional[datetime] = Field(None, description="创建时间")
    updated_at: Optional[datetime] = Field(None, description="更新时间")
    deleted_at: Optional[datetime] = Field(None, description="删除时间")

    class Config:
        from_attributes = True


class MerchantListResponse(BaseModel):
    """商家列表响应"""
    items: List[MerchantResponse] = Field(default_factory=list, description="商家列表")
    total: int = Field(0, description="总数")
    page: int = Field(1, description="页码")
    page_size: int = Field(20, description="每页数量")
