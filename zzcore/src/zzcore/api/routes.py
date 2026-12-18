"""ZZCore API routes - API路由定义。"""

from __future__ import annotations

from fastapi import APIRouter

from zzcore.resources.monitor import ResourceMonitor

router = APIRouter(prefix="/api/zzcore/v1", tags=["zzcore"])


@router.get("/health")
async def health_check():
    """健康检查接口。"""
    monitor = ResourceMonitor()
    return {
        "status": "healthy",
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "resources": monitor.get_all(),
        "omlx": monitor.check_omlx(),
        "zzgate": monitor.check_zzgate(),
    }


@router.get("/resource")
async def get_resources():
    """获取资源状态接口。"""
    monitor = ResourceMonitor()
    return monitor.get_all()


@router.get("/model")
async def get_models():
    """获取模型列表接口（占位符）。"""
    return {
        "models": [
            {"model_id": "qwen4-35b", "name": "Qwen4-35B-A3B-8bit", "status": "loaded"},
        ],
    }
