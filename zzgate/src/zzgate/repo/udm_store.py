"""UDM 入库：内存实现（单测）+ 可选 SQLAlchemy 实现。

Sprint 2.3：按业务唯一键 upsert，重复同步单据数不变。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Iterable, Protocol


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


@dataclass
class UpsertResult:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0

    @property
    def upserted(self) -> int:
        return self.inserted + self.updated


class UdmStore(Protocol):
    def count(self, entity: str, tenant_id: str) -> int: ...

    def upsert(
        self, entity: str, tenant_id: str, rows: list[dict[str, Any]]
    ) -> UpsertResult: ...

    def fetch(
        self,
        entity: str,
        tenant_id: str,
        filters: dict[str, Any],
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]: ...


@dataclass
class MemoryUdmStore:
    """进程内幂等库，供无 Postgres 时的单测。"""

    products: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    partners: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    docs: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)

    def count(self, entity: str, tenant_id: str, *, include_deleted: bool = False) -> int:
        if entity == "md_product":
            return sum(1 for k in self.products if k[0] == tenant_id)
        if entity == "md_partner":
            return sum(1 for k in self.partners if k[0] == tenant_id)
        if entity == "doc_header":
            n = 0
            for k, row in self.docs.items():
                if k[0] != tenant_id:
                    continue
                if not include_deleted and row.get("deleted_at"):
                    continue
                n += 1
            return n
        raise KeyError(entity)

    def list_docs(
        self, tenant_id: str, *, include_deleted: bool = False
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for key, row in self.docs.items():
            if key[0] != tenant_id:
                continue
            if not include_deleted and row.get("deleted_at"):
                continue
            out.append(dict(row))
        return out

    def mark_deleted(
        self,
        tenant_id: str,
        keys: Iterable[tuple[str, str]],
        *,
        deleted_at: datetime | None = None,
    ) -> int:
        """Mark docs soft-deleted by (doc_no, biz_date). Returns rows newly marked."""
        ts = deleted_at or datetime.now(timezone.utc).replace(tzinfo=None)
        iso = ts.strftime("%Y-%m-%dT%H:%M:%SZ") if ts.tzinfo is None else ts.strftime("%Y-%m-%dT%H:%M:%SZ")
        # store naive UTC iso with Z for API consistency
        marked = 0
        for doc_no, biz in keys:
            key = (tenant_id, str(doc_no), str(biz)[:10])
            row = self.docs.get(key)
            if row is None:
                continue
            if row.get("deleted_at"):
                continue
            row = {**row, "deleted_at": iso, "updated_at": iso}
            self.docs[key] = row
            marked += 1
        return marked

    def clear_deleted(self, tenant_id: str, keys: Iterable[tuple[str, str]]) -> int:
        """Clear tombstone when source doc reappears."""
        cleared = 0
        now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%SZ")
        for doc_no, biz in keys:
            key = (tenant_id, str(doc_no), str(biz)[:10])
            row = self.docs.get(key)
            if row is None or not row.get("deleted_at"):
                continue
            row = {**row, "deleted_at": None, "updated_at": now}
            self.docs[key] = row
            cleared += 1
        return cleared

    def upsert(
        self, entity: str, tenant_id: str, rows: list[dict[str, Any]]
    ) -> UpsertResult:
        result = UpsertResult()
        if entity == "md_product":
            for row in rows:
                key = (tenant_id, str(row["sku_code"]))
                payload = {**row, "tenant_id": tenant_id}
                payload.setdefault("product_id", str(uuid.uuid4()))
                prev = self.products.get(key)
                if prev is None:
                    self.products[key] = payload
                    result.inserted += 1
                elif _business_equal(prev, payload, ("name", "list_price_fen", "unit_cost_fen", "barcode", "uom")):
                    result.unchanged += 1
                else:
                    payload["product_id"] = prev.get("product_id", payload["product_id"])
                    self.products[key] = payload
                    result.updated += 1
            return result
        if entity == "md_partner":
            for row in rows:
                key = (tenant_id, str(row["partner_code"]))
                payload = {**row, "tenant_id": tenant_id}
                payload.setdefault("partner_id", str(uuid.uuid4()))
                prev = self.partners.get(key)
                if prev is None:
                    self.partners[key] = payload
                    result.inserted += 1
                elif _business_equal(prev, payload, ("name", "partner_role", "phone_masked")):
                    result.unchanged += 1
                else:
                    payload["partner_id"] = prev.get("partner_id", payload["partner_id"])
                    self.partners[key] = payload
                    result.updated += 1
            return result
        if entity == "doc_header":
            for row in rows:
                if row.get("_deleted"):
                    # tombstone-only rows are handled by soft_delete helpers
                    continue
                biz = _as_date(row["biz_date"]).isoformat()
                key = (tenant_id, str(row["doc_no"]), biz)
                payload = {**row, "tenant_id": tenant_id, "biz_date": biz}
                payload.setdefault("doc_id", str(uuid.uuid4()))
                # revive if re-synced
                payload["deleted_at"] = None
                prev = self.docs.get(key)
                if prev is None:
                    self.docs[key] = payload
                    result.inserted += 1
                elif _business_equal(
                    prev,
                    payload,
                    ("doc_type", "total_amount_fen", "tax_amount_fen", "status", "source_ref", "deleted_at"),
                ):
                    result.unchanged += 1
                else:
                    payload["doc_id"] = prev.get("doc_id", payload["doc_id"])
                    self.docs[key] = payload
                    result.updated += 1
            return result
        if entity == "merchants":
            # merchants 存储在partners里
            for row in rows:
                key = (tenant_id, str(row.get("merchant_code", str(uuid.uuid4())[:8])))
                payload = {**row, "tenant_id": tenant_id}
                payload.setdefault("partner_id", str(uuid.uuid4()))
                prev = self.partners.get(key)
                if prev is None:
                    self.partners[key] = payload
                    result.inserted += 1
                else:
                    payload["partner_id"] = prev.get("partner_id", payload["partner_id"])
                    self.partners[key] = payload
                    result.updated += 1
            return result
        if entity == "merchant_products":
            # merchant_products 存储在products里
            for row in rows:
                key = (tenant_id, str(row.get("product_code", str(uuid.uuid4())[:8])))
                payload = {**row, "tenant_id": tenant_id}
                payload.setdefault("product_id", str(uuid.uuid4()))
                prev = self.products.get(key)
                if prev is None:
                    self.products[key] = payload
                    result.inserted += 1
                else:
                    payload["product_id"] = prev.get("product_id", payload["product_id"])
                    self.products[key] = payload
                    result.updated += 1
            return result
        if entity == "merchant_orders":
            # merchant_orders 存储在docs里
            for row in rows:
                biz = _as_date(row.get("biz_date", date.today())).isoformat()
                key = (tenant_id, str(row.get("order_no", str(uuid.uuid4())[:8])), biz)
                payload = {**row, "tenant_id": tenant_id, "biz_date": biz}
                payload.setdefault("doc_id", str(uuid.uuid4()))
                payload["deleted_at"] = None
                prev = self.docs.get(key)
                if prev is None:
                    self.docs[key] = payload
                    result.inserted += 1
                else:
                    payload["doc_id"] = prev.get("doc_id", payload["doc_id"])
                    self.docs[key] = payload
                    result.updated += 1
            return result
        if entity == "ai_configs":
            # ai_configs 存储在docs里
            for row in rows:
                key = (tenant_id, str(row.get("config_key", str(uuid.uuid4())[:8])))
                payload = {**row, "tenant_id": tenant_id}
                payload.setdefault("doc_id", str(uuid.uuid4()))
                payload["deleted_at"] = None
                prev = self.docs.get(key)
                if prev is None:
                    self.docs[key] = payload
                    result.inserted += 1
                else:
                    payload["doc_id"] = prev.get("doc_id", payload["doc_id"])
                    self.docs[key] = payload
                    result.updated += 1
            return result
        raise KeyError(entity)

    def fetch(
        self,
        entity: str,
        tenant_id: str,
        filters: dict[str, Any],
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """按实体和过滤条件查询记录"""
        if entity == "merchants":
            # merchants 存储在partners里，键为(tenant_id, merchant_code)
            matches = [
                dict(row)
                for key, row in self.partners.items()
                if key[0] == tenant_id
                and all(row.get(k) == v for k, v in filters.items() if k != "id")
            ]
            # 如果有id筛选，单独处理
            if "id" in filters:
                matches = [r for r in matches if r.get("id") == filters["id"]]
            # 支持 merchant_code 筛选
            if "merchant_code" in filters:
                matches = [r for r in matches if r.get("merchant_code") == filters["merchant_code"]]
            # 分页
            total = len(matches)
            matches = matches[offset : offset + limit]
            return matches

        if entity == "merchant_products":
            # merchant_products 存储在products里
            matches = [
                dict(row)
                for key, row in self.products.items()
                if key[0] == tenant_id
                and all(row.get(k) == v for k, v in filters.items() if k != "id")
            ]
            # 如果有merchant_id筛选
            if "merchant_id" in filters:
                matches = [r for r in matches if r.get("merchant_id") == filters["merchant_id"]]
            # 分页
            total = len(matches)
            matches = matches[offset : offset + limit]
            return matches

        if entity == "merchant_orders":
            # orders 临时存储在docs里，使用 special key format
            matches = []
            for key, row in self.docs.items():
                if key[0] != tenant_id:
                    continue
                # 检查是否是订单记录（有biz_date和doc_no）
                if "biz_date" not in row or "doc_no" not in row:
                    continue
                # 检查过滤条件
                if not all(row.get(k) == v for k, v in filters.items() if k not in ["limit", "offset"]):
                    continue
                # 如果有merchant_id筛选
                if "merchant_id" in filters:
                    if row.get("merchant_id") != filters["merchant_id"]:
                        continue
                matches.append(dict(row))
            # 分页
            matches = matches[offset : offset + limit]
            return matches

        if entity == "ai_configs":
            # ai_configs 临时存储在docs里
            matches = []
            for key, row in self.docs.items():
                if key[0] != tenant_id:
                    continue
                # 检查是否是AI配置记录（有ai_model字段）
                if "ai_model" not in row:
                    continue
                if not all(row.get(k) == v for k, v in filters.items() if k not in ["limit", "offset"]):
                    continue
                matches.append(dict(row))
            # 分页
            matches = matches[offset : offset + limit]
            return matches

        raise KeyError(entity)


def _business_equal(a: dict[str, Any], b: dict[str, Any], fields: tuple[str, ...]) -> bool:
    return all(a.get(f) == b.get(f) for f in fields)


@dataclass
class SyncStateRecord:
    tenant_id: str
    entity: str
    watermark: datetime | None = None
    last_sync_id: str | None = None
    rows_upserted: int = 0
    checkpoint: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime | None = None


@dataclass
class MemorySyncStateStore:
    """检查点内存实现。"""

    states: dict[tuple[str, str], SyncStateRecord] = field(default_factory=dict)

    def get(self, tenant_id: str, entity: str) -> SyncStateRecord | None:
        return self.states.get((tenant_id, entity))

    def save(self, record: SyncStateRecord) -> None:
        record.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        self.states[(record.tenant_id, record.entity)] = record


DEAD_LETTER_STATUSES = frozenset({"open", "retried", "discarded", "resolved"})


@dataclass
class DeadLetterRecord:
    dlq_id: str
    tenant_id: str
    entity: str
    source_ref: str | None
    payload: dict[str, Any]
    error_code: str | None
    error_message: str
    sync_id: str | None = None
    status: str = "open"
    retry_count: int = 0
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )
    updated_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None)
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "dlq_id": self.dlq_id,
            "tenant_id": self.tenant_id,
            "entity": self.entity,
            "source_ref": self.source_ref,
            "payload": self.payload,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "sync_id": self.sync_id,
            "status": self.status,
            "retry_count": self.retry_count,
            "created_at": self.created_at.isoformat() + "Z"
            if self.created_at.tzinfo is None
            else self.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "updated_at": self.updated_at.isoformat() + "Z"
            if self.updated_at.tzinfo is None
            else self.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


@dataclass
class MemoryDeadLetterStore:
    """死信内存实现：脏数据入队，不阻塞同批；支持处理台 list/replay/resolve。"""

    items: list[DeadLetterRecord] = field(default_factory=list)

    def write(
        self,
        *,
        tenant_id: str,
        entity: str,
        payload: dict[str, Any],
        error_message: str,
        error_code: str | None = None,
        source_ref: str | None = None,
        sync_id: str | None = None,
    ) -> DeadLetterRecord:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        rec = DeadLetterRecord(
            dlq_id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            entity=entity,
            source_ref=source_ref,
            payload=payload,
            error_code=error_code,
            error_message=error_message,
            sync_id=sync_id,
            created_at=now,
            updated_at=now,
        )
        self.items.append(rec)
        return rec

    def get(self, dlq_id: str) -> DeadLetterRecord | None:
        for item in self.items:
            if item.dlq_id == dlq_id:
                return item
        return None

    def list(
        self,
        *,
        tenant_id: str | None = None,
        status: str | None = "open",
        entity: str | None = None,
        limit: int = 200,
    ) -> list[DeadLetterRecord]:
        out: list[DeadLetterRecord] = []
        for item in sorted(self.items, key=lambda r: r.created_at, reverse=True):
            if tenant_id and item.tenant_id != tenant_id:
                continue
            if status and item.status != status:
                continue
            if entity and item.entity != entity:
                continue
            out.append(item)
            if len(out) >= max(1, limit):
                break
        return out

    def count_open(self, tenant_id: str, entity: str | None = None) -> int:
        return sum(
            1
            for i in self.items
            if i.tenant_id == tenant_id
            and i.status == "open"
            and (entity is None or i.entity == entity)
        )

    def mark_resolved(self, dlq_id: str) -> DeadLetterRecord:
        rec = self.get(dlq_id)
        if rec is None:
            raise KeyError(dlq_id)
        rec.status = "resolved"
        rec.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return rec

    def replay(self, dlq_id: str) -> DeadLetterRecord:
        """标记 retried 并递增 retry_count；调用方负责用 payload 再入流水线。"""
        rec = self.get(dlq_id)
        if rec is None:
            raise KeyError(dlq_id)
        if rec.status == "resolved":
            raise ValueError("cannot replay a resolved dead letter")
        rec.retry_count += 1
        rec.status = "retried"
        rec.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        return rec

    def purge_older_than(
        self, cutoff: datetime, *, dry_run: bool = True
    ) -> tuple[int, list[str]]:
        """按 created_at 清理早于 cutoff 的死信；返回 (匹配数, 样例 dlq_id)。

        dry_run=True 时只统计不删除（包 H 默认）。
        """
        cut = cutoff
        if cut.tzinfo is not None:
            cut = cut.astimezone(timezone.utc).replace(tzinfo=None)
        victims = [i for i in self.items if i.created_at < cut]
        sample = [i.dlq_id for i in victims[:10]]
        matched = len(victims)
        if not dry_run and victims:
            drop = {i.dlq_id for i in victims}
            self.items = [i for i in self.items if i.dlq_id not in drop]
        return matched, sample
