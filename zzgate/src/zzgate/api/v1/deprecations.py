"""GET /api/v1/meta/deprecations — 弃用清单（必做包 O，免鉴权）。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from zzgate.api.deprecation import DEFAULT_COMPAT_DAYS, registry_as_list
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response

router = APIRouter(tags=["meta"])


@router.get("/meta/deprecations")
def list_deprecations(request: Request) -> dict:
    """列出带 Deprecation/Sunset 兼容窗口的路径。"""
    items = registry_as_list()
    # 中文说明放 body（响应头必须 latin-1）
    zh = {
        "/api/v1/legacy/health": "旧健康检查别名；请改用 /api/v1/health",
        "/api/v1/legacy/data-health": "旧数据健康别名；请改用 /api/v1/data-health",
    }
    for it in items:
        it["reason_zh"] = zh.get(str(it.get("path") or ""), it.get("reason") or "")
    return ok_response(
        request_id=get_request_id(request),
        data={
            "compat_days_default": DEFAULT_COMPAT_DAYS,
            "count": len(items),
            "items": items,
            "headers": ["Deprecation", "Sunset", "Link"],
            "note": "兼容窗口内别名仍可用；请迁移到 successor",
        },
    )
