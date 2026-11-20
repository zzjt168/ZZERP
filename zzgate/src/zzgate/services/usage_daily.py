"""API 用量日报（必做包 AA）：按租户调用量 + 配额预警。

与包 K ``quota_board``（实时 QPS/日调用快照）区分：本报告按「日报」口径
输出用量、配额占用率与预警等级（ok / warn / critical）。
旁路只读；进程内限流计数器；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

# 占用率阈值（基点：10000 = 100%）
DEFAULT_WARN_BPS = 7000  # 70%
DEFAULT_CRITICAL_BPS = 9000  # 90%

__all__ = [
    "DEFAULT_CRITICAL_BPS",
    "DEFAULT_WARN_BPS",
    "UsageDailyReport",
    "build_usage_daily",
    "classify_usage_alert",
]


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def classify_usage_alert(
    *,
    daily_calls: int,
    daily_quota: int,
    warn_bps: int = DEFAULT_WARN_BPS,
    critical_bps: int = DEFAULT_CRITICAL_BPS,
) -> str:
    """Return ok | warn | critical based on quota occupancy."""
    quota = max(1, int(daily_quota))
    calls = max(0, int(daily_calls))
    bps = int(round(calls * 10000 / quota))
    if bps >= max(1, int(critical_bps)):
        return "critical"
    if bps >= max(1, int(warn_bps)):
        return "warn"
    return "ok"


@dataclass
class UsageDailyReport:
    report_date: str
    items: list[dict[str, Any]]
    warn_count: int
    critical_count: int
    generated_at: str
    warn_bps: int = DEFAULT_WARN_BPS
    critical_bps: int = DEFAULT_CRITICAL_BPS

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "usage_daily",
            "report_date": self.report_date,
            "items": list(self.items),
            "count": len(self.items),
            "warn_count": self.warn_count,
            "critical_count": self.critical_count,
            "warn_bps": self.warn_bps,
            "critical_bps": self.critical_bps,
            "generated_at": self.generated_at,
            "source": "in_process_rate_limiter",
            "readonly": True,
            "note": "配额预警：占用≥warn_bps 为 warn，≥critical_bps 为 critical",
        }


def build_usage_daily(
    *,
    tenant_id: str | None = None,
    now: float | None = None,
    warn_bps: int = DEFAULT_WARN_BPS,
    critical_bps: int = DEFAULT_CRITICAL_BPS,
    report_date: date | str | None = None,
) -> UsageDailyReport:
    """Build per-tenant daily usage report with quota alerts."""
    from zzgate.api.rate_limit import get_rate_limiter

    limiter = get_rate_limiter()
    if tenant_id:
        snaps = [limiter.snapshot(str(tenant_id), now=now).as_dict()]
    else:
        snaps = limiter.board(now=now)

    if report_date is None:
        # Prefer limiter usage_date when available
        day = snaps[0]["usage_date"] if snaps else date.today().isoformat()
    elif isinstance(report_date, date):
        day = report_date.isoformat()
    else:
        day = str(report_date)[:10]

    items: list[dict[str, Any]] = []
    warn_n = 0
    crit_n = 0
    for snap in snaps:
        calls = int(snap.get("daily_calls") or 0)
        quota = int(snap.get("daily_quota") or 1)
        bps = int(round(calls * 10000 / max(1, quota)))
        alert = classify_usage_alert(
            daily_calls=calls,
            daily_quota=quota,
            warn_bps=warn_bps,
            critical_bps=critical_bps,
        )
        if alert == "warn":
            warn_n += 1
        elif alert == "critical":
            crit_n += 1
        items.append(
            {
                "tenant_id": snap.get("tenant_id"),
                "usage_date": snap.get("usage_date") or day,
                "daily_calls": calls,
                "daily_quota": quota,
                "remaining_daily": int(snap.get("remaining_daily") or max(0, quota - calls)),
                "usage_bps": bps,
                "usage_pct": round(bps / 100.0, 2),
                "alert": alert,
                "over_limit_count": int(snap.get("over_limit_count") or 0),
                "daily_over_limit_count": int(snap.get("daily_over_limit_count") or 0),
                "hits_last_minute": int(snap.get("hits_last_minute") or 0),
            }
        )

    items.sort(
        key=lambda r: (
            {"critical": 0, "warn": 1, "ok": 2}.get(str(r["alert"]), 9),
            -int(r["usage_bps"]),
            str(r["tenant_id"]),
        )
    )
    return UsageDailyReport(
        report_date=day,
        items=items,
        warn_count=warn_n,
        critical_count=crit_n,
        generated_at=utc_now_iso(),
        warn_bps=warn_bps,
        critical_bps=critical_bps,
    )
