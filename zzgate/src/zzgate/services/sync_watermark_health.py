"""同步水位健康分（必做包 J）：延迟 / 缺口 / 死信 → 0–100 + 红黄绿。

与数据质量分（包 C data_health）及布尔看板（包 E sync_status）区分：
本模块专评「同步水位」三维合成分。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.ops_report import (
    OPS_THRESHOLD_DEAD_LETTER_OPEN,
    OPS_THRESHOLD_SYNC_LAG_SECONDS,
)
from zzgate.services.sync_status import build_sync_status_board, utc_now

__all__ = [
    "SyncWatermarkHealth",
    "WatermarkDimension",
    "build_sync_watermark_health",
    "score_from_signals",
    "traffic_light",
    "report_to_json",
    "report_to_markdown",
]

# 权重：延迟 / 缺口 / 死信
_WEIGHTS = {
    "lag": 0.40,
    "gap": 0.35,
    "dead_letter": 0.25,
}

# 交通灯阈值
GREEN_MIN = 80
YELLOW_MIN = 60


def _clamp(value: float) -> int:
    return max(0, min(100, int(round(value))))


def traffic_light(score: int) -> str:
    if score >= GREEN_MIN:
        return "green"
    if score >= YELLOW_MIN:
        return "yellow"
    return "red"


@dataclass
class WatermarkDimension:
    name: str
    score: int
    weight: float
    raw_value: float | int | None = None
    threshold: float | int | None = None
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SyncWatermarkHealth:
    tenant_id: str
    score: int
    light: str  # green | yellow | red
    dimensions: list[WatermarkDimension]
    lag_seconds: float | None = None
    gap_count: int = 0
    dead_letter_open: int = 0
    generated_at: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_watermark_health",
            "tenant_id": self.tenant_id,
            "score": self.score,
            "light": self.light,
            "dimensions": [d.as_dict() for d in self.dimensions],
            "lag_seconds": self.lag_seconds,
            "gap_count": self.gap_count,
            "dead_letter_open": self.dead_letter_open,
            "generated_at": self.generated_at,
            "notes": list(self.notes),
            "thresholds": {
                "green_min": GREEN_MIN,
                "yellow_min": YELLOW_MIN,
                "sync_lag_seconds": OPS_THRESHOLD_SYNC_LAG_SECONDS,
                "dead_letter_open": OPS_THRESHOLD_DEAD_LETTER_OPEN,
            },
        }


def _score_lag(
    lag_seconds: float | None,
    *,
    lag_threshold: int = OPS_THRESHOLD_SYNC_LAG_SECONDS,
) -> WatermarkDimension:
    if lag_seconds is None:
        # 从未成功同步 → 0
        return WatermarkDimension(
            name="lag",
            score=0,
            weight=_WEIGHTS["lag"],
            raw_value=None,
            threshold=lag_threshold,
            detail="no_successful_sync",
        )
    # 线性：0 → 100；threshold → 50；2×threshold → 0
    if lag_seconds <= 0:
        score = 100
    else:
        score = _clamp(100 * (1.0 - lag_seconds / (2.0 * lag_threshold)))
    return WatermarkDimension(
        name="lag",
        score=score,
        weight=_WEIGHTS["lag"],
        raw_value=lag_seconds,
        threshold=lag_threshold,
        detail=f"lag={lag_seconds:.0f}s threshold={lag_threshold}s",
    )


def _score_gap(gap_count: int) -> WatermarkDimension:
    # 每缺 1 单扣 12 分
    score = _clamp(100 - max(0, gap_count) * 12)
    return WatermarkDimension(
        name="gap",
        score=score,
        weight=_WEIGHTS["gap"],
        raw_value=gap_count,
        threshold=0,
        detail=f"missing_or_mismatch={gap_count}",
    )


def _score_dead_letter(
    dead_letter_open: int,
    *,
    dl_threshold: int = OPS_THRESHOLD_DEAD_LETTER_OPEN,
) -> WatermarkDimension:
    score = _clamp(100 - max(0, dead_letter_open) * 8)
    return WatermarkDimension(
        name="dead_letter",
        score=score,
        weight=_WEIGHTS["dead_letter"],
        raw_value=dead_letter_open,
        threshold=dl_threshold,
        detail=f"open={dead_letter_open} threshold={dl_threshold}",
    )


def score_from_signals(
    *,
    tenant_id: str,
    lag_seconds: float | None,
    gap_count: int = 0,
    dead_letter_open: int = 0,
    lag_threshold: int = OPS_THRESHOLD_SYNC_LAG_SECONDS,
    dead_letter_threshold: int = OPS_THRESHOLD_DEAD_LETTER_OPEN,
    now: datetime | None = None,
) -> SyncWatermarkHealth:
    """纯信号评分（无 IO），便于单测。"""
    dims = [
        _score_lag(lag_seconds, lag_threshold=lag_threshold),
        _score_gap(gap_count),
        _score_dead_letter(dead_letter_open, dl_threshold=dead_letter_threshold),
    ]
    overall = _clamp(sum(d.score * d.weight for d in dims))
    n = utc_now(now)
    return SyncWatermarkHealth(
        tenant_id=tenant_id,
        score=overall,
        light=traffic_light(overall),
        dimensions=dims,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
        dead_letter_open=dead_letter_open,
        generated_at=n.strftime("%Y-%m-%dT%H:%M:%SZ"),
        notes=[
            "水位健康分 = 延迟×0.40 + 缺口×0.35 + 死信×0.25",
            f"交通灯：绿≥{GREEN_MIN} 黄≥{YELLOW_MIN} 红<{YELLOW_MIN}",
        ],
    )


def build_sync_watermark_health(
    *,
    tenant_id: str,
    sync_log: MemorySyncLogStore | None = None,
    dead_letters: MemoryDeadLetterStore | None = None,
    gap_count: int = 0,
    lag_seconds: float | None = None,
    now: datetime | None = None,
    lag_threshold: int = OPS_THRESHOLD_SYNC_LAG_SECONDS,
    dead_letter_threshold: int = OPS_THRESHOLD_DEAD_LETTER_OPEN,
) -> SyncWatermarkHealth:
    """从 sync_log / 死信聚合水位健康分；gap_count 可由昨日核对缺号数注入。"""
    dl_store = dead_letters if dead_letters is not None else MemoryDeadLetterStore()
    lag = lag_seconds
    if lag is None and sync_log is not None:
        board = build_sync_status_board(
            tenant_id=tenant_id,
            sync_log=sync_log,
            dead_letters=dl_store,
            now=now,
            lag_threshold_seconds=lag_threshold,
            dead_letter_threshold=dead_letter_threshold,
        )
        lag = board.lag_seconds
    dl_open = int(dl_store.count_open(tenant_id)) if dead_letters is not None else 0

    return score_from_signals(
        tenant_id=tenant_id,
        lag_seconds=lag,
        gap_count=gap_count,
        dead_letter_open=dl_open,
        lag_threshold=lag_threshold,
        dead_letter_threshold=dead_letter_threshold,
        now=now,
    )


def report_to_json(report: SyncWatermarkHealth, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_markdown(report: SyncWatermarkHealth) -> str:
    light_cn = {"green": "绿", "yellow": "黄", "red": "红"}.get(report.light, report.light)
    lines = [
        f"# 同步水位健康分 · `{report.tenant_id}`",
        "",
        f"- 总分：**{report.score}** / 100　灯色：**{light_cn}**（{report.light}）",
        f"- 延迟（秒）：{report.lag_seconds if report.lag_seconds is not None else '—'}",
        f"- 缺口：{report.gap_count}",
        f"- 死信 open：{report.dead_letter_open}",
        f"- 生成时间（UTC）：{report.generated_at}",
        "",
        "| 维度 | 分 | 权重 | 原始值 | 说明 |",
        "|------|----|------|--------|------|",
    ]
    for d in report.dimensions:
        lines.append(
            f"| {d.name} | {d.score} | {d.weight:.2f} | {d.raw_value} | {d.detail} |"
        )
    lines.extend(["", "## 备注", ""])
    for note in report.notes:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)
