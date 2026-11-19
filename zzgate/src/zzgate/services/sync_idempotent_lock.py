"""同步任务幂等锁（必做包 P）：同租户同窗口防双跑。

窗口键 = tenant_id + 调度槽（默认 cron 日切点，如 Asia/Shanghai 当天 17:30）。
进程内可测；旁路只读；无真实密钥。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from threading import Lock
from typing import Any, Iterator
from contextlib import contextmanager
from zoneinfo import ZoneInfo

from zzgate.core.config import DEFAULT_SYNC_CRON, DEFAULT_SYNC_TIMEZONE, parse_cron_expression

__all__ = [
    "SyncLockBusyError",
    "SyncLockAlreadyDoneError",
    "SyncWindowLock",
    "MemorySyncIdempotentLockStore",
    "SyncIdempotentLock",
    "window_id_for",
    "get_sync_idempotent_lock",
    "reset_sync_idempotent_lock",
]


class SyncLockBusyError(RuntimeError):
    """同窗口已有任务在跑。"""


class SyncLockAlreadyDoneError(RuntimeError):
    """同窗口已成功跑过（幂等跳过）。"""


def window_id_for(
    *,
    now: datetime | None = None,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
    local_day: date | None = None,
) -> str:
    """生成同步窗口 ID：``YYYY-MM-DDTHH:MM@tz``（按 cron 的分/时）。"""
    tz = ZoneInfo(timezone_name)
    if local_day is not None:
        day = local_day
    elif now is None:
        day = datetime.now(tz).date()
    elif now.tzinfo is None:
        day = now.replace(tzinfo=timezone.utc).astimezone(tz).date()
    else:
        day = now.astimezone(tz).date()
    minute, hour, *_ = parse_cron_expression(schedule_cron)
    # 仅支持数字分/时（默认 30 17）；通配符时回退 17:30
    try:
        hh = int(hour)
        mm = int(minute)
    except ValueError:
        hh, mm = 17, 30
    return f"{day.isoformat()}T{hh:02d}:{mm:02d}@{timezone_name}"


@dataclass
class SyncWindowLock:
    tenant_id: str
    window_id: str
    lock_id: str
    status: str = "held"  # held | done | released | failed
    holder: str = ""
    acquired_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    finished_at: datetime | None = None
    result_sync_id: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "window_id": self.window_id,
            "lock_id": self.lock_id,
            "status": self.status,
            "holder": self.holder,
            "acquired_at": self.acquired_at.isoformat() + "Z",
            "finished_at": None
            if self.finished_at is None
            else self.finished_at.isoformat() + "Z",
            "result_sync_id": self.result_sync_id,
            "meta": dict(self.meta),
        }


@dataclass
class MemorySyncIdempotentLockStore:
    """进程内幂等锁表：key=(tenant_id, window_id)。"""

    locks: dict[tuple[str, str], SyncWindowLock] = field(default_factory=dict)
    _guard: Lock = field(default_factory=Lock, repr=False)

    def get(self, tenant_id: str, window_id: str) -> SyncWindowLock | None:
        with self._guard:
            rec = self.locks.get((tenant_id, window_id))
            return None if rec is None else SyncWindowLock(**{**rec.__dict__})

    def try_acquire(
        self,
        *,
        tenant_id: str,
        window_id: str,
        holder: str = "zzgate.sync",
        force: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> SyncWindowLock:
        with self._guard:
            key = (tenant_id, window_id)
            existing = self.locks.get(key)
            if existing is not None and not force:
                if existing.status == "held":
                    raise SyncLockBusyError(
                        f"sync lock busy tenant={tenant_id} window={window_id}"
                    )
                if existing.status == "done":
                    raise SyncLockAlreadyDoneError(
                        f"sync already done tenant={tenant_id} window={window_id}"
                    )
                # released / failed → 允许重跑
            lock = SyncWindowLock(
                tenant_id=tenant_id,
                window_id=window_id,
                lock_id=f"slock_{uuid.uuid4().hex[:12]}",
                status="held",
                holder=holder,
                meta=dict(meta or {}),
            )
            self.locks[key] = lock
            return SyncWindowLock(**{**lock.__dict__})

    def mark_done(
        self,
        tenant_id: str,
        window_id: str,
        *,
        result_sync_id: str | None = None,
    ) -> SyncWindowLock | None:
        with self._guard:
            rec = self.locks.get((tenant_id, window_id))
            if rec is None:
                return None
            rec.status = "done"
            rec.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            rec.result_sync_id = result_sync_id
            return SyncWindowLock(**{**rec.__dict__})

    def mark_failed(self, tenant_id: str, window_id: str) -> SyncWindowLock | None:
        with self._guard:
            rec = self.locks.get((tenant_id, window_id))
            if rec is None:
                return None
            rec.status = "failed"
            rec.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            return SyncWindowLock(**{**rec.__dict__})

    def release(self, tenant_id: str, window_id: str) -> SyncWindowLock | None:
        with self._guard:
            rec = self.locks.get((tenant_id, window_id))
            if rec is None:
                return None
            if rec.status == "held":
                rec.status = "released"
                rec.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            return SyncWindowLock(**{**rec.__dict__})

    def clear(self) -> None:
        with self._guard:
            self.locks.clear()


@dataclass
class SyncIdempotentLock:
    """对外 API：acquire / finish / 查询。"""

    store: MemorySyncIdempotentLockStore = field(
        default_factory=MemorySyncIdempotentLockStore
    )
    timezone_name: str = DEFAULT_SYNC_TIMEZONE
    schedule_cron: str = DEFAULT_SYNC_CRON

    def window_id(self, *, now: datetime | None = None, local_day: date | None = None) -> str:
        return window_id_for(
            now=now,
            timezone_name=self.timezone_name,
            schedule_cron=self.schedule_cron,
            local_day=local_day,
        )

    def try_acquire(
        self,
        tenant_id: str,
        *,
        window_id: str | None = None,
        now: datetime | None = None,
        holder: str = "zzgate.sync",
        force: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> SyncWindowLock:
        wid = window_id or self.window_id(now=now)
        return self.store.try_acquire(
            tenant_id=tenant_id,
            window_id=wid,
            holder=holder,
            force=force,
            meta=meta,
        )

    def mark_done(
        self,
        tenant_id: str,
        window_id: str,
        *,
        result_sync_id: str | None = None,
    ) -> SyncWindowLock | None:
        return self.store.mark_done(
            tenant_id, window_id, result_sync_id=result_sync_id
        )

    def mark_failed(self, tenant_id: str, window_id: str) -> SyncWindowLock | None:
        return self.store.mark_failed(tenant_id, window_id)

    def get(self, tenant_id: str, window_id: str) -> SyncWindowLock | None:
        return self.store.get(tenant_id, window_id)

    @contextmanager
    def hold(
        self,
        tenant_id: str,
        *,
        window_id: str | None = None,
        now: datetime | None = None,
        force: bool = False,
        holder: str = "zzgate.sync",
    ) -> Iterator[SyncWindowLock]:
        """持锁跑任务；成功 mark_done，异常 mark_failed（允许下次重试）。"""
        lock = self.try_acquire(
            tenant_id, window_id=window_id, now=now, force=force, holder=holder
        )
        try:
            yield lock
        except Exception:
            self.mark_failed(tenant_id, lock.window_id)
            raise
        else:
            self.mark_done(tenant_id, lock.window_id)


_LOCK: SyncIdempotentLock | None = None
_LOCK_GUARD = Lock()


def get_sync_idempotent_lock(
    *,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
) -> SyncIdempotentLock:
    global _LOCK
    with _LOCK_GUARD:
        if _LOCK is None:
            _LOCK = SyncIdempotentLock(
                timezone_name=timezone_name,
                schedule_cron=schedule_cron,
            )
        return _LOCK


def reset_sync_idempotent_lock(
    *,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
) -> SyncIdempotentLock:
    global _LOCK
    with _LOCK_GUARD:
        _LOCK = SyncIdempotentLock(
            timezone_name=timezone_name,
            schedule_cron=schedule_cron,
        )
        return _LOCK
