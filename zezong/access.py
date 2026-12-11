"""部门权限（集团五大部门口径）。

主要部门（老板口径）：
1. 委外审计部
2. 销售部
3. 财务部
4. 总经理
5. 生产部（分三块：端子生产、绣花生产、包装生产）

财务敏感：人效薪酬 / 资金风控 / 现金流 — 仅财务部、总经理岗（总/副总/法人）、委外审计可看。
挂靠「总经理」的行政等岗位不自动看财务。
"""
from __future__ import annotations

from typing import Any

from .roles import APPOINTMENTS

# 登录别名 → 真名（兼容旧入口；权威源见 operators_store）
# 所有权帐号仅「委外审计」；本机别名张正博 / 试用号张永昊已从名册删除，不再映射登录
LOGIN_ALIASES: dict[str, str] = {
    "19315214308": "委外审计",
    "yunyingbu": "唐冲",
}


import time as _time

_login_choices_cache: list[dict[str, str]] | None = None
_login_choices_cache_ts: float = 0.0
_LOGIN_CHOICES_TTL: float = 300.0  # 5 分钟缓存


def login_choices(force_refresh: bool = False) -> list[dict[str, str]]:
    """登录下拉：优先操作员账号名册（缓存 5 分钟避免每次重建 ErpStore）。"""
    global _login_choices_cache, _login_choices_cache_ts
    now = _time.time()
    if (not force_refresh) and _login_choices_cache is not None and (now - _login_choices_cache_ts) < _LOGIN_CHOICES_TTL:
        return _login_choices_cache
    out: list[dict[str, str]] = []
    try:
        from .config import load_config
        from .operators_store import OperatorsStore

        out = OperatorsStore(cfg=load_config()).login_choices()
        _login_choices_cache = out
        _login_choices_cache_ts = now
        return out
    except Exception:  # noqa: BLE001
        if _login_choices_cache is not None:
            return _login_choices_cache
    alias_of = {v: k for k, v in LOGIN_ALIASES.items()}
    for name in sorted(APPOINTMENTS.keys()):
        row = {"name": name, "label": name, "value": name, "account": alias_of.get(name, name)}
        if name in alias_of:
            row["account"] = alias_of[name]
            row["value"] = alias_of[name]
            row["label"] = f"{name}（{alias_of[name]}）"
        out.append(row)
    _login_choices_cache = out
    _login_choices_cache_ts = now
    return out


def _match_login_choice(raw: str, choices: list[dict[str, str]]) -> str | None:
    """从登录下拉项解析会话真名；命中则免开 ErpStore。"""
    u = str(raw or "").strip()
    if not u:
        return None
    low = u.lower()
    for c in choices or []:
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        account = str(c.get("account") or "").strip()
        value = str(c.get("value") or "").strip()
        label = str(c.get("label") or "").strip()
        if u in {name, account, value, label}:
            return name
        if account.lower() == low or value.lower() == low:
            return name
    return None


def resolve_login_user(raw: str) -> str:
    """账号或真名 → 会话真名（优先操作员名册缓存，避免登录时反复抢 migrate 锁）。"""
    u = str(raw or "").strip()
    if not u:
        return ""
    # Fast path：与 /api/users 共用 5 分钟 login_choices 缓存
    try:
        hit = _match_login_choice(u, login_choices())
        if hit:
            return hit
    except Exception:  # noqa: BLE001
        pass
    try:
        from .config import load_config
        from .operators_store import OperatorsStore

        op = OperatorsStore(cfg=load_config()).resolve_login(u)
        if op and op.get("name"):
            return str(op["name"])
    except Exception:  # noqa: BLE001
        pass
    if u in APPOINTMENTS:
        return u
    return LOGIN_ALIASES.get(u) or LOGIN_ALIASES.get(u.lower()) or u


# —— 组织 SSOT ——
MAIN_DEPARTMENTS: tuple[str, ...] = (
    "委外审计部",
    "销售部",
    "财务部",
    "总经理",
    "生产部",
)

PRODUCTION_BLOCKS: tuple[str, ...] = (
    "端子生产",
    "绣花生产",
    "包装生产",
)

# 财务敏感模块：导航里直接隐藏
FINANCE_MODULES: frozenset[str] = frozenset({"payroll", "cash"})

ERP_MODULE: frozenset[str] = frozenset({"erp"})

# 全员可见（司令台对非财务脱敏）
PUBLIC_MODULES: frozenset[str] = frozenset(
    {
        "command",
        "advisor",  # 经营参谋（策略/人员/薪酬建议；财务数字对非授权脱敏）
        "sales",
        "seal",
        "supply",
        "warehouse",
        "production",
        "ops",
        "erp",
        "report",  # 手机/全员每日工作汇报
        "approve",  # OA 审批（请假/报销/用章）
        "todo",  # 待办中心
        "contacts",  # 通讯录
    }
)

