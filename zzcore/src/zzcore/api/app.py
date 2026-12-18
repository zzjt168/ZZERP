"""ZZCore FastAPI应用。"""

from __future__ import annotations

import sys
from os.path import abspath, dirname

# 添加src目录到python路径
sys.path.insert(0, abspath(dirname(__file__) + "/../.."))

from fastapi import FastAPI

from zzcore import __version__
from zzcore.api.routes import router as api_router

app = FastAPI(
    title="ZZCore",
    description="泽众智管 AI 交易内核",
    version=__version__,
)

app.include_router(api_router)


@app.get("/")
async def root():
    """根路径。"""
    return {
        "name": "ZZCore",
        "version": __version__,
        "status": "running",
        "description": "泽众智管 AI 交易内核",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8766)
