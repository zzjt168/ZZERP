"""ZZCore API routes - API路由定义。"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from zzcore.resources.monitor import ResourceMonitor

router = APIRouter(prefix="/api/zzcore/v1", tags=["zzcore"])


class HealthCheckResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    resources: dict
    omlx: dict
    zzgate: dict


@router.get("/health", response_model=HealthCheckResponse)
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


# 订单关联查询API - ZZAUDIT-001
from zzgate.api.v1.zzgate_erp_connector import ZZGateErpConnector

class OrderLinkageRequest(BaseModel):
    """订单关联查询请求"""
    order_no: str
    order_type: str = "outbound"


class OrderLinkageResponse(BaseModel):
    """订单关联查询响应"""
    order_no: str
    order_type: str
    linked_orders: list
    statistics: dict
    period_stats: dict
    unlinked_orders: list


@router.post("/order/linkage", response_model=OrderLinkageResponse)
async def query_order_linkage(request: OrderLinkageRequest):
    """查询订单关联关系 - ZZAUDIT-001
    
    功能：
    1. 输入销售订单编号，查询全部关联销售单
    2. 输入销售单编号，反向查询关联销售订单
    3. 查询订单数量、累计净发货数量、未交付数量及订单执行率
    4. 分别统计2025年4月1日前后的销售单数量和有效订单关联率
    5. 查询2025年4月1日之后未关联有效订单的销售单
    """
    try:
        connector = ZZGateErpConnector()
        result = connector.get_order_linkage(
            order_no=request.order_no,
            order_type=request.order_type
        )
        return result.get("data", {})
    except Exception as e:
        return {
            "order_no": request.order_no,
            "order_type": request.order_type,
            "linked_orders": [],
            "statistics": {},
            "period_stats": {},
            "unlinked_orders": [],
            "error": str(e)
        }
