"""断网 / 源端超时降级只读缓存（必做包 M）。

最近一次成功快照可继续对外只读服务；超时后标记 ``stale`` / ``expired``。
旁路只读；无真实密钥；进程内可测。
"""

from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Callable

__all__ = [
    "DEFAULT_EXPIRE_AFTER_SECONDS",
    "DEFAULT_STALE_AFTER_SECONDS",
    "CacheReadResult",
    "CacheSnapshot",
    "ReadonlySnapshotCache",
    "SourceOfflineError",
    "SourceTimeoutError",
    "get_readonly_cache",
    "reset_readonly_cache",
]

DEFAULT_STALE_AFTER_SECONDS = 300.0  # 5 分钟后标 stale，仍可降级返回
DEFAULT_EXPIRE_AFTER_SECONDS = 3600.0  # 1 小时后标 expired


class SourceTimeoutError(TimeoutError):
    """源端取数超时。"""


class SourceOfflineError(ConnectionError):
    """源端断网 / 不可达。"""


def _utc_iso(ts: float | None = None) -> str:
    if ts is None:
        ts = time.time()
    return (
        datetime.fromtimestamp(ts, tz=timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


@dataclass
class CacheSnapshot:
    tenant_id: str
    resource: str
    payload: Any
    captured_at: float
    source: str = "live"
    meta: dict[str, Any] = field(default_factory=dict)

    def age_seconds(self, *, now: float | None = None) -> float:
        t = time.time() if now is None else now
        return max(0.0, t - self.captured_at)

    def as_dict(self, *, now: float | None = None) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "resource": self.resource,
            "captured_at": _utc_iso(self.captured_at),
            "age_seconds": round(self.age_seconds(now=now), 3),
            "source": self.source,
            "meta": dict(self.meta),
        }


@dataclass
class CacheReadResult:
    """一次读结果：fresh / stale / expired / miss。"""

    status: str  # fresh | stale | expired | miss
    degraded: bool
    tenant_id: str
    resource: str
    payload: Any = None
    snapshot: CacheSnapshot | None = None
    reason: str | None = None
    stale: bool = False
    expired: bool = False

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "status": self.status,
            "degraded": self.degraded,
            "stale": self.stale,
            "expired": self.expired,
            "tenant_id": self.tenant_id,
            "resource": self.resource,
            "reason": self.reason,
            "payload": deepcopy(self.payload) if self.payload is not None else None,
        }
        if self.snapshot is not None:
            out["snapshot"] = self.snapshot.as_dict()
        return out


