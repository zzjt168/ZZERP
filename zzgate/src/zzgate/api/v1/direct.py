"""ZZ Direct 商家直连 API v1

商家直连中心 API，支持：
- 商家管理（创建、查询、更新、删除）
- 商品目录管理（查询、搜索、同步）
- 订单管理（创建、查询、更新、接单）
- AI能力（商品描述生成、订单摘要、营销文案）
"""

from __future__ import annotations

from fastapi import APIRouter

# import sub-modules
from zzgate.api.v1.merchants import router as merchants_router
from zzgate.api.v1.products import router as products_router
from zzgate.api.v1.orders import router as orders_router
from zzgate.api.v1.ai import router as ai_router

router = APIRouter(prefix="/direct/v1", tags=["direct"])

# Include sub-routers
router.include_router(merchants_router, prefix="/merchants")
router.include_router(products_router, prefix="/products")
router.include_router(orders_router, prefix="/orders")
router.include_router(ai_router, prefix="/ai")


# Keep legacy endpoints for backward compatibility
# These will be deprecated in future versions

from zzgate.api.responses import ok_response


@router.get("/health")
async def direct_health():
    """Health check - Legacy endpoint"""
    return ok_response(data={
        "service": "zz-direct",
        "status": "healthy",
        "version": "1.1.0",
        "message": "Use /api/v1/merchants, /api/v1/products, /api/v1/orders for new APIs",
    })
