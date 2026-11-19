"""部分失败续跑（必做包 P）：按实体 checkpoint 续传。

多实体有序同步；已成功实体跳过，从失败/未完成实体继续。
旁路只读源端；进程内 checkpoint 可测。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

from zzgate.repo.udm_store import MemorySyncStateStore, SyncStateRecord
from zzgate.services.sync_pipeline import SyncBatchResult, SyncPipeline

__all__ = [
    "DEFAULT_SYNC_ENTITIES",
    "EntityRunRecord",
    "SyncResumeCheckpoint",
    "SyncResumeResult",
    "MemorySyncResumeStore",
    "run_sync_with_resume",
    "get_resume_checkpoint",
]

DEFAULT_SYNC_ENTITIES: tuple[str, ...] = (
    "md_product",
    "md_partner",
    "doc_header",
)


@dataclass
class EntityRunRecord:
    entity: str
    status: str  # pending | running | success | partial | failed | skipped
    sync_id: str | None = None
    rows_read: int = 0
    rows_upserted: int = 0
    rows_dead_letter: int = 0
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "entity": self.entity,
            "status": self.status,
            "sync_id": self.sync_id,
            "rows_read": self.rows_read,
            "rows_upserted": self.rows_upserted,
            "rows_dead_letter": self.rows_dead_letter,
            "error": self.error,
            "started_at": None
            if self.started_at is None
            else self.started_at.isoformat() + "Z",
            "finished_at": None
            if self.finished_at is None
            else self.finished_at.isoformat() + "Z",
        }


@dataclass
class SyncResumeCheckpoint:
    """租户级多实体续跑检查点。"""

    tenant_id: str
    run_id: str
    entities: list[str] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)
    current_entity: str | None = None
    status: str = "pending"  # pending | running | success | partial | failed
    entity_runs: list[EntityRunRecord] = field(default_factory=list)
    updated_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "run_id": self.run_id,
            "entities": list(self.entities),
            "completed": list(self.completed),
            "current_entity": self.current_entity,
            "status": self.status,
            "entity_runs": [r.as_dict() for r in self.entity_runs],
            "updated_at": None
            if self.updated_at is None
            else self.updated_at.isoformat() + "Z",
            "next_entity": self.next_entity(),
        }

    def next_entity(self) -> str | None:
        done = set(self.completed)
        for ent in self.entities:
            if ent not in done:
                return ent
        return None


@dataclass
class SyncResumeResult:
    tenant_id: str
    run_id: str
    status: str
    resumed: bool
    checkpoint: SyncResumeCheckpoint
    batches: list[SyncBatchResult] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "sync_resume",
            "tenant_id": self.tenant_id,
            "run_id": self.run_id,
            "status": self.status,
            "resumed": self.resumed,
            "checkpoint": self.checkpoint.as_dict(),
            "batches": [
                {
                    "entity": b.entity,
                    "sync_id": b.sync_id,
                    "status": b.status,
                    "rows_read": b.rows_read,
                    "rows_upserted": b.rows_upserted,
                    "rows_dead_letter": b.rows_dead_letter,
                }
                for b in self.batches
            ],
        }


@dataclass
class MemorySyncResumeStore:
    """按 tenant 存最近一次续跑检查点。"""

    by_tenant: dict[str, SyncResumeCheckpoint] = field(default_factory=dict)

    def get(self, tenant_id: str) -> SyncResumeCheckpoint | None:
        return self.by_tenant.get(tenant_id)

    def save(self, cp: SyncResumeCheckpoint) -> None:
        cp.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        self.by_tenant[cp.tenant_id] = cp

    def clear(self, tenant_id: str | None = None) -> None:
        if tenant_id is None:
            self.by_tenant.clear()
        else:
            self.by_tenant.pop(tenant_id, None)


_RESUME_STORE = MemorySyncResumeStore()


def get_resume_store() -> MemorySyncResumeStore:
    return _RESUME_STORE


def reset_resume_store() -> MemorySyncResumeStore:
    global _RESUME_STORE
    _RESUME_STORE = MemorySyncResumeStore()
    return _RESUME_STORE


def get_resume_checkpoint(tenant_id: str) -> SyncResumeCheckpoint | None:
    return _RESUME_STORE.get(tenant_id)


def _entity_ok(status: str) -> bool:
    return status in ("success", "partial", "skipped")


def run_sync_with_resume(
    *,
    pipeline: SyncPipeline,
    tenant_id: str,
    entities: Sequence[str] | None = None,
    resume: bool = True,
    fail_on_entity: str | None = None,
    store: MemorySyncResumeStore | None = None,
    sync_state: MemorySyncStateStore | None = None,
    entity_runner: Callable[[str], SyncBatchResult] | None = None,
) -> SyncResumeResult:
    """按实体顺序同步；``resume=True`` 时跳过已完成实体。

    ``fail_on_entity`` 仅供单测注入失败（跑到该实体时抛错）。
    """
    ents = list(entities or DEFAULT_SYNC_ENTITIES)
    resume_store = store or _RESUME_STORE
    prior = resume_store.get(tenant_id) if resume else None
    resumed = False

    if prior is not None and resume and prior.status in ("failed", "partial", "running"):
        # 续跑：沿用 run_id / completed；实体列表以入参为准（可扩）
        completed = [e for e in prior.completed if e in ents]
        run_id = prior.run_id
        entity_runs = [r for r in prior.entity_runs if r.entity in ents]
        resumed = bool(completed) or prior.status in ("failed", "partial")
        cp = SyncResumeCheckpoint(
            tenant_id=tenant_id,
            run_id=run_id,
            entities=ents,
            completed=list(completed),
            current_entity=None,
            status="running",
            entity_runs=list(entity_runs),
        )
    else:
        run_id = f"srun_{uuid.uuid4().hex[:12]}"
        cp = SyncResumeCheckpoint(
            tenant_id=tenant_id,
            run_id=run_id,
            entities=ents,
            completed=[],
            current_entity=None,
            status="running",
            entity_runs=[],
        )

    resume_store.save(cp)
    batches: list[SyncBatchResult] = []
    failed = False
    had_partial = False

    for entity in ents:
        if entity in cp.completed:
            # 已成功实体：跳过
            if not any(r.entity == entity and r.status == "skipped" for r in cp.entity_runs):
                # 仅在本趟显式记一条 skipped（避免重复刷屏）
                if resumed:
                    cp.entity_runs.append(
                        EntityRunRecord(entity=entity, status="skipped")
                    )
            continue

        cp.current_entity = entity
        resume_store.save(cp)
        started = datetime.now(timezone.utc).replace(tzinfo=None)
        rec = EntityRunRecord(
            entity=entity, status="running", started_at=started
        )
        cp.entity_runs.append(rec)

        try:
            if fail_on_entity and entity == fail_on_entity:
                raise RuntimeError(f"injected failure on entity={entity}")
            if entity_runner is not None:
                batch = entity_runner(entity)
            else:
                batch = pipeline.run_entity(tenant_id, entity)
            batches.append(batch)
            rec.sync_id = batch.sync_id
            rec.rows_read = batch.rows_read
            rec.rows_upserted = batch.rows_upserted
            rec.rows_dead_letter = batch.rows_dead_letter
            rec.status = batch.status if batch.status in ("success", "partial") else "success"
            if batch.status == "partial":
                had_partial = True
            # 实体级成功即记入 completed（partial 也算完成，脏行在死信）
            if _entity_ok(rec.status):
                cp.completed.append(entity)
                # 同步把续跑进度写入 sync_state.checkpoint
                state_store = sync_state or pipeline.sync_state
                prior_state = state_store.get(tenant_id, entity)
                state_store.save(
                    SyncStateRecord(
                        tenant_id=tenant_id,
                        entity=entity,
                        watermark=batch.watermark
                        if batch.watermark is not None
                        else (prior_state.watermark if prior_state else None),
                        last_sync_id=batch.sync_id,
                        rows_upserted=batch.rows_upserted,
                        checkpoint={
                            **(prior_state.checkpoint if prior_state else {}),
                            "resume_run_id": run_id,
                            "resume_completed": list(cp.completed),
                            "entity_status": rec.status,
                        },
                    )
                )
        except Exception as exc:  # noqa: BLE001
            rec.status = "failed"
            rec.error = str(exc)[:500]
            failed = True
            rec.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            cp.current_entity = entity
            cp.status = "failed"
            resume_store.save(cp)
            break
        finally:
            if rec.finished_at is None:
                rec.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)

    if not failed:
        cp.current_entity = None
        if had_partial:
            cp.status = "partial"
        elif len(cp.completed) == len(ents):
            cp.status = "success"
        else:
            cp.status = "partial"
        resume_store.save(cp)

    return SyncResumeResult(
        tenant_id=tenant_id,
        run_id=run_id,
        status=cp.status,
        resumed=resumed,
        checkpoint=cp,
        batches=batches,
    )
