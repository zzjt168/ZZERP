"""单据软删墓碑：源端删除 → UDM deleted_at（必做包 I）。

旁路只读：只改本地 UDM，不写原 ERP。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Iterable, Protocol


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _as_date_iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def doc_business_key(tenant_id: str, row: dict[str, Any]) -> tuple[str, str, str]:
    return (tenant_id, str(row["doc_no"]), _as_date_iso(row["biz_date"]))


class SoftDeleteStore(Protocol):
    def list_docs(
        self, tenant_id: str, *, include_deleted: bool = False
    ) -> list[dict[str, Any]]: ...

    def mark_deleted(
        self,
        tenant_id: str,
        keys: Iterable[tuple[str, str]],
        *,
        deleted_at: datetime | None = None,
    ) -> int: ...

    def clear_deleted(self, tenant_id: str, keys: Iterable[tuple[str, str]]) -> int: ...


@dataclass
class TombstoneReconcileResult:
    tenant_id: str
    live_keys: int
    marked_deleted: int
    revived: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "live_keys": self.live_keys,
            "marked_deleted": self.marked_deleted,
            "revived": self.revived,
        }


def live_doc_keys(tenant_id: str, rows: Iterable[dict[str, Any]]) -> set[tuple[str, str, str]]:
    """Build (tenant, doc_no, biz_date) set from mapped/clean UDM rows (skip rejects)."""
    keys: set[tuple[str, str, str]] = set()
    for row in rows:
        if "_reject" in row:
            continue
        if row.get("deleted_at") or row.get("_deleted"):
            continue
        if "doc_no" not in row or "biz_date" not in row:
            continue
        keys.add(doc_business_key(tenant_id, row))
    return keys


def apply_row_tombstones(
    store: SoftDeleteStore,
    tenant_id: str,
    rows: Iterable[dict[str, Any]],
    *,
    deleted_at: datetime | None = None,
) -> int:
    """Rows flagged ``_deleted`` / ``deleted_at`` → mark UDM soft-deleted."""
    keys: list[tuple[str, str]] = []
    for row in rows:
        if not (row.get("_deleted") or row.get("deleted_at")):
            continue
        if "doc_no" not in row or "biz_date" not in row:
            continue
        keys.append((str(row["doc_no"]), _as_date_iso(row["biz_date"])))
    if not keys:
        return 0
    return store.mark_deleted(tenant_id, keys, deleted_at=deleted_at or utc_now())


def reconcile_doc_tombstones(
    store: SoftDeleteStore,
    tenant_id: str,
    live_keys: set[tuple[str, str, str]],
    *,
    deleted_at: datetime | None = None,
) -> TombstoneReconcileResult:
    """Compare UDM docs vs live source keys; missing → deleted_at；重新出现 → 清墓碑。"""
    now = deleted_at or utc_now()
    existing = store.list_docs(tenant_id, include_deleted=True)
    to_delete: list[tuple[str, str]] = []
    to_revive: list[tuple[str, str]] = []
    live_pairs = {(k[1], k[2]) for k in live_keys if k[0] == tenant_id}

    for row in existing:
        pair = (str(row["doc_no"]), _as_date_iso(row["biz_date"]))
        is_deleted = bool(row.get("deleted_at"))
        if pair not in live_pairs and not is_deleted:
            to_delete.append(pair)
        elif pair in live_pairs and is_deleted:
            to_revive.append(pair)

    marked = store.mark_deleted(tenant_id, to_delete, deleted_at=now) if to_delete else 0
    revived = store.clear_deleted(tenant_id, to_revive) if to_revive else 0
    return TombstoneReconcileResult(
        tenant_id=tenant_id,
        live_keys=len(live_pairs),
        marked_deleted=marked,
        revived=revived,
    )


__all__ = [
    "SoftDeleteStore",
    "TombstoneReconcileResult",
    "apply_row_tombstones",
    "doc_business_key",
    "live_doc_keys",
    "reconcile_doc_tombstones",
    "utc_now",
]
