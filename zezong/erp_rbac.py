"""泽众 ERP 岗位分权 —— 对齐管家婆 iShop / zzjt admin-rbac。

铁律（公司口径，与 zzjt/docs/ERP-RBAC-FROM-GRASP.md 一致）：
1. 库存变动只能仓库开：销售单出库、进货单入库、退货动库、移仓/盘点/调整
2. 销售主管：销售订单 + 客户；可看出库/库存，但不可出库过账
3. 采购经理：进货订单 + 供应商；收货入库归仓库
4. 操作员分权管理：仅实际老板（张正博 / 管家婆「委外审计」）；聘请的总部总经理/CEO 陈犇不管分权
"""
from __future__ import annotations

from typing import Any

from .roles import APPOINTMENTS

# —— 与 zzjt AdminRole 对齐的岗位码 ——
ERP_POSTS = (
    "owner",
    "ceo",
    "sales_lead",
    "purchase_mgr",
    "warehouse",
    "purchase_wh",
    "finance",
    "admin_ops",
    "audit",
    "packaging",
    "security",
)

# 公司任职头衔 → ERP 岗位码（多岗可叠加）
TITLE_TO_POST: dict[str, str] = {
    # 实际老板（张正博）；不是「总部总经理」头衔
    "老板": "owner",
    # 聘请的日常经营 CEO（陈犇）
    "总部总经理": "ceo",
    "总部副总经理": "ceo",
    "法人": "finance",  # 法人兼财务视角；与 EXEC 叠加见 posts_of
    "财务部": "finance",
    "销售部主管": "sales_lead",
    "绣花部销售经理": "sales_lead",
    "包装部销售经理": "sales_lead",
    "端子部销售总监": "sales_lead",
    "运营部经理": "sales_lead",
    "仓储部": "warehouse",
    "采购部经理": "purchase_mgr",
    "行政主管": "admin_ops",
    "行政总监": "admin_ops",
    "委外审计管理员": "audit",
    "端子生产主管": "packaging",
    "绣花生产主管": "packaging",
    "包装生产主管": "packaging",
}

# 细粒度权限（与 zzjt ADMIN_PERMISSIONS 同名子集）
ERP_PERMISSIONS = (
    "erp.workbench",
    "erp.sales.view",
    "erp.sales.write",
    "erp.sales.ship",
    "erp.sales.return",
    "erp.customers.view",
    "erp.customers.write",
    "erp.purchase.view",
    "erp.purchase.write",
    "erp.purchase.receive",
    "erp.suppliers.view",
    "erp.suppliers.write",
    "erp.inventory.view",
    "erp.inventory.write",
    "erp.warehouses.view",
    "erp.warehouses.write",
    "erp.stock_items.view",
    "erp.stock_items.write",
    "erp.stock_moves.view",
    "erp.stock_moves.write",
    "erp.stocktake.view",
    "erp.stocktake.write",
    "erp.finance.view",
    "erp.finance.write",
    "erp.reports.view",
    "erp.archives.view",
    "erp.archives.write",
    "erp.operators",
    "erp.products.write",
    "erp.gjp.sync",
)

VIEW_CORE: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.sales.view",
        "erp.customers.view",
        "erp.purchase.view",
        "erp.suppliers.view",
        "erp.inventory.view",
        "erp.warehouses.view",
        "erp.stock_items.view",
        "erp.stock_moves.view",
        "erp.stocktake.view",
        "erp.finance.view",
        "erp.reports.view",
        "erp.archives.view",
    }
)

SALES_LEAD: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.sales.view",
        "erp.sales.write",
        "erp.customers.view",
        "erp.customers.write",
        "erp.purchase.view",
        "erp.suppliers.view",
        "erp.inventory.view",
        "erp.warehouses.view",
        "erp.stock_items.view",
        "erp.stock_moves.view",
        "erp.stocktake.view",
        "erp.finance.view",
        "erp.reports.view",
        "erp.archives.view",
    }
)

