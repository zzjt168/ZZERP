"""手机端「泽众智管」模块目录（九宫格）。

按登录人 visible_modules + 部门属性过滤；未上线模块显示「即将上线」。
"""
from __future__ import annotations

from typing import Any

from .access import MAIN_DEPARTMENTS, depts_of, visible_modules
from .modules_map import module_by_id

# 手机端九宫格条目（逐步对齐 Mac）
# access_id: 对应 access.visible_modules 的 id；None=全员
MOBILE_TILES: list[dict[str, Any]] = [
    {
        "id": "report",
        "title": "工作汇报",
        "emoji": "📝",
        "dept_group": "全员",
        "access_id": "report",
        "status": "live",
        "blurb": "每天在手机里录汇报，方便系统评人效",
    },
    {
        "id": "approve",
        "title": "发起审批",
        "emoji": "✅",
        "dept_group": "全员",
        "access_id": "approve",
        "status": "live",
        "blurb": "请假 · 报销 · 用章申请",
    },
    {
        "id": "sales",
        "title": "销售作战",
        "emoji": "🎯",
        "dept_group": "销售部",
        "access_id": "sales",
        "status": "live",
        "blurb": "三线态势 · 毛利榜 · 独立站摘要",
    },
    {
        "id": "seal",
        "title": "合同盖章",
        "emoji": "🔏",
        "dept_group": "销售部",
        "access_id": "seal",
        "status": "live",
        "blurb": "智能扫描 / 微信导入 / 公司章内置",
    },
    {
        "id": "payroll",
        "title": "人效薪酬",
        "emoji": "💰",
        "dept_group": "财务部",
        "access_id": "payroll",
        "status": "live",
        "blurb": "发薪建议 · 未汇报 · 风险人",
    },
    {
        "id": "cash",
        "title": "资金风控",
        "emoji": "🏦",
        "dept_group": "财务部",
        "access_id": "cash",
        "status": "live",
        "blurb": "现金健康灯 · 发薪缺口",
    },
    {
        "id": "erp",
        "title": "进销存",
        "emoji": "📦",
        "dept_group": "生产部",
        "access_id": "erp",
        "status": "soon",
        "blurb": "采购入库销售出库（即将上线）",
    },
    {
        "id": "production",
        "title": "生产交付",
        "emoji": "🏭",
        "dept_group": "生产部",
        "access_id": "production",
        "status": "soon",
        "blurb": "端子/绣花/包装交期（即将上线）",
    },
    {
        "id": "command",
        "title": "司令台",
        "emoji": "🎛️",
        "dept_group": "总经理",
        "access_id": "command",
        "status": "soon",
        "blurb": "集团红黄绿灯（即将上线）",
    },
    {
        "id": "org",
        "title": "组织人才",
        "emoji": "👥",
        "dept_group": "总经理",
        "access_id": "org",
        "status": "soon",
        "blurb": "任职与备份风险（即将上线）",
    },
]

# 目录声明顺序（销售作战在合同盖章前）
_TILE_ORDER = {str(t.get("id")): i for i, t in enumerate(MOBILE_TILES)}

# 工作台分区：销售部置顶，其后全员，再其它部门
_SECTION_ORDER: tuple[str, ...] = (
    "销售部",
    "全员",
    *[d for d in MAIN_DEPARTMENTS if d != "销售部"],
)


def tiles_for_user(person_name: str, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """登录人可见的九宫格（按部门分组排序）。"""
    mods = visible_modules(person_name, cfg)
    depts = depts_of(person_name)
    out: list[dict[str, Any]] = []
    for t in MOBILE_TILES:
        aid = t.get("access_id")
        if aid and aid not in mods:
            continue
        row = dict(t)
        # 标注是否本部门主责
        row["mine"] = bool(depts) and (t.get("dept_group") in depts or t.get("dept_group") == "全员")
        # report is special — module_by_id may not exist for approve
        m = module_by_id(str(aid)) if aid and aid not in {"report", "approve", "todo", "contacts"} else None
        if m and not row.get("blurb"):
            row["blurb"] = m.get("one_liner")
        out.append(row)

    # 部门优先：本人部门相关 → 其它；同组保持目录声明顺序
    def sort_key(x: dict[str, Any]) -> tuple:
        dg = str(x.get("dept_group") or "")
        try:
            di = _SECTION_ORDER.index(dg) if dg in _SECTION_ORDER else 99
        except ValueError:
            di = 99
        live = 0 if x.get("status") == "live" else 1
        return (0 if x.get("mine") else 1, live, di, _TILE_ORDER.get(str(x.get("id")), 99))

    out.sort(key=sort_key)
    return out


def dept_sections_for_user(person_name: str, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """九宫格按部门分块（手机/电脑工作台）。销售部置顶。"""
    tiles = tiles_for_user(person_name, cfg)
    sections: list[dict[str, Any]] = []
    for dg in _SECTION_ORDER:
        items = [t for t in tiles if t.get("dept_group") == dg]
        if items:
            # 组内按目录声明顺序（销售作战第一）
            items.sort(key=lambda x: _TILE_ORDER.get(str(x.get("id")), 99))
            sections.append({"dept": dg, "tiles": items})
    # 其它未归类
    known = set(_SECTION_ORDER)
    rest = [t for t in tiles if t.get("dept_group") not in known]
    if rest:
        rest.sort(key=lambda x: _TILE_ORDER.get(str(x.get("id")), 99))
        sections.append({"dept": "其它", "tiles": rest})
    return sections
