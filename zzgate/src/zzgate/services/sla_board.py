"""SLA 达标看板：同步延迟 / API 可用性（包 U）。

旁路只读；进程内可测；无真实密钥。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Iterable, Protocol

from zzgate.services.ops_report import (
    OPS_THRESHOLD_SYNC_LAG_SECONDS,
    SyncStatSample,
    SyncStatSource,
)

# 默认可验收阈值
DEFAULT_SYNC_LAG_SLA_SECONDS = OPS_THRESHOLD_SYNC_LAG_SECONDS  # 3600
DEFAULT_API_AVAILABILITY_TARGET = 0.995  # 99.5%


class RequestSampleSource(Protocol):
    def list_requests(
        self, *, tenant_id: str | None = None
    ) -> Iterable[Any]: ...


@dataclass
class MemoryRequestSampleStore:
    """简易请求样本：status_code + optional business_code。"""

    samples: list[dict[str, Any]] = field(default_factory=list)

    def add(
        self,
        *,
        status_code: int,
        tenant_id: str | None = None,
        business_code: int | None = 0,
        path: str = "/api/v1/health",
    ) -> None:
        self.samples.append(
            {
                "status_code": int(status_code),
                "tenant_id": tenant_id,
                "business_code": business_code,
                "path": path,
            }
        )

    def list_requests(
        self, *, tenant_id: str | None = None
    ) -> list[dict[str, Any]]:
        if not tenant_id:
            return list(self.samples)
        return [s for s in self.samples if s.get("tenant_id") == tenant_id]


@dataclass(frozen=True)
class SlaThresholds:
    sync_lag_seconds: int = DEFAULT_SYNC_LAG_SLA_SECONDS
    api_availability_target: float = DEFAULT_API_AVAILABILITY_TARGET

    def as_dict(self) -> dict[str, Any]:
        return {
            "sync_lag_seconds": self.sync_lag_seconds,
            "api_availability_target": self.api_availability_target,
        }


@dataclass
class SlaMetric:
    name: str
    value: float
    target: float
    unit: str
    met: bool
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "target": self.target,
            "unit": self.unit,
            "met": self.met,
            "detail": dict(self.detail),
        }


@dataclass
class SlaBoard:
    tenant_id: str | None
    report_date: str
    overall_met: bool
    metrics: list[SlaMetric]
    thresholds: dict[str, Any]
    generated_at: str
    note: str = "旁路只读；同步延迟与 API 可用性达标看板"

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "report_date": self.report_date,
            "overall_met": self.overall_met,
            "metrics": [m.as_dict() for m in self.metrics],
            "thresholds": dict(self.thresholds),
            "generated_at": self.generated_at,
            "note": self.note,
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, indent=2) + "\n"

    def to_markdown(self) -> str:
        status = "达标" if self.overall_met else "未达标"
        lines = [
            f"# ZZGate SLA 看板 · {self.report_date}",
            "",
            f"- 租户：`{self.tenant_id or '*'}`",
            f"- 总评：**{status}**",
            f"- 生成：{self.generated_at}",
            "",
            "| 指标 | 实测 | 目标 | 结果 |",
            "|------|------|------|------|",
        ]
        for m in self.metrics:
            mark = "✓" if m.met else "✗"
            lines.append(
                f"| {m.name} | {m.value}{m.unit} | {m.target}{m.unit} | {mark} |"
            )
        lines.append("")
        lines.append(f"> {self.note}")
        lines.append("")
        return "\n".join(lines)


def _is_success_request(sample: Any) -> bool:
    if isinstance(sample, dict):
        status = int(sample.get("status_code") or 0)
        biz = sample.get("business_code")
    else:
        status = int(getattr(sample, "status_code", 0) or 0)
        biz = getattr(sample, "business_code", None)
    if status >= 500:
        return False
    if status in {401, 403}:
        return True  # 鉴权拒绝不算可用性故障
    if biz is not None and int(biz) != 0 and status >= 400:
        # 业务码非 0 且 4xx：计为已响应（可用）
        return True
    return 200 <= status < 500


def build_sla_board(
    *,
    sync_stats: SyncStatSource | None = None,
    request_samples: RequestSampleSource | None = None,
    tenant_id: str | None = None,
    report_date: date | str | None = None,
    thresholds: SlaThresholds | None = None,
    now: datetime | None = None,
    sync_lag_seconds: float | None = None,
) -> SlaBoard:
    """汇总同步延迟与 API 可用性是否达标。"""
    thr = thresholds or SlaThresholds()
    now_dt = now or datetime.now(timezone.utc)
    if isinstance(report_date, date) and not isinstance(report_date, datetime):
        day = report_date
    elif report_date:
        day = date.fromisoformat(str(report_date)[:10])
    else:
        day = now_dt.astimezone(timezone.utc).date() if now_dt.tzinfo else now_dt.date()

    # --- sync lag ---
    max_lag = 0.0
    sync_count = 0
    if sync_lag_seconds is not None:
        max_lag = max(0.0, float(sync_lag_seconds))
        sync_count = 1
    elif sync_stats is not None:
        samples: list[SyncStatSample] = list(
            sync_stats.list_syncs(tenant_id=tenant_id, day=day)
        )
        sync_count = len(samples)
        lags = [float(s.lag_seconds) for s in samples if s.lag_seconds is not None]
        max_lag = max(lags) if lags else 0.0

    sync_met = max_lag <= float(thr.sync_lag_seconds)
    sync_metric = SlaMetric(
        name="sync_lag",
        value=round(max_lag, 3),
        target=float(thr.sync_lag_seconds),
        unit="s",
        met=sync_met,
        detail={"sample_count": sync_count, "report_date": day.isoformat()},
    )

    # --- API availability ---
    total = 0
    ok = 0
    if request_samples is not None:
        for sample in request_samples.list_requests(tenant_id=tenant_id):
            total += 1
            if _is_success_request(sample):
                ok += 1
    availability = 1.0 if total == 0 else (ok / total)
    api_met = availability >= float(thr.api_availability_target)
    api_metric = SlaMetric(
        name="api_availability",
        value=round(availability, 6),
        target=float(thr.api_availability_target),
        unit="",
        met=api_met,
        detail={"total": total, "ok": ok, "fail": total - ok},
    )

    metrics = [sync_metric, api_metric]
    generated = now_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return SlaBoard(
        tenant_id=tenant_id,
        report_date=day.isoformat(),
        overall_met=all(m.met for m in metrics),
        metrics=metrics,
        thresholds=thr.as_dict(),
        generated_at=generated,
    )


__all__ = [
    "DEFAULT_API_AVAILABILITY_TARGET",
    "DEFAULT_SYNC_LAG_SLA_SECONDS",
    "MemoryRequestSampleStore",
    "SlaBoard",
    "SlaMetric",
    "SlaThresholds",
    "build_sla_board",
]
