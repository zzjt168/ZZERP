"""AI 能力数据模型和 Pydantic Schema"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AIResponse(BaseModel):
    """AI 响应模型"""
    success: bool = Field(False, description="是否成功")
    result: Optional[str] = Field(None, description="AI 生成结果")
    model: str = Field("", description="使用的模型名称")
    latency_ms: int = Field(0, description="响应时间（毫秒）")
    token_count: int = Field(0, description="使用的 token 数量")
    error_message: Optional[str] = Field(None, description="错误信息")


class AIProductDescriptionRequest(BaseModel):
    """商品描述生成请求"""
    product_name: str = Field(..., description="商品名称")
    product_features: str = Field("", description="商品特性")
    target_audience: str = Field("", description="目标用户")
    language: str = Field("zh", description="语言：zh/en")
    length: str = Field("medium", description="长度：short/medium/long")
    tone: str = Field("professional", description="语气：professional/friendly/creative")


class AIOrderSummaryRequest(BaseModel):
    """订单摘要生成请求"""
    order_items: List[Dict[str, Any]] = Field(..., description="订单项列表")
    customer_info: Dict[str, str] = Field(default_factory=dict, description="客户信息")
    language: str = Field("zh", description="语言：zh/en")


class AIMarketingCopyRequest(BaseModel):
    """营销文案生成请求"""
    business_type: str = Field(..., description="业务类型：promotion/discount/new_product")
    target_platform: str = Field("wechat", description="目标平台：wechat/telegram/douyin")
    product_info: Dict[str, str] = Field(default_factory=dict, description="产品信息")
    target_audience: str = Field("", description="目标用户")
    language: str = Field("zh", description="语言：zh/en")


class AIChatRequest(BaseModel):
    """AI 对话请求"""
    merchant_id: int = Field(..., description="商家ID")
    messages: List[Dict[str, str]] = Field(..., description="对话消息列表")
    temperature: float = Field(0.7, ge=0.0, le=1.0, description="温度参数")
    max_tokens: int = Field(2048, description="最大 token 数量")


class AIImageRequest(BaseModel):
    """AI 图片生成请求"""
    prompt: str = Field(..., description="图片描述")
    merchant_id: Optional[int] = Field(None, description="商家ID")
    style: str = Field("realistic", description="风格：realistic/illustration/3d")
    width: int = Field(1024, description="宽度")
    height: int = Field(1024, description="高度")
