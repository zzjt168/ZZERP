"""API v1 routers."""

from fastapi import APIRouter

from zzgate.api.v1.health import router as health_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)

__all__ = ["api_v1_router"]
