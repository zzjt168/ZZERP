"""Unified API response envelope (tech doc §6)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


# Error codes (4xx client errors, 5xx server errors)
ERROR_CODE_BAD_REQUEST = 400
ERROR_CODE_UNAUTHORIZED = 401
ERROR_CODE_FORBIDDEN = 403
ERROR_CODE_NOT_FOUND = 404
ERROR_CODE_INTERNAL_ERROR = 500
ERROR_CODE_SERVICE_UNAVAILABLE = 503

# Business-specific error codes (1000-1999)
ERROR_CODE_MERCHANT_LIST_ERROR = 1001
ERROR_CODE_MERCHANT_NOT_FOUND = 1002
ERROR_CODE_MERCHANT_GET_ERROR = 1003
ERROR_CODE_MERCHANT_CREATE_ERROR = 1004
ERROR_CODE_MERCHANT_UPDATE_ERROR = 1005
ERROR_CODE_MERCHANT_DELETE_ERROR = 1006
ERROR_CODE_MERCHANT_SEARCH_ERROR = 1007

ERROR_CODE_PRODUCT_LIST_ERROR = 1101
ERROR_CODE_PRODUCT_NOT_FOUND = 1102
ERROR_CODE_PRODUCT_GET_ERROR = 1103
ERROR_CODE_PRODUCT_CREATE_ERROR = 1104
ERROR_CODE_PRODUCT_UPDATE_ERROR = 1105
ERROR_CODE_PRODUCT_DELETE_ERROR = 1106
ERROR_CODE_PRODUCT_SEARCH_ERROR = 1107

ERROR_CODE_ORDER_LIST_ERROR = 1201
ERROR_CODE_ORDER_NOT_FOUND = 1202
ERROR_CODE_ORDER_GET_ERROR = 1203
ERROR_CODE_ORDER_CREATE_ERROR = 1204
ERROR_CODE_ORDER_UPDATE_ERROR = 1205
ERROR_CODE_ORDER_DELETE_ERROR = 1206
ERROR_CODE_ORDER_SEARCH_ERROR = 1207

ERROR_CODE_AI_CONFIG_ERROR = 1301


class ApiResponse(BaseModel):
    """Standard gateway response: code + message + request_id + data."""

    code: int = 0
    message: str = "ok"
    request_id: str
    data: Any = None


def ok_response(*, request_id: str, data: Any, message: str = "ok") -> dict[str, Any]:
    return ApiResponse(code=0, message=message, request_id=request_id, data=data).model_dump()


def err_response(
    *,
    request_id: str,
    code: int,
    message: str,
    data: Any = None,
) -> dict[str, Any]:
    return ApiResponse(code=code, message=message, request_id=request_id, data=data).model_dump()
