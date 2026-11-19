"""17:30 日同步水位看板（必做包 X）：各实体 last_ok / lag / 失败原因。

与包 E ``sync_status``（租户级聚合）及包 J ``sync_watermark_health``（合成分）区分：
本模块按 **实体** 列出上次成功时刻、相对期望窗口的延迟、最近失败原因。
默认期望窗口 = Asia/Shanghai 当日 17:30（``DEFAULT_SYNC_CRON``）。
旁路只读；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from zzgate.core.config import (
    DEFAULT_SYNC_CRON,
    DEFAULT_SYNC_TIMEZONE,
    parse_cron_expression,
)
from zzgate.repo.sync_log import MemorySyncLogStore, SyncLogRecord
from zzgate.services.sync_resume import DEFAULT_SYNC_ENTITIES

__all__ = [
    "DEFAULT_DAILY_BOARD_ENTITIES",
    "EntitySyncWaterLevel",
    "SyncDailyBoard",
    "build_sync_daily_board",
    "expected_slot_utc",
]

DEFAULT_DAILY_BOARD_ENTITIES: tuple[str, ...] = tuple(DEFAULT_SYNC_ENTITIES) + (
    "stock_snapshot",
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


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def expected_slot_utc(
    *,
    now: datetime | None = None,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
) -> datetime:
    """业务时区当日 cron 槽位（默认 17:30）转 UTC。"""
    n = utc_now(now)
    tz = ZoneInfo(timezone_name)
    local = n.astimezone(tz)
    try:
        minute, hour, *_ = parse_cron_expression(schedule_cron)
        mm = int(minute) if str(minute).isdigit() else 30
        hh = int(hour) if str(hour).isdigit() else 17
    except ValueError:
        hh, mm = 17, 30
    slot_local = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return slot_local.astimezone(timezone.utc)


@dataclass
class EntitySyncWaterLevel:
    entity: str
    last_ok_at: str | None
    last_ok_sync_id: str | None
    lag_seconds: float | None
    last_status: str | None
    fail_reason: str | None
    rows_upserted: int = 0
    healthy: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "entity": self.entity,
            "last_ok": self.last_ok_at,
            "last_ok_sync_id": self.last_ok_sync_id,
            "lag_seconds": self.lag_seconds,
            "last_status": self.last_status,
            "fail_reason": self.fail_reason,
            "rows_upserted": self.rows_upserted,
            "healthy": self.healthy,
        }


@dataclass
class SyncDailyBoard:
    tenant_id: str
    expected_slot_at: str
    schedule_cron: str
    timezone: str
    entities: list[EntitySyncWaterLevel]
    overall_healthy: bool
    lag_threshold_seconds: int
    generated_at: str
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_daily_board",
            "tenant_id": self.tenant_id,
            "expected_slot_at": self.expected_slot_at,
            "schedule_cron": self.schedule_cron,
            "timezone": self.timezone,
            "entities": [e.as_dict() for e in self.entities],
            "overall_healthy": self.overall_healthy,
            "lag_threshold_seconds": self.lag_threshold_seconds,
            "generated_at": self.generated_at,
            "notes": list(self.notes),
        }


def _records_for(
    sync_log: MemorySyncLogStore | Sequence[SyncLogRecord],
    tenant_id: str,
) -> list[SyncLogRecord]:
    if isinstance(sync_log, MemorySyncLogStore):
        return [r for r in sync_log.records if r.tenant_id == tenant_id]
    return [r for r in sync_log if r.tenant_id == tenant_id]


def _latest_success(recs: list[SyncLogRecord], entity: str) -> SyncLogRecord | None:
    ok = [
        r
        for r in recs
        if r.entity == entity and r.status == "success" and r.finished_at is not None
    ]
    if not ok:
        return None
    return max(ok, key=lambda r: _aware(r.finished_at) or datetime.min.replace(tzinfo=timezone.utc))


def _latest_any(recs: list[SyncLogRecord], entity: str) -> SyncLogRecord | None:
    matched = [r for r in recs if r.entity == entity]
    if not matched:
        return None

    def _key(r: SyncLogRecord) -> datetime:
        end = _aware(r.finished_at) or _aware(r.started_at)
        return end or datetime.min.replace(tzinfo=timezone.utc)

    return max(matched, key=_key)


def build_sync_daily_board(
    *,
    tenant_id: str,
    sync_log: MemorySyncLogStore | Sequence[SyncLogRecord],
    entities: Sequence[str] | None = None,
    now: datetime | None = None,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
    lag_threshold_seconds: int = 3600,
) -> SyncDailyBoard:
    """按实体聚合 last_ok / lag / 失败原因。"""
    n = utc_now(now)
    slot = expected_slot_utc(
        now=n, timezone_name=timezone_name, schedule_cron=schedule_cron
    )
    # 若尚未到今日窗口，以昨日窗口为期望水位（便于白天巡检）
    if n < slot:
        slot = slot - timedelta(days=1)

    entity_list = list(entities) if entities else list(DEFAULT_DAILY_BOARD_ENTITIES)
    recs = _records_for(sync_log, tenant_id)
    rows: list[EntitySyncWaterLevel] = []
    notes: list[str] = []

    for ent in entity_list:
        success = _latest_success(recs, ent)
        latest = _latest_any(recs, ent)
        last_ok_at = _aware(success.finished_at) if success else None
        lag: float | None = None
        if last_ok_at is not None:
            # 距上次成功的秒数（运维水位）
            lag = max(0.0, (n - last_ok_at).total_seconds())
            # 若从未赶上期望槽，额外把「落后期望槽」写进 notes
            if last_ok_at < slot:
                behind = (slot - last_ok_at).total_seconds()
                notes.append(f"{ent}: behind expected slot by {int(behind)}s")

        fail_reason: str | None = None
        last_status = latest.status if latest else None
        if latest and latest.status in {"failed", "partial"}:
            fail_reason = latest.error_summary or f"status={latest.status}"
        elif success is None and latest is None:
            fail_reason = "never_synced"
            notes.append(f"{ent}: never synced")
        elif success is None and latest is not None:
            fail_reason = latest.error_summary or f"no_success; last={latest.status}"

        healthy = True
        if success is None:
            healthy = False
        elif lag is not None and lag > lag_threshold_seconds:
            healthy = False
        if latest and latest.status == "failed":
            healthy = False

        rows.append(
            EntitySyncWaterLevel(
                entity=ent,
                last_ok_at=_iso(last_ok_at),
                last_ok_sync_id=success.sync_id if success else None,
                lag_seconds=lag,
                last_status=last_status,
                fail_reason=fail_reason,
                rows_upserted=int(success.rows_upserted) if success else 0,
                healthy=healthy,
            )
        )

    overall = all(r.healthy for r in rows) if rows else False
    return SyncDailyBoard(
        tenant_id=tenant_id,
        expected_slot_at=_iso(slot) or "",
        schedule_cron=schedule_cron,
        timezone=timezone_name,
        entities=rows,
        overall_healthy=overall,
        lag_threshold_seconds=lag_threshold_seconds,
        generated_at=_iso(n) or "",
        notes=notes,
    )
