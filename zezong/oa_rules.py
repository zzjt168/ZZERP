"""审批权限规则（MVP）。"""
from __future__ import annotations

from typing import Any

from .access import depts_of, is_audit_admin, is_exec, is_finance_viewer, roles_of
from .roles import APPOINTMENTS


# 可批请假：实际老板 / 总/副总 / 行政 / 审计
LEAVE_APPROVER_ROLES = frozenset(
    {"老板", "总部总经理", "总部副总经理", "行政主管", "行政总监", "委外审计管理员"}
)

# 可批报销：财务 + 老板 / 总/副总 / 法人 / 审计
EXPENSE_APPROVER_ROLES = frozenset(
    {"财务部", "法人", "老板", "总部总经理", "总部副总经理", "委外审计管理员"}
)

# 可批用章：销售主管级 + 老板 / 总/副总 + 行政 + 审计
SEAL_USE_APPROVER_ROLES = frozenset(
    {
        "销售部主管",
        "端子部销售总监",
        "绣花部销售经理",
        "包装部销售经理",
        "老板",
        "总部总经理",
        "总部副总经理",
        "行政主管",
        "行政总监",
        "委外审计管理员",
    }
)


def can_approve_kind(person_name: str, kind: str) -> bool:
    roles = set(roles_of(person_name))
    if kind == "leave":
        return bool(roles & LEAVE_APPROVER_ROLES) or is_exec(person_name)
    if kind == "expense":
        return bool(roles & EXPENSE_APPROVER_ROLES) or is_finance_viewer(person_name)
    if kind == "seal_use":
        return bool(roles & SEAL_USE_APPROVER_ROLES) or is_exec(person_name) or is_audit_admin(person_name)
    return False


def approver_candidates(kind: str) -> list[str]:
    """创建单据时通知这些人。"""
    out: list[str] = []
    for name in APPOINTMENTS:
        if can_approve_kind(name, kind):
            out.append(name)
    return sorted(out)


def contacts_directory() -> list[dict[str, Any]]:
    """通讯录：按部门分组的扁平列表。"""
    from .access import dept_display, MAIN_DEPARTMENTS
    from .roles import APPOINTMENT_NOTES

    people: list[dict[str, Any]] = []
    for name, roles in sorted(APPOINTMENTS.items()):
        depts = depts_of(name)
        people.append(
            {
                "name": name,
                "roles": list(roles),
                "dept": dept_display(name),
                "depts": depts,
                "note": APPOINTMENT_NOTES.get(name) or "",
            }
        )
    # 分组
    sections: list[dict[str, Any]] = []
    for d in MAIN_DEPARTMENTS:
        items = [p for p in people if d in (p.get("depts") or [])]
        if items:
            sections.append({"dept": d, "people": items})
    # 未分配
    rest = [p for p in people if not p.get("depts")]
    if rest:
        sections.append({"dept": "未分配", "people": rest})
    return sections
