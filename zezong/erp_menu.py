"""泽众 ERP 菜单 SSOT -- 严格对齐管家婆 iShop 骨架。

产品铁律(老板口径 · 双 App):
1. 管家婆继续租用 = 日常开单正本;泽众智管 = 全量备份镜像 + 智能统子;
2. 左侧 ≥60% 必须是管家婆同款进销存菜单(常用→短信),员工不用重新学位置;
3. 「AI智管」挂在管家婆骨架后面,下级飞出:待办/汇报/销售作战等;
   合同盖章挂在「销售」飞出内(合同盖章new),不占左侧长列表;
4. 手机可同时装管家婆 + 泽众智管两个 App(可接受);数据靠导出吸收/日后官方 API 同步。

样式:左侧深色主导航 + 飞出「业务流程图」。未接通入口 status=soon。
详见 docs/DUAL_APP_GUANJIAPO.md
"""
from __future__ import annotations

from typing import Any

COMPANY_NAME = "海南润邦电子有限公司"

# status: live = 已接通可开单/可看; soon = 骨架已挂、内容后续充实
# kind: erp = 管家婆骨架; smart = 泽众智管扩展(必须排在短信之后)


def _i(
    iid: str,
    title: str,
    *,
    status: str = "soon",
    can_new: bool = False,
    doc_type: str | None = None,
    module: str | None = None,
    score: bool = True,
    badge: str | None = None,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": iid,
        "title": title,
        "status": status,
        "can_new": can_new,
        "doc_type": doc_type,
        "module": module,
        "score": score,
    }
    if badge:
        d["badge"] = badge
    return d


def _col(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"title": title, "items": items}


def _nav(
    nid: str,
    title: str,
    *,
    icon: str,
    kind: str = "erp",
    status: str = "soon",
    blurb: str = "",
    flyout_title: str = "",
    columns: list[dict[str, Any]] | None = None,
    module: str | None = None,
) -> dict[str, Any]:
    return {
        "id": nid,
        "title": title,
        "icon": icon,
        "kind": kind,
        "status": status,
        "blurb": blurb,
        "flyout_title": flyout_title,
        "columns": columns or [],
        "module": module,
    }


