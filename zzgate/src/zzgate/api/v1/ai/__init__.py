"""ZZ Direct AI 能力 API v1

商家直连中心 AI 能力 API，支持：
- 商品描述生成
- 订单摘要生成
- 营销文案生成
- AI 对话
"""

from .routes import router
from .schemas import (
    AIProductDescriptionRequest,
    AIOrderSummaryRequest,
    AIMarketingCopyRequest,
    AIChatRequest,
    AIResponse,
)

__all__ = [
    "router",
    "AIProductDescriptionRequest",
    "AIOrderSummaryRequest",
    "AIMarketingCopyRequest",
    "AIChatRequest",
    "AIResponse",
]
