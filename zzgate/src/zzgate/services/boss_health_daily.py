"""老板白话健康日报模板（必做包 O）：水位 / 缺号 / 死信 → 一段中文。

输入信号对齐包 J 水位健康分与昨日缺号核对；输出给老板看的白话，
不含密钥、连接串、手机号。旁路只读。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

from zzgate.services.sync_watermark_health import (
    GREEN_MIN,
    YELLOW_MIN,
    SyncWatermarkHealth,
    score_from_signals,
    traffic_light,
)

__all__ = [
    "BOSS_HEALTH_DAILY_VERSION",
    "BossHealthDaily",
    "build_boss_health_daily",
    "render_boss_paragraph",
    "report_to_json",
    "report_to_text",
]

BOSS_HEALTH_DAILY_VERSION = "2026.11.19.o1"

_LIGHT_CN = {"green": "绿灯", "yellow": "黄灯", "red": "红灯"}


def _fmt_lag(lag_seconds: float | None) -> str:
    if lag_seconds is None:
        return "还没有成功同步过"
    sec = max(0.0, float(lag_seconds))
    if sec < 60:
        return f"大约落后 {int(sec)} 秒"
    if sec < 3600:
        return f"大约落后 {int(round(sec / 60))} 分钟"
    hours = sec / 3600.0
    if hours < 24:
        return f"大约落后 {hours:.1f} 小时".replace(".0 ", " ")
    return f"大约落后 {hours / 24.0:.1f} 天".replace(".0 ", " ")


def _sample_missing(missing_doc_nos: Sequence[str], *, limit: int = 3) -> str:
    items = [str(x) for x in missing_doc_nos if str(x).strip()]
    if not items:
        return ""
    head = "、".join(items[:limit])
    if len(items) > limit:
        return f"{head} 等"
    return head


def render_boss_paragraph(
    *,
    score: int,
    light: str,
    lag_seconds: float | None,
    gap_count: int = 0,
    dead_letter_open: int = 0,
    missing_doc_nos: Sequence[str] | None = None,
) -> str:
    """纯函数：三维信号 → 一段白话中文。"""
    light_cn = _LIGHT_CN.get(light, light)
    lag_txt = _fmt_lag(lag_seconds)
    gap = max(0, int(gap_count))
    dl = max(0, int(dead_letter_open))
    missing = list(missing_doc_nos or [])
    sample = _sample_missing(missing)

    if light == "green" and gap == 0 and dl == 0:
        if lag_seconds is None:
            lag_ok = "同步状态待确认"
        elif float(lag_seconds) < 60:
            lag_ok = f"延迟约 {int(max(0.0, float(lag_seconds)))} 秒"
        elif float(lag_seconds) < 3600:
            lag_ok = f"延迟约 {int(round(float(lag_seconds) / 60))} 分钟"
        else:
            lag_ok = lag_txt.replace("大约落后 ", "延迟约 ")
        return (
            f"今天同步水位健康分 {score}（{light_cn}）。"
            f"数据{lag_ok}，缺号 0 张，待处理死信 0 条。整体正常，无需操心。"
        )

    # 黄/红或有缺号/死信
    parts = [
        f"今天同步水位健康分 {score}（{light_cn}）。",
        f"数据{lag_txt}，",
    ]
    if gap == 0:
        parts.append("缺号 0 张，")
    elif sample:
        parts.append(f"缺了 {gap} 张单据（如 {sample}），")
    else:
        parts.append(f"缺了 {gap} 张单据，")

    if dl == 0:
        parts.append("待处理死信 0 条。")
    else:
        parts.append(f"还有 {dl} 条死信没处理。")

    if light == "red" or gap > 0 or dl >= 10:
        parts.append("请让运维先对一下昨天的单子和死信。")
    elif light == "yellow":
        parts.append("建议今天抽空看一眼同步看板。")
    else:
        parts.append("有点小毛刺，不影响大局。")

    return "".join(parts)


@dataclass
class BossHealthDaily:
    version: str
    tenant_id: str
    score: int
    light: str
    lag_seconds: float | None
    gap_count: int
    dead_letter_open: int
    missing_doc_nos: list[str] = field(default_factory=list)
    paragraph: str = ""
    generated_at: str = ""
    thresholds: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "boss_health_daily",
            "version": self.version,
            "tenant_id": self.tenant_id,
            "score": self.score,
            "light": self.light,
            "lag_seconds": self.lag_seconds,
            "gap_count": self.gap_count,
            "dead_letter_open": self.dead_letter_open,
            "missing_doc_nos": list(self.missing_doc_nos),
            "paragraph": self.paragraph,
            "generated_at": self.generated_at,
            "thresholds": dict(self.thresholds),
            "note": "白话日报；旁路只读；无密钥",
        }


def build_boss_health_daily(
    *,
    tenant_id: str,
    lag_seconds: float | None = None,
    gap_count: int = 0,
    dead_letter_open: int = 0,
    missing_doc_nos: Sequence[str] | None = None,
    watermark: SyncWatermarkHealth | None = None,
    now: datetime | None = None,
) -> BossHealthDaily:
    """组装老板白话日报；可注入已有水位报告或原始信号。"""
    missing = [str(x) for x in (missing_doc_nos or [])]
    if watermark is not None:
        score = watermark.score
        light = watermark.light
        lag = watermark.lag_seconds if lag_seconds is None else lag_seconds
        gap = watermark.gap_count if gap_count == 0 and not missing else gap_count
        if gap == 0 and missing:
            gap = len(missing)
        dl = watermark.dead_letter_open if dead_letter_open == 0 else dead_letter_open
    else:
        # 若调用方只给了缺号清单，用其长度作为 gap
        gap = gap_count if gap_count else len(missing)
        wm = score_from_signals(
            tenant_id=tenant_id,
            lag_seconds=lag_seconds,
            gap_count=gap,
            dead_letter_open=dead_letter_open,
            now=now,
        )
        score = wm.score
        light = wm.light
        lag = wm.lag_seconds
        dl = wm.dead_letter_open

    # 再校准灯色（防御）
    light = traffic_light(score)
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    paragraph = render_boss_paragraph(
        score=score,
        light=light,
        lag_seconds=lag,
        gap_count=gap,
        dead_letter_open=dl,
        missing_doc_nos=missing,
    )
    return BossHealthDaily(
        version=BOSS_HEALTH_DAILY_VERSION,
        tenant_id=tenant_id,
        score=score,
        light=light,
        lag_seconds=lag,
        gap_count=gap,
        dead_letter_open=dl,
        missing_doc_nos=missing,
        paragraph=paragraph,
        generated_at=n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        thresholds={"green_min": GREEN_MIN, "yellow_min": YELLOW_MIN},
    )


def report_to_json(report: BossHealthDaily, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_text(report: BossHealthDaily) -> str:
    return report.paragraph + ("\n" if not report.paragraph.endswith("\n") else "")