WAREHOUSE: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.sales.view",
        "erp.sales.ship",
        "erp.sales.return",
        "erp.purchase.view",
        "erp.purchase.receive",
        "erp.suppliers.view",
        "erp.inventory.view",
        "erp.inventory.write",
        "erp.warehouses.view",
        "erp.warehouses.write",
        "erp.stock_items.view",
        "erp.stock_items.write",
        "erp.stock_moves.view",
        "erp.stock_moves.write",
        "erp.stocktake.view",
        "erp.stocktake.write",
        "erp.reports.view",
        "erp.archives.view",
    }
)

PURCHASE: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.sales.view",
        "erp.purchase.view",
        "erp.purchase.write",
        "erp.suppliers.view",
        "erp.suppliers.write",
        "erp.inventory.view",
        "erp.warehouses.view",
        "erp.stock_items.view",
        "erp.stock_moves.view",
        "erp.reports.view",
        "erp.archives.view",
    }
)

FINANCE: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.sales.view",
        "erp.customers.view",
        "erp.purchase.view",
        "erp.suppliers.view",
        "erp.inventory.view",
        "erp.finance.view",
        "erp.finance.write",
        "erp.reports.view",
        "erp.archives.view",
        "erp.archives.write",
    }
)

PACKAGING: frozenset[str] = frozenset(
    {
        "erp.workbench",
        "erp.inventory.view",
        "erp.warehouses.view",
        "erp.stock_items.view",
        "erp.stock_items.write",
        "erp.archives.view",
        "erp.archives.write",
        "erp.products.write",
    }
)

# 行政：监督只读 + 同步；不含操作员分权
ADMIN_OPS: frozenset[str] = VIEW_CORE | frozenset({"erp.gjp.sync"})

# 委外审计：全模块只读监督；操作员分权仅「老板」岗（张正博）有，不单靠审计岗
AUDIT: frozenset[str] = VIEW_CORE | frozenset({"erp.gjp.sync"})

CEO: frozenset[str] = frozenset(ERP_PERMISSIONS) - frozenset({"erp.operators"})

OWNER: frozenset[str] = frozenset(ERP_PERMISSIONS)

PURCHASE_WH: frozenset[str] = PURCHASE | WAREHOUSE

SECURITY: frozenset[str] = frozenset({"erp.workbench"})

WAREHOUSE_SYNC = WAREHOUSE | frozenset({"erp.gjp.sync"})
FINANCE_SYNC = FINANCE | frozenset({"erp.gjp.sync"})

POST_PERMISSIONS: dict[str, frozenset[str]] = {
    "owner": OWNER,
    "ceo": CEO,
    "sales_lead": SALES_LEAD,
    "purchase_mgr": PURCHASE,
    "warehouse": WAREHOUSE_SYNC,
    "purchase_wh": PURCHASE_WH | frozenset({"erp.gjp.sync"}),
    "finance": FINANCE_SYNC,
    "admin_ops": ADMIN_OPS,
    "audit": AUDIT,
    "packaging": PACKAGING,
    "security": SECURITY,
}

# 岗位显示名 = 管家婆 iShop RoleName（海南润邦账套原文）
POST_LABEL_ZH: dict[str, str] = {
    "owner": "老板/CEO",
    "ceo": "总经理CEO",
    "sales_lead": "销售主管",
    "purchase_mgr": "采购经理",
    "warehouse": "仓库主管",
    "purchase_wh": "采购兼仓库",
    "finance": "财务主管CFO",
    "admin_ops": "公司大脑（行政部）",
    "audit": "委外审计",
    "packaging": "包装部",
    "security": "保安室",
}

# 管家婆操作员卡片 Remarks（销售主管为 API 实抓原文；其余对齐岗位说明）
POST_BLURB: dict[str, str] = {
    "owner": "老板角色默认拥有所有模块权限",
    "ceo": "总经理CEO",
    "sales_lead": "侧重销售业务，以及销售业务相关的客户管理和推广运营等",
    "purchase_mgr": "侧重采购业务与供应商；收货入库归仓库",
    "warehouse": "库存变动单据只能仓库开，否则必罚",
    "purchase_wh": "采购开单 + 仓库收发",
    "finance": "侧重财务对账、收付款与报表",
    "admin_ops": "公司大脑（行政部）：规矩与监督",
    "audit": "委外审计只读监督",
    "packaging": "包装部商品/件号建档",
    "security": "保安室 · 仅工作台",
}

