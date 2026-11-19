"""sync_log 内存实现（对齐 zz.sync_log；单测 / 无 PG 演示）。

可转成 ops_report.SyncStatSample，与 #10 运维日报共用。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from threading import Lock
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from zzgate.services.ops_report import SyncStatSample


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


@dataclass
class SyncLogRecord:
    sync_id: str
    tenant_id: str
    adapter_type: str
    entity: str
    direction: str = "pull"
    status: str = "running"  # running|success|partial|failed
    rows_read: int = 0
    rows_upserted: int = 0
    watermark: datetime | None = None
    started_at: datetime = field(default_factory=_utc_now)
    finished_at: datetime | None = None
    error_summary: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_stat_sample(self) -> SyncStatSample:
        from zzgate.services.ops_report import SyncStatSample

        started = self.started_at
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        finished = self.finished_at
        if finished is not None and finished.tzinfo is None:
            finished = finished.replace(tzinfo=timezone.utc)
        return SyncStatSample(
            tenant_id=self.tenant_id,
            status=self.status,
            started_at=started,
            finished_at=finished,
        )


class MemorySyncLogStore:
    """进程内 sync_log；可按租户 / 自然日（业务时区日）查询。"""

    def __init__(self) -> None:
        self.records: list[SyncLogRecord] = []
        self._lock = Lock()

    def start(
        self,
        *,
        tenant_id: str,
        adapter_type: str,
        entity: str,
        direction: str = "pull",
        meta: dict[str, Any] | None = None,
        sync_id: str | None = None,
    ) -> SyncLogRecord:
        rec = SyncLogRecord(
            sync_id=sync_id or str(uuid.uuid4()),
            tenant_id=tenant_id,
            adapter_type=adapter_type,
            entity=entity,
            direction=direction,
            status="running",
            meta=dict(meta or {}),
        )
        with self._lock:
            self.records.append(rec)
        return rec

    def finish(
        self,
        sync_id: str,
        *,
        status: str,
        rows_read: int = 0,
        rows_upserted: int = 0,
        watermark: datetime | None = None,
        error_summary: str | None = None,
        meta_update: dict[str, Any] | None = None,
    ) -> SyncLogRecord:
        with self._lock:
            for rec in self.records:
                if rec.sync_id == sync_id:
                    rec.status = status
                    rec.rows_read = rows_read
                    rec.rows_upserted = rows_upserted
                    rec.watermark = watermark
                    rec.finished_at = _utc_now()
                    rec.error_summary = error_summary
                    if meta_update:
                        rec.meta.update(meta_update)
                    return rec
        raise KeyError(f"sync_log not found: {sync_id}")

    def latest(self, tenant_id: str, entity: str | None = None) -> SyncLogRecord | None:
        with self._lock:
            items = [
                r
                for r in self.records
                if r.tenant_id == tenant_id
                and (entity is None or r.entity == entity)
            ]
        return items[-1] if items else None

    def for_local_day(
        self,
        tenant_id: str,
        local_day: date,
        *,
        timezone_name: str = "Asia/Shanghai",
    ) -> list[SyncLogRecord]:
        """按业务时区自然日筛选 started_at。"""
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(timezone_name)
        with self._lock:
            out: list[SyncLogRecord] = []
            for rec in self.records:
                if rec.tenant_id != tenant_id:
                    continue
                aware = rec.started_at.replace(tzinfo=timezone.utc).astimezone(tz)
                if aware.date() == local_day:
                    out.append(rec)
            return out

    def today_ok(
        self,
        tenant_id: str,
        *,
        timezone_name: str = "Asia/Shanghai",
        now: datetime | None = None,
    ) -> bool:
        """今天是否已有 success/partial（失败不算成功）。"""
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(timezone_name)
        if now is None:
            local_day = datetime.now(tz).date()
        elif now.tzinfo is None:
            local_day = now.replace(tzinfo=timezone.utc).astimezone(tz).date()
        else:
            local_day = now.astimezone(tz).date()
        rows = self.for_local_day(tenant_id, local_day, timezone_name=timezone_name)
        return any(r.status in {"success", "partial"} for r in rows)

    def list_syncs(self, *, tenant_id: str | None, day: date) -> list[SyncStatSample]:
        """实现 ops_report.SyncStatSource（按 UTC 日，与 MemorySyncStatStore 一致）。"""
        with self._lock:
            out: list[SyncStatSample] = []
            for rec in self.records:
                if tenant_id and rec.tenant_id != tenant_id:
                    continue
                started = rec.started_at
                if started.tzinfo is None:
                    started_d = started.date()
                else:
                    started_d = started.astimezone(timezone.utc).date()
                if started_d != day:
                    continue
                out.append(rec.to_stat_sample())
            return out
