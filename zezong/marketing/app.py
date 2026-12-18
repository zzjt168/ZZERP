#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZMarketing - ZZERP 统一营销网关
"""

__version__ = "0.1.0"
__author__ = "OpenClaw Agent"

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# 初始化 FastAPI 应用
app = FastAPI(
    title="ZZMarketing API",
    description="ZZERP 统一营销网关",
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 健康检查
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": __version__,
        "timestamp": __import__("datetime").datetime.now().isoformat()
    }

# 统一异常处理
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail,
            "data": None
        }
    )

# 导入路由
from .api.routes import router as marketing_router
app.include_router(marketing_router, prefix="/api/marketing")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8766)