@dataclass
class ReadonlySnapshotCache:
    """进程内最近成功快照；断网/超时降级只读。"""

    stale_after_seconds: float = DEFAULT_STALE_AFTER_SECONDS
    expire_after_seconds: float = DEFAULT_EXPIRE_AFTER_SECONDS
    clock: Callable[[], float] = field(default=time.time)
    _rows: dict[tuple[str, str], CacheSnapshot] = field(default_factory=dict, init=False)
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.stale_after_seconds < 0:
            raise ValueError("stale_after_seconds must be >= 0")
        if self.expire_after_seconds < self.stale_after_seconds:
            raise ValueError("expire_after_seconds must be >= stale_after_seconds")

    def put(
        self,
        *,
        tenant_id: str,
        resource: str,
        payload: Any,
        source: str = "live",
        meta: dict[str, Any] | None = None,
        captured_at: float | None = None,
    ) -> CacheSnapshot:
        snap = CacheSnapshot(
            tenant_id=tenant_id,
            resource=resource,
            payload=deepcopy(payload),
            captured_at=self.clock() if captured_at is None else captured_at,
            source=source,
            meta=dict(meta or {}),
        )
        with self._lock:
            self._rows[(tenant_id, resource)] = snap
        return snap

    def get_snapshot(
        self, tenant_id: str, resource: str
    ) -> CacheSnapshot | None:
        with self._lock:
            snap = self._rows.get((tenant_id, resource))
            return None if snap is None else deepcopy(snap)

    def clear(self, tenant_id: str | None = None, resource: str | None = None) -> int:
        with self._lock:
            if tenant_id is None and resource is None:
                n = len(self._rows)
                self._rows.clear()
                return n
            keys = [
                k
                for k in self._rows
                if (tenant_id is None or k[0] == tenant_id)
                and (resource is None or k[1] == resource)
            ]
            for k in keys:
                del self._rows[k]
            return len(keys)

    def list_entries(self) -> list[dict[str, Any]]:
        now = self.clock()
        with self._lock:
            items = list(self._rows.values())
        return [s.as_dict(now=now) for s in items]

    def _classify(self, snap: CacheSnapshot, *, now: float) -> str:
        age = snap.age_seconds(now=now)
        if age >= self.expire_after_seconds:
            return "expired"
        if age >= self.stale_after_seconds:
            return "stale"
        return "fresh"

    def read_cached(
        self,
        tenant_id: str,
        resource: str,
        *,
        allow_expired: bool = True,
    ) -> CacheReadResult:
        """只读缓存（不打源端）。"""
        snap = self.get_snapshot(tenant_id, resource)
        if snap is None:
            return CacheReadResult(
                status="miss",
                degraded=True,
                tenant_id=tenant_id,
                resource=resource,
                reason="no_snapshot",
            )
        now = self.clock()
        status = self._classify(snap, now=now)
        if status == "expired" and not allow_expired:
            return CacheReadResult(
                status="expired",
                degraded=True,
                tenant_id=tenant_id,
                resource=resource,
                snapshot=snap,
                reason="snapshot_expired",
                stale=True,
                expired=True,
            )
        return CacheReadResult(
            status=status,
            degraded=status != "fresh",
            tenant_id=tenant_id,
            resource=resource,
            payload=deepcopy(snap.payload),
            snapshot=snap,
            reason=None if status == "fresh" else f"serving_{status}_snapshot",
            stale=status in {"stale", "expired"},
            expired=status == "expired",
        )

    def get_or_fetch(
        self,
        *,
        tenant_id: str,
        resource: str,
        fetcher: Callable[[], Any],
        allow_expired: bool = True,
        source_label: str = "live",
    ) -> CacheReadResult:
        """优先打源端；超时/断网则降级最近成功快照。"""
        try:
            payload = fetcher()
        except (SourceTimeoutError, SourceOfflineError, TimeoutError, ConnectionError) as exc:
            cached = self.read_cached(tenant_id, resource, allow_expired=allow_expired)
            if cached.status == "miss" or (
                cached.status == "expired" and cached.payload is None
            ):
                return CacheReadResult(
                    status="miss",
                    degraded=True,
                    tenant_id=tenant_id,
                    resource=resource,
                    reason=f"source_unavailable:{type(exc).__name__}",
                )
            reason = f"degraded:{type(exc).__name__}"
            return CacheReadResult(
                status=cached.status if cached.status != "fresh" else "stale",
                degraded=True,
                tenant_id=tenant_id,
                resource=resource,
                payload=cached.payload,
                snapshot=cached.snapshot,
                reason=reason,
                stale=True,
                expired=cached.expired or cached.status == "expired",
            )
        except Exception:
            # 非网络类异常不吞；直接抛出
            raise

        snap = self.put(
            tenant_id=tenant_id,
            resource=resource,
            payload=payload,
            source=source_label,
        )
        return CacheReadResult(
            status="fresh",
            degraded=False,
            tenant_id=tenant_id,
            resource=resource,
            payload=deepcopy(payload),
            snapshot=snap,
            reason=None,
            stale=False,
            expired=False,
        )


_CACHE: ReadonlySnapshotCache | None = None


def get_readonly_cache() -> ReadonlySnapshotCache:
    global _CACHE
    if _CACHE is None:
        _CACHE = ReadonlySnapshotCache()
    return _CACHE


def reset_readonly_cache(
    *,
    stale_after_seconds: float = DEFAULT_STALE_AFTER_SECONDS,
    expire_after_seconds: float = DEFAULT_EXPIRE_AFTER_SECONDS,
) -> ReadonlySnapshotCache:
    global _CACHE
    _CACHE = ReadonlySnapshotCache(
        stale_after_seconds=stale_after_seconds,
        expire_after_seconds=expire_after_seconds,
    )
    return _CACHE
