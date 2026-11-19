"""GET /api/v1/meta/error-codes — 错误码中文目录查询（必做包 I）。

列表免鉴权（集成友好）；单码查询同路径。
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.error_catalog import catalog_meta, get_error_code, list_error_codes
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response

router = APIRouter(tags=["meta"])


@router.get("/meta/error-codes")
def list_codes(
    request: Request,
    category: str | None = Query(None, description="success|auth|client|throttle|server"),
    q: str | None = Query(None, description="按 name/中文/英文/数字模糊查"),
) -> dict:
    items = list_error_codes(category=category, q=q)
    return ok_response(
        request_id=get_request_id(request),
        data={
            "items": items,
            "count": len(items),
            "meta": catalog_meta(),
        },
    )


@router.get("/meta/error-codes/{code}")
def get_code(request: Request, code: int) -> dict:
    row = get_error_code(code)
    if row is None:
        raise HTTPException(status_code=404, detail=f"error code not found: {code}")
    return ok_response(
        request_id=get_request_id(request),
        data={"item": row},
    )
