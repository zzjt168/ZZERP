"""APScheduler 闸门：租户串行、全局≤3、同步窗口。"""

from __future__ import annotations

import threading
import time
from datetime import datetime

import pytest

from zzgate.core.config import SyncSettings, load_settings
from zzgate.tasks.scheduler import SyncScheduler, TenantSyncGate


def test_sync_settings_defaults() -> None:
    s = load_settings(environ={"ZZ_ENV": "test"})
    assert s.sync.per_tenant_concurrency == 1
    assert s.sync.global_concurrency == 3
    assert s.sync.window_start_hour == 0
    assert s.sync.window_end_hour == 24
    assert s.sync.schedule_cron == "30 17 * * *"
    assert s.sync.timezone == "Asia/Shanghai"
    assert s.sync.enabled is True


def test_window_outside_skips() -> None:
    gate = TenantSyncGate(
        SyncSettings(window_start_hour=2, window_end_hour=4, timeout_seconds=1)
    )
    assert gate.in_sync_window(datetime(2026, 11, 19, 1, 0)) is False
    assert gate.in_sync_window(datetime(2026, 11, 19, 3, 0)) is True
    with pytest.raises(RuntimeError, match="outside sync window"):
        with gate.acquire("t1", now=datetime(2026, 11, 19, 1, 0)):
            pass


def test_tenant_serial_and_global_cap() -> None:
    gate = TenantSyncGate(SyncSettings(global_concurrency=3, timeout_seconds=2))
    started = threading.Event()
    release = threading.Event()
    errors: list[str] = []
    peak = {"n": 0}

    def worker(tid: str, hold: bool = False) -> None:
        try:
            with gate.acquire(tid, now=datetime(2026, 11, 19, 12, 0)):
                with gate._stats_lock:
                    peak["n"] = max(peak["n"], gate._active_global)
                if hold:
                    started.set()
                    release.wait(timeout=2)
                else:
                    time.sleep(0.05)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{tid}:{exc}")

    # same tenant: second must wait / serialize
    t_hold = threading.Thread(target=worker, args=("A", True))
    t_hold.start()
    assert started.wait(timeout=1)
    # try non-blocking feel: second same tenant with short timeout
    gate_strict = gate
    blocked = []

    def second() -> None:
        t0 = time.monotonic()
        with gate_strict.acquire("A", now=datetime(2026, 11, 19, 12, 0)):
            blocked.append(time.monotonic() - t0)

    t2 = threading.Thread(target=second)
    t2.start()
    time.sleep(0.1)
    release.set()
    t_hold.join(timeout=2)
    t2.join(timeout=2)
    assert not errors
    assert blocked and blocked[0] >= 0.05

    # global peak across 4 tenants never exceeds 3
    release2 = threading.Event()
    ready = []

    def hold_tenant(tid: str) -> None:
        with gate.acquire(tid, now=datetime(2026, 11, 19, 12, 0)):
            ready.append(tid)
            release2.wait(timeout=2)

    threads = [threading.Thread(target=hold_tenant, args=(f"T{i}",)) for i in range(4)]
    for th in threads:
        th.start()
    # wait until 3 are inside
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline and len(ready) < 3:
        time.sleep(0.02)
    assert len(ready) == 3
    assert gate.active_global == 3
    release2.set()
    for th in threads:
        th.join(timeout=2)
    assert gate.active_global == 0
    assert peak["n"] <= 3


def test_scheduler_tick_ok() -> None:
    settings = load_settings(environ={"ZZ_ENV": "test"})
    seen: list[str] = []

    def job(tid: str) -> str:
        seen.append(tid)
        return "done"

    sched = SyncScheduler.from_settings(
        settings, job=job, tenant_ids=["t1", "t2"]
    )
    out = sched.tick(now=datetime(2026, 11, 19, 10, 0))
    assert [x[1] for x in out] == ["ok", "ok"]
    assert seen == ["t1", "t2"]
