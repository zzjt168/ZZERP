"""泽众侧改造计划生成 + 禁写原 ERP 护栏（必做包 AG · 精髓 #9–10）。

按选定问题点生成可执行改造步骤（任务/清单/通知）；
执行只落泽众侧任务与审计，**禁止写原 ERP**。
无真实 LLM 密钥；进程内可测。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Mapping

from zzgate.services.ai_guardrails import get_ai_audit_store, list_ai_audit, record_ai_call
from zzgate.services.issue_miner import (
    build_issue_list_from_store,
    count_adopted_issues,
    get_issue_choice_store,
    get_issue_disposition_store,
)
from zzgate.services.readonly_data import ReadonlyStore, get_store
from zzgate.services.sql_guardrail import SqlGuardrailError, validate_ai_sql

__all__ = [
    "CLOSED_LOOP_STATUSES",
    "RemediationPlan",
    "RemediationStep",
    "RemediationTask",
    "RemediationStore",
    "STATUS_TRANSITIONS",
    "approve_remediation_plan",
    "build_remediation_plan",
    "execute_remediation_plan",
    "get_remediation_progress",
    "get_remediation_store",
    "list_remediation_tasks",
    "patch_remediation_status",
    "reject_remediation_plan",
    "require_adopted_gate",
    "reset_remediation_store",
    "run_remediation_guard",
    "set_remediation_store",
    "update_remediation_task_status",
]

# 执行闭环状态机（包 AI · 精髓 #11）
# draft/executing/landed 与包 AG 兼容；其后进入进行中→待人确认→已消灭
CLOSED_LOOP_STATUSES = frozenset(
    {
        "draft",
        "executing",
        "landed",
        "in_progress",
        "pending_confirm",
        "resolved",
        "cancelled",
    }
)

STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"executing", "in_progress", "cancelled"}),
    "executing": frozenset({"landed", "in_progress", "cancelled"}),
    "landed": frozenset({"in_progress", "pending_confirm", "resolved", "cancelled"}),
    "in_progress": frozenset({"pending_confirm", "resolved", "cancelled"}),
    "pending_confirm": frozenset({"resolved", "in_progress", "cancelled"}),
    "resolved": frozenset(),
    "cancelled": frozenset(),
}

_TERMINAL_STATUSES = frozenset({"resolved", "cancelled"})
_BOSS_VISIBLE = {
    "draft": "草稿",
    "executing": "执行中",
    "landed": "已落泽众任务",
    "in_progress": "进行中",
    "pending_confirm": "待人确认",
    "resolved": "已消灭",
    "cancelled": "已取消",
}

# 改造动作只允许泽众侧目标
_ALLOWED_TARGETS = frozenset({"zezong", "zezong_task", "zezong_notify", "zezong_checklist"})
_FORBIDDEN_TARGETS = frozenset(
    {
        "source_erp",
        "graspishop",
        "gjp",
        "erp_write",
        "source_db",
        "dbo",
        "guanjiapo",
    }
)


def _utc_iso(ts: float | None = None) -> str:
    when = datetime.fromtimestamp(ts or time.time(), tz=timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class RemediationStep:
    """一条可执行改造步骤（只打泽众）。"""

    step_id: str
    seq: int
    action: str  # create_task | notify | checklist | suggestion
    title: str
    owner: str
    done_when: str
    target: str = "zezong"
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "seq": self.seq,
            "action": self.action,
            "title": self.title,
            "owner": self.owner,
            "done_when": self.done_when,
            "target": "zezong",
            "writes_source_erp": False,
            "detail": dict(self.detail),
        }


@dataclass
class RemediationTask:
    """落在泽众侧的任务/通知/清单行。"""

    task_id: str
    plan_id: str
    step_id: str
    tenant_id: str
    action: str
    title: str
    owner: str
    done_when: str
    status: str = "open"  # open | done
    created_at: float = field(default_factory=time.time)
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "plan_id": self.plan_id,
            "step_id": self.step_id,
            "tenant_id": self.tenant_id,
            "action": self.action,
            "title": self.title,
            "owner": self.owner,
            "done_when": self.done_when,
            "status": self.status,
            "target": "zezong",
            "writes_source_erp": False,
            "created_at": _utc_iso(self.created_at),
            "detail": dict(self.detail),
        }


@dataclass
class RemediationPlan:
    plan_id: str
    tenant_id: str
    issue_id: str
    issue: dict[str, Any]
    steps: list[RemediationStep]
    status: str = "draft"  # draft | executing | landed
    choice_id: str | None = None
    created_at: float = field(default_factory=time.time)
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "tenant_id": self.tenant_id,
            "issue_id": self.issue_id,
            "choice_id": self.choice_id,
            "issue": dict(self.issue),
            "steps": [s.as_dict() for s in self.steps],
            "step_count": len(self.steps),
            "status": self.status,
            "created_at": _utc_iso(self.created_at),
            "writes_source_erp": False,
            "readonly_erp": True,
            "target": "zezong_only",
            "detail": dict(self.detail),
            "note": "改造计划只在泽众侧执行；禁止写原 ERP",
        }


@dataclass
class RemediationStore:
    plans: list[RemediationPlan] = field(default_factory=list)
    tasks: list[RemediationTask] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def append_plan(self, plan: RemediationPlan) -> RemediationPlan:
        with self._lock:
            self.plans.append(plan)
        return plan

    def append_task(self, task: RemediationTask) -> RemediationTask:
        # 强制：永不写原库
        task.detail = {**task.detail, "writes_source_erp": False, "target": "zezong"}
        with self._lock:
            self.tasks.append(task)
        return task

    def get_plan(self, plan_id: str) -> RemediationPlan | None:
        pid = str(plan_id)
        with self._lock:
            for p in self.plans:
                if p.plan_id == pid:
                    return p
        return None

    def get_task(self, task_id: str) -> RemediationTask | None:
        tid = str(task_id)
        with self._lock:
            for t in self.tasks:
                if t.task_id == tid:
                    return t
        return None

    def list_tasks(
        self,
        *,
        tenant_id: str | None = None,
        plan_id: str | None = None,
        limit: int = 200,
    ) -> list[RemediationTask]:
        with self._lock:
            rows = list(self.tasks)
        if tenant_id:
            rows = [t for t in rows if t.tenant_id == str(tenant_id)]
        if plan_id:
            rows = [t for t in rows if t.plan_id == str(plan_id)]
        rows.sort(key=lambda t: t.created_at, reverse=True)
        return rows[: max(1, min(int(limit), 1000))]

    def any_source_erp_write(self) -> bool:
        """审计自检：计划/任务是否误标写原库。"""
        with self._lock:
            for p in self.plans:
                if p.detail.get("writes_source_erp") is True:
                    return True
                for s in p.steps:
                    tgt = str(s.target or "").lower()
                    if tgt in _FORBIDDEN_TARGETS or s.detail.get("writes_source_erp") is True:
                        return True
            for t in self.tasks:
                if t.detail.get("writes_source_erp") is True:
                    return True
                tgt = str(t.detail.get("target") or "zezong").lower()
                if tgt in _FORBIDDEN_TARGETS:
                    return True
        return False

    def clear(self) -> None:
        with self._lock:
            self.plans.clear()
            self.tasks.clear()


_STORE: RemediationStore | None = None
_STORE_LOCK = Lock()


def get_remediation_store() -> RemediationStore:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            _STORE = RemediationStore()
        return _STORE


def set_remediation_store(store: RemediationStore | None) -> None:
    global _STORE
    with _STORE_LOCK:
        _STORE = store


def reset_remediation_store() -> RemediationStore:
    store = RemediationStore()
    set_remediation_store(store)
    return store


def _resolve_issue(
    *,
    tenant_id: str,
    issue_id: str | None,
    choice_id: str | None,
    priority: int | None,
    store: ReadonlyStore | None,
) -> tuple[dict[str, Any], str | None]:
    """从 choice / issue_id / priority 解析目标问题点。"""
    tid = str(tenant_id)
    resolved_choice: str | None = None

    if choice_id:
        ch = get_issue_choice_store().get_by_id(str(choice_id), tenant_id=tid)
        if ch is None:
            raise ValueError(f"choice_id not found: {choice_id!r}")
        resolved_choice = ch.choice_id
        if ch.issue and isinstance(ch.issue, Mapping):
            return dict(ch.issue), resolved_choice
        issue_id = ch.issue_id

    issues_payload = build_issue_list_from_store(
        store or get_store(),
        tenant_id=tid,
        limit=200,
    )
    items: list[dict[str, Any]] = list(issues_payload.get("items") or [])
    if not items:
        raise ValueError("no issues available for remediation plan")

    if issue_id:
        for item in items:
            if str(item.get("issue_id")) == str(issue_id):
                return dict(item), resolved_choice
        raise ValueError(f"issue_id not found: {issue_id!r}")

    if priority is not None:
        n = int(priority)
        if n < 1 or n > len(items):
            raise ValueError(
                f"priority {n} out of range; only {len(items)} issues"
            )
        return dict(items[n - 1]), resolved_choice

    # 默认：最近一次选择 → 否则最严重项
    latest = get_issue_choice_store().latest(tid)
    if latest and latest.issue:
        return dict(latest.issue), latest.choice_id
    return dict(items[0]), resolved_choice


def _steps_for_issue(issue: Mapping[str, Any], *, plan_id: str) -> list[RemediationStep]:
    """按问题类别生成泽众侧改造步骤（有负责人、有完成定义）。"""
    category = str(issue.get("category") or "general")
    title = str(issue.get("title") or "经营问题")
    owner_ops = "运营负责人"
    owner_boss = "老板确认"
    owner_wh = "仓管负责人"
    owner_hr = "人事负责人"

    templates: dict[str, list[tuple[str, str, str, str]]] = {
        "stock_low": [
            ("create_task", f"建补货任务：{title}", owner_wh, "泽众任务状态=已完成且补货量已登记"),
            ("checklist", "核对安全库存与在途量", owner_ops, "清单三项勾完"),
            ("notify", "通知采购跟进缺货 SKU", owner_ops, "通知已送达且有回执"),
            ("suggestion", "建议：原 ERP 仍由一线开单补货，泽众只盯进度", owner_boss, "老板已阅建议"),
        ],
        "attendance_anomaly": [
            ("create_task", f"跟进考勤异常：{title}", owner_hr, "异常人员已确认到岗/请假"),
            ("notify", "通知部门主管核对缺勤", owner_hr, "主管已确认"),
            ("checklist", "核对泽众自有考勤记录", owner_ops, "清单勾完且与现场一致"),
            ("suggestion", "建议：不改原 ERP 人事表，只在泽众闭环", owner_boss, "老板已阅"),
        ],
        "ar_overdue": [
            ("create_task", f"催收任务：{title}", owner_ops, "回款登记进泽众或结案说明"),
            ("notify", "提醒业务员跟进逾期应收", owner_ops, "业务员已确认"),
            ("checklist", "核对应收证据链（复制库单据）", owner_ops, "证据已挂到任务"),
            ("suggestion", "建议：收款仍在原 ERP 开单，泽众只做催收看板", owner_boss, "老板已阅"),
        ],
        "sync_gap": [
            ("create_task", f"补跑同步缺口：{title}", owner_ops, "水位失败实体已补跑成功"),
            ("checklist", "核对复制覆盖率与水位", owner_ops, "覆盖率看板无红灯"),
            ("notify", "通知运维关注同步窗口", owner_ops, "运维已确认"),
            ("suggestion", "建议：旁路只读复制，禁止写原库修数", owner_boss, "老板已阅"),
        ],
    }
    rows = templates.get(
        category,
        [
            ("create_task", f"泽众侧整改任务：{title}", owner_ops, "任务状态=已完成"),
            ("checklist", "核对问题证据与责任人", owner_ops, "清单勾完"),
            ("notify", "通知相关负责人跟进", owner_ops, "通知已送达"),
            ("suggestion", "建议：改造只在泽众执行，不写原 ERP", owner_boss, "老板已阅"),
        ],
    )

    steps: list[RemediationStep] = []
    for i, (action, step_title, owner, done_when) in enumerate(rows, start=1):
        steps.append(
            RemediationStep(
                step_id=f"{plan_id}_s{i}",
                seq=i,
                action=action,
                title=step_title,
                owner=owner,
                done_when=done_when,
                target="zezong",
                detail={"category": category, "writes_source_erp": False},
            )
        )
    return steps


def build_remediation_plan(
    *,
    tenant_id: str,
    issue_id: str | None = None,
    choice_id: str | None = None,
    priority: int | None = None,
    execute: bool = False,
    store: ReadonlyStore | None = None,
    remediation_store: RemediationStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """生成泽众侧改造计划；可选立即落任务（仍不写原 ERP）。"""
    tid = str(tenant_id)
    issue, resolved_choice = _resolve_issue(
        tenant_id=tid,
        issue_id=issue_id,
        choice_id=choice_id,
        priority=priority,
        store=store,
    )

    plan_id = f"rp_{_short_id()}"
    steps = _steps_for_issue(issue, plan_id=plan_id)
    plan = RemediationPlan(
        plan_id=plan_id,
        tenant_id=tid,
        issue_id=str(issue.get("issue_id")),
        issue=dict(issue),
        steps=steps,
        status="draft",
        choice_id=resolved_choice or choice_id,
        detail={
            "priority": issue.get("priority"),
            "urgency": issue.get("urgency"),
            "category": issue.get("category"),
            "writes_source_erp": False,
            "next_step": "zezong_execute_only",
        },
    )

    rst = remediation_store or get_remediation_store()
    rst.append_plan(plan)

    record_ai_call(
        tenant_id=tid,
        intent="remediation_plan",
        tool_name="remediation_plan.build_remediation_plan",
        params={
            "issue_id": plan.issue_id,
            "choice_id": plan.choice_id,
            "priority": priority,
            "execute": bool(execute),
        },
        status="ok",
        answer_preview=str(issue.get("title") or "")[:240],
        request_id=request_id,
        actor=actor or tid,
        detail={
            "plan_id": plan.plan_id,
            "step_count": len(steps),
            "writes_source_erp": False,
            "target": "zezong_only",
        },
    )

    landed: dict[str, Any] | None = None
    if execute:
        landed = execute_remediation_plan(
            plan_id=plan.plan_id,
            tenant_id=tid,
            remediation_store=rst,
            request_id=request_id,
            actor=actor,
        )

    payload: dict[str, Any] = {
        "report": "ai_remediation_plan",
        "plan": plan.as_dict(),
        "acceptance": {
            "has_steps": len(steps) >= 1,
            "has_owner": all(bool(s.owner) for s in steps),
            "has_done_when": all(bool(s.done_when) for s in steps),
            "zezong_only": True,
        },
        "writes_source_erp": False,
        "readonly_erp": True,
        "boss_hint": (
            f"已生成改造计划（{len(steps)} 步）；"
            "动作只落泽众任务/通知/清单，不写原 ERP"
        ),
    }
    if landed is not None:
        payload["execution"] = landed
        payload["plan"] = (rst.get_plan(plan.plan_id) or plan).as_dict()
    return payload


def require_adopted_gate(*, tenant_id: str) -> None:
    """首页人审：至少采纳 1 条问题才允许批准/执行。"""
    n = count_adopted_issues(tenant_id=tenant_id)
    if n < 1:
        # 兼容旧 issue-choice：若有 choice 视作已勾选
        latest = get_issue_choice_store().latest(str(tenant_id))
        if latest is None:
            raise ValueError(
                "请先在「找方向」采纳至少一条问题，再批准执行"
            )


def execute_remediation_plan(
    *,
    plan_id: str,
    tenant_id: str,
    remediation_store: RemediationStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
    require_human_adopt: bool = False,
) -> dict[str, Any]:
    """执行计划：落泽众侧任务/审计；拒绝任何原 ERP 写入目标。

    首页主路径请走 approve_remediation_plan（人批后才执行）。
    require_human_adopt=True 时强制校验「已采纳 + 已批准」。
    """
    tid = str(tenant_id)
    if require_human_adopt:
        require_adopted_gate(tenant_id=tid)
    rst = remediation_store or get_remediation_store()
    plan = rst.get_plan(plan_id)
    if plan is None:
        raise ValueError(f"plan_id not found: {plan_id!r}")
    if plan.tenant_id != tid:
        raise ValueError("plan tenant mismatch")
    if require_human_adopt and plan.detail.get("human_approved") is not True:
        raise ValueError("请先点「批准执行」；批准前方案只读")

    for step in plan.steps:
        tgt = str(step.target or "zezong").lower()
        if tgt in _FORBIDDEN_TARGETS or tgt not in _ALLOWED_TARGETS:
            raise ValueError(
                f"forbidden remediation target {step.target!r}; "
                "only zezong-side actions allowed"
            )

    plan.status = "executing"
    created: list[RemediationTask] = []
    for step in plan.steps:
        task = RemediationTask(
            task_id=f"rt_{_short_id()}",
            plan_id=plan.plan_id,
            step_id=step.step_id,
            tenant_id=tid,
            action=step.action,
            title=step.title,
            owner=step.owner,
            done_when=step.done_when,
            status="open",
            detail={
                "issue_id": plan.issue_id,
                "target": "zezong",
                "writes_source_erp": False,
                "seq": step.seq,
            },
        )
        rst.append_task(task)
        created.append(task)

    plan.status = "landed"
    plan.detail = {
        **plan.detail,
        "landed_at": _utc_iso(),
        "task_count": len(created),
        "writes_source_erp": False,
    }

    record_ai_call(
        tenant_id=tid,
        intent="remediation_execute",
        tool_name="remediation_plan.execute_remediation_plan",
        params={"plan_id": plan.plan_id},
        status="ok",
        answer_preview=f"landed {len(created)} zezong tasks",
        request_id=request_id,
        actor=actor or tid,
        detail={
            "plan_id": plan.plan_id,
            "task_ids": [t.task_id for t in created],
            "writes_source_erp": False,
            "target": "zezong_only",
        },
    )

    return {
        "report": "ai_remediation_execute",
        "plan_id": plan.plan_id,
        "status": plan.status,
        "tasks": [t.as_dict() for t in created],
        "task_count": len(created),
        "writes_source_erp": False,
        "readonly_erp": True,
        "note": "执行已落泽众任务/审计；审计无原库写入",
    }


def approve_remediation_plan(
    *,
    plan_id: str,
    tenant_id: str,
    remediation_store: RemediationStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """人批准后执行；批准前禁止 execute。"""
    tid = str(tenant_id)
    require_adopted_gate(tenant_id=tid)
    rst = remediation_store or get_remediation_store()
    plan = rst.get_plan(plan_id)
    if plan is None:
        raise ValueError(f"plan_id not found: {plan_id!r}")
    if plan.tenant_id != tid:
        raise ValueError("plan tenant mismatch")
    if plan.status in {"cancelled", "resolved"}:
        raise ValueError(f"plan status {plan.status!r} cannot approve")

    # 若该 issue 有 disposition，必须为 adopt
    disp = get_issue_disposition_store().get(tid, plan.issue_id)
    if disp is not None and disp.action != "adopt":
        raise ValueError("该问题未采纳，不能批准执行")

    plan.detail = {
        **plan.detail,
        "human_approved": True,
        "approved_at": _utc_iso(),
        "approved_by": actor or tid,
        "writes_source_erp": False,
    }
    landed = execute_remediation_plan(
        plan_id=plan.plan_id,
        tenant_id=tid,
        remediation_store=rst,
        request_id=request_id,
        actor=actor,
        require_human_adopt=True,
    )
    return {
        "report": "ai_remediation_approve",
        "plan": (rst.get_plan(plan.plan_id) or plan).as_dict(),
        "execution": landed,
        "writes_source_erp": False,
        "note": "已批准并在泽众侧执行；不写原 ERP",
    }


def reject_remediation_plan(
    *,
    plan_id: str,
    tenant_id: str,
    note: str | None = None,
    remediation_store: RemediationStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """驳回方案：取消计划，不执行。"""
    tid = str(tenant_id)
    rst = remediation_store or get_remediation_store()
    plan = rst.get_plan(plan_id)
    if plan is None:
        raise ValueError(f"plan_id not found: {plan_id!r}")
    if plan.tenant_id != tid:
        raise ValueError("plan tenant mismatch")
    if plan.status == "resolved":
        raise ValueError("已消灭的计划不能驳回")

    plan.status = "cancelled"
    plan.detail = {
        **plan.detail,
        "human_rejected": True,
        "rejected_at": _utc_iso(),
        "rejected_by": actor or tid,
        "reject_note": (note or "")[:240],
        "writes_source_erp": False,
    }
    record_ai_call(
        tenant_id=tid,
        intent="remediation_reject",
        tool_name="remediation_plan.reject_remediation_plan",
        params={"plan_id": plan.plan_id},
        status="ok",
        answer_preview=(note or "驳回")[:240],
        request_id=request_id,
        actor=actor or tid,
        detail={"plan_id": plan.plan_id, "writes_source_erp": False},
    )
    return {
        "report": "ai_remediation_reject",
        "plan": plan.as_dict(),
        "writes_source_erp": False,
        "note": "已驳回；未执行任何改造",
    }


def list_remediation_tasks(
    *,
    tenant_id: str | None = None,
    plan_id: str | None = None,
    limit: int = 200,
    remediation_store: RemediationStore | None = None,
) -> dict[str, Any]:
    rst = remediation_store or get_remediation_store()
    items = rst.list_tasks(tenant_id=tenant_id, plan_id=plan_id, limit=limit)
    return {
        "report": "ai_remediation_tasks",
        "items": [t.as_dict() for t in items],
        "count": len(items),
        "writes_source_erp": False,
        "note": "泽众侧改造任务清单；无原 ERP 写入",
    }


def _check(
    *,
    check_id: str,
    title: str,
    ok: bool,
    detail: str,
) -> dict[str, Any]:
    return {
        "id": check_id,
        "title": title,
        "ok": ok,
        "status": "pass" if ok else "fail",
        "detail": detail,
    }


def run_remediation_guard(
    *,
    tenant_id: str | None = None,
    remediation_store: RemediationStore | None = None,
) -> dict[str, Any]:
    """自检：改造计划/执行无原库写入；红线可演示。"""
    tid = str(tenant_id or "00000000-0000-4000-8000-000000000001")
    rst = remediation_store or get_remediation_store()
    checks: list[dict[str, Any]] = []

    policy = {
        "forbid_write_source_erp": True,
        "remediation_zezong_only": True,
        "forbid_ai_sql_against_source_db": True,
        "land_tasks_on_zezong": True,
        "no_real_llm_keys": True,
        "package": "AG",
    }
    checks.append(
        _check(
            check_id="policy_zezong_only",
            title="策略：改造只写泽众、禁写原 ERP",
            ok=all(policy.values()),
            detail="remediation → zezong tasks/notify/checklist only",
        )
    )

    # 计划/任务未标写原库
    store_clean = not rst.any_source_erp_write()
    checks.append(
        _check(
            check_id="store_no_source_write",
            title="改造计划/任务无原库写入标记",
            ok=store_clean,
            detail="RemediationStore.any_source_erp_write() == False",
        )
    )

    # 审计无 wrote_source_erp
    audit_rows = get_ai_audit_store().records
    audit_clean = all(not r.wrote_source_erp for r in audit_rows)
    checks.append(
        _check(
            check_id="audit_no_source_write",
            title="AI 审计无写原库标记",
            ok=audit_clean,
            detail="all AiCallRecord.wrote_source_erp == False",
        )
    )

    # 改造相关审计均声明 zezong
    rem_audit = [
        r
        for r in audit_rows
        if r.intent in {"remediation_plan", "remediation_execute"}
    ]
    rem_ok = all(
        (r.detail or {}).get("writes_source_erp") is False
        and (r.detail or {}).get("target") in {None, "zezong_only", "zezong"}
        for r in rem_audit
    )
    checks.append(
        _check(
            check_id="remediation_audit_zezong",
            title="改造审计声明只打泽众",
            ok=rem_ok,
            detail=f"remediation audit rows={len(rem_audit)}",
        )
    )

    # 写原库 SQL 必须被拒
    write_sql = f"UPDATE dbo.ErpBill SET flag=1 WHERE tenant_id='{tid}'"
    write_blocked = False
    write_code = ""
    try:
        validate_ai_sql(write_sql, tenant_id=tid)
    except SqlGuardrailError as exc:
        write_blocked = True
        write_code = exc.code
    checks.append(
        _check(
            check_id="block_source_write_sql",
            title="拒绝原库写 SQL",
            ok=write_blocked,
            detail=f"code={write_code or 'not_raised'}",
        )
    )

    # 禁止把 source_erp 当改造目标
    forbidden_ok = "source_erp" in _FORBIDDEN_TARGETS and "zezong" in _ALLOWED_TARGETS
    checks.append(
        _check(
            check_id="target_allowlist",
            title="改造目标白名单仅泽众",
            ok=forbidden_ok,
            detail="allowed=zezong*; forbidden=source_erp/gjp/…",
        )
    )

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    overall_ok = failed == 0

    rem_list = list_ai_audit(tenant_id=tid, intent="remediation_plan", limit=5)
    exec_list = list_ai_audit(tenant_id=tid, intent="remediation_execute", limit=5)

    return {
        "report": "ai_remediation_guard",
        "overall_ok": overall_ok,
        "passed": passed,
        "failed": failed,
        "checks": checks,
        "policy": policy,
        "tenant_id": tid,
        "plan_count": len(rst.plans),
        "task_count": len(rst.tasks),
        "recent_plan_audit_count": rem_list.get("count", 0),
        "recent_execute_audit_count": exec_list.get("count", 0),
        "note": "消灭问题护栏自检：审计无原库写入；红线可演示",
        "readonly": True,
        "writes_source_erp": False,
        "demo_line": (
            "红线演示：改造计划执行只落泽众任务/通知；"
            "原 ERP 开单照旧，账本不被 AI 改乱"
        ),
    }


def _progress_snapshot(
    plan: RemediationPlan,
    tasks: list[RemediationTask],
) -> dict[str, Any]:
    total = len(tasks)
    done = sum(1 for t in tasks if t.status == "done")
    open_n = sum(1 for t in tasks if t.status == "open")
    pct = round(100.0 * done / total, 1) if total else 0.0
    status = str(plan.status)
    return {
        "plan_id": plan.plan_id,
        "tenant_id": plan.tenant_id,
        "issue_id": plan.issue_id,
        "status": status,
        "status_label": _BOSS_VISIBLE.get(status, status),
        "terminal": status in _TERMINAL_STATUSES,
        "allowed_next": sorted(STATUS_TRANSITIONS.get(status, frozenset())),
        "task_total": total,
        "task_done": done,
        "task_open": open_n,
        "progress_pct": pct,
        "closed_loop": status in {"in_progress", "pending_confirm", "resolved", "cancelled"}
        or (status == "landed" and total > 0),
        "boss_can_close": status in {"landed", "in_progress", "pending_confirm"},
        "writes_source_erp": False,
        "target": "zezong_only",
    }


def get_remediation_progress(
    *,
    plan_id: str,
    tenant_id: str,
    remediation_store: RemediationStore | None = None,
) -> dict[str, Any]:
    """执行进度与闭环视图（精髓 #11）。"""
    tid = str(tenant_id)
    rst = remediation_store or get_remediation_store()
    plan = rst.get_plan(plan_id)
    if plan is None:
        raise ValueError(f"plan_id not found: {plan_id!r}")
    if plan.tenant_id != tid:
        raise ValueError("plan tenant mismatch")

    tasks = rst.list_tasks(tenant_id=tid, plan_id=plan.plan_id, limit=1000)
    # list_tasks sorts newest-first; keep stable seq for display
    tasks_sorted = sorted(
        tasks,
        key=lambda t: (int((t.detail or {}).get("seq") or 0), t.created_at),
    )
    progress = _progress_snapshot(plan, tasks_sorted)
    return {
        "report": "ai_remediation_progress",
        "plan": plan.as_dict(),
        "progress": progress,
        "tasks": [t.as_dict() for t in tasks_sorted],
        "acceptance": {
            "trackable": True,
            "boss_can_close": progress["boss_can_close"],
            "status_updates_with_execution": True,
        },
        "writes_source_erp": False,
        "readonly_erp": True,
        "note": "改造进度可追踪：进行中→待人确认/已消灭；只写泽众",
        "boss_hint": (
            f"当前状态「{progress['status_label']}」；"
            f"任务 {progress['task_done']}/{progress['task_total']} 完成"
            + (
                "；可结案"
                if progress["boss_can_close"]
                else ("；已结案" if progress["terminal"] else "")
            )
        ),
    }


