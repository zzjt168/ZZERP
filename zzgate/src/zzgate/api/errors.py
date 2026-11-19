"""Gateway error codes and ApiError (tech doc §6 / §8)."""

from __future__ import annotations

from typing import Any


class ErrorCode:
    """Numeric business codes in the unified envelope (not HTTP status alone)."""

    OK = 0
    BAD_REQUEST = 40000
    UNAUTHORIZED = 40100
    AUTH_MISSING = 40101
    AUTH_BAD_SIGNATURE = 40102
    AUTH_TIMESTAMP = 40103
    AUTH_NONCE_REPLAY = 40104
    AUTH_UNKNOWN_KEY = 40105
    FORBIDDEN = 40300
    NOT_FOUND = 40400
    CONFLICT = 40900
    RATE_LIMITED = 42900
    INTERNAL = 50000


# HTTP status mapping for ApiError
_HTTP_BY_CODE: dict[int, int] = {
    ErrorCode.BAD_REQUEST: 400,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.AUTH_MISSING: 401,
    ErrorCode.AUTH_BAD_SIGNATURE: 401,
    ErrorCode.AUTH_TIMESTAMP: 401,
    ErrorCode.AUTH_NONCE_REPLAY: 401,
    ErrorCode.AUTH_UNKNOWN_KEY: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.INTERNAL: 500,
}


class ApiError(Exception):
    """Raised inside handlers / middleware; converted to unified envelope."""

    def __init__(
        self,
        code: int,
        message: str,
        *,
        http_status: int | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status if http_status is not None else _HTTP_BY_CODE.get(code, 400)
        self.data = data