# 岗位权限弹窗：模块行（对齐管家婆 查看/新增/修改/删除/审核/打印/过账…）
PERM_FUNC_DEFS: tuple[tuple[str, str], ...] = (
    ("view", "查看"),
    ("add", "新增"),
    ("edit", "修改"),
    ("delete", "删除"),
    ("audit", "审核"),
    ("print", "打印"),
    ("post", "过账"),
    ("share", "分享"),
    ("force_del", "强制删除"),
    ("attach", "附件修改"),
    ("biz_date", "业务日期修改"),
)

# 每行：模块名 → 各功能对应的 erp.* 权限（无则不可开）
PERM_MATRIX: list[dict[str, Any]] = [
    {
        "group": "进货业务",
        "rows": [
            {
                "name": "进货订单",
                "funcs": {
                    "view": "erp.purchase.view",
                    "add": "erp.purchase.write",
                    "edit": "erp.purchase.write",
                    "delete": "erp.purchase.write",
                    "audit": "erp.purchase.write",
                    "print": "erp.purchase.view",
                    "post": "erp.purchase.write",
                    "share": "erp.purchase.view",
                    "attach": "erp.purchase.write",
                    "biz_date": "erp.purchase.write",
                },
            },
            {
                "name": "进货单",
                "funcs": {
                    "view": "erp.purchase.view",
                    "add": "erp.purchase.receive",
                    "edit": "erp.purchase.receive",
                    "delete": "erp.purchase.receive",
                    "audit": "erp.purchase.receive",
                    "print": "erp.purchase.view",
                    "post": "erp.purchase.receive",
                    "share": "erp.purchase.view",
                    "attach": "erp.purchase.receive",
                    "biz_date": "erp.purchase.receive",
                },
            },
            {
                "name": "进货退货单",
                "funcs": {
                    "view": "erp.purchase.view",
                    "add": "erp.purchase.receive",
                    "edit": "erp.purchase.receive",
                    "delete": "erp.purchase.receive",
                    "audit": "erp.purchase.receive",
                    "print": "erp.purchase.view",
                    "post": "erp.purchase.receive",
                },
            },
            {
                "name": "进货订单查询",
                "funcs": {"view": "erp.purchase.view", "print": "erp.purchase.view"},
            },
            {
                "name": "进货单查询",
                "funcs": {"view": "erp.purchase.view", "print": "erp.purchase.view"},
            },
        ],
    },
    {
        "group": "销售业务",
        "rows": [
            {
                "name": "销售订单",
                "funcs": {
                    "view": "erp.sales.view",
                    "add": "erp.sales.write",
                    "edit": "erp.sales.write",
                    "delete": "erp.sales.write",
                    "audit": "erp.sales.write",
                    "print": "erp.sales.view",
                    "post": "erp.sales.write",
                    "share": "erp.sales.view",
                    "attach": "erp.sales.write",
                    "biz_date": "erp.sales.write",
                },
            },
            {
                "name": "销售单",
                "funcs": {
                    "view": "erp.sales.view",
                    "add": "erp.sales.ship",
                    "edit": "erp.sales.ship",
                    "delete": "erp.sales.ship",
                    "audit": "erp.sales.ship",
                    "print": "erp.sales.view",
                    "post": "erp.sales.ship",
                    "share": "erp.sales.view",
                    "attach": "erp.sales.ship",
                    "biz_date": "erp.sales.ship",
                },
            },
            {
                "name": "销售退货单",
                "funcs": {
                    "view": "erp.sales.view",
                    "add": "erp.sales.return",
                    "edit": "erp.sales.return",
                    "delete": "erp.sales.return",
                    "audit": "erp.sales.return",
                    "print": "erp.sales.view",
                    "post": "erp.sales.return",
                },
            },
            {
                "name": "销售订单查询",
                "funcs": {"view": "erp.sales.view", "print": "erp.sales.view", "share": "erp.sales.view"},
            },
            {
                "name": "销售单查询",
                "funcs": {"view": "erp.sales.view", "print": "erp.sales.view", "share": "erp.sales.view"},
            },
            {
                "name": "销售单统计",
                "funcs": {"view": "erp.reports.view", "print": "erp.reports.view", "share": "erp.reports.view"},
            },
            {
                "name": "退换货率设置",
                "funcs": {"view": "erp.finance.view", "edit": "erp.finance.write", "print": "erp.finance.view"},
            },
        ],
    },
    {
        "group": "库存业务",
        "rows": [
            {
                "name": "其他入库/出库",
                "funcs": {
                    "view": "erp.inventory.view",
                    "add": "erp.inventory.write",
                    "edit": "erp.inventory.write",
                    "post": "erp.inventory.write",
                    "print": "erp.inventory.view",
                },
            },
            {
                "name": "移仓单",
                "funcs": {
                    "view": "erp.stock_moves.view",
                    "add": "erp.stock_moves.write",
                    "post": "erp.stock_moves.write",
                    "print": "erp.stock_moves.view",
                },
            },
            {
                "name": "盘点单",
                "funcs": {
                    "view": "erp.stocktake.view",
                    "add": "erp.stocktake.write",
                    "post": "erp.stocktake.write",
                    "print": "erp.stocktake.view",
                },
            },
            {
                "name": "库存查询",
                "funcs": {"view": "erp.inventory.view", "print": "erp.inventory.view"},
            },
        ],
    },
    {
        "group": "财务业务",
        "rows": [
            {
                "name": "收款单/付款单",
                "funcs": {
                    "view": "erp.finance.view",
                    "add": "erp.finance.write",
                    "edit": "erp.finance.write",
                    "post": "erp.finance.write",
                    "print": "erp.finance.view",
                },
            },
            {
                "name": "费用/凭证/转账",
                "funcs": {
                    "view": "erp.finance.view",
                    "add": "erp.finance.write",
                    "post": "erp.finance.write",
                    "print": "erp.finance.view",
                },
            },
            {
                "name": "财务报表",
                "funcs": {"view": "erp.reports.view", "print": "erp.reports.view"},
            },
        ],
    },
    {
        "group": "档案与员工",
        "rows": [
            {
                "name": "商品/往来档案",
                "funcs": {
                    "view": "erp.archives.view",
                    "add": "erp.archives.write",
                    "edit": "erp.archives.write",
                },
            },
            {
                "name": "操作员分权",
                "funcs": {"view": "erp.operators", "edit": "erp.operators"},
            },
            {
                "name": "吸收管家婆同步",
                "funcs": {"view": "erp.gjp.sync", "edit": "erp.gjp.sync"},
            },
        ],
    },
]


