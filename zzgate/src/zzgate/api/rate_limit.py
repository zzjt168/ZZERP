"""Per-tenant API rate limiting (tech doc §6 / §3).

Default: 600 requests / tenant / rolling minute. Configurable via
``ZZ_RATE_LIMIT_PER_MINUTE``. Wired from ``auth.require_hmac`` after signature OK.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from threading import Lock

DEFAULT_RATE_LIMIT_PER_MINUTE = 600
WINDOW_SECONDS = 60.0
RATE_LIMIT_CODE = 42900


class RateLimitExceeded(Exception):
    """Raised when the tenant exceeds the per-minute quota."""

    def __init__(self, message: str, *, limit_per_minute: int) -> None:
        super().__init__(message)
        self.message = message
        self.limit_per_minute = limit_per_minute
        self.code = RATE_LIMIT_CODE
        self.http_status = 429


class RateLimiter:
    """Sliding-window counter keyed by tenant_id."""

    def __init__(self, *, default_limit: int = DEFAULT_RATE_LIMIT_PER_MINUTE) -> None:
        self.default_limit = max(1, int(default_limit))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, tenant_id: str, *, limit: int | None = None, now: float | None = None) -> None:
        cap = self.default_limit if limit is None else max(1, int(limit))
        now = time.time() if now is None else now
        cutoff = now - WINDOW_SECONDS
        with self._lock:
            q = self._hits[tenant_id]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= cap:
                raise RateLimitExceeded(
                    f"rate limit exceeded ({cap}/min)",
                    limit_per_minute=cap,
                )
            q.append(now)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()

    def remaining(self, tenant_id: str, *, limit: int | None = None, now: float | None = None) -> int:
        cap = self.default_limit if limit is None else max(1, int(limit))
        now = time.time() if now is None else now
        cutoff = now - WINDOW_SECONDS
        with self._lock:
            q = self._hits[tenant_id]
            while q and q[0] < cutoff:
                q.popleft()
            return max(0, cap - len(q))


def _default_limit_from_env() -> int:
    raw = (os.environ.get("ZZ_RATE_LIMIT_PER_MINUTE") or "").strip()
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return DEFAULT_RATE_LIMIT_PER_MINUTE


_limiter = RateLimiter(default_limit=_default_limit_from_env())


def get_rate_limiter() -> RateLimiter:
    return _limiter


def reset_rate_limiter(*, default_limit: int | None = None) -> RateLimiter:
    """Replace the process limiter (tests)."""
    global _limiter
    limit = default_limit if default_limit is not None else _default_limit_from_env()
    _limiter = RateLimiter(default_limit=limit)
    return _limiter