# 岗位头衔 → 五大部门之一
ROLE_TO_DEPT: dict[str, str] = {
    # 财务部
    "财务部": "财务部",
    "法人": "财务部",
    # 销售部（含运营获客）
    "销售部主管": "销售部",
    "绣花部销售经理": "销售部",
    "包装部销售经理": "销售部",
    "端子部销售总监": "销售部",
    "运营部经理": "销售部",
    # 总经理办（行政挂靠；看财务仍看岗位是否总/副总/法人/老板）
    "总部总经理": "总经理",
    "总部副总经理": "总经理",
    "行政主管": "总经理",
    "行政总监": "总经理",
    # 生产部（仓储/采购服务产线）
    "仓储部": "生产部",
    "采购部经理": "生产部",
    "端子生产主管": "生产部",
    "绣花生产主管": "生产部",
    "包装生产主管": "生产部",
    # 实际老板 + 委外审计
    "老板": "委外审计部",
    "委外审计管理员": "委外审计部",
}

# 岗位 → 生产三块（仅生产相关岗；销售岗不算产线）
ROLE_TO_PRODUCTION_BLOCK: dict[str, str] = {
    "端子生产主管": "端子生产",
    "绣花生产主管": "绣花生产",
    "包装生产主管": "包装生产",
}

# 可看财务敏感数据的岗位（聘请 CEO 可看经营财务；实际老板/审计同样可看）
EXEC_ROLES: frozenset[str] = frozenset({"总部总经理", "总部副总经理", "法人", "老板"})
FINANCE_ROLES: frozenset[str] = frozenset({"财务部", "法人"})
AUDIT_ROLES: frozenset[str] = frozenset({"委外审计管理员", "老板"})

# 部门 → 默认可进模块（在公共模块基础上叠加）
# 注意：「总经理」部门本身不送财务模块；总/副总靠 EXEC_ROLES 全开
DEPT_EXTRA_MODULES: dict[str, frozenset[str]] = {
    "财务部": FINANCE_MODULES | ERP_MODULE,
    "销售部": frozenset({"sales", "seal", "ops", "erp"}),
    "生产部": frozenset({"production", "warehouse", "supply", "erp"}),
    "总经理": frozenset({"command", "ops"}),
    "委外审计部": PUBLIC_MODULES | FINANCE_MODULES,
}


def roles_of(person_name: str) -> list[str]:
    return list(APPOINTMENTS.get(person_name, []))


def depts_of(person_name: str) -> list[str]:
    """返回五大部门标签（去重、保序）。"""
    depts: list[str] = []
    for r in roles_of(person_name):
        d = ROLE_TO_DEPT.get(r)
        if d and d not in depts:
            depts.append(d)
    return depts


def production_blocks_of(person_name: str) -> list[str]:
    """生产部下的端子/绣花/包装块（可空）。"""
    blocks: list[str] = []
    for r in roles_of(person_name):
        b = ROLE_TO_PRODUCTION_BLOCK.get(r)
        if b and b not in blocks:
            blocks.append(b)
    return blocks


def dept_display(person_name: str) -> str:
    """登录预览用：部门 + 可选产线。"""
    depts = depts_of(person_name)
    if not depts:
        return "未分配部门"
    parts: list[str] = []
    blocks = production_blocks_of(person_name)
    for d in depts:
        if d == "生产部" and blocks:
            parts.append(f"生产部（{'、'.join(blocks)}）")
        else:
            parts.append(d)
    return "、".join(parts)


def is_finance_viewer(person_name: str | None) -> bool:
    if not person_name:
        return False
    roles = set(roles_of(person_name))
    if roles & FINANCE_ROLES:
        return True
    if roles & EXEC_ROLES:
        return True
    if roles & AUDIT_ROLES:
        return True
    return False


def is_exec(person_name: str | None) -> bool:
    if not person_name:
        return False
    return bool(set(roles_of(person_name)) & EXEC_ROLES)


def is_audit_admin(person_name: str | None) -> bool:
    if not person_name:
        return False
    return bool(set(roles_of(person_name)) & AUDIT_ROLES)


def visible_modules(person_name: str | None, cfg: dict[str, Any] | None = None) -> set[str]:
    """当前登录人可见的模块 ID 集合。"""
    access = (cfg or {}).get("access") or {}
    overrides = access.get("user_modules") or {}

    if not person_name:
        return set(PUBLIC_MODULES)

    if person_name in overrides:
        mods = overrides[person_name]
        if mods == "*" or mods == ["*"]:
            return set(PUBLIC_MODULES) | set(FINANCE_MODULES)
        return set(mods)

    roles = set(roles_of(person_name))
    mods: set[str] = set(PUBLIC_MODULES)

    if roles & EXEC_ROLES or roles & AUDIT_ROLES:
        extra = {"org"} if roles & AUDIT_ROLES else set()
        return set(PUBLIC_MODULES) | set(FINANCE_MODULES) | extra

    if roles & FINANCE_ROLES:
        mods |= set(FINANCE_MODULES)

    for d in depts_of(person_name):
        mods |= set(DEPT_EXTRA_MODULES.get(d, frozenset()))

    deny = set((access.get("deny_modules") or {}).get(person_name) or [])
    return mods - deny