def post_permission_matrix(post_code: str) -> dict[str, Any]:
    """某岗位的管家婆式权限矩阵（只读展示，权限以 POST_PERMISSIONS 为准）。"""
    code = str(post_code or "").strip()
    held = set(POST_PERMISSIONS.get(code, SECURITY))
    groups_out: list[dict[str, Any]] = []
    for g in PERM_MATRIX:
        rows_out = []
        for row in g["rows"]:
            funcs = row.get("funcs") or {}
            chips = []
            any_on = False
            for fid, flab in PERM_FUNC_DEFS:
                need = funcs.get(fid)
                if not need:
                    continue
                on = need in held
                if on:
                    any_on = True
                chips.append({"id": fid, "label": flab, "on": on, "perm": need})
            rows_out.append(
                {
                    "name": row["name"],
                    "module_on": any_on,
                    "funcs": chips,
                }
            )
        groups_out.append({"group": g["group"], "rows": rows_out})
    return {
        "post": code,
        "label": POST_LABEL_ZH.get(code, code),
        "blurb": POST_BLURB.get(code, ""),
        "perm_count": len(held),
        "groups": groups_out,
        "readonly": True,
        # 对齐管家婆：岗位权限页只展示勾选结果，改权在岗位模板侧
        "note": "模块权限 / 功能权限（红框=已授权）。改岗后刷新即生效。",
    }


