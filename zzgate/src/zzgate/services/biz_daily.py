"""经营日报 Agent 骨架：确定性 SQL 汇总 + Webhook 推送钩子。

口径对齐 ``zz.v_ai_biz_daily`` / ``BIZ_DAILY_SELECT_SQL``。
模型只负责中文叙述；数字全部来自本模块确定性聚合。
cron 可配置（默认 Asia/Shanghai ``0 8 * * *``）。
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence
from zoneinfo import ZoneInfo

from zzgate.core.config import (
    DEFAULT_SYNC_TIMEZONE,
    parse_cron_expression,
    validate_timezone,
)
from zzgate.services.webhook import DeliveryRecord, WebhookDispatcher

# 郑总可配：经营日报默认每天 08:00（北京时间）推送
DEFAULT_BIZ_DAILY_CRON = "0 8 * * *"
DEFAULT_BIZ_DAILY_TIMEZONE = DEFAULT_SYNC_TIMEZONE

# 与 db/sql/008_alerts_biz_daily.sql 视图同源
BIZ_DAILY_SELECT_SQL = """
SELECT
    tenant_id,
    report_date,
    sales_doc_count,
    sales_qty_sum,
    sales_fen,
    ar_closing_fen,
    ar_overdue_fen
FROM zz.v_ai_biz_daily
WHERE tenant_id = :tenant_id
  AND report_date = :report_date
