"""同步健康日报与补跑入口（必做包 AH · 精髓 #4）。

每天复制结果白话推送；失败当天看得见；挂一键补跑 CTA。
旁路只读；不写原 ERP；无真实密钥；进程内可测。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

from zzgate.services.boss_health_daily import (
    build_boss_health_daily,
    render_boss_paragraph,
)
from zzgate.services.sync_resume import SyncResumeCheckpoint, get_resume_checkpoint
from zzgate.services.sync_watermark import build_sync_watermark

__all__ = [
    "SYNC_HEALTH_DAILY_VERSION",
    "SyncHealthDaily",
    "build_sync_health_daily",
    "render_sync_health_paragraph",
]

SYNC_HEALTH_DAILY_VERSION = "2026.11.20.ah1"

RESUME_ENDPOINT = "POST /api/v1/sync/resume"


def _utc_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _biz_date(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%d")


def render_sync_health_paragraph(
    *,
    score: int,
    light: str,
    lag_seconds: float | None,
    gap_count: int,
    dead_letter_open: int,
    resumable_count: int,
    can_resume: bool,
    next_entity: str | None,
    failed_entities: Sequence[str],
    missing_doc_nos: Sequence[str] | None = None,
) -> str:
    """白话日报：复制结果 + 失败可见 + 补跑提示。"""
    base = render_boss_paragraph(
        score=score,
        light=light,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
        dead_letter_open=dead_letter_open,
        missing_doc_nos=missing_doc_nos,
    )
    if can_resume or resumable_count > 0:
        ents = list(failed_entities) or ([] if not next_entity else [next_entity])
        ent_txt = "、".join(str(e) for e in ents[:3]) if ents else "失败实体"
        nxt = f"，下一步从 {next_entity} 续跑" if next_entity else ""
        return (
            f"{base}"
            f"今天有 {max(resumable_count, len(ents) or 1)} 类复制失败可补跑"
            f"（{ent_txt}{nxt}）。点一下一键补跑即可续跑，不用等明天。"
        )
    return base + "复制正常，无需补跑。"


@dataclass
class SyncHealthDaily:
    version: str
    tenant_id: str
    biz_date: str
    score: int
    light: str
    paragraph: str
    lag_seconds: float | None
    gap_count: int
    dead_letter_open: int
    resumable_count: int
    failures: list[dict[str, Any]] = field(default_factory=list)
    resume: dict[str, Any] = field(default_factory=dict)
    watermark_summary: dict[str, Any] = field(default_factory=dict)
    generated_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_health_daily",
            "version": self.version,
            "tenant_id": self.tenant_id,
            "biz_date": self.biz_date,
            "generated_at": self.generated_at,
            "score": self.score,
            "light": self.light,
            "paragraph": self.paragraph,
            "lag_seconds": self.lag_seconds,
            "gap_count": self.gap_count,
            "dead_letter_open": self.dead_letter_open,
            "resumable_count": self.resumable_count,
            "failures": list(self.failures),
            "resume": dict(self.resume),
            "watermark": dict(self.watermark_summary),
            "acceptance": {
                "failure_visible": True,  # 日报当天推送即可见
                "one_click_resume": bool(self.resume.get("endpoint")),
                "can_resume_today": bool(self.resume.get("can_resume")),
            },
            "readonly": True,
            "writes_source_erp": False,
            "note": "同步健康日报（精髓 #4）；白话推送；一键补跑；旁路只读不写原 ERP",
        }


def build_sync_health_daily(
    *,
    tenant_id: str,
    lag_seconds: float | None = None,
    gap_count: int | None = None,
    dead_letter_open: int = 0,
    missing_doc_nos: Sequence[str] | None = None,
    resume_checkpoint: SyncResumeCheckpoint | None = None,
    now: datetime | None = None,
    lag_threshold_seconds: int = 3600,
) -> SyncHealthDaily:
    """组装同步健康日报：水位 + 白话 + 补跑 CTA。"""
    tid = str(tenant_id)
    wm = build_sync_watermark(
        tenant_id=tid,
        resume_checkpoint=resume_checkpoint,
        lag_threshold_seconds=lag_threshold_seconds,
        now=now.replace(tzinfo=None)
        if now is not None and now.tzinfo is not None
        else now,
    )
    resume = dict(wm.resume)
    # 显式注入 checkpoint 时 watermark 已挂载；否则再读进程内续跑点兜底
    if resume_checkpoint is None and not resume.get("has_checkpoint"):
        cp = get_resume_checkpoint(tid)
        if cp is not None:
            resume = {
                "has_checkpoint": True,
                "can_resume": cp.status in {"partial", "failed", "running"}
                and cp.next_entity() is not None,
                "status": cp.status,
                "run_id": cp.run_id,
                "next_entity": cp.next_entity(),
                "completed": list(cp.completed),
                "failed_entities": [
                    r.entity
                    for r in cp.entity_runs
                    if r.status in {"failed", "partial"}
                ],
            }

    failures: list[dict[str, Any]] = []
    for ent in wm.entities:
        d = ent.as_dict()
        if d.get("resumable") or d.get("last_error") or d.get("status") in {
            "failed",
            "lagging",
        }:
            failures.append(
                {
                    "entity": d.get("entity"),
                    "status": d.get("status"),
                    "resumable": bool(d.get("resumable")),
                    "last_error": d.get("last_error"),
                    "lag_seconds": d.get("lag_seconds"),
                }
            )

    # 信号：优先显式入参，否则从水位失败推导
    worst_lag = lag_seconds
    if worst_lag is None:
        lags = [
            float(f["lag_seconds"])
            for f in failures
            if f.get("lag_seconds") is not None
        ]
        worst_lag = max(lags) if lags else 120.0
    gap = int(gap_count) if gap_count is not None else max(0, len(failures))

    boss = build_boss_health_daily(
        tenant_id=tid,
        lag_seconds=worst_lag,
        gap_count=gap,
        dead_letter_open=dead_letter_open,
        missing_doc_nos=missing_doc_nos,
        now=now,
    )

    can_resume = bool(resume.get("can_resume")) or wm.resumable_count > 0
    next_entity = resume.get("next_entity")
    failed_entities = list(resume.get("failed_entities") or [])
    if not failed_entities:
        failed_entities = [str(f["entity"]) for f in failures if f.get("entity")]

    paragraph = render_sync_health_paragraph(
        score=boss.score,
        light=boss.light,
        lag_seconds=boss.lag_seconds,
        gap_count=boss.gap_count,
        dead_letter_open=boss.dead_letter_open,
        resumable_count=wm.resumable_count,
        can_resume=can_resume,
        next_entity=str(next_entity) if next_entity else None,
        failed_entities=failed_entities,
        missing_doc_nos=missing_doc_nos,
    )

    resume_cta = {
        **resume,
        "can_resume": can_resume,
        "cta": "一键补跑" if can_resume else "暂无可补跑",
        "endpoint": RESUME_ENDPOINT,
        "method": "POST",
        "path": "/api/v1/sync/resume",
        "hint": "失败当天点一下续跑；旁路只读复制，不写原 ERP",
    }

    return SyncHealthDaily(
        version=SYNC_HEALTH_DAILY_VERSION,
        tenant_id=tid,
        biz_date=_biz_date(now),
        score=boss.score,
        light=boss.light,
        paragraph=paragraph,
        lag_seconds=boss.lag_seconds,
        gap_count=boss.gap_count,
        dead_letter_open=boss.dead_letter_open,
        resumable_count=wm.resumable_count,
        failures=failures,
        resume=resume_cta,
        watermark_summary={
            "overall_status": wm.overall_status,
            "entity_count": len(wm.entities),
            "resumable_count": wm.resumable_count,
            "missing_count": wm.missing_count,
        },
        generated_at=_utc_iso(now),
    )
