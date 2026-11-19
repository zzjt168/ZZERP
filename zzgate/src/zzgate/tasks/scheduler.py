"""APScheduler 同步调度（Sprint 2.5）。

【必须】单租户串行（per_tenant_concurrency=1）、全局并发 ≤3。
同步窗口可配置（默认全天 0–24 + cron */15）。
"""

from __future__ import annotations

import argparse
import logging
import threading
import time
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterator

from zzgate.core.config import Settings, SyncSettings, load_settings

logger = logging.getLogger(__name__)

SyncJobFn = Callable[[str], Any]


@dataclass
class TenantSyncGate:
    """租户串行 + 全局并发闸门。"""

    sync: SyncSettings
    _global_sem: threading.BoundedSemaphore = field(init=False)
    _tenant_locks: dict[str, threading.Lock] = field(default_factory=dict)
    _tenant_locks_guard: threading.Lock = field(default_factory=threading.Lock)
    _active_global: int = 0
    _stats_lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        if self.sync.global_concurrency < 1 or self.sync.global_concurrency > 3:
            # 阶段一硬顶 3（可配更小，不可更大）
            raise ValueError("global_concurrency must be 1..3")
        if self.sync.per_tenant_concurrency != 1:
            raise ValueError("per_tenant_concurrency must be 1 (tenant serial)")
        if not (0 <= self.sync.window_start_hour <= 24 and 0 <= self.sync.window_end_hour <= 24):
            raise ValueError("window hours must be in 0..24")
        object.__setattr__(
            self,
            "_global_sem",
            threading.BoundedSemaphore(self.sync.global_concurrency),
        )

    def in_sync_window(self, now: datetime | None = None) -> bool:
        """默认窗口 [start, end)；跨午夜时 end < start。"""
        now = now or datetime.now()
        hour = now.hour + now.minute / 60.0
        start = float(self.sync.window_start_hour)
        end = float(self.sync.window_end_hour)
        if start == end:
            return False
        if start < end:
            return start <= hour < end
        return hour >= start or hour < end

    def _tenant_lock(self, tenant_id: str) -> threading.Lock:
        with self._tenant_locks_guard:
            lock = self._tenant_locks.get(tenant_id)
            if lock is None:
                lock = threading.Lock()
                self._tenant_locks[tenant_id] = lock
            return lock

    @contextmanager
    def acquire(self, tenant_id: str, *, now: datetime | None = None) -> Iterator[None]:
        if not self.in_sync_window(now):
            raise RuntimeError("outside sync window")
        if not self._global_sem.acquire(blocking=True, timeout=self.sync.timeout_seconds):
            raise TimeoutError("global sync concurrency saturated")
        tlock = self._tenant_lock(tenant_id)
        if not tlock.acquire(blocking=True, timeout=self.sync.timeout_seconds):
            self._global_sem.release()
            raise TimeoutError(f"tenant {tenant_id} sync still running")
        with self._stats_lock:
            self._active_global += 1
        try:
            yield
        finally:
            with self._stats_lock:
                self._active_global -= 1
            tlock.release()
            self._global_sem.release()

    @property
    def active_global(self) -> int:
        with self._stats_lock:
            return self._active_global


@dataclass
class SyncScheduler:
    """包装 APScheduler；单测可注入 job 回调与租户列表。"""

    settings: Settings
    gate: TenantSyncGate
    job: SyncJobFn
    tenant_ids: list[str] = field(default_factory=list)
    _scheduler: Any = field(default=None, init=False, repr=False)

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        job: SyncJobFn,
        tenant_ids: Iterable[str] | None = None,
    ) -> SyncScheduler:
        gate = TenantSyncGate(sync=settings.sync)
        return cls(
            settings=settings,
            gate=gate,
            job=job,
            tenant_ids=list(tenant_ids or []),
        )

    def run_tenant(self, tenant_id: str, *, now: datetime | None = None) -> Any:
        with self.gate.acquire(tenant_id, now=now):
            return self.job(tenant_id)

    def tick(self, *, now: datetime | None = None) -> list[tuple[str, str, Any]]:
        """对当前租户列表各跑一次（窗口外整批跳过）。"""
        if not self.gate.in_sync_window(now):
            return [("*", "skipped_window", None)]
        results: list[tuple[str, str, Any]] = []
        for tid in self.tenant_ids:
            try:
                out = self.run_tenant(tid, now=now)
                results.append((tid, "ok", out))
            except Exception as exc:  # noqa: BLE001 — 单租户失败不挡其它
                logger.exception("sync failed tenant=%s", tid)
                results.append((tid, "error", str(exc)))
        return results

    def start(self) -> None:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger
        except ImportError as exc:
            raise RuntimeError(
                "APScheduler required: pip install apscheduler"
            ) from exc

        if self._scheduler is not None:
            return
        cron = self.settings.sync.schedule_cron.strip()
        parts = cron.split()
        if len(parts) != 5:
            raise ValueError(f"schedule_cron must have 5 fields, got {cron!r}")
        minute, hour, day, month, day_of_week = parts
        trigger = CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
        )
        sched = BackgroundScheduler()
        sched.add_job(self.tick, trigger=trigger, id="zzgate_sync_tick", replace_existing=True)
        sched.start()
        self._scheduler = sched
        logger.info(
            "SyncScheduler started cron=%s window=%s-%s global_max=%s",
            cron,
            self.settings.sync.window_start_hour,
            self.settings.sync.window_end_hour,
            self.settings.sync.global_concurrency,
        )

    def shutdown(self, wait: bool = True) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=wait)
            self._scheduler = None


def _default_job(tenant_id: str) -> dict[str, Any]:
    """占位：真实环境由调用方注入 SyncPipeline。"""
    return {"tenant_id": tenant_id, "status": "noop"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate sync scheduler (APScheduler)")
    parser.add_argument(
        "--once",
        action="store_true",
        help="run one tick then exit (no background loop)",
    )
    parser.add_argument(
        "--tenants",
        default="",
        help="comma-separated tenant UUIDs (demo/placeholder ok)",
    )
    parser.add_argument(
        "--config",
        default="",
        help="optional settings YAML (no secrets)",
    )
    args = parser.parse_args(argv)

    settings = load_settings(yaml_path=args.config or None)
    tenants = [t.strip() for t in args.tenants.split(",") if t.strip()]
    sched = SyncScheduler.from_settings(settings, job=_default_job, tenant_ids=tenants)
    if args.once:
        print(sched.tick())
        return 0
    sched.start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        sched.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
