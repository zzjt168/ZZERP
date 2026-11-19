"""同步流水线 Sprint 2.1–2.4：取数 → 映射清洗 → upsert / 死信 → 检查点。

不含 2.5–2.7（全量校准 / Webhook / 调度等，留给后续任务）。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from zzgate.adapters.base import BaseAdapter
from zzgate.repo.udm_store import (
    DeadLetterRecord,
    MemoryDeadLetterStore,
    MemorySyncStateStore,
    MemoryUdmStore,
    SyncStateRecord,
    UdmStore,
)


@dataclass
class SyncBatchResult:
    sync_id: str
    tenant_id: str
    entity: str
    rows_read: int = 0
    rows_upserted: int = 0
    rows_inserted: int = 0
    rows_updated: int = 0
    rows_unchanged: int = 0
    rows_dead_letter: int = 0
    quality: dict[str, Any] = field(default_factory=dict)
    watermark: datetime | None = None
    status: str = "success"


class SyncPipeline:
    """编排旁路同步；脏行进死信，同批其余行继续。"""

    def __init__(
        self,
        *,
        adapter: BaseAdapter,
        store: UdmStore | None = None,
        sync_state: MemorySyncStateStore | None = None,
        dead_letters: MemoryDeadLetterStore | None = None,
    ) -> None:
        self.adapter = adapter
        self.store = store or MemoryUdmStore()
        self.sync_state = sync_state or MemorySyncStateStore()
        self.dead_letters = dead_letters or MemoryDeadLetterStore()

    def run_entity(
        self,
        tenant_id: str,
        entity: str,
        *,
        doc_types: set[str] | None = None,
    ) -> SyncBatchResult:
        sync_id = str(uuid.uuid4())
        prior = self.sync_state.get(tenant_id, entity)
        since = prior.watermark if prior else None

        if entity == "doc_header":
            raw_rows = list(self.adapter.fetch_docs(since=since))
        else:
            raw_rows = list(self.adapter.fetch_master(entity))

        mapped = list(self.adapter.map_to_udm(entity, raw_rows))
        good: list[dict[str, Any]] = []
        dlq_count = 0
        quality: dict[str, Any] = {}
        allowed_types = doc_types

        for row in mapped:
            quality = row.get("_quality") or quality
            if "_reject" in row:
                reject = row["_reject"]
                self.dead_letters.write(
                    tenant_id=tenant_id,
                    entity=entity,
                    payload={k: v for k, v in row.items() if not str(k).startswith("_") or k == "_source_ref"},
                    error_code=str(reject.get("code") or "REJECT"),
                    error_message=str(reject.get("message") or "rejected"),
                    source_ref=row.get("_source_ref"),
                    sync_id=sync_id,
                )
                dlq_count += 1
                continue
            if (
                entity == "doc_header"
                and allowed_types is not None
                and str(row.get("doc_type") or "") not in allowed_types
            ):
                # 非核心 doc_type：跳过，不进死信、不 upsert
                continue
            # strip internal keys before upsert
            clean = {k: v for k, v in row.items() if not str(k).startswith("_")}
            if row.get("_source_ref"):
                clean.setdefault("source_ref", row["_source_ref"])
            good.append(clean)

        upsert = self.store.upsert(entity, tenant_id, good)
        watermark = _compute_watermark(entity, raw_rows, mapped, since)

        self.sync_state.save(
            SyncStateRecord(
                tenant_id=tenant_id,
                entity=entity,
                watermark=watermark,
                last_sync_id=sync_id,
                rows_upserted=upsert.upserted,
                checkpoint={
                    "rows_read": len(raw_rows),
                    "rows_ok": len(good),
                    "rows_dead_letter": dlq_count,
                    "quality": quality,
                },
            )
        )

        status = "success"
        if dlq_count and good:
            status = "partial"
        elif dlq_count and not good and raw_rows:
            status = "partial"

        return SyncBatchResult(
            sync_id=sync_id,
            tenant_id=tenant_id,
            entity=entity,
            rows_read=len(raw_rows),
            rows_upserted=upsert.upserted,
            rows_inserted=upsert.inserted,
            rows_updated=upsert.updated,
            rows_unchanged=upsert.unchanged,
            rows_dead_letter=dlq_count,
            quality=quality,
            watermark=watermark,
            status=status,
        )


def _compute_watermark(
    entity: str,
    raw_rows: list[dict[str, Any]],
    mapped: list[dict[str, Any]],
    prior: datetime | None,
) -> datetime | None:
    candidates: list[datetime] = []
    if entity == "doc_header":
        for row in raw_rows:
            raw = row.get("date") or row.get("biz_date")
            dt = _try_parse_dt(raw)
            if dt:
                candidates.append(dt)
        for row in mapped:
            if "_reject" in row:
                continue
            dt = _try_parse_dt(row.get("biz_date"))
            if dt:
                candidates.append(dt)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not candidates:
        return prior or now
    return max(candidates)


def _try_parse_dt(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    text = str(value).strip().replace("Z", "")
    try:
        if "T" in text or " " in text:
            return datetime.fromisoformat(text[:19])
        return datetime.strptime(text[:10].replace("/", "-"), "%Y-%m-%d")
    except ValueError:
        return None


# re-export for callers
__all__ = [
    "SyncPipeline",
    "SyncBatchResult",
    "DeadLetterRecord",
]
