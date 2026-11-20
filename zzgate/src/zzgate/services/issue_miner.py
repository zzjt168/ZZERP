"""问题点挖掘与紧急度排序（必做包 AF · 精髓 #5–7）。

只读复制库 + 泽众自有录入；按紧急度降序；点最严重项；
记录老板「自动处理 / 优先第几项」选择。**禁止写原 ERP**。
无真实 LLM 密钥；进程内可测。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Mapping, Sequence
from uuid import uuid4

from zzgate.services.ai_guardrails import record_ai_call
from zzgate.services.native_entries import get_native_store, list_attendance
from zzgate.services.readonly_data import ReadonlyStore, get_store
from zzgate.services.sync_watermark import build_sync_watermark

__all__ = [
    "CHOICE_AUTO",
    "CHOICE_PRIORITY_N",
    "Issue",
    "IssueChoice",
    "IssueChoiceStore",
    "build_issue_list",
    "build_issue_list_from_store",
    "get_issue_choice_store",
    "get_top_issue",
    "record_issue_choice",
    "reset_issue_choice_store",
    "set_issue_choice_store",
]

CHOICE_AUTO = "auto"
CHOICE_PRIORITY_N = "priority_n"

_VALID_MODES = frozenset({CHOICE_AUTO, CHOICE_PRIORITY_N})


def _utc_iso(ts: float | None = None) -> str:
    when = datetime.fromtimestamp(ts or time.time(), tz=timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Issue:
    """一条经营问题点（找方向）。"""

    issue_id: str
    category: str
    title: str
    summary: str
    urgency: float
    source: str
    evidence: dict[str, Any] = field(default_factory=dict)
    boss_hint: str = ""
    priority: int = 0  # 排序后 1-based

    def as_dict(self) -> dict[str, Any]:
        return {
            "issue_id": self.issue_id,
            "priority": self.priority,
            "urgency": round(float(self.urgency), 2),
            "category": self.category,
            "title": self.title,
            "summary": self.summary,
            "boss_hint": self.boss_hint,
            "source": self.source,
            "evidence": dict(self.evidence),
            "writes_source_erp": False,
            "readonly": True,
        }


@dataclass
class IssueChoice:
    choice_id: str
    tenant_id: str
    mode: str
    priority: int
    issue_id: str | None
    issue: dict[str, Any] | None
    created_at: float = field(default_factory=time.time)
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "choice_id": self.choice_id,
            "tenant_id": self.tenant_id,
            "mode": self.mode,
            "priority": self.priority,
            "issue_id": self.issue_id,
            "issue": self.issue,
            "created_at": _utc_iso(self.created_at),
            "writes_source_erp": False,
            "readonly_erp": True,
            "detail": dict(self.detail),
            "note": "选择只记泽众侧；不写原 ERP；后续消灭问题走泽众改造",
        }


@dataclass
class IssueChoiceStore:
    choices: list[IssueChoice] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def append(self, choice: IssueChoice) -> IssueChoice:
        with self._lock:
            self.choices.append(choice)
        return choice

    def latest(self, tenant_id: str) -> IssueChoice | None:
        tid = str(tenant_id)
        with self._lock:
            rows = [c for c in self.choices if c.tenant_id == tid]
        if not rows:
            return None
        return max(rows, key=lambda c: c.created_at)

    def get_by_id(
        self, choice_id: str, *, tenant_id: str | None = None
    ) -> IssueChoice | None:
        cid = str(choice_id)
        tid = str(tenant_id) if tenant_id else None
        with self._lock:
            rows = [c for c in self.choices if c.choice_id == cid]
            if tid is not None:
                rows = [c for c in rows if c.tenant_id == tid]
        return rows[-1] if rows else None

    def clear(self) -> None:
        with self._lock:
            self.choices.clear()


_CHOICE_STORE: IssueChoiceStore | None = None
_CHOICE_LOCK = Lock()


def get_issue_choice_store() -> IssueChoiceStore:
    global _CHOICE_STORE
    with _CHOICE_LOCK:
        if _CHOICE_STORE is None:
            _CHOICE_STORE = IssueChoiceStore()
        return _CHOICE_STORE


def set_issue_choice_store(store: IssueChoiceStore | None) -> None:
    global _CHOICE_STORE
    with _CHOICE_LOCK:
        _CHOICE_STORE = store


def reset_issue_choice_store() -> IssueChoiceStore:
    store = IssueChoiceStore()
    set_issue_choice_store(store)
    return store


def _clamp_urgency(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def _mine_stock_low(store: ReadonlyStore) -> list[Issue]:
    issues: list[Issue] = []
    for row in store.stock():
        if not isinstance(row, Mapping):
            continue
        on_hand = float(row.get("qty_on_hand") or 0)
        safety = float(row.get("safety_qty") or 0)
        if safety <= 0 or on_hand >= safety:
            continue
        short = safety - on_hand
        ratio = short / safety
        urgency = _clamp_urgency(40.0 + ratio * 60.0)
        sku = str(row.get("sku_code") or "?")
        wh = str(row.get("warehouse_code") or "?")
        issues.append(
            Issue(
                issue_id=f"iss_stock_{sku}_{wh}".replace(" ", "_"),
                category="stock_low",
                title=f"库存低于安全线：{sku} @ {wh}",
                summary=(
                    f"{sku} 在 {wh} 现存量 {on_hand:g}，安全线 {safety:g}，"
                    f"缺口 {short:g}（{ratio:.0%}）"
                ),
                urgency=urgency,
                source="erp_copy",
                evidence={
                    "sku_code": sku,
                    "warehouse_code": wh,
                    "qty_on_hand": on_hand,
                    "safety_qty": safety,
                    "qty_short": short,
                    "caliber": "erp_copy_readonly",
                },
                boss_hint="今天最该先补货或调拨的仓位之一",
            )
        )
    return issues


def _mine_ar(store: ReadonlyStore) -> list[Issue]:
    issues: list[Issue] = []
    for row in store.balances():
        if not isinstance(row, Mapping):
            continue
        if str(row.get("balance_side") or "").upper() != "AR":
            continue
        overdue = int(row.get("overdue_fen") or 0)
        closing = int(row.get("closing_fen") or 0)
        partner = str(row.get("partner_code") or "?")
        if overdue > 0:
            urgency = _clamp_urgency(70.0 + min(30.0, overdue / 10000.0))
            issues.append(
                Issue(
                    issue_id=f"iss_ar_overdue_{partner}",
                    category="ar_overdue",
                    title=f"应收逾期：{partner}",
                    summary=f"客户 {partner} 逾期欠款 {overdue} 分（结余 {closing} 分）",
                    urgency=urgency,
                    source="erp_copy",
                    evidence={
                        "partner_code": partner,
                        "overdue_fen": overdue,
                        "closing_fen": closing,
                        "as_of_date": row.get("as_of_date"),
                        "caliber": "erp_copy_readonly",
                    },
                    boss_hint="逾期应收优先催收，避免坏账扩大",
                )
            )
        elif closing >= 10000:
            # 无逾期字段时：结余偏高也给中等紧急度，便于演示排序
            urgency = _clamp_urgency(35.0 + min(25.0, closing / 20000.0))
            issues.append(
                Issue(
                    issue_id=f"iss_ar_open_{partner}",
                    category="ar_outstanding",
                    title=f"应收结余偏高：{partner}",
                    summary=f"客户 {partner} 应收结余 {closing} 分，建议核对回款节奏",
                    urgency=urgency,
                    source="erp_copy",
                    evidence={
                        "partner_code": partner,
                        "closing_fen": closing,
                        "overdue_fen": overdue,
                        "as_of_date": row.get("as_of_date"),
                        "caliber": "erp_copy_readonly",
                    },
                    boss_hint="结余偏高，可排进今日催款清单",
                )
            )
    return issues


def _mine_attendance(*, tenant_id: str) -> list[Issue]:
    issues: list[Issue] = []
    get_native_store()
    listed = list_attendance(tenant_id=tenant_id)
    for item in listed.get("items") or []:
        status = str(item.get("status") or "")
        if status not in {"absent", "late"}:
            continue
        staff = str(item.get("staff_code") or "?")
        name = str(item.get("staff_name") or staff)
        biz = str(item.get("biz_date") or "")
        base = 80.0 if status == "absent" else 55.0
        issues.append(
            Issue(
                issue_id=f"iss_att_{staff}_{biz}_{status}",
                category="attendance_anomaly",
                title=f"考勤异常：{name}（{status}）",
                summary=f"{name}（{staff}）在 {biz} 状态为 {status}（泽众自有录入）",
                urgency=_clamp_urgency(base),
                source="zezong_native",
                evidence={
                    "entry_id": item.get("entry_id"),
                    "staff_code": staff,
                    "staff_name": name,
                    "biz_date": biz,
                    "status": status,
                    "caliber": "zezong_native_attendance",
                },
                boss_hint="一线人力异常，影响当天产能与排班",
            )
        )
    return issues


def _mine_sync_watermark(*, tenant_id: str) -> list[Issue]:
    report = build_sync_watermark(tenant_id=tenant_id)
    issues: list[Issue] = []
    for ent in report.entities:
        d = ent.as_dict()
        entity = str(d.get("entity") or "?")
        resumable = bool(d.get("resumable"))
        last_error = d.get("last_error")
        lag_raw = d.get("lag_seconds")
        lag = float(lag_raw or 0)
        status = str(d.get("status") or "")
        if not (resumable or last_error or status in {"failed", "lagging"} or lag >= 3600):
            continue
        urgency = _clamp_urgency(
            65.0 if resumable or last_error else 45.0 + min(20.0, lag / 3600.0)
        )
        issues.append(
            Issue(
                issue_id=f"iss_sync_{entity}",
                category="sync_resume",
                title=f"复制同步可补跑：{entity}",
                summary=(
                    f"实体 {entity} 水位异常"
                    + (f"；错误={last_error}" if last_error else "")
                    + (f"；滞后 {lag:g}s" if lag else "")
                ),
                urgency=urgency,
                source="erp_copy",
                evidence={
                    "entity": entity,
                    "resumable": resumable,
                    "last_error": last_error,
                    "lag_seconds": lag_raw,
                    "status": status,
                    "caliber": "erp_copy_readonly",
                },
                boss_hint="找数据没齐就找方向不可信——先把失败实体补跑完",
            )
        )
    return issues


def _mine_work_orders(store: ReadonlyStore) -> list[Issue]:
    issues: list[Issue] = []
    raw = getattr(store, "_data", {}) or {}
    for wo in raw.get("work_orders") or []:
        if not isinstance(wo, Mapping):
            continue
        status = str(wo.get("status") or "")
        plan = float(wo.get("qty_plan") or 0)
        done = float(wo.get("qty_done") or 0)
        if status not in {"in_progress", "blocked", "delayed"}:
            continue
        if plan <= 0:
            continue
        remain_ratio = max(0.0, (plan - done) / plan)
        if remain_ratio < 0.2 and status == "in_progress":
            continue
        urgency = _clamp_urgency(50.0 + remain_ratio * 40.0)
        if status in {"blocked", "delayed"}:
            urgency = _clamp_urgency(urgency + 15.0)
        wo_no = str(wo.get("wo_no") or wo.get("wo_id") or "?")
        issues.append(
            Issue(
                issue_id=f"iss_wo_{wo_no}",
                category="work_order_risk",
                title=f"工单进度风险：{wo_no}",
                summary=(
                    f"工单 {wo_no} 状态 {status}，完成 {done:g}/{plan:g}"
                    f"（剩余 {remain_ratio:.0%}）"
                ),
                urgency=urgency,
                source="erp_copy",
                evidence={
                    "wo_no": wo_no,
                    "status": status,
                    "qty_plan": plan,
                    "qty_done": done,
                    "current_step": wo.get("current_step"),
                    "caliber": "erp_copy_readonly",
                },
                boss_hint="工厂前端卡点，影响交期",
            )
        )
    return issues


def _demo_issues() -> list[Issue]:
    """无数据时的演示问题点（确定性；便于单测排序）。"""
    return [
        Issue(
            issue_id="iss_demo_ar_worst",
            category="ar_overdue",
            title="应收逾期：演示客户甲",
            summary="演示：客户甲逾期 128000 分，今天最该催",
            urgency=92.0,
            source="erp_copy",
            evidence={
                "partner_code": "C-DEMO",
                "overdue_fen": 128000,
                "caliber": "demo_readonly",
            },
            boss_hint="打开泽众先看到这一项：今天最严重",
        ),
        Issue(
            issue_id="iss_demo_stock",
            category="stock_low",
            title="库存低于安全线：SKU-DEMO @ WH-MAIN",
            summary="演示：SKU-DEMO 缺口 80%，需补货",
            urgency=78.0,
            source="erp_copy",
            evidence={
                "sku_code": "SKU-DEMO",
                "qty_short": 40,
                "caliber": "demo_readonly",
            },
            boss_hint="补货优先级第二",
        ),
        Issue(
            issue_id="iss_demo_att",
            category="attendance_anomaly",
            title="考勤异常：演示员工（absent）",
            summary="演示：泽众自有考勤缺勤，影响排班",
            urgency=60.0,
            source="zezong_native",
            evidence={
                "staff_code": "E-DEMO",
                "status": "absent",
                "caliber": "demo_native",
            },
            boss_hint="人效异常，可排第三",
        ),
    ]


def _assign_priorities(issues: list[Issue]) -> list[Issue]:
    ranked = sorted(
        issues,
        key=lambda i: (-float(i.urgency), i.category, i.issue_id),
    )
    # de-dupe by issue_id keeping highest urgency
    seen: set[str] = set()
    out: list[Issue] = []
    for iss in ranked:
        if iss.issue_id in seen:
            continue
        seen.add(iss.issue_id)
        iss.priority = len(out) + 1
        out.append(iss)
    return out


def build_issue_list(
    *,
    tenant_id: str,
    issues: Sequence[Issue] | None = None,
    limit: int = 50,
    use_demo_fallback: bool = True,
) -> dict[str, Any]:
    """按紧急度降序返回问题清单。"""
    tid = str(tenant_id)
    items = list(issues) if issues is not None else []
    ranked = _assign_priorities(items)
    if not ranked and use_demo_fallback:
        ranked = _assign_priorities(_demo_issues())
    if limit > 0:
        ranked = ranked[: int(limit)]
    top = ranked[0] if ranked else None
    return {
        "report": "ai_issues",
        "tenant_id": tid,
        "generated_at": _utc_iso(),
        "count": len(ranked),
        "sorted_by": "urgency_desc",
        "top_issue_id": top.issue_id if top else None,
        "items": [i.as_dict() for i in ranked],
        "prompt": {
            "boss": "今天最该管哪一件？",
            "choices": [
                {"mode": CHOICE_AUTO, "label": "自动处理（默认第 1 项）"},
                {
                    "mode": CHOICE_PRIORITY_N,
                    "label": "优先处理第几项",
                    "param": "priority",
                },
            ],
        },
        "readonly": True,
        "writes_source_erp": False,
        "data_sources": ["erp_copy", "zezong_native"],
        "note": "找方向：AI 挖问题点按紧急度降序；只读复制库+自有录入；不写原 ERP",
    }


def build_issue_list_from_store(
    store: ReadonlyStore | None = None,
    *,
    tenant_id: str = "t1",
    limit: int = 50,
    include_sync: bool = True,
    use_demo_fallback: bool = True,
) -> dict[str, Any]:
    st = store if store is not None else get_store()
    mined: list[Issue] = []
    if st is not None:
        mined.extend(_mine_stock_low(st))
        mined.extend(_mine_ar(st))
        mined.extend(_mine_work_orders(st))
    mined.extend(_mine_attendance(tenant_id=tenant_id))
    if include_sync:
        mined.extend(_mine_sync_watermark(tenant_id=tenant_id))
    return build_issue_list(
        tenant_id=tenant_id,
        issues=mined,
        limit=limit,
        use_demo_fallback=use_demo_fallback,
    )


def get_top_issue(
    store: ReadonlyStore | None = None,
    *,
    tenant_id: str = "t1",
    limit: int = 50,
) -> dict[str, Any]:
    """老板提醒：今天最严重的一项。"""
    payload = build_issue_list_from_store(
        store, tenant_id=tenant_id, limit=limit
    )
    items = payload.get("items") or []
    top = items[0] if items else None
    return {
        "report": "ai_top_issue",
        "tenant_id": str(tenant_id),
        "generated_at": payload.get("generated_at"),
        "issue_count": payload.get("count", 0),
        "top_issue": top,
        "boss_reminder": (
            f"今天最严重：{top['title']}"
            if top
            else "暂无问题点；数据齐了再找方向"
        ),
        "prompt": payload.get("prompt"),
        "readonly": True,
        "writes_source_erp": False,
        "note": "打开泽众先推最严重一项；再问自动处理或优先第几项",
    }


def record_issue_choice(
    *,
    tenant_id: str,
    mode: str,
    priority: int | None = None,
    store: ReadonlyStore | None = None,
    choice_store: IssueChoiceStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """记录老板选择：auto → 第 1 项；priority_n → 第 n 项。"""
    tid = str(tenant_id)
    m = str(mode or "").strip().lower()
    if m not in _VALID_MODES:
        raise ValueError(
            f"mode must be one of {sorted(_VALID_MODES)}; got {mode!r}"
        )

    issues_payload = build_issue_list_from_store(store, tenant_id=tid)
    items: list[dict[str, Any]] = list(issues_payload.get("items") or [])
    if not items:
        raise ValueError("no issues available to choose")

    if m == CHOICE_AUTO:
        n = 1
    else:
        if priority is None:
            raise ValueError("priority_n requires priority >= 1")
        n = int(priority)
        if n < 1:
            raise ValueError("priority must be >= 1")
        if n > len(items):
            raise ValueError(
                f"priority {n} out of range; only {len(items)} issues"
            )

    selected = items[n - 1]
    choice = IssueChoice(
        choice_id=f"ch_{uuid4().hex[:12]}",
        tenant_id=tid,
        mode=m,
        priority=n,
        issue_id=str(selected.get("issue_id")),
        issue=selected,
        detail={
            "issue_count": len(items),
            "sorted_by": "urgency_desc",
            "next_step": "zezong_remediation_only",
        },
    )
    (choice_store or get_issue_choice_store()).append(choice)

    record_ai_call(
        tenant_id=tid,
        intent="issue_choice",
        tool_name="issue_miner.record_issue_choice",
        params={"mode": m, "priority": n},
        status="ok",
        answer_preview=str(selected.get("title") or "")[:240],
        request_id=request_id,
        actor=actor or tid,
        detail={
            "choice_id": choice.choice_id,
            "issue_id": choice.issue_id,
            "writes_source_erp": False,
        },
    )

    return {
        "report": "ai_issue_choice",
        "choice": choice.as_dict(),
        "selected_priority": n,
        "selected_issue": selected,
        "remaining_prompt": (
            "已选定；消灭问题只在泽众侧执行改造，不写原 ERP"
        ),
        "writes_source_erp": False,
        "readonly_erp": True,
    }
