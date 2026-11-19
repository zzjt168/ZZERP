"""同步状态看板：上次成功、延迟秒数、死信 open 数（可测）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol, Sequence

from zzgate.repo.sync_log import MemorySyncLogStore, SyncLogRecord
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.ops_report import (
    OPS_THRESHOLD_DEAD_LETTER_OPEN,
    OPS_THRESHOLD_SYNC_LAG_SECONDS,
)


def utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SyncLogSource(Protocol):
    def records_for(self, tenant_id: str) -> Sequence[SyncLogRecord]: ...


class DeadLetterCounter(Protocol):
    def count_open(self, tenant_id: str, entity: str | None = None) -> int: ...


@dataclass
class SyncLogAdapter:
    """把 MemorySyncLogStore 适配为 SyncLogSource。"""

    store: MemorySyncLogStore

    def records_for(self, tenant_id: str) -> Sequence[SyncLogRecord]:
        return [r for r in self.store.records if r.tenant_id == tenant_id]


@dataclass
class SyncStatusBoard:
    tenant_id: str
    last_success_at: str | None
    last_success_sync_id: str | None
    last_status: str | None
    lag_seconds: float | None
    dead_letter_open: int
    running_count: int
    failed_count_recent: int
    healthy: bool
    alerts: list[dict[str, Any]] = field(default_factory=list)
    thresholds: dict[str, int] = field(default_factory=dict)
    generated_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "last_success_at": self.last_success_at,
            "last_success_sync_id": self.last_success_sync_id,
            "last_status": self.last_status,
            "lag_seconds": self.lag_seconds,
            "dead_letter_open": self.dead_letter_open,
            "running_count": self.running_count,
            "failed_count_recent": self.failed_count_recent,
            "healthy": self.healthy,
            "alerts": list(self.alerts),
            "thresholds": dict(self.thresholds),
            "generated_at": self.generated_at,
        }


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_sync_status_board(
    *,
    tenant_id: str,
    sync_log: MemorySyncLogStore | SyncLogSource,
    dead_letters: DeadLetterCounter,
    now: datetime | None = None,
    lag_threshold_seconds: int = OPS_THRESHOLD_SYNC_LAG_SECONDS,
    dead_letter_threshold: int = OPS_THRESHOLD_DEAD_LETTER_OPEN,
) -> SyncStatusBoard:
    """看板聚合：上次成功 / 延迟 / 死信数。"""
    n = utc_now(now)
    if isinstance(sync_log, MemorySyncLogStore):
        records = [r for r in sync_log.records if r.tenant_id == tenant_id]
    else:
        records = list(sync_log.records_for(tenant_id))

    # 按 finished/started 时间排序
    def _sort_key(r: SyncLogRecord) -> datetime:
        return _aware(r.finished_at) or _aware(r.started_at) or datetime.min.replace(
            tzinfo=timezone.utc
        )

    ordered = sorted(records, key=_sort_key)
    last = ordered[-1] if ordered else None
    successes = [r for r in ordered if r.status in {"success", "partial"}]
    last_ok = successes[-1] if successes else None

    last_success_at_dt = _aware(last_ok.finished_at if last_ok else None) or _aware(
        last_ok.started_at if last_ok else None
    )
    lag: float | None
    if last_success_at_dt is None:
        lag = None
    else:
        lag = max(0.0, (n - last_success_at_dt).total_seconds())

    dl_open = int(dead_letters.count_open(tenant_id))
    running = sum(1 for r in records if r.status == "running")
    failed_recent = sum(1 for r in ordered[-20:] if r.status == "failed")

    alerts: list[dict[str, Any]] = []
    if lag is not None and lag >= lag_threshold_seconds:
        alerts.append(
            {
                "code": "sync.lag",
                "level": "warn",
                "message": f"sync lag {lag:.0f}s >= {lag_threshold_seconds}s",
                "value": lag,
                "threshold": lag_threshold_seconds,
            }
        )
    if last_success_at_dt is None and records:
        alerts.append(
            {
                "code": "sync.never_success",
                "level": "critical",
                "message": "no successful sync recorded",
                "value": 0,
                "threshold": 1,
            }
        )
    if dl_open >= dead_letter_threshold:
        alerts.append(
            {
                "code": "dead_letter.open",
                "level": "warn",
                "message": f"open dead letters {dl_open} >= {dead_letter_threshold}",
                "value": dl_open,
                "threshold": dead_letter_threshold,
            }
        )

    healthy = not alerts and (last_ok is not None)

    return SyncStatusBoard(
        tenant_id=tenant_id,
        last_success_at=_iso(last_success_at_dt),
        last_success_sync_id=last_ok.sync_id if last_ok else None,
        last_status=last.status if last else None,
        lag_seconds=lag,
        dead_letter_open=dl_open,
        running_count=running,
        failed_count_recent=failed_recent,
        healthy=healthy,
        alerts=alerts,
        thresholds={
            "sync_lag_seconds": lag_threshold_seconds,
            "dead_letter_open": dead_letter_threshold,
        },
        generated_at=_iso(n) or utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def empty_dead_letter_store() -> MemoryDeadLetterStore:
    return MemoryDeadLetterStore()
