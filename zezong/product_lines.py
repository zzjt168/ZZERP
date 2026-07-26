"""泽众集团 · 销售三产品线 SSOT（总指挥视角）。

当前判断：销售部是全集团最难的一块。
三条线打法不同，不能再用「一个销售排行」糊弄过去。
"""
from __future__ import annotations

from typing import Any

# 产品线定义
PRODUCT_LINES: list[dict[str, Any]] = [
    {
        "id": "terminal",
        "name": "端子系列",
        "short": "端子",
        "status": "green",  # 相对健康
        "status_label": "正常 · 国内已打开",
        "site": "外采为主 → 规划湖北工厂自主生产",
        "mode": "国内市场已打开；目前外采购端子，正计划湖北工厂落地实业自主生产",
        "owners": ["李力"],
        "owner_roles": ["端子部销售总监", "总部副总经理"],
        "capacity": "采购供应链 + 湖北实业规划中",
        "channels": ["国内销售", "湖北工厂自产（规划）"],
        "pain_points": [
            "外采依赖供应商，交期与成本受制于人",
            "湖北工厂落地节奏一旦拖，自产红利推迟",
            "国内已打开后，要防低价换量侵蚀毛利率",
        ],
        "ai_decisions": [
            "湖北工厂：本季必须拍板的开工/设备/人员节点是什么？",
            "外采切换自产的过渡期，安全库存与双供策略怎么定？",
            "端子线谁在用低毛利率冲量，要不要控价？",
        ],
        "next_actions": [
            "稳住国内成交与毛利率，不拿价格换虚假繁荣",
            "把湖北工厂落地拆成可验收节点（场地/设备/试产/量产）",
            "外采合同保留第二供应商，避免断供",
        ],
        "keywords": ["端子", "terminal", "湖北"],
    },
    {
        "id": "embroidery",
        "name": "绣花系列",
        "short": "绣花",
        "status": "yellow",
        "status_label": "加工强 · 出口弱 · 国际站待加强",
        "site": "东莞石排",
        "mode": (
            "7台百灵达20头绣花机，目前以加工为主；"
            "能整合上下楼或周边供应链做帽子、箱包、手袋等出口"
        ),
        "owners": ["裴向静"],
        "owner_roles": ["绣花部销售经理"],
        "capacity": "百灵达20头绣花机 × 7 台（石排）",
        "channels": ["加工单", "供应链整合出口", "泽众阿里国际站（今年初交30万·2年期·已过约半年，反响一般）"],
        "pain_points": [
            "加工单为主，附加值与议价权偏弱",
            "阿里国际站今年初交30万、投的2年期，目前过约半年，询盘与成交反响一般",
            "帽子/箱包/手袋出口能力有，但获客与转化未打穿",
        ],
        "ai_decisions": [
            "国际站该加运营还是砍无效类目、改内容打法？",
            "本周该推哪 3 个可出口的帽子/箱包/手袋样品组合？",
            "加工老客里，谁最可能转成品/出口单？",
        ],
        "next_actions": [
            "国际站：每周盯询盘→报价→成交漏斗，停无效铺货",
            "用石排机台产能 + 上下楼供应链，打包「可出口成品方案」而不是只卖针数",
            "销售经理盯老加工客户升级：从代工到包材/成品配套",
        ],
        "keywords": ["绣花", "帽子", "箱包", "手袋", "石排", "百灵达"],
    },
    {
        "id": "packaging",
        "name": "包装系列",
        "short": "包装",
        "status": "yellow",
        "status_label": "加工强 · 精品盒可扩 · 国际站待加强",
        "site": "东莞",
        "mode": (
            "以加工单为主；能整合上下楼或周边供应链做香水盒、腕表箱、精品包装盒等出口或内销"
        ),
        "owners": ["贺茂华"],
        "owner_roles": ["包装部销售经理", "行政总监"],
        "capacity": "东莞加工 + 周边供应链整合",
        "channels": ["加工单", "精品包装内销/出口", "泽众阿里国际站（今年初交30万·2年期·已过约半年，反响一般）"],
        "pain_points": [
            "加工单为主，精品盒出口/内销的主动获客不足",
            "与绣花共用国际站（今年初交30万·2年期·已过约半年），反响一般，责任与转化说不清",
            "香水盒/腕表箱样品与交期承诺若跟不上，询盘浪费",
        ],
        "ai_decisions": [
            "本月国际站包装类目，该主推香水盒还是腕表箱？",
            "哪些加工单客户可转化成精品盒复购？",
            "包装与绣花国际站线索，如何分责到人？",
        ],
        "next_actions": [
            "国际站包装类目单独盯转化，和绣花分责到人",
            "做 3 套可拍照可寄样的香水盒/腕表箱/精品盒标准样",
            "加工老客清单：每周跟进「升级精品包装」名单",
        ],
        "keywords": ["包装", "香水盒", "腕表", "精品盒"],
    },
]

# 阿里国际站（绣花+包装共用投入）
# 事实：今年初一次性交 30 万，买的是 2 年期；目前大约过了半年（不是「已投满 2 年」）。
ALI_INTL: dict[str, Any] = {
    "brand": "泽众",
    "platform": "阿里国际站",
    "paid_when": "今年初",
    "term_years": 2,
    "elapsed_months": 6,
    "invest_cny": 300_000,
    "result": "反响一般",
    "lines": ["embroidery", "packaging"],
    "owner_ops": ["李荣"],
    "verdict": (
        "不是立刻关站，而是改打法：从铺货等询盘，改为「样品组合 + 老客升级 + 周漏斗复盘」。"
        "运营部盯线索质量，绣花/包装销售经理盯成交。"
    ),
}


def ali_intl_headline() -> str:
    """司令台/决策清单用一句话（老板口径）。"""
    a = ALI_INTL
    return (
        f"阿里国际站{a['paid_when']}交{a['invest_cny']:,.0f}元"
        f"（{a['term_years']}年期，目前过约{a['elapsed_months']}个月），{a['result']}"
    )


def ali_intl_summary() -> str:
    """销售作战页说明文字。"""
    a = ALI_INTL
    return (
        f"阿里国际站（泽众）：{a['paid_when']}一次性交 {a['invest_cny']:,.0f} 元，"
        f"投的是 {a['term_years']} 年期，目前过约 {a['elapsed_months']} 个月（还剩约一半期），"
        f"结果「{a['result']}」。覆盖绣花+包装。运营负责人：{'、'.join(a['owner_ops'])}。\n"
        f"定调：{a['verdict']}"
    )


def line_by_id(line_id: str) -> dict[str, Any] | None:
    for line in PRODUCT_LINES:
        if line["id"] == line_id:
            return line
    return None


def owner_to_line(person_name: str) -> str | None:
    for line in PRODUCT_LINES:
        if person_name in (line.get("owners") or []):
            return line["id"]
    return None


def build_sales_line_brief() -> dict[str, Any]:
    """总指挥用：三线态势一页纸。"""
    return {
        "thesis": "销售部是当前最难模块；三条产品线必须分线指挥，不能只看一张总排行。",
        "hardest": ["embroidery", "packaging"],
        "stable": ["terminal"],
        "ali_intl": ALI_INTL,
        "lines": PRODUCT_LINES,
        "commander_focus": [
            "端子：国内稳住 + 湖北工厂节点",
            "绣花：加工升级出口成品 + 国际站漏斗",
            "包装：精品盒样品与老客升级 + 国际站分责",
        ],
    }
