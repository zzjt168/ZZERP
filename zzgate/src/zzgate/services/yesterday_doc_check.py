"""昨日单据一键核对（必做包 J）：源端 vs UDM，输出缺号清单。

对接日常 17:30 同步后验收；默认业务日 = Asia/Shanghai「昨天」。
旁路只读；不写源 ERP。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from zzgate.repo.udm_store import MemoryUdmStore, UdmStore
from zzgate.services.sync_reconcile import _source_doc_keys, _udm_doc_keys

if TYPE_CHECKING:
    from zzgate.adapters.base import BaseAdapter

__all__ = [
    "YesterdayDocCheckReport",
    "biz_yesterday",
    "build_yesterday_doc_check",
    "report_to_json",
    "report_to_markdown",
]

BIZ_TZ = ZoneInfo("Asia/Shanghai")


def biz_yesterday(*, now: datetime | None = None, tz: ZoneInfo = BIZ_TZ) -> date:
    """业务时区「昨天」自然日。"""
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    local = n.astimezone(tz)
    return (local.date() - timedelta(days=1))


@dataclass
class YesterdayDocCheckReport:
    tenant_id: str
    biz_date: str
    source_count: int
    udm_count: int
    missing_doc_nos: list[str] = field(default_factory=list)
    extra_doc_nos: list[str] = field(default_factory=list)
    matched: bool = False
    note: str = "对接日常 17:30 同步后验；旁路只读"

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "yesterday_doc_check",
            "tenant_id": self.tenant_id,
            "biz_date": self.biz_date,
            "source_count": self.source_count,
            "udm_count": self.udm_count,
            "delta": self.source_count - self.udm_count,
            "missing_doc_nos": list(self.missing_doc_nos),
            "extra_doc_nos": list(self.extra_doc_nos),
            "missing_count": len(self.missing_doc_nos),
            "extra_count": len(self.extra_doc_nos),
            "matched": self.matched,
            "note": self.note,
        }


def build_yesterday_doc_check(
    *,
    tenant_id: str,
    adapter: BaseAdapter,
    store: MemoryUdmStore | UdmStore,
    biz_date: date | str | None = None,
    now: datetime | None = None,
) -> YesterdayDocCheckReport:
    """核对指定业务日（默认昨日）源端单据号 vs UDM，输出缺号清单。"""
    if biz_date is None:
        day = biz_yesterday(now=now)
    elif isinstance(biz_date, date):
        day = biz_date
    else:
        day = date.fromisoformat(str(biz_date)[:10])
    day_s = day.isoformat()

    _, src_docs, _ = _source_doc_keys(adapter, since=None)
    _, udm_docs = _udm_doc_keys(store, tenant_id)

    source_set = set(src_docs.get(day_s, set()))
    udm_set = set(udm_docs.get(day_s, set()))
    missing = sorted(source_set - udm_set)
    extra = sorted(udm_set - source_set)
    sc = len(source_set)
    uc = len(udm_set)

    matched = not missing and not extra and sc == uc
    return YesterdayDocCheckReport(
        tenant_id=tenant_id,
        biz_date=day_s,
        source_count=sc,
        udm_count=uc,
        missing_doc_nos=missing,
        extra_doc_nos=extra,
        matched=matched,
    )


def report_to_json(report: YesterdayDocCheckReport, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_markdown(report: YesterdayDocCheckReport) -> str:
    d = report.as_dict()
    lines = [
        f"# 昨日单据核对 · `{d['tenant_id']}`",
        "",
        f"- 业务日：`{d['biz_date']}`（Asia/Shanghai）",
        f"- 源端：{d['source_count']}　UDM：{d['udm_count']}　Δ：{d['delta']}",
        f"- 对齐：{'是' if d['matched'] else '否'}",
        f"- 缺号数：{d['missing_count']}　多余：{d['extra_count']}",
        f"- 说明：{d['note']}",
        "",
        "## 缺号清单",
        "",
    ]
    if not report.missing_doc_nos:
        lines.append("_无缺号_")
    else:
        for no in report.missing_doc_nos:
            lines.append(f"- `{no}`")
    if report.extra_doc_nos:
        lines.extend(["", "## UDM 多余单号", ""])
        for no in report.extra_doc_nos:
            lines.append(f"- `{no}`")
    lines.append("")
    return "\n".join(lines)
