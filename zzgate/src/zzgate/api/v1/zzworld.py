"""ZZWorld API 路由定义。

通过 FastAPI 路由暴露 ZZWorld 功能，通过 ZZGate 对外提供服务。
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional, Dict, Any, List
from datetime import datetime

router = APIRouter(prefix="/zzworld/v1", tags=["zzworld"])

# ============ 健康检查 ============

@router.get("/health")
async def health_check():
    """ZZWorld 健康检查接口。
    
    Returns:
        健康状态
    """
    return {
        "ok": True,
        "service": "zzworld",
        "version": "0.1.0",
        "timestamp": datetime.now().isoformat()
    }

# ============ 客户相关接口 ============

@router.get("/customers")
async def get_customers(limit: int = 100):
    """获取客户列表。
    
    Args:
        limit: 返回数量
        
    Returns:
        客户列表
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        customers = store.get_all_customers(limit=limit)
        return {"ok": True, "data": customers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/customers/{customer_id}")
async def get_customer(customer_id: int):
    """获取单个客户信息。
    
    Args:
        customer_id: 客户 ID
        
    Returns:
        客户信息
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        customer = store.get_customer_by_id(customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {"ok": True, "data": customer}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/customers/{customer_id}/stats")
async def get_customer_stats(customer_id: int, days: int = 365):
    """获取客户订单统计。
    
    Args:
        customer_id: 客户 ID
        days: 统计天数
        
    Returns:
        订单统计信息
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        stats = store.get_customer_order_stats(customer_id, days)
        return {"ok": True, "data": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============ 商品相关接口 ============

@router.get("/products")
async def get_products(limit: int = 100):
    """获取商品列表。
    
    Args:
        limit: 返回数量
        
    Returns:
        商品列表
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        products = store.get_all_products(limit=limit)
        return {"ok": True, "data": products}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/products/{product_id}")
async def get_product(product_id: int):
    """获取单个商品信息。
    
    Args:
        product_id: 商品 ID
        
    Returns:
        商品信息
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        product = store.get_product_by_id(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        return {"ok": True, "data": product}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============ 预测相关接口（占位符） ============

@router.get("/predictions/customer-churn")
async def predict_customer_churn(customer_id: int):
    """预测客户流失风险（占位符）。
    
    Args:
        customer_id: 客户 ID
        
    Returns:
        流失风险预测结果
    """
    # TODO: 实现 JEPA 流失预测
    return {
        "ok": True,
        "data": {
            "customer_id": customer_id,
            "churn_risk": "pending",  # 待实现
            "reason": " JEPA model not implemented yet"
        }
    }

@router.get("/predictions/customer-possible-deal")
async def predict_customer_possible_deal(customer_id: int):
    """预测客户成交可能性（占位符）。
    
    Args:
        customer_id: 客户 ID
        
    Returns:
        成交可能性预测结果
    """
    # TODO: 实现 JEPA 成交预测
    return {
        "ok": True,
        "data": {
            "customer_id": customer_id,
            "possible_deal": "pending",  # 待实现
            "reason": " JEPA model not implemented yet"
        }
    }

@router.get("/predictions/product-sales")
async def predict_product_sales(product_id: int, days: int = 30):
    """预测商品销量（占位符）。
    
    Args:
        product_id: 商品 ID
        days: 预测天数
        
    Returns:
        销量预测结果
    """
    # TODO: 实现 JEPA 销量预测
    return {
        "ok": True,
        "data": {
            "product_id": product_id,
            "forecast_days": days,
            "forecast_sales": "pending",  # 待实现
            "reason": " JEPA model not implemented yet"
        }
    }

# ============ ZZWorld 经营分析接口 ============

@router.get("/analytics/inactive-customers")
async def get_inactive_customers(days: int = 55):
    """获取 N 天未成交的客户列表。
    
    Args:
        days: 未成交天数阈值
        
    Returns:
        未成交客户列表
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        customers = store.get_inactive_customers(days=days)
        return {"ok": True, "data": customers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analytics/churn-risk-customers")
async def get_churn_risk_customers(threshold: float = 0.7):
    """获取流失风险客户。
    
    Args:
        threshold: 流失风险阈值
        
    Returns:
        流失风险客户列表
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        customers = store.get_churn_risk_customers(threshold=threshold)
        return {"ok": True, "data": customers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analytics/margin/calculate")
async def calculate_margin(product_id: int, sell_price: float):
    """计算商品毛利。
    
    Args:
        product_id: 商品 ID
        sell_price: 销售价格
        
    Returns:
        毛利计算结果
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        result = store.calculate_margin(product_id, sell_price)
        return {"ok": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/analytics/margin/simulate")
async def simulate_margin(product_id: int, price_range: List[float]):
    """模拟不同价格下的毛利。
    
    Args:
        product_id: 商品 ID
        price_range: 价格范围列表
        
    Returns:
        不同价格下的毛利结果
    """
    try:
        from zzworld.services.zzworld_store import ZZWorldStore
        store = ZZWorldStore()
        results = store.simulate_margin(product_id, price_range)
        return {"ok": True, "data": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
