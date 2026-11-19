"""应收日切快照（必做包 J）：按日冻结余额，可回溯。

计算口径复用 ar_aging；进程内 MemoryArDaycutStore 供单测与 CLI；
落库目标为 zz.ar_ap_balance（as_of_date + frozen_at），见 db/sql/010_ar_daycut.sql。
旁路只读源 ERP；不写客户原库。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from zzgate.services.ar_aging import (
    OpenDoc,
    PaymentAlloc,
    compute_ar_balances,
    load_ar_fixture,
)

__all__ = [
    "ArDaycutFreezeResult",
    "ArDaycutSnapshot",
    "MemoryArDaycutStore",
    "freeze_ar_daycut",
    "recall_ar_daycut",
    "reset_ar_daycut_store",
    "get_ar_daycut_store",
    "snapshot_to_json",
    "snapshot_to_markdown",
]


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


@dataclass
class ArDaycutSnapshot:
    tenant_id: str
    as_of_date: str
    freeze_run_id: str
    frozen_at: str
    balances: list[dict[str, Any]] = field(default_factory=list)
    total_closing_fen: int = 0
    partner_count: int = 0
    immutable: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "ar_daycut",
            "tenant_id": self.tenant_id,
            "as_of_date": self.as_of_date,
            "freeze_run_id": self.freeze_run_id,
            "frozen_at": self.frozen_at,
            "partner_count": self.partner_count,
            "total_closing_fen": self.total_closing_fen,
            "immutable": self.immutable,
            "balances": list(self.balances),
        }


@dataclass
class ArDaycutFreezeResult:
    snapshot: ArDaycutSnapshot
    created: bool
    overwritten: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            **self.snapshot.as_dict(),
            "created": self.created,
            "overwritten": self.overwritten,
        }


@dataclass
class MemoryArDaycutStore:
    """进程内日切快照：key=(tenant_id, as_of_date)。"""

    _rows: dict[tuple[str, str], ArDaycutSnapshot] = field(default_factory=dict)

    def put(self, snap: ArDaycutSnapshot, *, force: bool = False) -> ArDaycutFreezeResult:
        key = (snap.tenant_id, snap.as_of_date)
        existed = key in self._rows
        if existed and not force:
            return ArDaycutFreezeResult(
                snapshot=self._rows[key],
                created=False,
                overwritten=False,
            )
        self._rows[key] = snap
        return ArDaycutFreezeResult(
            snapshot=snap,
            created=not existed,
            overwritten=existed,
        )

    def get(self, tenant_id: str, as_of: date | str) -> ArDaycutSnapshot | None:
        return self._rows.get((tenant_id, _as_date(as_of).isoformat()))

    def list_dates(self, tenant_id: str) -> list[str]:
        return sorted(d for (tid, d) in self._rows if tid == tenant_id)

    def clear(self) -> None:
        self._rows.clear()


_STORE: MemoryArDaycutStore | None = None


def get_ar_daycut_store() -> MemoryArDaycutStore:
    global _STORE
    if _STORE is None:
        _STORE = MemoryArDaycutStore()
    return _STORE


def reset_ar_daycut_store() -> MemoryArDaycutStore:
    store = MemoryArDaycutStore()
    global _STORE
    _STORE = store
    return store


def freeze_ar_daycut(
    *,
    tenant_id: str,
    as_of: date | str,
    docs: Iterable[OpenDoc],
    payments: Iterable[PaymentAlloc] | None = None,
    opening_by_partner: dict[str, int] | None = None,
    store: MemoryArDaycutStore | None = None,
    force: bool = False,
    now: datetime | None = None,
    overdue_after_days: int = 30,
) -> ArDaycutFreezeResult:
    """按日冻结应收余额；同日已存在且 force=False 则返回既有快照（不可变）。"""
    as_of_d = _as_date(as_of)
    balances = compute_ar_balances(
        as_of=as_of_d,
        docs=docs,
        payments=payments,
        opening_by_partner=opening_by_partner,
        overdue_after_days=overdue_after_days,
    )
    frozen_at = _utc_now(now)
    snap = ArDaycutSnapshot(
        tenant_id=tenant_id,
        as_of_date=as_of_d.isoformat(),
        freeze_run_id=str(uuid.uuid4()),
        frozen_at=_iso(frozen_at),
        balances=[b.as_dict() for b in balances],
        total_closing_fen=sum(int(b.closing_fen) for b in balances),
        partner_count=len(balances),
        immutable=True,
    )
    target = store or get_ar_daycut_store()
    return target.put(snap, force=force)


def freeze_ar_daycut_from_fixture(
    *,
    tenant_id: str,
    fixture_path: Path | str,
    store: MemoryArDaycutStore | None = None,
    force: bool = False,
    as_of: date | str | None = None,
) -> ArDaycutFreezeResult:
    fixture_as_of, docs, payments, _ = load_ar_fixture(fixture_path)
    return freeze_ar_daycut(
        tenant_id=tenant_id,
        as_of=as_of or fixture_as_of,
        docs=docs,
        payments=payments,
        store=store,
        force=force,
    )


def recall_ar_daycut(
    *,
    tenant_id: str,
    as_of: date | str,
    store: MemoryArDaycutStore | None = None,
) -> ArDaycutSnapshot | None:
    """回溯某日冻结余额；无快照返回 None。"""
    target = store or get_ar_daycut_store()
    return target.get(tenant_id, as_of)


def snapshot_to_json(snap: ArDaycutSnapshot, *, indent: int = 2) -> str:
    return json.dumps(snap.as_dict(), ensure_ascii=False, indent=indent)


def snapshot_to_markdown(snap: ArDaycutSnapshot) -> str:
    lines = [
        f"# 应收日切快照 · `{snap.tenant_id}`",
        "",
        f"- 冻结日：`{snap.as_of_date}`",
        f"- 冻结时间（UTC）：{snap.frozen_at}",
        f"- freeze_run_id：`{snap.freeze_run_id}`",
        f"- 往来数：{snap.partner_count}",
        f"- 合计期末（分）：{snap.total_closing_fen}",
        f"- 不可变：{'是' if snap.immutable else '否'}",
        "",
        "| 往来编码 | 期末分 | 逾期分 |",
        "|----------|--------|--------|",
    ]
    for b in snap.balances:
        lines.append(
            f"| {b.get('partner_code')} | {b.get('closing_fen')} | {b.get('overdue_fen')} |"
        )
    lines.append("")
    return "\n".join(lines)