def operators_board() -> dict[str, Any]:
    """操作员页：按岗位卡片分组（对齐管家婆布局；账号列=唯一登录键）。"""
    from .config import load_config
    from .operators_store import OperatorsStore
    from .roles import APPOINTMENT_NOTES

    ops = OperatorsStore(cfg=load_config()).list_operators(include_disabled=True)
    order = [
        "owner", "ceo", "sales_lead", "finance", "warehouse",
        "purchase_mgr", "purchase_wh", "admin_ops", "audit", "packaging", "security",
    ]
    by_post: dict[str, list[dict[str, Any]]] = {p: [] for p in order}
    flat: list[dict[str, Any]] = []
    for op in ops:
        posts = list(op.get("erp_posts") or []) or ([op.get("role_post")] if op.get("role_post") else [])
        row = {
            "account": op.get("account"),
            "name": op.get("name"),
            "mobile": op.get("mobile") or op.get("phone") or "",
            "phone": op.get("phone") or "",
            "titles": op.get("titles") or [],
            "note": op.get("remark") or APPOINTMENT_NOTES.get(str(op.get("name") or ""), ""),
            "erp_posts": posts,
            "erp_post_labels": op.get("erp_post_labels") or [],
            "role_post": op.get("role_post"),
            "role_label": op.get("role_label"),
            "default_warehouse": op.get("default_warehouse"),
            "bind_salesperson": op.get("bind_salesperson"),
            "join_date": op.get("join_date"),
            "can_operators": op.get("can_operators"),
            "perm_count": op.get("perm_count"),
            "enabled": op.get("enabled", True),
            "perms": op.get("perms") or {},
        }
        flat.append(row)
        # 卡片只按管家婆「所属角色」挂人，不因兼职岗位重复出现在别的卡
        primary = str(op.get("role_post") or "")
        if primary:
            by_post.setdefault(primary, []).append(row)

    cards = []
    # 管家婆也会展示空岗位卡（采购经理/行政/包装/保安）
    always_show = {
        "owner", "ceo", "sales_lead", "purchase_mgr", "finance", "warehouse",
        "purchase_wh", "admin_ops", "packaging", "security",
    }
    for p in order:
        members = by_post.get(p) or []
        # 去重同账号
        seen: set[str] = set()
        uniq = []
        for m in members:
            a = str(m.get("account") or "")
            if a in seen:
                continue
            seen.add(a)
            uniq.append(m)
        if not uniq and p not in always_show:
            continue
        cards.append(
            {
                "post": p,
                "label": POST_LABEL_ZH.get(p, p),
                "blurb": POST_BLURB.get(p, ""),
                "members": uniq,
                "member_count": len(uniq),
            }
        )
    for p, members in by_post.items():
        if p in order or not members:
            continue
        cards.append(
            {
                "post": p,
                "label": POST_LABEL_ZH.get(p, p),
                "blurb": POST_BLURB.get(p, ""),
                "members": members,
                "member_count": len(members),
            }
        )
    # 本机额外账号不计入黄条「管家婆 16」；黄条仍显示总启用数
    enabled = sum(1 for r in flat if r.get("enabled"))
    gjp_like = [r for r in flat if str(r.get("account") or "") not in {"18071566168", "zzgfdsa"}]
    gjp_on = sum(1 for r in gjp_like if r.get("enabled"))
    return {
        "cards": cards,
        "rows": flat,
        "user_count": len(flat),
        "enabled_count": enabled,
        "gjp_user_count": len(gjp_like),
        "gjp_enabled_count": gjp_on,
        "banner": f"用户数：{len(gjp_like)}，启用：{gjp_on}（同一账号可在电脑端、手机端、Pad、POS 端登录）· 本机另保留试用/别名",
        "role_options": [
            {"post": "owner", "label": POST_LABEL_ZH["owner"]},
            {"post": "ceo", "label": POST_LABEL_ZH["ceo"]},
            {"post": "sales_lead", "label": POST_LABEL_ZH["sales_lead"]},
            {"post": "purchase_mgr", "label": POST_LABEL_ZH["purchase_mgr"]},
            {"post": "finance", "label": POST_LABEL_ZH["finance"]},
            {"post": "warehouse", "label": POST_LABEL_ZH["warehouse"]},
            {"post": "purchase_wh", "label": POST_LABEL_ZH["purchase_wh"]},
            {"post": "admin_ops", "label": POST_LABEL_ZH["admin_ops"]},
            {"post": "packaging", "label": POST_LABEL_ZH["packaging"]},
            {"post": "security", "label": POST_LABEL_ZH["security"]},
            {"post": "audit", "label": POST_LABEL_ZH["audit"]},
        ],
    }

