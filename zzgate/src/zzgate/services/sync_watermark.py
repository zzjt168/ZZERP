"""ERP 复制水位可见（必做包 AE · 精髓 #1）。

按实体展示复制水位、最近成功/失败，以及失败可补跑状态。
与包 J ``sync_watermark_health``（合成分）及包 X ``sync_daily_board``（17:30 槽位）区分：
本报告面向「找数据」一眼看出水位与能否续跑。旁路只读；无真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from zzgate.repo.udm_store import MemorySyncStateStore, SyncStateRecord
from zzgate.services.sync_resume import (
    DEFAULT_SYNC_ENTITIES,
    SyncResumeCheckpoint,
    get_resume_checkpoint,
)

__all__ = [
    "DEFAULT_WATERMARK_ENTITIES",
    "EntityWatermark",
    "SyncWatermarkReport",
    "build_sync_watermark",
    "demo_entity_states",
]

DEFAULT_WATERMARK_ENTITIES: tuple[str, ...] = tuple(DEFAULT_SYNC_ENTITIES) + (
    "stock_snapshot",
    "sale_out",
)


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def demo_entity_states(
    *,
    tenant_id: str = "t1",
    now: datetime | None = None,
) -> list[SyncStateRecord]:
    """演示水位：主数据/单据有水位；sale_out 刻意落后以便看板可见。"""
    n = _utc_now(now).replace(tzinfo=None)
    fresh = n
    stale = n.replace(hour=max(0, n.hour - 6)) if n.hour >= 6 else n
    return [
        SyncStateRecord(
            tenant_id=tenant_id,
            entity="md_product",
            watermark=fresh,
            last_sync_id="sync_demo_md",
            rows_upserted=120,
            updated_at=fresh,
        ),
        SyncStateRecord(
            tenant_id=tenant_id,
            entity="md_partner",
            watermark=fresh,
            last_sync_id="sync_demo_md",
            rows_upserted=45,
            updated_at=fresh,
        ),
        SyncStateRecord(
            tenant_id=tenant_id,
            entity="doc_header",
            watermark=fresh,
            last_sync_id="sync_demo_doc",
            rows_upserted=80,
            updated_at=fresh,
        ),
        SyncStateRecord(
            tenant_id=tenant_id,
            entity="stock_snapshot",
            watermark=fresh,
            last_sync_id="sync_demo_stock",
            rows_upserted=200,
            updated_at=fresh,
        ),
        SyncStateRecord(
            tenant_id=tenant_id,
            entity="sale_out",
            watermark=stale,
            last_sync_id="sync_demo_sale_stale",
            rows_upserted=12,
            updated_at=stale,
            checkpoint={"last_error": "source_timeout", "resumable": True},
        ),
    ]


@dataclass
class EntityWatermark:
    entity: str
    watermark: str | None
    last_sync_id: str | None = None
    rows_upserted: int = 0
    updated_at: str | None = None
    lag_seconds: float | None = None
    last_error: str | None = None
    resumable: bool = False
    status: str = "unknown"  # ok | lagging | failed | missing

    def as_dict(self) -> dict[str, Any]:
        return {
            "entity": self.entity,
            "watermark": self.watermark,
            "last_sync_id": self.last_sync_id,
            "rows_upserted": self.rows_upserted,
            "updated_at": self.updated_at,
            "lag_seconds": self.lag_seconds,
            "last_error": self.last_error,
            "resumable": self.resumable,
            "status": self.status,
        }


@dataclass
class SyncWatermarkReport:
    tenant_id: str
    entities: list[EntityWatermark] = field(default_factory=list)
    resume: dict[str, Any] = field(default_factory=dict)
    generated_at: str = ""
    overall_status: str = "ok"
    resumable_count: int = 0
    missing_count: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_watermark",
            "tenant_id": self.tenant_id,
            "generated_at": self.generated_at,
            "overall_status": self.overall_status,
            "entity_count": len(self.entities),
            "resumable_count": self.resumable_count,
            "missing_count": self.missing_count,
            "entities": [e.as_dict() for e in self.entities],
            "resume": dict(self.resume),
            "readonly": True,
            "note": "实体水位 + 失败可补跑；旁路只读，不写原 ERP",
        }


def _resume_payload(cp: SyncResumeCheckpoint | None) -> dict[str, Any]:
    if cp is None:
        return {
            "has_checkpoint": False,
            "can_resume": False,
            "status": None,
            "run_id": None,
            "next_entity": None,
            "failed_entities": [],
        }
    failed = [
        r.entity
        for r in cp.entity_runs
        if r.status in {"failed", "partial"}
    ]
    can = cp.status in {"partial", "failed", "running"} and cp.next_entity() is not None
    return {
        "has_checkpoint": True,
        "can_resume": can or bool(failed),
        "status": cp.status,
        "run_id": cp.run_id,
        "next_entity": cp.next_entity(),
        "completed": list(cp.completed),
        "failed_entities": failed,
        "checkpoint": cp.as_dict(),
    }


def build_sync_watermark(
    *,
    tenant_id: str,
    entities: Sequence[str] | None = None,
    state_store: MemorySyncStateStore | None = None,
    state_rows: Sequence[SyncStateRecord] | Mapping[str, Mapping[str, Any]] | None = None,
    resume_checkpoint: SyncResumeCheckpoint | None = None,
    use_demo: bool = True,
    now: datetime | None = None,
    lag_threshold_seconds: int = 3600,
) -> SyncWatermarkReport:
    """Build entity watermark board with resumable failure flags."""
    tid = str(tenant_id)
    n = _utc_now(now)
    types = list(entities) if entities is not None else list(DEFAULT_WATERMARK_ENTITIES)

    by_entity: dict[str, SyncStateRecord] = {}
    if state_store is not None:
        for ent in types:
            rec = state_store.get(tid, ent)
            if rec is not None:
                by_entity[ent] = rec
        # also pick up any other known states for this tenant
        for (t, ent), rec in state_store.states.items():
            if t == tid and ent not in by_entity:
                by_entity[ent] = rec
                if ent not in types:
                    types.append(ent)
    elif state_rows is not None:
        if isinstance(state_rows, Mapping):
            for ent, raw in state_rows.items():
                wm = raw.get("watermark")
                if isinstance(wm, str):
                    wm_dt = datetime.fromisoformat(wm.replace("Z", "+00:00")).replace(
                        tzinfo=None
                    )
                else:
                    wm_dt = wm
                by_entity[str(ent)] = SyncStateRecord(
                    tenant_id=tid,
                    entity=str(ent),
                    watermark=wm_dt,
                    last_sync_id=raw.get("last_sync_id"),
                    rows_upserted=int(raw.get("rows_upserted") or 0),
                    checkpoint=dict(raw.get("checkpoint") or {}),
                    updated_at=wm_dt,
                )
        else:
            for rec in state_rows:
                by_entity[rec.entity] = rec
    elif use_demo:
        for rec in demo_entity_states(tenant_id=tid, now=n):
            by_entity[rec.entity] = rec

    cp = resume_checkpoint
    if cp is None:
        try:
            cp = get_resume_checkpoint(tid)
        except Exception:  # noqa: BLE001 — demo path tolerates missing store
            cp = None
    resume = _resume_payload(cp)
    failed_set = set(resume.get("failed_entities") or [])
    next_ent = resume.get("next_entity")

    rows: list[EntityWatermark] = []
    resumable_count = 0
    missing_count = 0
    worst = "ok"

    for ent in types:
        rec = by_entity.get(ent)
        if rec is None:
            missing_count += 1
            rows.append(
                EntityWatermark(
                    entity=ent,
                    watermark=None,
                    status="missing",
                    resumable=ent == next_ent or ent in failed_set,
                )
            )
            if worst == "ok":
                worst = "missing"
            if ent == next_ent or ent in failed_set:
                resumable_count += 1
            continue

        wm = rec.watermark
        lag: float | None = None
        if wm is not None:
            wm_aware = wm if wm.tzinfo else wm.replace(tzinfo=timezone.utc)
            lag = max(0.0, (n - wm_aware.astimezone(timezone.utc)).total_seconds())

        last_error = None
        if isinstance(rec.checkpoint, dict):
            last_error = rec.checkpoint.get("last_error") or rec.checkpoint.get("error")
        resumable = bool(
            (isinstance(rec.checkpoint, dict) and rec.checkpoint.get("resumable"))
            or ent in failed_set
            or ent == next_ent
            or last_error
        )
        if lag is not None and lag > lag_threshold_seconds:
            status = "lagging"
        elif last_error or ent in failed_set:
            status = "failed"
        else:
            status = "ok"
        if resumable:
            resumable_count += 1
        if status == "failed":
            worst = "failed"
        elif status == "lagging" and worst in {"ok", "missing"}:
            worst = "lagging"
        elif status == "missing" and worst == "ok":
            worst = "missing"

        rows.append(
            EntityWatermark(
                entity=ent,
                watermark=_iso(wm),
                last_sync_id=rec.last_sync_id,
                rows_upserted=int(rec.rows_upserted or 0),
                updated_at=_iso(rec.updated_at or wm),
                lag_seconds=lag,
                last_error=str(last_error) if last_error else None,
                resumable=resumable,
                status=status,
            )
        )

    if resume.get("can_resume") and worst == "ok":
        worst = "partial"

    return SyncWatermarkReport(
        tenant_id=tid,
        entities=rows,
        resume=resume,
        generated_at=_iso(n) or "",
        overall_status=worst if worst != "partial" else "partial",
        resumable_count=resumable_count,
        missing_count=missing_count,
    )