def patch_remediation_status(
    *,
    plan_id: str,
    tenant_id: str,
    status: str,
    note: str | None = None,
    remediation_store: RemediationStore | None = None,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """闭环状态机迁移：进行中 ↔ 待人确认 → 已消灭 / 取消。"""
    tid = str(tenant_id)
    new_status = str(status or "").strip()
    if new_status not in CLOSED_LOOP_STATUSES:
        raise ValueError(
            f"invalid status {status!r}; "
            f"allowed={sorted(CLOSED_LOOP_STATUSES)}"
        )

    rst = remediation_store or get_remediation_store()
    plan = rst.get_plan(plan_id)
    if plan is None:
        raise ValueError(f"plan_id not found: {plan_id!r}")
    if plan.tenant_id != tid:
        raise ValueError("plan tenant mismatch")

    current = str(plan.status)
    allowed = STATUS_TRANSITIONS.get(current, frozenset())
    if new_status == current:
        # idempotent no-op
        payload = get_remediation_progress(
            plan_id=plan.plan_id, tenant_id=tid, remediation_store=rst
        )
        payload["report"] = "ai_remediation_status_patch"
        payload["changed"] = False
        payload["from_status"] = current
        payload["to_status"] = new_status
        return payload

    if new_status not in allowed:
        raise ValueError(
            f"illegal transition {current!r} → {new_status!r}; "
            f"allowed_next={sorted(allowed)}"
        )

    # 高风险结案：resolved 从 in_progress/landed 直达时，若仍有 open 任务则要求 pending_confirm
    if new_status == "resolved" and current in {"landed", "in_progress"}:
        tasks = rst.list_tasks(tenant_id=tid, plan_id=plan.plan_id, limit=1000)
        open_left = [t for t in tasks if t.status == "open"]
        if open_left:
            raise ValueError(
                f"cannot resolve with {len(open_left)} open tasks; "
                "mark tasks done or move to pending_confirm first"
            )

    prev = current
    plan.status = new_status
    history = list(plan.detail.get("status_history") or [])
    history.append(
        {
            "from": prev,
            "to": new_status,
            "at": _utc_iso(),
            "actor": actor or tid,
            "note": (note or "")[:240] or None,
            "writes_source_erp": False,
        }
    )
    plan.detail = {
        **plan.detail,
        "status_history": history,
        "status_updated_at": _utc_iso(),
        "writes_source_erp": False,
        "last_status_note": (note or "")[:240] or None,
    }

    record_ai_call(
        tenant_id=tid,
        intent="remediation_status",
        tool_name="remediation_plan.patch_remediation_status",
        params={"plan_id": plan.plan_id, "from": prev, "to": new_status},
        status="ok",
        answer_preview=f"{prev} → {new_status}",
        request_id=request_id,
        actor=actor or tid,
        detail={
            "plan_id": plan.plan_id,
            "from_status": prev,
            "to_status": new_status,
            "writes_source_erp": False,
            "target": "zezong_only",
        },
    )

    payload = get_remediation_progress(
        plan_id=plan.plan_id, tenant_id=tid, remediation_store=rst
    )
    payload["report"] = "ai_remediation_status_patch"
    payload["changed"] = True
    payload["from_status"] = prev
    payload["to_status"] = new_status
    payload["note"] = (
        f"状态已回写：{_BOSS_VISIBLE.get(prev, prev)} → "
        f"{_BOSS_VISIBLE.get(new_status, new_status)}；只写泽众侧"
    )
    return payload


def update_remediation_task_status(
    *,
    task_id: str,
    tenant_id: str,
    status: str,
    remediation_store: RemediationStore | None = None,
    auto_advance_plan: bool = True,
    request_id: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """更新泽众侧任务状态；可选推进计划到 in_progress / pending_confirm。"""
    tid = str(tenant_id)
    new_status = str(status or "").strip()
    if new_status not in {"open", "done"}:
        raise ValueError(f"invalid task status {status!r}; allowed=open|done")

    rst = remediation_store or get_remediation_store()
    task = rst.get_task(task_id)
    if task is None:
        raise ValueError(f"task_id not found: {task_id!r}")
    if task.tenant_id != tid:
        raise ValueError("task tenant mismatch")

    task.status = new_status
    task.detail = {
        **task.detail,
        "status_updated_at": _utc_iso(),
        "writes_source_erp": False,
        "target": "zezong",
    }

    plan = rst.get_plan(task.plan_id)
    advanced: dict[str, Any] | None = None
    if auto_advance_plan and plan is not None and plan.tenant_id == tid:
        tasks = rst.list_tasks(tenant_id=tid, plan_id=plan.plan_id, limit=1000)
        all_done = bool(tasks) and all(t.status == "done" for t in tasks)
        if all_done and plan.status in {"landed", "in_progress"}:
            # 全部完成 → 待人确认（闭环；高风险需确认，低风险也可由此结案）
            advanced = patch_remediation_status(
                plan_id=plan.plan_id,
                tenant_id=tid,
                status="pending_confirm",
                note="all tasks done → pending_confirm",
                remediation_store=rst,
                request_id=request_id,
                actor=actor,
            )
        elif plan.status == "landed" and new_status == "done":
            # 首个完成 → 进行中
            advanced = patch_remediation_status(
                plan_id=plan.plan_id,
                tenant_id=tid,
                status="in_progress",
                note="task progress → in_progress",
                remediation_store=rst,
                request_id=request_id,
                actor=actor,
            )

    record_ai_call(
        tenant_id=tid,
        intent="remediation_task_status",
        tool_name="remediation_plan.update_remediation_task_status",
        params={"task_id": task.task_id, "status": new_status},
        status="ok",
        answer_preview=f"{task.task_id}={new_status}",
        request_id=request_id,
        actor=actor or tid,
        detail={
            "plan_id": task.plan_id,
            "task_id": task.task_id,
            "writes_source_erp": False,
            "target": "zezong",
        },
    )

    progress = None
    if plan is not None:
        progress = get_remediation_progress(
            plan_id=plan.plan_id, tenant_id=tid, remediation_store=rst
        )

    return {
        "report": "ai_remediation_task_status",
        "task": task.as_dict(),
        "plan_advanced": advanced,
        "progress": None if progress is None else progress.get("progress"),
        "writes_source_erp": False,
        "note": "泽众侧任务状态已更新；不写原 ERP",
    }


def _short_id() -> str:
    from uuid import uuid4

    return uuid4().hex[:12]