# 单据类型 → 开单/过账所需权限
DOC_WRITE_PERM: dict[str, str] = {
    "so": "erp.sales.write",
    "outbound": "erp.sales.ship",
    "sales_return": "erp.sales.return",
    "po": "erp.purchase.write",
    "inbound": "erp.purchase.receive",
    "purchase_return": "erp.purchase.receive",
    "receipt": "erp.finance.write",
    "payment": "erp.finance.write",
    "pre_receipt": "erp.finance.write",
    "pre_payment": "erp.finance.write",
    "writeoff": "erp.finance.write",
    "other_expense": "erp.finance.write",
    "other_income": "erp.finance.write",
    "voucher": "erp.finance.write",
    "transfer": "erp.finance.write",
    "acct_adjust": "erp.finance.write",
    "other_in": "erp.inventory.write",
    "other_out": "erp.inventory.write",
    "stock_transfer": "erp.stock_moves.write",
    "stock_adjust": "erp.inventory.write",
    "stock_check": "erp.stocktake.write",
}

# 菜单项 id → 查看权限（无映射则 workbench）
ITEM_VIEW_PERM: dict[str, str] = {
    "so": "erp.sales.view",
    "outbound": "erp.sales.view",
    "sales_return": "erp.sales.view",
    "po": "erp.purchase.view",
    "inbound": "erp.purchase.view",
    "purchase_return": "erp.purchase.view",
    "receipt": "erp.finance.view",
    "payment": "erp.finance.view",
    "pre_receipt": "erp.finance.view",
    "pre_payment": "erp.finance.view",
    "writeoff": "erp.finance.view",
    "other_expense": "erp.finance.view",
    "other_income": "erp.finance.view",
    "voucher": "erp.finance.view",
    "transfer": "erp.finance.view",
    "acct_adjust": "erp.finance.view",
    "stock_transfer": "erp.stock_moves.view",
    "stock_check": "erp.stocktake.view",
    "stock_adjust": "erp.inventory.view",
    "cost_adjust": "erp.inventory.view",
    "other_in": "erp.inventory.view",
    "other_out": "erp.inventory.view",
    "batch_check": "erp.stocktake.view",
    "stock_query": "erp.inventory.view",
    "stock_dist": "erp.inventory.view",
    "a_wh": "erp.warehouses.view",
    "a_settle": "erp.archives.view",
    "a_expense": "erp.archives.view",
    "a_income": "erp.archives.view",
    "a_acct": "erp.archives.view",
    "a_logistics": "erp.archives.view",
    "a_addr": "erp.archives.view",
    "goods_list": "erp.archives.view",
    "operator": "erp.operators",
    "salesperson": "erp.operators",
    "r_balance": "erp.finance.view",
    "r_pl": "erp.finance.view",
    "r_cf": "erp.finance.view",
}

STOCK_MUTATE_TYPES: frozenset[str] = frozenset(
    {
        "inbound",
        "outbound",
        "sales_return",
        "purchase_return",
        "other_in",
        "other_out",
        "stock_transfer",
        "stock_adjust",
        "stock_check",
    }
)


def titles_of(person_name: str | None) -> list[str]:
    if not person_name:
        return []
    return list(APPOINTMENTS.get(person_name, []))


