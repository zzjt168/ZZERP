"""任职岗位津贴 SSOT。

规则：
- 默认同岗位 +1000 元/月，多岗可叠加
- 个别高职可单独定价（如行政总监）
"""
from __future__ import annotations

from typing import Any

# 岗位默认津贴
DEFAULT_ROLE_ALLOWANCE = 1000.0

# 岗位单价（未列出的岗位按 DEFAULT）
ROLE_RATES: dict[str, float] = {
    "财务部": 1000.0,
    "仓储部": 1000.0,
    "销售部主管": 1000.0,
    "绣花部销售经理": 1000.0,
    "包装部销售经理": 1000.0,
    "采购部经理": 1000.0,
    "运营部经理": 1000.0,
    "端子部销售总监": 1000.0,
    "总部副总经理": 1000.0,
    # 聘请的日常经营 CEO（非实际老板）
    "总部总经理": 1000.0,
    "法人": 1000.0,
    # 贺茂华：行政总监 + 包装部销售经理 = 2000（各 1000，可叠加）
    "行政总监": 1000.0,
    # 唐冲：行政主管（管运营部、绣花部行政）
    "行政主管": 1000.0,
    # 生产部三块（有人任职再挂名）
    "端子生产主管": 1000.0,
    "绣花生产主管": 1000.0,
    "包装生产主管": 1000.0,
    # 实际老板（可兼委外审计）；不发「老板」岗津贴，审计岗仍为 0
    "老板": 0.0,
    # 委外审计：查账账号，不发岗位津贴
    "委外审计管理员": 0.0,
}

# 员工 → 任职岗位列表（真名 = 管家婆操作员姓名）
APPOINTMENTS: dict[str, list[str]] = {
    # 老板 / 审计
    "委外审计": ["老板", "委外审计管理员"],
    "张正博": ["老板", "委外审计管理员"],
    "张永昊": ["老板"],
    # 销售主管（管家婆）
    "贺青山": ["销售部主管"],
    "刘毅": ["销售部主管"],
    "王霜琴": ["销售部主管"],
    "李冬阳": ["销售部主管"],
    "李蓉": ["销售部主管"],
    "裴志乾": ["销售部主管"],
    # 财务主管 CFO
    "裴甜甜": ["财务部"],
    "饶小川": ["财务部"],
    "马洁": ["财务部"],
    # 仓库
    "林凤娟": ["仓储部"],
    # 总经理 CEO
    "李力": ["端子部销售总监", "总部副总经理"],
    "陈犇": ["总部总经理"],
    # 采购兼仓库
    "唐冲": ["采购部经理", "行政主管"],
    "裴向静": ["仓储部", "绣花部销售经理"],
    "周加余": ["采购部经理"],
    # 历史名册保留（人效/旧单可能仍出现）
    "裴衣非": ["财务部"],
    "贺茂华": ["行政总监", "包装部销售经理"],
    "李荣": ["运营部经理"],
}

# 岗位职责备注（组织人才页展示，不另加津贴）
APPOINTMENT_NOTES: dict[str, str] = {
    "委外审计": "所有权帐号；全模块权限（含员工选项卡/操作员分权）；不可删除",
    "张正博": "实际老板兼委外审计；与管家婆「委外审计」同一人",
    "张永昊": "原试用管理员（zzgfdsa）· 已从操作员名册删除",
    "唐冲": "管家婆账号 yunyingbu · 采购兼仓库",
    "贺茂华": "行政总监兼包装销售经理（历史）",
    "裴向静": "仓储兼绣花销售经理",
    "李力": "端子销售总监兼总部副总",
    "刘毅": "管家婆挂销售主管",
    "陈犇": "聘请的总部总经理/CEO，负责日常经营；非实际老板",
    "李蓉": "管家婆操作员姓名（原本地李荣）",
}

# 不在册人员（示例数据/已离职等）：人效与发薪一律排除
EXCLUDED_PEOPLE: set[str] = {
    "沈晨",
    "金贝",
    "张亚伶",
    "兼职张亚伶",
}


def is_excluded_person(person_name: str) -> bool:
    """真名或带「兼职」前缀的离职/不在册人员。"""
    n = str(person_name or "").strip()
    if not n:
        return False
    if n in EXCLUDED_PEOPLE:
        return True
    # 兼职张亚伶 / 张亚伶兼职 等
    core = n
    for prefix in ("兼职", "临时", "外包"):
        if core.startswith(prefix):
            core = core[len(prefix) :].strip()
    if core in EXCLUDED_PEOPLE:
        return True
    return False


def role_rate(role: str) -> float:
    return float(ROLE_RATES.get(role, DEFAULT_ROLE_ALLOWANCE))


def appointments_of(person_name: str) -> list[str]:
    return list(APPOINTMENTS.get(person_name, []))


def role_allowance_detail(person_name: str) -> dict[str, Any]:
    roles = appointments_of(person_name)
    lines = [{"role": r, "amount": role_rate(r)} for r in roles]
    total = round(sum(x["amount"] for x in lines), 2)
    note = APPOINTMENT_NOTES.get(person_name, "")
    return {
        "roles": roles,
        "role_lines": lines,
        "role_allowance": total,
        "roles_text": "、".join(roles) if roles else "",
        "note": note,
    }


def sales_pay_cap(gross_profit: float, ratio: float = 0.25) -> float:
    """薪资+奖励上限 = 毛利 × ratio（默认 25%）。不含岗位额外津贴。"""
    gp = max(0.0, float(gross_profit or 0))
    return round(gp * float(ratio), 2)
