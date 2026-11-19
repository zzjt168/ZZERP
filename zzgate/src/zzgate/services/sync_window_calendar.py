"""同步窗口日历（必做包 M）：每日 17:30 计划 / 实际 / 跳过原因。

旁路只读；无真实密钥。默认 Asia/Shanghai ``30 17 * * *``。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from zzgate.core.config import (
    DEFAULT_SYNC_CRON,
    DEFAULT_SYNC_TIMEZONE,
    Settings,
    load_settings,
    parse_cron_expression,
)
from zzgate.repo.sync_log import MemorySyncLogStore, SyncLogRecord

__all__ = [
    "SKIP_REASONS",
    "SyncWindowCalendar",
    "SyncWindowDay",
    "build_sync_window_calendar",
    "calendar_to_json",
    "calendar_to_markdown",
    "planned_local_datetime",
    "record_skip",
]

# 常见跳过 / 未跑原因（可扩展；写入日历条目）
SKIP_REASONS = (
    "sync.disabled",
    "outside_window",
    "already_ran_today",
    "circuit_open",
    "source_timeout",
    "source_unreachable",
    "manual_skip",
    "holiday",
    "no_tenant",
)


@dataclass
class SyncWindowDay:
    """单日同步窗口条目。"""

    biz_date: str  # YYYY-MM-DD（业务时区）
    planned_at: str  # ISO8601 UTC
    planned_local: str  # 本地墙钟，如 2026-11-19T17:30:00+08:00
    status: str  # planned | success | partial | failed | skipped | missed | running
    actual_started_at: str | None = None
    actual_finished_at: str | None = None
    skip_reason: str | None = None
    sync_id: str | None = None
    rows_upserted: int | None = None
    error_summary: str | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "biz_date": self.biz_date,
            "planned_at": self.planned_at,
            "planned_local": self.planned_local,
            "status": self.status,
            "actual_started_at": self.actual_started_at,
            "actual_finished_at": self.actual_finished_at,
            "skip_reason": self.skip_reason,
            "sync_id": self.sync_id,
            "rows_upserted": self.rows_upserted,
            "error_summary": self.error_summary,
            "notes": list(self.notes),
        }


@dataclass
class SyncWindowCalendar:
    tenant_id: str
    timezone: str
    schedule_cron: str
    from_date: str
    to_date: str
    days: list[SyncWindowDay]
    generated_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_window_calendar",
            "tenant_id": self.tenant_id,
            "timezone": self.timezone,
            "schedule_cron": self.schedule_cron,
            "from_date": self.from_date,
            "to_date": self.to_date,
            "day_count": len(self.days),
            "days": [d.as_dict() for d in self.days],
            "generated_at": self.generated_at,
            "skip_reasons_catalog": list(SKIP_REASONS),
        }


def _parse_date(value: str | date) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return _aware(dt).strftime("%Y-%m-%dT%H:%M:%SZ")  # type: ignore[union-attr]


def planned_local_datetime(
    biz_date: date | str,
    *,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    schedule_cron: str = DEFAULT_SYNC_CRON,
) -> datetime:
    """解析 cron 的 minute/hour，生成当日计划墙钟（带 tz）。"""
    minute, hour, _, _, _ = parse_cron_expression(schedule_cron)
    # 仅支持固定数字；通配时回落 17:30
    try:
        h = int(hour)
        m = int(minute)
    except ValueError:
        h, m = 17, 30
    d = _parse_date(biz_date)
    tz = ZoneInfo(timezone_name)
    return datetime.combine(d, time(hour=h, minute=m), tzinfo=tz)


def _local_day_of(dt: datetime, timezone_name: str) -> date:
    tz = ZoneInfo(timezone_name)
    aware = _aware(dt)
    assert aware is not None
    return aware.astimezone(tz).date()


def _pick_run_for_day(
    records: Sequence[SyncLogRecord],
    *,
    biz_date: date,
    timezone_name: str,
) -> SyncLogRecord | None:
    """选当日最相关一条：优先 success，否则最新一条。"""
    day_recs: list[SyncLogRecord] = []
    for r in records:
        started = _aware(r.started_at)
        if started is None:
            continue
        if _local_day_of(started, timezone_name) == biz_date:
            day_recs.append(r)
    if not day_recs:
        return None
    success = [r for r in day_recs if r.status in {"success", "partial"}]
    pool = success or day_recs
    return sorted(
        pool,
        key=lambda r: _aware(r.started_at) or datetime.min.replace(tzinfo=timezone.utc),
    )[-1]


def record_skip(
    sync_log: MemorySyncLogStore,
    *,
    tenant_id: str,
    reason: str,
    adapter_type: str = "gjp",
    entity: str = "doc_header",
    now: datetime | None = None,
    meta: dict[str, Any] | None = None,
) -> SyncLogRecord:
    """写入一条 skipped 同步日志（供日历展示跳过原因）。"""
    if reason not in SKIP_REASONS and not reason.startswith("custom:"):
        # 允许扩展，但规范内原因优先
        pass
    started = now or datetime.now(timezone.utc)
    if started.tzinfo is not None:
        started_naive = started.astimezone(timezone.utc).replace(tzinfo=None)
    else:
        started_naive = started
    rec = sync_log.start(
        tenant_id=tenant_id,
        adapter_type=adapter_type,
        entity=entity,
        meta={
            "skipped": True,
            "skip_reason": reason,
            **(meta or {}),
        },
    )
    # 回填 started_at 便于按日对齐
    rec.started_at = started_naive
    sync_log.finish(
        rec.sync_id,
        status="skipped",
        error_summary=None,
        meta_update={"skip_reason": reason},
    )
    rec.finished_at = started_naive
    return rec


def build_sync_window_calendar(
    *,
    tenant_id: str,
    from_date: str | date,
    to_date: str | date | None = None,
    sync_log: MemorySyncLogStore | None = None,
    settings: Settings | None = None,
    timezone_name: str | None = None,
    schedule_cron: str | None = None,
    now: datetime | None = None,
    records: Sequence[SyncLogRecord] | None = None,
) -> SyncWindowCalendar:
    """生成 [from, to] 闭区间日历；未到计划时刻且无记录 → planned；已过且无记录 → missed。"""
    cfg = settings or load_settings()
    tz_name = timezone_name or cfg.sync.timezone or DEFAULT_SYNC_TIMEZONE
    cron = schedule_cron or cfg.sync.schedule_cron or DEFAULT_SYNC_CRON
    start = _parse_date(from_date)
    end = _parse_date(to_date) if to_date is not None else start
    if end < start:
        raise ValueError("to_date must be >= from_date")

    if records is None:
        store = sync_log or MemorySyncLogStore()
        records = [r for r in store.records if r.tenant_id == tenant_id]

    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)

    days: list[SyncWindowDay] = []
    cur = start
    while cur <= end:
        planned_local = planned_local_datetime(
            cur, timezone_name=tz_name, schedule_cron=cron
        )
        planned_utc = planned_local.astimezone(timezone.utc)
        run = _pick_run_for_day(records, biz_date=cur, timezone_name=tz_name)

        if run is None:
            if n < planned_utc:
                status = "planned"
                skip_reason = None
            else:
                status = "missed"
                skip_reason = None
            days.append(
                SyncWindowDay(
                    biz_date=cur.isoformat(),
                    planned_at=_iso(planned_utc) or "",
                    planned_local=planned_local.isoformat(),
                    status=status,
                    skip_reason=skip_reason,
                )
            )
        else:
            skip_reason = None
            if run.status == "skipped":
                skip_reason = (
                    (run.meta or {}).get("skip_reason")
                    or run.error_summary
                    or "manual_skip"
                )
            status = run.status
            notes: list[str] = []
            if run.meta.get("skipped"):
                notes.append("recorded_as_skip")
            days.append(
                SyncWindowDay(
                    biz_date=cur.isoformat(),
                    planned_at=_iso(planned_utc) or "",
                    planned_local=planned_local.isoformat(),
                    status=status,
                    actual_started_at=_iso(_aware(run.started_at)),
                    actual_finished_at=_iso(_aware(run.finished_at)),
                    skip_reason=str(skip_reason) if skip_reason else None,
                    sync_id=run.sync_id,
                    rows_upserted=run.rows_upserted,
                    error_summary=run.error_summary,
                    notes=notes,
                )
            )
        cur += timedelta(days=1)

    return SyncWindowCalendar(
        tenant_id=tenant_id,
        timezone=tz_name,
        schedule_cron=cron,
        from_date=start.isoformat(),
        to_date=end.isoformat(),
        days=days,
        generated_at=_iso(n) or "",
    )


def calendar_to_json(cal: SyncWindowCalendar, *, indent: int = 2) -> str:
    return json.dumps(cal.as_dict(), ensure_ascii=False, indent=indent)


def calendar_to_markdown(cal: SyncWindowCalendar) -> str:
    lines = [
        f"# 同步窗口日历 · {cal.tenant_id}",
        "",
        f"- 时区：`{cal.timezone}`",
        f"- cron：`{cal.schedule_cron}`（默认 17:30）",
        f"- 区间：{cal.from_date} → {cal.to_date}",
        f"- 生成：{cal.generated_at}",
        "",
        "| 业务日 | 计划(本地) | 状态 | 实际开始 | 跳过原因 | sync_id |",
        "|--------|------------|------|----------|----------|---------|",
    ]
    for d in cal.days:
        lines.append(
            "| {biz} | {plan} | {st} | {act} | {sk} | {sid} |".format(
                biz=d.biz_date,
                plan=d.planned_local,
                st=d.status,
                act=d.actual_started_at or "—",
                sk=d.skip_reason or "—",
                sid=(d.sync_id or "—")[:8],
            )
        )
    lines.append("")
    return "\n".join(lines)