def posts_of(person_name: str | None) -> list[str]:
    """任职头衔 → ERP 岗位码（去重保序）。"""
    posts: list[str] = []
    for t in titles_of(person_name):
        p = TITLE_TO_POST.get(t)
        if p and p not in posts:
            posts.append(p)
    # 仓储 + 销售 → 视为 purchase_wh 补强（与裴向静一致）
    if "warehouse" in posts and "sales_lead" in posts and "purchase_wh" not in posts:
        posts.append("purchase_wh")
    if "warehouse" in posts and "purchase_mgr" in posts and "purchase_wh" not in posts:
        posts.append("purchase_wh")
    if not posts:
        return ["security"]
    return posts


def permissions_of(person_name: str | None) -> set[str]:
    """多岗权限并集。"""
    perms: set[str] = set()
    for p in posts_of(person_name):
        perms |= set(POST_PERMISSIONS.get(p, SECURITY))
    return perms


def has_perm(person_name: str | None, permission: str) -> bool:
    return permission in permissions_of(person_name)


def deny_reason(permission: str) -> str:
    hints = {
        "erp.sales.ship": "库存变动只能仓库开：销售单出库请仓库过账",
        "erp.purchase.receive": "库存变动只能仓库开：进货入库请仓库收货",
        "erp.sales.return": "退货动库仅仓库可开",
        "erp.inventory.write": "库存调整仅仓库可开",
        "erp.stock_moves.write": "移仓仅仓库可开",
        "erp.stocktake.write": "盘点仅仓库可开",
        "erp.operators": "操作员分权仅实际老板（张正博 / 委外审计）可管",
        "erp.finance.write": "收付款单仅财务可开",
        "erp.sales.write": "无销售开单权限",
        "erp.purchase.write": "无采购开单权限",
        "erp.gjp.sync": "无管家婆同步权限",
    }
    return hints.get(permission, f"无权限：{permission}")


def require_perm(person_name: str | None, permission: str) -> dict[str, Any] | None:
    """无权限时返回 {ok:False,error}；有权限返回 None。"""
    if has_perm(person_name, permission):
        return None
    return {"ok": False, "error": deny_reason(permission), "need": permission}


def perm_for_doc_write(doc_type: str) -> str | None:
    return DOC_WRITE_PERM.get(doc_type)


def can_write_doc(person_name: str | None, doc_type: str) -> bool:
    need = perm_for_doc_write(doc_type)
    if not need:
        return has_perm(person_name, "erp.workbench")
    return has_perm(person_name, need)


def require_doc_write(person_name: str | None, doc_type: str) -> dict[str, Any] | None:
    need = perm_for_doc_write(doc_type)
    if not need:
        return require_perm(person_name, "erp.workbench")
    return require_perm(person_name, need)


def can_view_item(person_name: str | None, item_id: str, *, doc_type: str | None = None) -> bool:
    key = doc_type or item_id
    need = ITEM_VIEW_PERM.get(key) or ITEM_VIEW_PERM.get(item_id) or "erp.workbench"
    return has_perm(person_name, need)


def session_rbac(person_name: str | None) -> dict[str, Any]:
    posts = posts_of(person_name)
    perms = sorted(permissions_of(person_name))
    account = ""
    account_perms: dict[str, Any] = {}
    try:
        from .config import load_config
        from .operators_store import OperatorsStore, default_account_perms

        op = OperatorsStore(cfg=load_config()).get_by_name(str(person_name or "").strip())
        if op:
            account = str(op.get("account") or "")
            raw = op.get("perms")
            account_perms = raw if isinstance(raw, dict) else default_account_perms()
    except Exception:  # noqa: BLE001
        pass
    return {
        "erp_posts": posts,
        "erp_post_labels": [POST_LABEL_ZH.get(p, p) for p in posts],
        "erp_permissions": perms,
        "operator_account": account,
        "account_perms": account_perms,
        "iron_rules": [
            "库存变动只能仓库开（出库/入库/移仓/盘点）",
            "销售开单不出库；采购开单不收货",
            "操作员分权仅实际老板（张正博 / 管家婆委外审计）",
            "登录键=管家婆操作员账号；单据制单人=操作员姓名",
        ],
    }
