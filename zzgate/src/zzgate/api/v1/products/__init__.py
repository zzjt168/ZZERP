"""ZZ Direct 商品管理 API v1

商家直连中心商品管理 API，支持：
- 商品创建、查询、更新、删除
- 商品搜索和列表
- 商品同步
"""

from .routes import router
from .schemas import (
    ProductCreateRequest,
    ProductUpdateRequest,
    ProductResponse,
    ProductListResponse,
)

__all__ = [
    "router",
    "ProductCreateRequest",
    "ProductUpdateRequest",
    "ProductResponse",
    "ProductListResponse",
]
