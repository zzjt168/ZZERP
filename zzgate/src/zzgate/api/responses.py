"""Unified API response envelope (tech doc §6)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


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