def can_view_module(person_name: str | None, module_id: str, cfg: dict[str, Any] | None = None) -> bool:
    return module_id in visible_modules(person_name, cfg)


def can_view_finance(person_name: str | None, cfg: dict[str, Any] | None = None) -> bool:
    if is_finance_viewer(person_name):
        return True
    access = (cfg or {}).get("access") or {}
    extra = set(access.get("finance_extra_users") or [])
    return bool(person_name and person_name in extra)


def session_from_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    return dict(cfg.get("_session") or {})


def set_session(cfg: dict[str, Any], person_name: str) -> dict[str, Any]:
    from .erp_rbac import session_rbac

    depts = depts_of(person_name)
    blocks = production_blocks_of(person_name)
    rbac = session_rbac(person_name)
    sess = {
        "user": person_name,
        "depts": depts,
        "dept_label": dept_display(person_name),
        "production_blocks": blocks,
        "roles": roles_of(person_name),
        "finance": can_view_finance(person_name, cfg),
        "modules": sorted(visible_modules(person_name, cfg)),
        **rbac,
    }
    cfg["_session"] = sess
    access = dict(cfg.get("access") or {})
    access["last_user"] = person_name
    cfg["access"] = access
    return sess


def known_users() -> list[str]:
    """可登录姓名：优先 login_choices 缓存（含 AI·IT），回退任职表。

    登录热路径必须走缓存：每次 new OperatorsStore/ErpStore 都会抢 migrate 锁，
    库忙时 /api/login 会卡几十秒，前端一直「正在进入…」。
    """
    try:
        names = [
            str(c.get("name") or "").strip()
            for c in login_choices()
            if str(c.get("name") or "").strip()
        ]
        if names:
            return sorted(set(names))
    except Exception:  # noqa: BLE001
        pass
    try:
        from .config import load_config
        from .operators_store import OperatorsStore

        names = [
            str(r.get("name") or "").strip()
            for r in OperatorsStore(cfg=load_config()).list_operators(include_disabled=False)
            if r.get("enabled", True) and str(r.get("name") or "").strip()
        ]
        if names:
            return sorted(set(names))
    except Exception:  # noqa: BLE001
        pass
    return sorted(APPOINTMENTS.keys())


def org_overview() -> dict[str, Any]:
    """五大部门 + 在职名单（供说明页 / 调试）。"""
    by_dept: dict[str, list[str]] = {d: [] for d in MAIN_DEPARTMENTS}
    for name in known_users():
        for d in depts_of(name):
            if d in by_dept and name not in by_dept[d]:
                by_dept[d].append(name)
    return {
        "main_departments": list(MAIN_DEPARTMENTS),
        "production_blocks": list(PRODUCTION_BLOCKS),
        "by_dept": by_dept,
    }


def redact_brief_for_viewer(brief: dict[str, Any], person_name: str | None, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """司令台/经营参谋脱敏：非财务看不到发薪合计、用工成本、财务决策明细数字。"""
    out = dict(brief)
    if can_view_finance(person_name, cfg):
        return out
    out["wage_suggest_total"] = None
    out["labor_cost_total"] = None
    out["sales_gross_profit"] = None
    out["_redacted"] = True
    out["_redact_note"] = "财务数据仅财务部 / 总经理岗 / 委外审计可见；您看到的是脱敏简报。"
    decisions = []
    for d in out.get("decisions") or []:
        mid = d.get("module_id")
        if mid in FINANCE_MODULES:
            decisions.append(
                {
                    **d,
                    "title": "【财务内部】" + str(d.get("title") or ""),
                    "reason": "详情仅财务部可见",
                    "action": "请财务同事在「人效薪酬 / 资金风控」处理",
                }
            )
        else:
            decisions.append(d)
    out["decisions"] = decisions
    must = []
    for d in out.get("must_decide_today") or []:
        mid = d.get("module_id")
        if mid in FINANCE_MODULES:
            must.append(
                {
                    **d,
                    "title": "【财务内部】" + str(d.get("title") or ""),
                    "reason": "详情仅财务部可见",
                    "action": "请财务同事处理",
                }
            )
        else:
            must.append(d)
    out["must_decide_today"] = must
    # 经营参谋：薪酬块整体收口；策略里含薪酬数字的条目改提示
    if "payroll" in out:
        out["payroll"] = [
            {
                "level": "财务内部",
                "title": "薪酬与资金建议已脱敏",
                "detail": "请财务或总经理在「人效薪酬 / 资金风控」查看完整数字。",
                "owner": "财务部",
            }
        ]
    if "strategy" in out:
        strat = []
        for s in out.get("strategy") or []:
            if str(s.get("level") or "") in {"薪酬策略", "紧急"} and "毛利" in str(s.get("detail") or ""):
                strat.append(
                    {
                        **s,
                        "detail": "（金额已脱敏）请财务同事对照毛利封顶线给出编制与发薪建议。",
                    }
                )
            else:
                strat.append(s)
        out["strategy"] = strat
    return out