""".strip()


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class BizDailySettings:
    """经营日报调度配置（无密钥）。"""

    enabled: bool = True
    timezone: str = DEFAULT_BIZ_DAILY_TIMEZONE
    schedule_cron: str = DEFAULT_BIZ_DAILY_CRON

    def as_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "timezone": self.timezone,
            "schedule_cron": self.schedule_cron,
        }


def load_biz_daily_settings(raw: Mapping[str, Any] | None = None) -> BizDailySettings:
    data = dict(raw or {})
    cron = str(data.get("schedule_cron") or DEFAULT_BIZ_DAILY_CRON)
    parse_cron_expression(cron)
    tz = validate_timezone(str(data.get("timezone") or DEFAULT_BIZ_DAILY_TIMEZONE))
    enabled_raw = data.get("enabled", True)
    if isinstance(enabled_raw, str):
        enabled = enabled_raw.strip().lower() in {"1", "true", "yes", "on"}
    else:
        enabled = bool(enabled_raw)
    return BizDailySettings(enabled=enabled, timezone=tz, schedule_cron=cron)


@dataclass
class SalesDaySample:
    tenant_id: str
    biz_date: date
    sales_fen: int = 0
    doc_count: int = 0
    qty_sum: float = 0.0


@dataclass
class ArDaySample:
    tenant_id: str
    as_of_date: date
    closing_fen: int = 0
    overdue_fen: int = 0


class BizDailySource(Protocol):
    def sales_for(self, tenant_id: str, report_date: date) -> SalesDaySample | None: ...

    def ar_for(self, tenant_id: str, report_date: date) -> ArDaySample | None: ...

    def low_stock_count(self, tenant_id: str) -> int: ...


@dataclass
class MemoryBizDailySource:
    """进程内确定性汇总源（单测 / 无 PG）。"""

    sales: list[SalesDaySample] = field(default_factory=list)
    ar: list[ArDaySample] = field(default_factory=list)
    low_stock_by_tenant: dict[str, int] = field(default_factory=dict)

    def sales_for(self, tenant_id: str, report_date: date) -> SalesDaySample | None:
        matched = [
            s
            for s in self.sales
            if s.tenant_id == tenant_id and s.biz_date == report_date
        ]
        if not matched:
            return None
        return SalesDaySample(
            tenant_id=tenant_id,
            biz_date=report_date,
            sales_fen=sum(s.sales_fen for s in matched),
            doc_count=sum(s.doc_count for s in matched),
            qty_sum=sum(s.qty_sum for s in matched),
        )

    def ar_for(self, tenant_id: str, report_date: date) -> ArDaySample | None:
        matched = [
            a
            for a in self.ar
            if a.tenant_id == tenant_id and a.as_of_date == report_date
        ]
        if not matched:
            return None
        return ArDaySample(
            tenant_id=tenant_id,
            as_of_date=report_date,
            closing_fen=sum(a.closing_fen for a in matched),
            overdue_fen=sum(a.overdue_fen for a in matched),
        )

    def low_stock_count(self, tenant_id: str) -> int:
        return int(self.low_stock_by_tenant.get(tenant_id, 0))


@dataclass
class BizDailyReport:
    tenant_id: str
    report_date: str
    sales_fen: int
    sales_doc_count: int
    sales_qty_sum: float
    ar_closing_fen: int
    ar_overdue_fen: int
    low_stock_count: int
    generated_at: str
    schedule: dict[str, Any] = field(default_factory=dict)
    narrative_hint: str = ""  # 留给模型填中文；骨架不调用 LLM

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "report_date": self.report_date,
            "sales_fen": self.sales_fen,
            "sales_doc_count": self.sales_doc_count,
            "sales_qty_sum": self.sales_qty_sum,
            "ar_closing_fen": self.ar_closing_fen,
            "ar_overdue_fen": self.ar_overdue_fen,
            "low_stock_count": self.low_stock_count,
            "generated_at": self.generated_at,
            "schedule": dict(self.schedule),
            "narrative_hint": self.narrative_hint,
            "sql_ref": "zz.v_ai_biz_daily",
            "amounts_unit": "fen",
        }

    def to_text(self) -> str:
        lines = [
            f"ZZGate 经营日报 {self.report_date}",
            f"tenant: {self.tenant_id}",
            f"销售额(分): {self.sales_fen} / 单据: {self.sales_doc_count} / 数量: {self.sales_qty_sum}",
            f"应收结余(分): {self.ar_closing_fen} / 逾期(分): {self.ar_overdue_fen}",
            f"低于安全线 SKU 数: {self.low_stock_count}",
            f"generated_at: {self.generated_at}",
        ]
        if self.schedule:
            lines.append(
                "schedule: "
                + json.dumps(self.schedule, ensure_ascii=False, sort_keys=True)
            )
        if self.narrative_hint:
            lines.append(f"narrative_hint: {self.narrative_hint}")
        return "\n".join(lines) + "\n"

    def webhook_payload(self) -> dict[str, Any]:
        return {
            "alert_kind": "biz.daily",
            "report": self.as_dict(),
        }


def _as_date(value: date | str | None, *, timezone_name: str) -> date:
    if value is None:
        tz = ZoneInfo(timezone_name)
        return datetime.now(tz).date() - timedelta(days=1)
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def build_biz_daily_report(
    *,
    tenant_id: str,
    source: BizDailySource,
    report_date: date | str | None = None,
    settings: BizDailySettings | None = None,
    now: datetime | None = None,
    low_stock_count: int | None = None,
) -> BizDailyReport:
    cfg = settings or BizDailySettings()
    day = _as_date(report_date, timezone_name=cfg.timezone)
    sales = source.sales_for(tenant_id, day)
    ar = source.ar_for(tenant_id, day)
    low_n = (
        int(low_stock_count)
        if low_stock_count is not None
        else int(source.low_stock_count(tenant_id))
    )
    return BizDailyReport(
        tenant_id=tenant_id,
        report_date=day.isoformat(),
        sales_fen=int(sales.sales_fen if sales else 0),
        sales_doc_count=int(sales.doc_count if sales else 0),
        sales_qty_sum=float(sales.qty_sum if sales else 0.0),
        ar_closing_fen=int(ar.closing_fen if ar else 0),
        ar_overdue_fen=int(ar.overdue_fen if ar else 0),
        low_stock_count=low_n,
        generated_at=utc_now_iso(now),
        schedule=cfg.as_dict(),
        narrative_hint="（骨架）请用本地模型根据上述确定性数字写中文经营简述，勿改数字。",
    )


def push_biz_daily(
    report: BizDailyReport,
    dispatcher: WebhookDispatcher,
    *,
    endpoint_id: str | None = None,
) -> list[DeliveryRecord]:
    """推送钩子：事件 ``ai.alert``，payload.alert_kind=biz.daily。"""
    return dispatcher.enqueue(
        tenant_id=report.tenant_id,
        event="ai.alert",
        payload=report.webhook_payload(),
        endpoint_id=endpoint_id,
    )


def build_and_push_biz_daily(
    *,
    tenant_id: str,
    source: BizDailySource,
    dispatcher: WebhookDispatcher | None = None,
    report_date: date | str | None = None,
    settings: BizDailySettings | None = None,
    push: bool = True,
    endpoint_id: str | None = None,
    now: datetime | None = None,
) -> tuple[BizDailyReport, list[DeliveryRecord]]:
    cfg = settings or BizDailySettings()
    if not cfg.enabled and push:
        report = build_biz_daily_report(
            tenant_id=tenant_id,
            source=source,
            report_date=report_date,
            settings=cfg,
            now=now,
        )
        return report, []
    report = build_biz_daily_report(
        tenant_id=tenant_id,
        source=source,
        report_date=report_date,
        settings=cfg,
        now=now,
    )
    deliveries: list[DeliveryRecord] = []
    if push and dispatcher is not None:
        deliveries = push_biz_daily(report, dispatcher, endpoint_id=endpoint_id)
    return report, deliveries


def write_biz_report(
    report: BizDailyReport,
    path: str | Path | None = None,
    *,
    fmt: str = "text",
) -> str:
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


@dataclass
class BizDailyScheduler:
    """经营日报 cron 骨架；单测可不依赖 APScheduler。"""

    settings: BizDailySettings
    job: Any  # Callable[[str], Any]
    tenant_ids: list[str] = field(default_factory=list)
    _scheduler: Any = field(default=None, init=False, repr=False)

    def tick(self, *, force: bool = False) -> list[tuple[str, str, Any]]:
        if not self.settings.enabled and not force:
            return [("*", "skipped_disabled", None)]
        results: list[tuple[str, str, Any]] = []
        for tid in self.tenant_ids:
            try:
                out = self.job(tid)
                results.append((tid, "ok", out))
            except Exception as exc:  # noqa: BLE001
                results.append((tid, "error", str(exc)))
        return results

    def start(self) -> None:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger
        except ImportError as exc:
            raise RuntimeError("APScheduler required: pip install apscheduler") from exc

        if self._scheduler is not None:
            return
        if not self.settings.enabled:
            return
        minute, hour, day, month, day_of_week = parse_cron_expression(
            self.settings.schedule_cron
        )
        tz = ZoneInfo(self.settings.timezone)
        trigger = CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            timezone=tz,
        )
        sched = BackgroundScheduler(timezone=tz)
        sched.add_job(
            self.tick, trigger=trigger, id="zzgate_biz_daily", replace_existing=True
        )
        sched.start()
        self._scheduler = sched

    def shutdown(self, wait: bool = True) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=wait)
            self._scheduler = None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate business daily report skeleton")
    parser.add_argument("--tenant-id", default="00000000-0000-4000-8000-000000000001")
    parser.add_argument("--date", default=None, help="YYYY-MM-DD（业务日；默认昨天）")
    parser.add_argument("--fmt", choices=("text", "json"), default="text")
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--cron",
        default=DEFAULT_BIZ_DAILY_CRON,
        help="可配置 cron（仅写入报告 schedule，本 CLI 不常驻）",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    settings = load_biz_daily_settings(
        {"schedule_cron": args.cron, "timezone": DEFAULT_BIZ_DAILY_TIMEZONE}
    )
    report = build_biz_daily_report(
        tenant_id=args.tenant_id,
        source=MemoryBizDailySource(),
        report_date=args.date,
        settings=settings,
    )
    body = write_biz_report(report, path=args.out, fmt=args.fmt)
    if args.out is None:
        print(body, end="")
    else:
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
