"""Per-tenant API rate limiting + usage counters（tech doc §6 / §3 · 包 K）.

Default: 600 requests / tenant / rolling minute. Configurable via
``ZZ_RATE_LIMIT_PER_MINUTE``. Daily soft/hard quota via ``ZZ_DAILY_QUOTA``.
Wired from ``auth.require_hmac`` after signature OK.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any

DEFAULT_RATE_LIMIT_PER_MINUTE = 600
DEFAULT_DAILY_QUOTA = 100_000
WINDOW_SECONDS = 60.0
QPS_WINDOW_SECONDS = 1.0
RATE_LIMIT_CODE = 42900
DAILY_QUOTA_CODE = 42901


class RateLimitExceeded(Exception):
    """Raised when the tenant exceeds the per-minute quota."""

    def __init__(
        self,
        message: str,
        *,
        limit_per_minute: int,
        code: int = RATE_LIMIT_CODE,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.limit_per_minute = limit_per_minute
        self.code = code
        self.http_status = 429


class DailyQuotaExceeded(Exception):
    """Raised when the tenant exceeds the daily call quota."""

    def __init__(self, message: str, *, daily_quota: int) -> None:
        super().__init__(message)
        self.message = message
        self.daily_quota = daily_quota
        self.code = DAILY_QUOTA_CODE
        self.http_status = 429
        self.limit_per_minute = 0


@dataclass
class TenantUsageStats:
    tenant_id: str
    hits_last_second: int = 0
    hits_last_minute: int = 0
    daily_calls: int = 0
    over_limit_count: int = 0
    daily_over_limit_count: int = 0
    limit_per_minute: int = DEFAULT_RATE_LIMIT_PER_MINUTE
    daily_quota: int = DEFAULT_DAILY_QUOTA
    remaining_per_minute: int = 0
    remaining_daily: int = 0
    usage_date: str = ""

    def as_dict(self) -> dict[str, Any]:
        qps = float(self.hits_last_second)
        return {
            "tenant_id": self.tenant_id,
            "qps": qps,
            "hits_last_second": self.hits_last_second,
            "hits_last_minute": self.hits_last_minute,
            "limit_per_minute": self.limit_per_minute,
            "remaining_per_minute": self.remaining_per_minute,
            "daily_calls": self.daily_calls,
            "daily_quota": self.daily_quota,
            "remaining_daily": self.remaining_daily,
            "over_limit_count": self.over_limit_count,
            "daily_over_limit_count": self.daily_over_limit_count,
            "usage_date": self.usage_date,
            "over_limit": self.hits_last_minute >= self.limit_per_minute
            or self.daily_calls >= self.daily_quota,
        }


class RateLimiter:
    """Sliding-window counter keyed by tenant_id + daily usage board."""

    def __init__(
        self,
        *,
        default_limit: int = DEFAULT_RATE_LIMIT_PER_MINUTE,
        daily_quota: int = DEFAULT_DAILY_QUOTA,
    ) -> None:
        self.default_limit = max(1, int(default_limit))
        self.daily_quota = max(1, int(daily_quota))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._daily: dict[tuple[str, str], int] = defaultdict(int)
        self._over_limit: dict[str, int] = defaultdict(int)
        self._daily_over: dict[str, int] = defaultdict(int)
        self._lock = Lock()

    @staticmethod
    def _usage_date(now: float) -> str:
        return datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")

    def check(
        self,
        tenant_id: str,
        *,
        limit: int | None = None,
        daily_quota: int | None = None,
        now: float | None = None,
    ) -> None:
        cap = self.default_limit if limit is None else max(1, int(limit))
        day_cap = self.daily_quota if daily_quota is None else max(1, int(daily_quota))
        now = time.time() if now is None else now
        day = self._usage_date(now)
        cutoff = now - WINDOW_SECONDS
        with self._lock:
            # daily first
            daily_key = (tenant_id, day)
            if self._daily[daily_key] >= day_cap:
                self._daily_over[tenant_id] += 1
                raise DailyQuotaExceeded(
                    f"daily quota exceeded ({day_cap}/day)",
                    daily_quota=day_cap,
                )
            q = self._hits[tenant_id]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= cap:
                self._over_limit[tenant_id] += 1
                raise RateLimitExceeded(
                    f"rate limit exceeded ({cap}/min)",
                    limit_per_minute=cap,
                )
            q.append(now)
            self._daily[daily_key] += 1

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()
            self._daily.clear()
            self._over_limit.clear()
            self._daily_over.clear()

    def remaining(
        self,
        tenant_id: str,
        *,
        limit: int | None = None,
        now: float | None = None,
    ) -> int:
        cap = self.default_limit if limit is None else max(1, int(limit))
        now = time.time() if now is None else now
        cutoff = now - WINDOW_SECONDS
        with self._lock:
            q = self._hits[tenant_id]
            while q and q[0] < cutoff:
                q.popleft()
            return max(0, cap - len(q))

    def snapshot(
        self,
        tenant_id: str,
        *,
        limit: int | None = None,
        daily_quota: int | None = None,
        now: float | None = None,
    ) -> TenantUsageStats:
        cap = self.default_limit if limit is None else max(1, int(limit))
        day_cap = self.daily_quota if daily_quota is None else max(1, int(daily_quota))
        now = time.time() if now is None else now
        day = self._usage_date(now)
        cutoff_min = now - WINDOW_SECONDS
        cutoff_sec = now - QPS_WINDOW_SECONDS
        with self._lock:
            q = self._hits[tenant_id]
            while q and q[0] < cutoff_min:
                q.popleft()
            hits_min = len(q)
            hits_sec = sum(1 for t in q if t >= cutoff_sec)
            daily = self._daily[(tenant_id, day)]
            return TenantUsageStats(
                tenant_id=tenant_id,
                hits_last_second=hits_sec,
                hits_last_minute=hits_min,
                daily_calls=daily,
                over_limit_count=int(self._over_limit[tenant_id]),
                daily_over_limit_count=int(self._daily_over[tenant_id]),
                limit_per_minute=cap,
                daily_quota=day_cap,
                remaining_per_minute=max(0, cap - hits_min),
                remaining_daily=max(0, day_cap - daily),
                usage_date=day,
            )

    def board(
        self,
        tenant_ids: list[str] | None = None,
        *,
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        now = time.time() if now is None else now
        with self._lock:
            ids = tenant_ids or sorted(
                set(self._hits.keys())
                | {t for (t, _) in self._daily.keys()}
                | set(self._over_limit.keys())
            )
        return [self.snapshot(tid, now=now).as_dict() for tid in ids]


def _default_limit_from_env() -> int:
    raw = (os.environ.get("ZZ_RATE_LIMIT_PER_MINUTE") or "").strip()
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return DEFAULT_RATE_LIMIT_PER_MINUTE


def _daily_quota_from_env() -> int:
    raw = (os.environ.get("ZZ_DAILY_QUOTA") or "").strip()
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return DEFAULT_DAILY_QUOTA


_limiter = RateLimiter(
    default_limit=_default_limit_from_env(),
    daily_quota=_daily_quota_from_env(),
)


def get_rate_limiter() -> RateLimiter:
    return _limiter


def reset_rate_limiter(
    *,
    default_limit: int | None = None,
    daily_quota: int | None = None,
) -> RateLimiter:
    """Replace the process limiter (tests)."""
    global _limiter
    limit = default_limit if default_limit is not None else _default_limit_from_env()
    day = daily_quota if daily_quota is not None else _daily_quota_from_env()
    _limiter = RateLimiter(default_limit=limit, daily_quota=day)
    return _limiter