FULL_MENU: list[dict[str, Any]] = [
    _nav("favorites", "常用", icon="⭐", status="live", blurb="收藏入口,后续可自定义"),
    _nav("overview", "概况", icon="📊", status="live", blurb="经营情况 · 智能分析"),
    _nav(
        "goods",
        "商品",
        icon="🛍️",
        status="live",
        # 管家婆商品飞出标题就是「商品」(不是业务流程图)
        flyout_title="商品",
        columns=[
            # 对齐管家婆:商品信息 / 套餐 / 商品管理组 / 条码组 / 协议价
            _col(
                "",
                [
                    _i("goods_list", "商品信息", status="live", can_new=True),
                    _i("goods_combo", "套餐商品", status="live", can_new=True, score=True),
                ],
            ),
            _col(
                "商品管理",
                [
                    _i("goods_category", "商品分类", status="live"),
                    _i("brand", "品牌管理", status="live"),
                    _i("price_level", "价格等级", status="live"),
                    _i("price_adjust", "调价单", status="live", can_new=True, doc_type="stock_adjust"),
                    _i("goods_unit", "商品单位", status="live"),
                    _i("goods_spec", "商品规格", status="live"),
                    _i("price_type", "价格类型", status="live"),
                    _i("goods_nature", "商品性质档案", status="live"),
                ],
            ),
            _col(
                "条码管理",
                [
                    _i("barcode_mgr", "条码管理", status="live", can_new=True),
                    _i("barcode_map", "条码对照表", status="live"),
                    _i("barcode_plan", "条码方案", status="live"),
                ],
            ),
            _col(
                "",
                [
                    _i("goods_agree", "商品协议价格管理", status="live", can_new=True),
                ],
            ),
        ],
    ),
    _nav(
        "customer",
        "客户",
        icon="👤",
        status="live",
        flyout_title="客户业务流程图",
        columns=[
            _col(
                "客户",
                [
                    _i("customer_list", "客户", status="live", can_new=True),
                    _i("customer_category", "客户分类", status="live"),
                ],
            ),
            _col(
                "供应商",
                [
                    _i("supplier_list", "供应商", status="live", can_new=True),
                    _i("supplier_category", "供应商分类", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "purchase",
        "进货",
        icon="🛒",
        status="live",
        flyout_title="进货业务流程图",
        columns=[
            _col(
                "进货业务",
                [
                    _i("po", "进货订单", status="live", can_new=True, doc_type="po"),
                    _i("inbound", "进货单", status="live", can_new=True, doc_type="inbound"),
                    _i("purchase_return", "进货退货单", status="live", can_new=True, doc_type="purchase_return"),
                    _i("payment", "付款单", status="live", can_new=True, doc_type="payment"),
                ],
            ),
            _col(
                "进货报表",
                [
                    _i("supplier_recon", "供应商对账", status="live"),
                    _i("purchase_analysis", "进货分析", status="live"),
                    _i("po_exec", "进货订单执行表", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "sales",
        "销售",
        icon="🏪",
        status="live",
        flyout_title="销售业务流程图",
        columns=[
            _col(
                "销售业务",
                [
                    _i("so", "销售订单", status="live", can_new=True, doc_type="so"),
                    _i("outbound", "销售单", status="live", can_new=True, doc_type="outbound"),
                    _i("sales_return", "销售退货单", status="live", can_new=True, doc_type="sales_return"),
                    _i("receipt", "收款单", status="live", can_new=True, doc_type="receipt"),
                    _i("return_rate", "退换货率设置", status="live"),
                    _i(
                        "contract_seal_new",
                        "合同盖章new",
                        status="live",
                        module="seal",
                        badge="NEW",
                    ),
                ],
            ),
            _col(
                "销售报表",
                [
                    _i("customer_recon", "客户对账", status="live"),
                    _i("sales_analysis", "销售分析", status="live"),
                    _i("so_exec", "销售订单执行表", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "inventory",
        "库存",
        icon="📦",
        status="live",
        flyout_title="库存业务流程图",
        columns=[
            _col(
                "库存业务",
                [
                    _i("stock_transfer", "移仓单", status="live", can_new=True, doc_type="stock_transfer"),
                    _i("stock_check", "盘点单", status="live", can_new=True, doc_type="stock_check"),
                    _i("stock_adjust", "库存调整单", status="live", can_new=True, doc_type="stock_adjust"),
                    _i("cost_adjust", "成本调整单", status="live", can_new=True, doc_type="stock_adjust"),
                    _i("other_in", "其他入库单", status="live", can_new=True, doc_type="other_in"),
                    _i("other_out", "其他出库单", status="live", can_new=True, doc_type="other_out"),
                    _i("batch_check", "分量盘点单", status="live", can_new=True, doc_type="stock_check"),
                ],
            ),
            _col(
                "库存报表",
                [
                    _i("stock_query", "库存查询", status="live"),
                    _i("stock_warning", "库存预警", status="live"),
                    _i("stock_warn_stats", "库存预警统计", status="live"),
                    _i("negative_stock", "负库存查询", status="live"),
                    _i("zero_stock", "零库存查询", status="live"),
                    _i("stock_history", "历史库存查询", status="live"),
                    _i("stock_dist", "库存分布表", status="live"),
                    _i("warehouse_summary", "仓库库存汇总", status="live"),
                    _i("rfid", "RFID报表", status="live"),
                    _i("turnover", "库存周转率报表", status="live"),
                    _i("stock_aging", "库存库龄分析", status="live"),
                    _i("stock_abc", "库存ABC分析", status="live"),
                    _i("slow_moving", "滞销/未销售分析", status="live"),
                ],
            ),
            _col(
                "数据处理",
                [
                    _i("cost_recalc", "成本重算", status="live"),
                    _i("cost_report", "成本重算报告", status="live"),
                    _i("closing", "结存", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "finance",
        "财务",
        icon="💰",
        status="live",
        flyout_title="财务业务流程图",
        columns=[
            # 管家婆飞出两列:财务业务(7) + 单据报表(3)。预收/预付/核销不在 iShop 飞出(仍保留单据能力,不挂菜单)
            _col(
                "财务业务",
                [
                    _i("receipt", "收款单", status="live", can_new=True, doc_type="receipt"),
                    _i("payment", "付款单", status="live", can_new=True, doc_type="payment"),
                    _i("other_expense", "其他费用单", status="live", can_new=True, doc_type="other_expense"),
                    _i("other_income", "其他收入单", status="live", can_new=True, doc_type="other_income"),
                    _i("voucher", "会计凭证", status="live", can_new=True, doc_type="voucher"),
                    _i("transfer", "账户转款单", status="live", can_new=True, doc_type="transfer"),
                    _i("acct_adjust", "账户调整单", status="live", can_new=True, doc_type="acct_adjust"),
                ],
            ),
            _col(
                "单据报表",
                [
                    _i("doc_stats", "单据综合统计", status="live"),
                    _i("drafts", "业务草稿", status="live"),
                    _i("history", "经营历程", status="live", module="history"),
                ],
            ),
        ],
    ),
    _nav(
        "reports",
        "报表",
        icon="📈",
        flyout_title="经营报表",
        columns=[
            _col(
                "进货",
                [
                    _i("supplier_recon", "供应商对账", status="live"),
                    _i("r_purchase_trend", "进货走势", status="live"),
                    _i("purchase_analysis", "进货分析", status="live"),
                    _i("product_purchase_analysis", "商品进货分析", status="live"),
                    _i("r_purchase_rank", "进货排行报表", status="live"),
                    _i("r_supplier_rank", "供应商排行报表", status="live"),
                    _i("r_purchase_return_rank", "进货退货排行", status="live"),
                    _i("r_purchase_detail", "进货明细表", status="live"),
                    _i("r_po_exec", "进货订单执行表", status="live"),
                    _i("r_open_orders", "未完成订单表", status="live"),
                    _i("r_inbound_stats", "进货单统计", status="live"),
                    _i("r_po_track", "进货订单跟踪表", status="live"),
                ],
            ),
            _col(
                "销售",
                [
                    _i("customer_recon", "客户对账", status="live"),
                    _i("r_sales_daily", "销售日报", status="live"),
                    _i("sales_analysis", "销售分析", status="live"),
                    _i("product_sales_analysis", "商品销售分析", status="live"),
                    _i("customer_sales_analysis", "客户销售分析", status="live"),
                    _i("r_sales_rank", "销售排行报表", status="live"),
                    _i("r_customer_rank", "客户排行报表", status="live"),
                    _i("r_gross_rank", "毛利排行报表", status="live"),
                    _i("r_return_rank", "销售退货排行", status="live"),
                    _i("r_purchase_return_rank", "进货退货排行", status="live"),
                    _i("r_sales_detail", "销售明细表", status="live"),
                    _i("r_outbound_stats", "销售单统计", status="live"),
                    _i("r_so_exec", "销售订单执行表", status="live"),
                    _i("r_open_orders", "未完成订单表", status="live"),
                    _i("r_sales_perf", "业务员业绩分析", status="live"),
                    _i("r_sale_profit", "销售利润分析", status="live"),
                    _i("r_sale_multi", "销售综合统计", status="live"),
                    _i("r_repurchase", "复购率统计", status="live"),
                    _i("r_dist_analysis", "铺货分析", status="live"),
                    _i("r_so_track", "销售订单跟踪表", status="live"),
                ],
            ),
            _col(
                "库存",
                [
                    _i("r_stock", "库存查询", status="live"),
                    _i("stock_warning", "库存预警", status="live"),
                    _i("stock_warn_stats", "库存预警统计", status="live"),
                    _i("negative_stock", "负库存查询", status="live"),
                    _i("zero_stock", "零库存查询", status="live"),
                    _i("r_stock_hist", "历史库存查询", status="live"),
                    _i("r_transfer", "移仓单统计", status="live"),
                    _i("r_other_in_stats", "其他入库单统计", status="live"),
                    _i("r_other_out_stats", "其他出库单统计", status="live"),
                    _i("r_dist", "库存分布表", status="live"),
                    _i("r_turn", "库存周转率报表", status="live"),
                    _i("stock_aging", "库存库龄分析", status="live"),
                    _i("stock_abc", "库存ABC分析", status="live"),
                    _i("slow_moving", "滞销/未销售分析", status="live"),
                    _i("rfid", "RFID报表", status="live"),
                    _i("cost_report", "成本重算报告", status="live"),
                ],
            ),
            _col(
                "财务",
                [
                    _i("r_balance", "资产负债表", status="live"),
                    _i("r_pl", "利润表", status="live"),
                    _i("r_cf", "现金流量表", status="live"),
                    _i("r_partner_stats", "往来统计", status="live"),
                    _i("r_profit_analysis", "利润分析", status="live"),
                    _i("r_sale_profit", "销售利润分析", status="live"),
                    _i("r_acct_io_old", "账户收支分析(旧)", status="live"),
                    _i("r_overdue", "超期应收应付查询", status="live"),
                    _i("r_receipt_stats", "收款统计", status="live"),
                    _i("r_payment_stats", "付款统计", status="live"),
                    _i("r_expense", "费用报表", status="live"),
                    _i("r_income", "收入报表", status="live"),
                    _i("r_paytong", "支付通对账单", status="live"),
                ],
            ),
            _col(
                "业务报表",
                [
                    _i("drafts", "业务草稿", status="live"),
                    _i("history", "经营历程", status="live", module="history"),
                    _i("doc_stats", "单据综合统计", status="live"),
                    _i("r_psi", "进销存综合分析", status="live"),
                    _i("r_op_daily", "操作员日报", status="live"),
                    _i("r_price_track", "价格跟踪报表", status="live"),
                    _i("r_tier", "客户分层管理", status="live"),
                    _i("r_share_hist", "分享历史", status="live"),
                    _i("r_gift", "赠品报表", status="live"),
                    _i("r_customer_analysis", "客户分析报表", status="live"),
                    _i("asm_stats", "拆装单统计", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "archive",
        "档案",
        icon="📂",
        flyout_title="档案",
        columns=[
            _col(
                "科目档案",
                [
                    _i("a_settle", "结算账户", status="live"),
                    _i("a_expense", "费用科目", status="live"),
                    _i("a_income", "收入科目", status="live"),
                    _i("a_acct", "会计科目", status="live"),
                ],
            ),
            _col(
                "其他档案",
                [
                    _i("a_wh", "仓库档案", status="live"),
                    _i("a_logistics", "物流商档案", status="live"),
                    _i("a_addr", "地址管理", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "staff",
        "员工",
        icon="👥",
        status="live",
        flyout_title="员工管理",
        columns=[
            _col(
                "员工管理",
                [
                    _i("operator", "操作员", status="live"),
                    _i("salesperson", "业务员", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "settings",
        "设置",
        icon="⚙️",
        flyout_title="系统设置",
        columns=[
            _col(
                "系统设置",
                [
                    _i("s_basic", "基础设置", status="live"),
                    _i("s_doc", "单据设置", status="live"),
                    _i("s_device", "设备管理", status="live", can_new=True),
                    _i("s_migrate", "跨账套迁移及打印模板", status="live", can_new=True),
                ],
            ),
            _col(
                "其他管理",
                [
                    _i("s_init", "系统初始化", status="live"),
                    _i("s_backup", "数据备份/还原", status="live"),
                ],
            ),
            _col(
                "个性化设置",
                [
                    _i("s_fields", "自定义字段", status="live", can_new=True),
                ],
            ),
        ],
    ),
    _nav(
        "service",
        "服务",
        icon="⬜",
        flyout_title="服务",
        columns=[
            _col(
                "服务",
                [
                    _i("svc_buy", "购买/续期/加用户", status="live", score=False),
                    _i("svc_mall", "官方商城", status="live", score=False),
                    _i("svc_guide", "新手入门", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "member",
        "会员",
        icon="💎",
        flyout_title="会员信息",
        columns=[
            _col(
                "会员",
                [
                    _i("member_levels", "会员", status="live", can_new=True, score=False),
                ],
            ),
        ],
    ),
    _nav(
        "webshop",
        "网店",
        icon="💻",
        flyout_title="网店业务流程图",
        columns=[
            _col(
                "网店业务",
                [
                    _i("ws_order", "网店订单", status="live", can_new=True, score=False),
                    _i("ws_after", "网店售后单", status="live", can_new=True, score=False),
                    _i("ws_out", "网店出库单", status="live", can_new=True, score=False),
                    _i("ws_in", "网店入库单", status="live", can_new=True, score=False),
                ],
            ),
            _col(
                "基础设置",
                [
                    _i("ws_list", "网店列表", status="live", can_new=True, score=False),
                    _i("ws_map", "商品下载与对应", status="live", can_new=True, score=False),
                ],
            ),
        ],
    ),
    _nav(
        "assembly",
        "组装",
        icon="🧩",
        flyout_title="组装业务流程图",
        columns=[
            _col(
                "组装业务",
                [
                    _i("asm_doc", "拆装单", status="live", can_new=True, doc_type="stock_adjust"),
                ],
            ),
            _col(
                "组装报表",
                [
                    _i("asm_stats", "拆装单统计", status="live"),
                ],
            ),
        ],
    ),
    _nav(
        "sms",
        "短信",
        icon="💬",
        flyout_title="短信业务流程图",
        columns=[
            _col(
                "短信业务",
                [
                    _i("sms_mass", "群发短信", status="live", can_new=True, score=False),
                    _i("sms_push", "短信推送", status="live", can_new=True, score=False),
                    _i("sms_sign", "签名管理", status="live", can_new=True, score=False),
                    _i("sms_tpl", "正文模板管理", status="live", can_new=True, score=False),
                    _i("sms_pkg", "短信套餐", status="live", score=False),
                    _i("sms_set", "短信设置", status="live", score=False),
                ],
            ),
            _col(
                "短信报表",
                [
                    _i("sms_vol", "短信发送量统计", status="live", score=False),
                    _i("sms_detail", "短信发送明细", status="live", score=False),
                ],
            ),
        ],
    ),
    _nav(
        "info",
        "信息",
        icon="ℹ️",
        flyout_title="信息",
        columns=[
            _col(
                "单据同步",
                [
                    _i("gjp_sync_passthru", "单据同步穿透", status="live"),
                ],
            ),
        ],
    ),
    # -- AI智管:短信之后整组飞出(合同盖章在「销售 → 合同盖章new」)--
    _nav(
        "ai_smart",
        "AI智管",
        icon="✦",
        kind="smart",
        status="live",
        flyout_title="AI智管",
        blurb="泽众自研 · 网页与手机同功能",
        columns=[
            _col(
                "日常办公",
                [
                    _i("smart_todo", "我的待办", status="live", module="todo"),
                    _i("smart_report", "工作汇报", status="live", module="report"),
                ],
            ),
            _col(
                "经营指挥",
                [
                    _i("smart_onboard", "新手入门", status="live", module="onboard", badge="入门"),
                    _i("smart_advisor", "经营参谋", status="live", module="advisor", badge="AI"),
                    _i("smart_ai_order", "AI助手录单", status="live", module="ai_order", badge="AI"),
                    _i("smart_sales", "销售作战", status="live", module="sales"),
                    _i("smart_payroll", "人效薪酬", status="live", module="payroll"),
                ],
            ),
            _col(
                "决策组织",
                [
                    _i("smart_ai_center", "AI组织中枢", status="live", module="ai_center", badge="Org"),
                    _i("smart_cash", "资金风控", status="live", module="cash"),
                    _i("smart_command", "司令台", status="live", module="command"),
                    _i("smart_org", "组织人才", status="live", module="org"),
                ],
            ),
            # 原顶栏快捷:消息/资金/帮助/吸收管家婆 → 收进 AI智管,侧栏与右上入口共用
            _col(
                "快捷入口",
                [
                    _i("smart_msg", "消息", status="live", module="todo", score=False),
                    _i("smart_fund_turn", "资金周转", status="live", module="cash", score=False),
                    _i("smart_help", "帮助", status="live", module="onboard", score=False),
                    _i("absorb_gjp", "吸收管家婆", status="live", score=False, badge="老板"),
                ],
            ),
        ],
    ),
]          


def company_name(cfg: dict[str, Any] | None = None) -> str:
    try:
        from .config import load_config
        from .erp_store import ErpStore
        from .os_settings import company_display_name

        return company_display_name(ErpStore(cfg or load_config()))
    except Exception:  # noqa: BLE001
        return str(((cfg or {}).get("erp") or {}).get("company_name") or COMPANY_NAME)


def erp_menu_items() -> list[dict[str, Any]]:
    return [m for m in FULL_MENU if m.get("kind") != "smart"]


def smart_menu_items() -> list[dict[str, Any]]:
    """AI智管飞出内的技能项。"""
    for nav in FULL_MENU:
        if nav.get("id") == "ai_smart":
            items: list[dict[str, Any]] = []
            for col in nav.get("columns") or []:
                items.extend(list(col.get("items") or []))
            return items
    return []


def find_item(item_id: str) -> dict[str, Any] | None:
    for nav in FULL_MENU:
        if nav.get("id") == item_id:
            return nav
        for col in nav.get("columns") or []:
            for it in col.get("items") or []:
                if it.get("id") == item_id:
                    return {**it, "nav_id": nav.get("id"), "nav_title": nav.get("title")}
    return None


def _filter_menu_for_user(menu: list[dict[str, Any]], user: str | None) -> list[dict[str, Any]]:
    """按岗位分权裁剪 can_new;仅单据类显示可开/仅查看。"""
    from .erp_rbac import DOC_WRITE_PERM, can_view_item, can_write_doc, has_perm

    # 菜单 id → 开单类型(无 doc_type 时)
    id_to_doc = {
        "price_adjust": "stock_adjust",
        "cost_adjust": "stock_adjust",
        "asm_doc": "stock_adjust",
        "batch_check": "stock_check",
        **{k: k for k in DOC_WRITE_PERM},
    }

    out: list[dict[str, Any]] = []
    for nav in menu:
        nav2 = dict(nav)
        cols_out: list[dict[str, Any]] = []
        for col in nav.get("columns") or []:
            col2 = dict(col)
            items_out: list[dict[str, Any]] = []
            for it in col.get("items") or []:
                it2 = dict(it)
                item_id = str(it2.get("id") or "")
                dtype = str(it2.get("doc_type") or "") or None
                write_type = dtype or id_to_doc.get(item_id)
                if write_type and not dtype:
                    it2["doc_type"] = write_type
                    dtype = write_type
                # 操作员:有 erp.operators 则上线
                if item_id in {"operator", "salesperson"} and has_perm(user, "erp.operators"):
                    it2["status"] = "live"
                visible = can_view_item(user, item_id, doc_type=dtype)
                it2["hidden"] = not visible
                # 仅「单据类」才谈 can_new;报表/档案不标只读
                if write_type:
                    it2["is_doc"] = True
                    it2["can_new"] = can_write_doc(user, write_type)
                else:
                    it2["is_doc"] = False
                    # 档案类「+ 新增」:商品/客户/供应商(对齐管家婆流程图红字)
                    if item_id == "goods_list":
                        it2["can_new"] = bool(
                            it2.get("can_new")
                            and (has_perm(user, "erp.products.write") or has_perm(user, "erp.archives.write"))
                        )
                    elif item_id == "customer_list":
                        it2["can_new"] = bool(it2.get("can_new") and has_perm(user, "erp.customers.write"))
                    elif item_id == "supplier_list":
                        it2["can_new"] = bool(
                            it2.get("can_new")
                            and (has_perm(user, "erp.suppliers.write") or has_perm(user, "erp.customers.write"))
                        )
                if visible:
                    items_out.append(it2)
            if items_out:
                col2["items"] = items_out
                cols_out.append(col2)
        # 有任一 live 子项 → 左侧导航标 live(避免员工等父级卡在 soon 被误认未开通)
        if cols_out and any(
            (it.get("status") == "live")
            for c in cols_out
            for it in (c.get("items") or [])
        ):
            nav2["status"] = "live"
        # 员工卡:有操作员权限时即使子项被裁光也保留入口(所有权帐号铁律)
        if not cols_out and nav.get("id") == "staff" and has_perm(user, "erp.operators"):
            cols_out = [
                {
                    "title": "员工管理",
                    "items": [
                        {"id": "operator", "title": "操作员", "status": "live", "can_new": False, "hidden": False, "is_doc": False},
                        {"id": "salesperson", "title": "业务员", "status": "live", "can_new": False, "hidden": False, "is_doc": False},
                    ],
                }
            ]
            nav2["status"] = "live"
        if cols_out or not (nav.get("columns") or []):
            if cols_out:
                nav2["columns"] = cols_out
            out.append(nav2)
        elif nav.get("kind") in {"smart", "smart_divider", "footer"} or not nav.get("columns"):
            out.append(nav2)
    return out


def menu_for_api(cfg: dict[str, Any] | None = None, user: str | None = None) -> dict[str, Any]:
    """给手机 / 外部应用的菜单树。骨架=管家婆;智管扩展仅在短信之后。按 user 岗位分权。"""
    from .erp_rbac import session_rbac

    raw = FULL_MENU
    menu = _filter_menu_for_user(raw, user) if user else raw
    erp = [m for m in menu if m.get("kind") != "smart"]
    smart = [m for m in menu if m.get("kind") == "smart"]
    live_erp = sum(1 for m in erp if m.get("status") == "live")
    rbac = session_rbac(user) if user else {}
    return {
        "ok": True,
        "company": company_name(cfg),
        "thesis": "管家婆正本继续租;智管=同款菜单备份壳+智能层。双 App 可接受。",
        "erp_ratio": round(len(erp) / max(len(FULL_MENU), 1), 2),
        "live_erp_top": live_erp,
        "menu": menu,
        "erp": erp,
        "smart": smart,
        "rbac": rbac,
        "dual_app": {
            "primary": "管家婆iShop(正本·继续租用)",
            "backup": "泽众智管(全量备份镜像+智能模块)",
            "policy_doc": "docs/DUAL_APP_GUANJIAPO.md",
            "rbac_doc": "docs/ERP_RBAC_FROM_GRASP.md",
        },
    }
