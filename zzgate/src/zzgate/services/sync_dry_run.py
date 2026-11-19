"""同步预演 dry-run（必做包 G）：不落库，输出将插入/更新/跳过计数与样例。

旁路只读；不写 UDM、不写 sync_state、不写死信落库（拒绝样例仅内存统计）。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

from zzgate.repo.udm_store import MemoryUdmStore, _as_date, _business_equal
from zzgate.services.sync_pipeline import _compute_watermark

if TYPE_CHECKING:
    from zzgate.adapters.base import BaseAdapter

__all__ = [
    "DryRunSample",
    "SyncDryRunResult",
    "run_sync_dry_run",
    "result_to_json",
]

_SAMPLE_LIMIT = 5

_DOC_COMPARE_FIELDS = ("doc_type", "total_amount_fen", "tax_amount_fen", "status", "source_ref")
_PRODUCT_COMPARE_FIELDS = ("name", "list_price_fen", "unit_cost_fen", "barcode", "uom")
_PARTNER_COMPARE_FIELDS = ("name", "partner_role", "phone_masked")


@dataclass
class DryRunSample:
    action: str  # insert | update | skip | reject
    key: str
    preview: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"action": self.action, "key": self.key, "preview": dict(self.preview)}


@dataclass
class SyncDryRunResult:
    sync_id: str
    tenant_id: str
    entity: str
    dry_run: bool = True
    rows_read: int = 0
    would_insert: int = 0
    would_update: int = 0
    would_skip: int = 0
    would_reject: int = 0
    samples: list[DryRunSample] = field(default_factory=list)
    watermark: datetime | None = None
    status: str = "preview"

    def as_dict(self) -> dict[str, Any]:
        return {
            "sync_id": self.sync_id,
            "tenant_id": self.tenant_id,
            "entity": self.entity,
            "dry_run": True,
            "rows_read": self.rows_read,
            "would_insert": self.would_insert,
            "would_update": self.would_update,
            "would_skip": self.would_skip,
            "would_reject": self.would_reject,
            "samples": [s.as_dict() for s in self.samples],
            "watermark": self.watermark.isoformat() + "Z" if self.watermark else None,
            "status": self.status,
            "persisted": False,
        }


def _row_key(entity: str, tenant_id: str, row: dict[str, Any]) -> str | None:
    if entity == "md_product":
        sku = row.get("sku_code")
        return f"{tenant_id}|sku:{sku}" if sku else None
    if entity == "md_partner":
        code = row.get("partner_code")
        return f"{tenant_id}|partner:{code}" if code else None
    if entity == "doc_header":
        doc_no = row.get("doc_no")
        biz = row.get("biz_date")
        if not doc_no or not biz:
            return None
        try:
            biz_s = _as_date(biz).isoformat()
        except (TypeError, ValueError):
            return None
        return f"{tenant_id}|doc:{doc_no}|{biz_s}"
    return None


def _existing(store: MemoryUdmStore, entity: str, tenant_id: str, row: dict[str, Any]) -> dict[str, Any] | None:
    if entity == "md_product":
        return store.products.get((tenant_id, str(row["sku_code"])))
    if entity == "md_partner":
        return store.partners.get((tenant_id, str(row["partner_code"])))
    if entity == "doc_header":
        biz = _as_date(row["biz_date"]).isoformat()
        return store.docs.get((tenant_id, str(row["doc_no"]), biz))
    return None


def _compare_fields(entity: str) -> tuple[str, ...]:
    if entity == "md_product":
        return _PRODUCT_COMPARE_FIELDS
    if entity == "md_partner":
        return _PARTNER_COMPARE_FIELDS
    return _DOC_COMPARE_FIELDS


def _sample_preview(row: dict[str, Any]) -> dict[str, Any]:
    keep = ("sku_code", "partner_code", "doc_no", "biz_date", "doc_type", "name", "total_amount_fen", "status")
    return {k: row[k] for k in keep if k in row}


def run_sync_dry_run(
    *,
    adapter: BaseAdapter,
    tenant_id: str,
    entity: str,
    store: MemoryUdmStore | None = None,
    doc_types: set[str] | None = None,
    sample_limit: int = _SAMPLE_LIMIT,
) -> SyncDryRunResult:
    """预演同步：读源 → 映射 → 与现有 UDM 比对；不调用 store.upsert。"""
    store = store or MemoryUdmStore()
    sync_id = str(uuid.uuid4())

    if entity == "doc_header":
        raw_rows = list(adapter.fetch_docs(since=None))
    else:
        raw_rows = list(adapter.fetch_master(entity))

    mapped = list(adapter.map_to_udm(entity, raw_rows))
    result = SyncDryRunResult(
        sync_id=sync_id,
        tenant_id=tenant_id,
        entity=entity,
        rows_read=len(raw_rows),
    )
    samples: list[DryRunSample] = []
    fields = _compare_fields(entity)

    for row in mapped:
        if "_reject" in row:
            result.would_reject += 1
            if len(samples) < sample_limit:
                reject = row.get("_reject") or {}
                samples.append(
                    DryRunSample(
                        action="reject",
                        key=str(row.get("_source_ref") or row.get("doc_no") or "?"),
                        preview={
                            "error_code": reject.get("code"),
                            "error_message": reject.get("message"),
                        },
                    )
                )
            continue
        if (
            entity == "doc_header"
            and doc_types is not None
            and str(row.get("doc_type") or "") not in doc_types
        ):
            result.would_skip += 1
            if len(samples) < sample_limit:
                samples.append(
                    DryRunSample(
                        action="skip",
                        key=str(row.get("doc_no") or "?"),
                        preview={"reason": "doc_type_filtered", **_sample_preview(row)},
                    )
                )
            continue

        clean = {k: v for k, v in row.items() if not str(k).startswith("_")}
        if row.get("_source_ref"):
            clean.setdefault("source_ref", row["_source_ref"])
        if entity == "doc_header" and "biz_date" in clean:
            clean["biz_date"] = _as_date(clean["biz_date"]).isoformat()

        key = _row_key(entity, tenant_id, clean) or "?"
        prev = None
        try:
            prev = _existing(store, entity, tenant_id, clean)
        except (KeyError, TypeError, ValueError):
            prev = None

        if prev is None:
            action = "insert"
            result.would_insert += 1
        elif _business_equal(prev, {**clean, "tenant_id": tenant_id}, fields):
            action = "skip"
            result.would_skip += 1
        else:
            action = "update"
            result.would_update += 1

        if len(samples) < sample_limit:
            samples.append(
                DryRunSample(action=action, key=key, preview=_sample_preview(clean))
            )

    result.samples = samples
    result.watermark = _compute_watermark(entity, raw_rows, mapped, None)
    if result.would_reject and (result.would_insert or result.would_update or result.would_skip):
        result.status = "preview_partial"
    elif result.would_reject and not (result.would_insert or result.would_update):
        result.status = "preview_partial"
    else:
        result.status = "preview"
    return result


def result_to_json(result: SyncDryRunResult) -> str:
    return json.dumps(result.as_dict(), ensure_ascii=False, indent=2)
