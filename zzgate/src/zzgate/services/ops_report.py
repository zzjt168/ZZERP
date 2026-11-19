"""运维日报骨架：同步失败 / 延迟 / 死信聚合 + 告警阈值常量。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Protocol

# ---------------------------------------------------------------------------
# 告警阈值（§9 运维；可测常量，勿散落魔法数）
# ---------------------------------------------------------------------------

# 单日同步失败次数告警
OPS_THRESHOLD_SYNC_FAIL_COUNT = 3
# 同步延迟（秒）：距上次成功超过此值告警
OPS_THRESHOLD_SYNC_LAG_SECONDS = 3600
# 未解决死信条数告警
OPS_THRESHOLD_DEAD_LETTER_OPEN = 10
# Webhook 死信（耗尽重试）日增告警
OPS_THRESHOLD_WEBHOOK_DEAD_COUNT = 5


@dataclass(frozen=True)
class OpsThresholds:
    sync_fail_count: int = OPS_THRESHOLD_SYNC_FAIL_COUNT
    sync_lag_seconds: int = OPS_THRESHOLD_SYNC_LAG_SECONDS
    dead_letter_open: int = OPS_THRESHOLD_DEAD_LETTER_OPEN
    webhook_dead_count: int = OPS_THRESHOLD_WEBHOOK_DEAD_COUNT

    def as_dict(self) -> dict[str, int]:
        return {
            "sync_fail_count": self.sync_fail_count,
            "sync_lag_seconds": self.sync_lag_seconds,
            "dead_letter_open": self.dead_letter_open,
            "webhook_dead_count": self.webhook_dead_count,
        }


DEFAULT_THRESHOLDS = OpsThresholds()


@dataclass
class SyncStatSample:
    tenant_id: str
    status: str  # success | partial | failed | running
    started_at: datetime
    finished_at: datetime | None = None
    lag_seconds: float | None = None  # 相对期望水位的延迟；可空


class SyncStatSource(Protocol):
    def list_syncs(
        self, *, tenant_id: str | None, day: date
    ) -> list[SyncStatSample]: ...


class DeadLetterSource(Protocol):
    def count_open(self, tenant_id: str, entity: str | None = None) -> int: ...

    def items_for(self, tenant_id: str | None = None) -> Iterable[Any]: ...


class WebhookDeliverySource(Protocol):
    def deliveries_for(self, tenant_id: str | None = None) -> Iterable[Any]: ...


@dataclass
class MemorySyncStatStore:
    samples: list[SyncStatSample] = field(default_factory=list)

    def add(self, sample: SyncStatSample) -> None:
        self.samples.append(sample)

    def list_syncs(self, *, tenant_id: str | None, day: date) -> list[SyncStatSample]:
        out: list[SyncStatSample] = []
        for s in self.samples:
            if tenant_id and s.tenant_id != tenant_id:
                continue
            started = s.started_at
            if started.tzinfo is None:
                started_d = started.date()
            else:
                started_d = started.astimezone(timezone.utc).date()
            if started_d != day:
                continue
            out.append(s)
        return out


@dataclass
class AlertLine:
    code: str
    level: str  # warn | critical
    message: str
    value: float | int
    threshold: float | int

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "level": self.level,
            "message": self.message,
            "value": self.value,
            "threshold": self.threshold,
        }


@dataclass
class DailyOpsReport:
    report_date: str
    tenant_id: str | None
    sync_fail_count: int
    sync_partial_count: int
    sync_success_count: int
    max_lag_seconds: float
    dead_letter_open: int
    webhook_dead_count: int
    alerts: list[AlertLine]
    thresholds: dict[str, int]
    generated_at: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "report_date": self.report_date,
            "tenant_id": self.tenant_id,
            "sync_fail_count": self.sync_fail_count,
            "sync_partial_count": self.sync_partial_count,
            "sync_success_count": self.sync_success_count,
            "max_lag_seconds": self.max_lag_seconds,
            "dead_letter_open": self.dead_letter_open,
            "webhook_dead_count": self.webhook_dead_count,
            "alerts": [a.as_dict() for a in self.alerts],
            "thresholds": self.thresholds,
            "generated_at": self.generated_at,
        }

    def to_text(self) -> str:
        lines = [
            f"ZZGate 运维日报 {self.report_date}",
            f"tenant: {self.tenant_id or '*'}",
            f"sync fail/partial/success: "
            f"{self.sync_fail_count}/{self.sync_partial_count}/{self.sync_success_count}",
            f"max sync lag (s): {self.max_lag_seconds}",
            f"dead letter open: {self.dead_letter_open}",
            f"webhook dead: {self.webhook_dead_count}",
            f"generated_at: {self.generated_at}",
            "alerts:",
        ]
        if not self.alerts:
            lines.append("  (none)")
        else:
            for a in self.alerts:
                lines.append(f"  [{a.level}] {a.code}: {a.message}")
        lines.append("thresholds: " + json.dumps(self.thresholds, ensure_ascii=False))
        return "\n".join(lines) + "\n"


def _day(value: date | str | None) -> date:
    if value is None:
        return datetime.now(timezone.utc).date()
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def build_daily_report(
    *,
    sync_stats: SyncStatSource,
    dead_letters: Any,
    webhook_dispatcher: Any | None = None,
    tenant_id: str | None = None,
    report_date: date | str | None = None,
    thresholds: OpsThresholds | None = None,
    now: datetime | None = None,
) -> DailyOpsReport:
    day = _day(report_date)
    thr = thresholds or DEFAULT_THRESHOLDS
    samples = sync_stats.list_syncs(tenant_id=tenant_id, day=day)

    fail = sum(1 for s in samples if s.status == "failed")
    partial = sum(1 for s in samples if s.status == "partial")
    success = sum(1 for s in samples if s.status == "success")
    lags = [float(s.lag_seconds) for s in samples if s.lag_seconds is not None]
    max_lag = max(lags) if lags else 0.0

    # 死信 open 数
    if tenant_id:
        dl_open = int(dead_letters.count_open(tenant_id))
    else:
        # 跨租户：遍历 items
        items = list(getattr(dead_letters, "items", []))
        dl_open = sum(1 for i in items if getattr(i, "status", None) == "open")

    wh_dead = 0
    if webhook_dispatcher is not None:
        for d in getattr(webhook_dispatcher, "deliveries", []):
            tid = getattr(d, "tenant_id", None)
            if tenant_id and tid != tenant_id:
                continue
            status = getattr(d, "status", None)
            status_v = status.value if hasattr(status, "value") else str(status)
            created = getattr(d, "created_at", "") or ""
            if status_v == "dead" and created.startswith(day.isoformat()):
                wh_dead += 1

    alerts: list[AlertLine] = []
    if fail >= thr.sync_fail_count:
        alerts.append(
            AlertLine(
                code="sync.fail",
                level="critical" if fail >= thr.sync_fail_count * 2 else "warn",
                message=f"sync failures {fail} >= {thr.sync_fail_count}",
                value=fail,
                threshold=thr.sync_fail_count,
            )
        )
    if max_lag >= thr.sync_lag_seconds:
        alerts.append(
            AlertLine(
                code="sync.lag",
                level="warn",
                message=f"max sync lag {max_lag:.0f}s >= {thr.sync_lag_seconds}s",
                value=max_lag,
                threshold=thr.sync_lag_seconds,
            )
        )
    if dl_open >= thr.dead_letter_open:
        alerts.append(
            AlertLine(
                code="dead_letter.open",
                level="warn",
                message=f"open dead letters {dl_open} >= {thr.dead_letter_open}",
                value=dl_open,
                threshold=thr.dead_letter_open,
            )
        )
    if wh_dead >= thr.webhook_dead_count:
        alerts.append(
            AlertLine(
                code="webhook.dead",
                level="warn",
                message=f"webhook dead {wh_dead} >= {thr.webhook_dead_count}",
                value=wh_dead,
                threshold=thr.webhook_dead_count,
            )
        )

    generated = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return DailyOpsReport(
        report_date=day.isoformat(),
        tenant_id=tenant_id,
        sync_fail_count=fail,
        sync_partial_count=partial,
        sync_success_count=success,
        max_lag_seconds=max_lag,
        dead_letter_open=dl_open,
        webhook_dead_count=wh_dead,
        alerts=alerts,
        thresholds=thr.as_dict(),
        generated_at=generated,
    )


def write_report(
    report: DailyOpsReport,
    path: str | Path | None = None,
    *,
    fmt: str = "text",
) -> str:
    """打印或写文件；返回正文。"""
    fmt_l = (fmt or "text").lower()
    if fmt_l == "json":
        body = json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n"
    else:
        body = report.to_text()
    if path is not None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return body


def yesterday_utc(now: datetime | None = None) -> date:
    n = now or datetime.now(timezone.utc)
    return (n - timedelta(days=1)).date()


def main(argv: list[str] | None = None) -> int:
    """CLI：打印空骨架日报或写文件（无库时用空聚合）。"""
    import argparse

    from zzgate.repo.udm_store import MemoryDeadLetterStore

    parser = argparse.ArgumentParser(description="ZZGate ops daily report skeleton")
    parser.add_argument("--tenant-id", default=None)
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (UTC)")
    parser.add_argument("--fmt", choices=("text", "json"), default="text")
    parser.add_argument("--out", default=None, help="write file path")
    args = parser.parse_args(argv)

    report = build_daily_report(
        sync_stats=MemorySyncStatStore(),
        dead_letters=MemoryDeadLetterStore(),
        webhook_dispatcher=None,
        tenant_id=args.tenant_id,
        report_date=args.date,
    )
    body = write_report(report, path=args.out, fmt=args.fmt)
    if args.out is None:
        print(body, end="")
    else:
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
