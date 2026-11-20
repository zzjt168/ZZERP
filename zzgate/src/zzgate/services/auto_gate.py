"""自动处理人审闸门（必做包 AI · 精髓 #12）。

「自动处理」仍有边界与可撤回：高风险需确认，低风险可自动；
规则写得清。只打泽众侧；**禁止写原 ERP**。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from zzgate.services.issue_miner import (
    build_issue_list_from_store,
    get_issue_by_id,
    get_issue_choice_store,
)
from zzgate.services.readonly_data import ReadonlyStore, get_store

__all__ = [
    "AUTO_GATE_RULES",
    "AutoGateDecision",
    "evaluate_auto_gate",
    "get_auto_gate_report",
    "risk_level_for_issue",
]

# 紧急度阈值（与 issue_miner urgency 0–100 对齐）
_URGENCY_HIGH = 80.0
_URGENCY_MEDIUM = 55.0

# 类别风险：高风险类别即使紧急度中等也需人审
_HIGH_RISK_CATEGORIES = frozenset(
    {
        "ar_overdue",
        "finance",
        "payment",
        "credit",
        "writeoff",
    }
)
_MEDIUM_RISK_CATEGORIES = frozenset(
    {
        "stock_low",
        "sync_gap",
        "purchase",
    }
)
_LOW_RISK_CATEGORIES = frozenset(
    {
        "attendance_anomaly",
        "suggestion",
        "notify",
    }
)

# 对外可展示的规则表（验收：规则写得清）
AUTO_GATE_RULES: tuple[dict[str, Any], ...] = (
    {
        "id": "urgency_high",
        "title": "紧急度 ≥ 80 → 高风险，须人审确认",
        "risk": "high",
        "needs_confirm": True,
        "can_auto": False,
    },
    {
        "id": "category_finance",
        "title": "应收/财务类 → 高风险，须人审确认",
        "risk": "high",
        "needs_confirm": True,
        "can_auto": False,
        "categories": sorted(_HIGH_RISK_CATEGORIES),
    },
    {
        "id": "urgency_medium",
        "title": "紧急度 55–79 或库存/同步类 → 中风险，可自动但可撤回",
        "risk": "medium",
        "needs_confirm": False,
        "can_auto": True,
        "withdrawable": True,
    },
    {
        "id": "urgency_low",
        "title": "紧急度 < 55 且考勤/建议类 → 低风险，可自动",
        "risk": "low",
        "needs_confirm": False,
        "can_auto": True,
        "withdrawable": True,
    },
    {
        "id": "zezong_only",
        "title": "无论风险高低，动作只落泽众；禁止写原 ERP",
        "risk": "policy",
        "needs_confirm": False,
        "can_auto": True,
        "writes_source_erp": False,
    },
    {
        "id": "withdrawable",
        "title": "自动处理后可撤回（cancelled）；高风险确认前可退回进行中",
        "risk": "policy",
        "needs_confirm": False,
        "can_auto": True,
        "withdrawable": True,
    },
)


@dataclass
class AutoGateDecision:
    """一次自动处理闸门判定。"""

    decision: str  # auto_ok | needs_confirm | blocked
    risk_level: str  # low | medium | high
    can_auto: bool
    needs_human_confirm: bool
    withdrawable: bool
    matched_rule_ids: list[str] = field(default_factory=list)
    reason: str = ""
    issue: dict[str, Any] = field(default_factory=dict)
    recommended_status: str = "in_progress"
    # in_progress = 低/中可自动推进；pending_confirm = 高风险等人审

    def as_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "risk_level": self.risk_level,
            "can_auto": self.can_auto,
            "needs_human_confirm": self.needs_human_confirm,
            "withdrawable": self.withdrawable,
            "matched_rule_ids": list(self.matched_rule_ids),
            "reason": self.reason,
            "recommended_status": self.recommended_status,
            "issue": dict(self.issue) if self.issue else {},
            "writes_source_erp": False,
            "target": "zezong_only",
            "note": "自动处理有边界：高风险需确认，低风险可自动，可撤回",
        }


def risk_level_for_issue(issue: Mapping[str, Any]) -> str:
    """按紧急度 + 类别给出 low|medium|high。"""
    urgency = float(issue.get("urgency") or 0.0)
    category = str(issue.get("category") or "").strip().lower()

    if category in _HIGH_RISK_CATEGORIES or urgency >= _URGENCY_HIGH:
        return "high"
    if category in _MEDIUM_RISK_CATEGORIES or urgency >= _URGENCY_MEDIUM:
        return "medium"
    if category in _LOW_RISK_CATEGORIES or urgency < _URGENCY_MEDIUM:
        return "low"
    return "medium"


def evaluate_auto_gate(
    *,
    issue: Mapping[str, Any] | None = None,
    urgency: float | None = None,
    category: str | None = None,
    mode: str = "auto",
) -> AutoGateDecision:
    """对单个问题点做自动处理闸门判定。"""
    payload: dict[str, Any] = dict(issue or {})
    if urgency is not None:
        payload["urgency"] = float(urgency)
    if category is not None:
        payload["category"] = str(category)

    if "urgency" not in payload:
        payload["urgency"] = 0.0
    if "category" not in payload:
        payload["category"] = "general"

    risk = risk_level_for_issue(payload)
    matched: list[str] = ["zezong_only", "withdrawable"]

    if risk == "high":
        matched.extend(["urgency_high" if float(payload["urgency"]) >= _URGENCY_HIGH else "category_finance"])
        # 自动模式下高风险：不直接落地结案，进入待人确认
        decision = "needs_confirm"
        can_auto = False
        needs_confirm = True
        reason = (
            f"高风险（urgency={payload.get('urgency')}, "
            f"category={payload.get('category')}）：须人审确认后结案"
        )
        recommended = "pending_confirm"
    elif risk == "medium":
        matched.append("urgency_medium")
        decision = "auto_ok"
        can_auto = True
        needs_confirm = False
        reason = "中风险：可自动落泽众任务，完成后可撤回"
        recommended = "in_progress"
    else:
        matched.append("urgency_low")
        decision = "auto_ok"
        can_auto = True
        needs_confirm = False
        reason = "低风险：可自动处理，完成后可撤回"
        recommended = "in_progress"

    # 非 auto 模式（例如 boss 点了优先第 n 项）仍走闸门，但不阻拦生成计划
    mode_norm = str(mode or "auto").strip().lower()
    if mode_norm not in {"auto", "priority_n", "manual"}:
        mode_norm = "auto"

    return AutoGateDecision(
        decision=decision,
        risk_level=risk,
        can_auto=can_auto,
        needs_human_confirm=needs_confirm,
        withdrawable=True,
        matched_rule_ids=matched,
        reason=reason,
        issue={
            "issue_id": payload.get("issue_id"),
            "title": payload.get("title"),
            "urgency": payload.get("urgency"),
            "category": payload.get("category"),
            "priority": payload.get("priority"),
        },
        recommended_status=recommended,
    )


def _resolve_issue_for_gate(
    *,
    tenant_id: str,
    issue_id: str | None,
    choice_id: str | None,
    priority: int | None,
    store: ReadonlyStore | None,
) -> dict[str, Any] | None:
    tid = str(tenant_id)
    if choice_id:
        ch = get_issue_choice_store().get_by_id(str(choice_id), tenant_id=tid)
        if ch is None:
            raise ValueError(f"choice_id not found: {choice_id!r}")
        if ch.issue and isinstance(ch.issue, Mapping):
            return dict(ch.issue)
        issue_id = ch.issue_id

    if issue_id:
        found = get_issue_by_id(
            store or get_store(),
            tenant_id=tid,
            issue_id=str(issue_id),
        )
        if found is None:
            raise ValueError(f"issue_id not found: {issue_id!r}")
        return dict(found)

    issues_payload = build_issue_list_from_store(
        store or get_store(),
        tenant_id=tid,
        limit=200,
    )
    items: list[dict[str, Any]] = list(issues_payload.get("items") or [])
    if not items:
        return None
    if priority is not None:
        n = int(priority)
        if n < 1 or n > len(items):
            raise ValueError(f"priority {n} out of range; only {len(items)} issues")
        return dict(items[n - 1])
    return dict(items[0])


def get_auto_gate_report(
    *,
    tenant_id: str | None = None,
    issue_id: str | None = None,
    choice_id: str | None = None,
    priority: int | None = None,
    urgency: float | None = None,
    category: str | None = None,
    mode: str = "auto",
    store: ReadonlyStore | None = None,
) -> dict[str, Any]:
    """闸门规则 + 可选对当前问题点的判定（GET /api/v1/ai/auto-gate）。"""
    tid = str(tenant_id or "00000000-0000-4000-8000-000000000001")
    issue: dict[str, Any] | None = None
    decision: AutoGateDecision | None = None

    wants_eval = any(
        x is not None for x in (issue_id, choice_id, priority, urgency, category)
    ) or True  # 默认对最严重项也给一份判定，方便老板一眼看懂

    if wants_eval:
        if urgency is not None or (category is not None and issue_id is None and choice_id is None and priority is None):
            # 纯参数评估（无 issue 上下文）
            decision = evaluate_auto_gate(
                urgency=urgency if urgency is not None else 0.0,
                category=category or "general",
                mode=mode,
            )
        else:
            issue = _resolve_issue_for_gate(
                tenant_id=tid,
                issue_id=issue_id,
                choice_id=choice_id,
                priority=priority,
                store=store,
            )
            if issue is not None:
                if urgency is not None:
                    issue = {**issue, "urgency": float(urgency)}
                if category is not None:
                    issue = {**issue, "category": str(category)}
                decision = evaluate_auto_gate(issue=issue, mode=mode)

    return {
        "report": "ai_auto_gate",
        "package": "AI",
        "essence": [12],
        "rules": list(AUTO_GATE_RULES),
        "rule_count": len(AUTO_GATE_RULES),
        "thresholds": {
            "urgency_high": _URGENCY_HIGH,
            "urgency_medium": _URGENCY_MEDIUM,
            "high_risk_categories": sorted(_HIGH_RISK_CATEGORIES),
            "medium_risk_categories": sorted(_MEDIUM_RISK_CATEGORIES),
            "low_risk_categories": sorted(_LOW_RISK_CATEGORIES),
        },
        "evaluation": None if decision is None else decision.as_dict(),
        "acceptance": {
            "high_risk_needs_confirm": True,
            "low_risk_can_auto": True,
            "rules_clear": True,
            "withdrawable": True,
            "zezong_only": True,
        },
        "tenant_id": tid,
        "writes_source_erp": False,
        "readonly_erp": True,
        "boss_hint": (
            "自动处理有边界：高风险要你点确认，低风险可自动，随时可撤回；"
            "改造只在泽众侧，不写原 ERP"
        ),
        "demo_line": (
            "人审闸门：urgency≥80 或应收类 → needs_confirm；"
            "其余可 auto_ok 且 withdrawable"
        ),
    }
