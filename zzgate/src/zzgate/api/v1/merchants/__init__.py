"""ZZ Direct 商家管理 API v1

商家直连中心商家管理 API，支持：
- 商家创建、查询、更新、删除
- 商家搜索和列表
"""

from .routes import router
from .schemas import (
    MerchantCreateRequest,
    MerchantUpdateRequest,
    MerchantResponse,
    MerchantListResponse,
)

__all__ = [
    "router",
    "MerchantCreateRequest",
    "MerchantUpdateRequest",
    "MerchantResponse",
    "MerchantListResponse",
]
