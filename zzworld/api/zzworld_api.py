#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZWorld API 服务

用途：提供 ZZWorld 经营预测的 API 接口

作者: OpenClaw Agent
创建日期: 2026-12-19
版本: v1.0
"""

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from pathlib import Path
import sys
import os

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.zzworld_store import ZZWorldStore


# 创建 FastAPI 应用
app = FastAPI(
    title="ZZWorld 经营预测 API",
    description="ZZWorld 经营预测系统的 API 接口",
    version="1.0.0"
)


# ==================== 数据模型 ====================

class BasicInfoResponse(BaseModel):
    """基础信息响应"""
    customer_count: int
    product_count: int
    so_count: int
    so_line_count: int
    recent_so_count: int
    database_path: str
    timestamp: str


class CustomerOverdueRequest(BaseModel):
    """超期客户查询请求"""
    days: int = 55


class SalesAnalysisRequest(BaseModel):
    """销售分析请求"""
    days: int = 30


# ==================== API 端点 ====================

@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "ZZWorld 经营预测 API",
        "version": "1.0.0",
        "status": "running",
        "timestamp": "2026-12-19"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    store = ZZWorldStore()
    connected = store.connect()
    store.close()
    
    return {
        "status": "healthy" if connected else "unhealthy",
        "timestamp": "2026-12-19"
    }


@app.get("/basic-info")
async def get_basic_info():
    """获取基础信息"""
    store = ZZWorldStore()
    result = store.get_basic_info()
    store.close()
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@app.post("/customers/overdue")
async def get_customers_overdue(request: CustomerOverdueRequest):
    """获取超期客户"""
    store = ZZWorldStore()
    result = store.get_customers_overdue(days=request.days)
    store.close()
    
    if "error" in result[0]:
        raise HTTPException(status_code=500, detail=result[0]["error"])
    
    return {
        "total": len(result),
        "customers": result
    }


@app.get("/sales/analysis")
async def get_sales_analysis(days: int = Query(default=30, ge=1, le=365)):
    """获取销售分析"""
    store = ZZWorldStore()
    result = store.get_sales_analysis(days=days)
    store.close()
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@app.get("/customers/value-ranking")
async def get_customer_value_ranking():
    """获取客户价值排名"""
    store = ZZWorldStore()
    result = store.get_customer_value_ranking()
    store.close()
    
    if "error" in result[0]:
        raise HTTPException(status_code=500, detail=result[0]["error"])
    
    return {
        "total": len(result),
        "ranking": result
    }


@app.get("/products/sales-analysis")
async def get_product_sales_analysis():
    """获取商品销售分析"""
    store = ZZWorldStore()
    result = store.get_product_sales_analysis()
    store.close()
    
    if "error" in result[0]:
        raise HTTPException(status_code=500, detail=result[0]["error"])
    
    return {
        "total": len(result),
        "products": result
    }


# ==================== 主程序 ====================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 80)
    print("ZZWorld 经营预测 API 服务")
    print("=" * 80)
    print("\n启动 API 服务...")
    print("访问 http://localhost:8766/docs 查看 API 文档")
    print("\nAPI 端点:")
    print("  GET  /                          - 服务信息")
    print("  GET  /health                    - 健康检查")
    print("  GET  /basic-info                - 基础信息")
    print("  POST /customers/overdue         - 超期客户查询")
    print("  GET  /sales/analysis            - 销售分析")
    print("  GET  /customers/value-ranking   - 客户价值排名")
    print("  GET  /products/sales-analysis   - 商品销售分析")
    print("\n" + "=" * 80)
    
    uvicorn.run(app, host="127.0.0.1", port=8766, log_level="info")
