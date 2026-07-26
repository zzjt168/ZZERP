"""管家婆式岗位权限目录：模块分组 + 功能芯片 → erp.* 权限码。

UI：红框=已授权，黑灰=未授权；保存后写入 post_permissions_held。
"""
from __future__ import annotations

from typing import Any

# 功能芯片（对齐管家婆常用动作；无独立码的映射到最近 erp.*）
PERM_FUNC_DEFS: tuple[tuple[str, str], ...] = (
    ("view", "查看"),
    ("add", "新增"),
    ("edit", "修改"),
    ("delete", "删除"),
    ("audit", "审核"),
    ("print", "打印"),
    ("post", "过账"),
    ("share", "分享"),
    ("red", "红冲"),
    ("force_del", "强制删除"),
    ("attach", "附件修改"),
    ("biz_date", "业务日期修改"),
)


def _doc(view: str, write: str, *, ship: str | None = None) -> dict[str, str]:
    """单据类：查看/增改删审打过账…"""
    w = write
    p = ship or write
    return {
        "view": view,
        "add": w,
        "edit": w,
        "delete": w,
        "audit": w,
        "print": view,
        "post": p,
        "share": view,
        "red": w,
        "force_del": w,
        "attach": w,
        "biz_date": w,
    }


def _view_print(view: str) -> dict[str, str]:
    return {"view": view, "print": view, "share": view}


def _arch(view: str = "erp.archives.view", write: str = "erp.archives.write") -> dict[str, str]:
    return {"view": view, "add": write, "edit": write, "delete": write, "print": view}


# 全部分组（按管家婆岗位权限页分类）
PERM_MATRIX: list[dict[str, Any]] = [
    {
        "group": "进货业务",
        "rows": [
            {"name": "进货订单", "funcs": _doc("erp.purchase.view", "erp.purchase.write")},
            {"name": "进货单", "funcs": _doc("erp.purchase.view", "erp.purchase.receive", ship="erp.purchase.receive")},
            {"name": "进货退货单", "funcs": _doc("erp.purchase.view", "erp.purchase.receive", ship="erp.purchase.receive")},
            {"name": "进货订单查询", "funcs": _view_print("erp.purchase.view")},
            {"name": "进货单查询", "funcs": _view_print("erp.purchase.view")},
            {"name": "进货退货单查询", "funcs": _view_print("erp.purchase.view")},
            {"name": "进货订单统计", "funcs": _view_print("erp.reports.view")},
            {"name": "进货单统计", "funcs": _view_print("erp.reports.view")},
        ],
    },
    {
        "group": "销售业务",
        "rows": [
            {"name": "销售订单", "funcs": _doc("erp.sales.view", "erp.sales.write")},
            {"name": "销售单", "funcs": _doc("erp.sales.view", "erp.sales.ship", ship="erp.sales.ship")},
            {"name": "销售退货单", "funcs": _doc("erp.sales.view", "erp.sales.return", ship="erp.sales.return")},
            {"name": "销售订单查询", "funcs": _view_print("erp.sales.view")},
            {"name": "销售单查询", "funcs": _view_print("erp.sales.view")},
            {"name": "销售退货单查询", "funcs": _view_print("erp.sales.view")},
            {"name": "销售订单统计", "funcs": _view_print("erp.reports.view")},
            {"name": "销售单统计", "funcs": _view_print("erp.reports.view")},
            {"name": "销售排行统计", "funcs": _view_print("erp.reports.view")},
            {"name": "退换货率设置", "funcs": {"view": "erp.finance.view", "edit": "erp.finance.write", "print": "erp.finance.view"}},
        ],
    },
    {
        "group": "网店",
        "rows": [
            {"name": "网店列表", "funcs": _view_print("erp.workbench")},
            {"name": "商品下载与对应", "funcs": {"view": "erp.archives.view", "edit": "erp.archives.write", "add": "erp.archives.write"}},
            {"name": "网店订单", "funcs": _doc("erp.sales.view", "erp.sales.write")},
            {"name": "网店售后单", "funcs": _doc("erp.sales.view", "erp.sales.return")},
            {"name": "网店出库单", "funcs": _doc("erp.sales.view", "erp.sales.ship")},
            {"name": "网店入库单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "网店设置", "funcs": {"view": "erp.workbench", "edit": "erp.operators"}},
        ],
    },
    {
        "group": "库存业务",
        "rows": [
            {"name": "移仓单", "funcs": _doc("erp.stock_moves.view", "erp.stock_moves.write")},
            {"name": "其它入库单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "其它出库单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "成本调整单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "盘点单", "funcs": _doc("erp.stocktake.view", "erp.stocktake.write")},
            {"name": "分量盘点单", "funcs": _doc("erp.stocktake.view", "erp.stocktake.write")},
            {"name": "库存调整单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "移仓单查询", "funcs": _view_print("erp.stock_moves.view")},
            {"name": "其它入库单查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "其它出库单查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "成本调整单查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "盘点单查询", "funcs": _view_print("erp.stocktake.view")},
            {"name": "库存调整单查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "分量盘点单查询", "funcs": _view_print("erp.stocktake.view")},
            {"name": "实时库存分布", "funcs": _view_print("erp.inventory.view")},
            {"name": "历史库存查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "结存", "funcs": {"view": "erp.inventory.view", "post": "erp.inventory.write", "edit": "erp.inventory.write"}},
            {"name": "成本重算", "funcs": {"view": "erp.inventory.view", "edit": "erp.inventory.write", "post": "erp.inventory.write"}},
        ],
    },
    {
        "group": "组装",
        "rows": [
            {"name": "拆装单", "funcs": _doc("erp.inventory.view", "erp.inventory.write")},
            {"name": "拆装单查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "拆装单统计", "funcs": _view_print("erp.reports.view")},
        ],
    },
    {
        "group": "资金业务",
        "rows": [
            {"name": "付款单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "收款单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "其他费用单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "其他收入单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "账户转款单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "账户转款单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "账户调整单", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "账户调整单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "会计凭证", "funcs": _doc("erp.finance.view", "erp.finance.write")},
            {"name": "付款单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "收款单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "其他费用单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "其他收入单查询", "funcs": _view_print("erp.finance.view")},
            {"name": "会计凭证查询", "funcs": _view_print("erp.finance.view")},
        ],
    },
    {
        "group": "报表中心",
        "rows": [
            {"name": "草稿中心", "funcs": _view_print("erp.workbench")},
            {"name": "经营历程", "funcs": _view_print("erp.reports.view")},
            {"name": "往来统计", "funcs": _view_print("erp.reports.view")},
            {"name": "利润分析", "funcs": _view_print("erp.reports.view")},
            {"name": "超期应收应付查询", "funcs": _view_print("erp.finance.view")},
            {"name": "进销存综合分析", "funcs": _view_print("erp.reports.view")},
            {"name": "赠品报表", "funcs": _view_print("erp.reports.view")},
            {"name": "资产负债", "funcs": _view_print("erp.finance.view")},
            {"name": "单据综合统计", "funcs": _view_print("erp.reports.view")},
            {"name": "费用报表", "funcs": _view_print("erp.finance.view")},
            {"name": "收入报表", "funcs": _view_print("erp.finance.view")},
            {"name": "供应商进货分析", "funcs": _view_print("erp.purchase.view")},
            {"name": "商品进价分析", "funcs": _view_print("erp.purchase.view")},
            {"name": "商品进货分析", "funcs": _view_print("erp.purchase.view")},
            {"name": "客户销售分析", "funcs": _view_print("erp.sales.view")},
            {"name": "商品销售分析", "funcs": _view_print("erp.sales.view")},
            {"name": "销售利润分析", "funcs": _view_print("erp.reports.view")},
            {"name": "业务员业绩分析", "funcs": _view_print("erp.reports.view")},
            {"name": "仓库销售分析", "funcs": _view_print("erp.reports.view")},
            {"name": "操作员日报", "funcs": _view_print("erp.reports.view")},
            {"name": "复购率统计", "funcs": _view_print("erp.reports.view")},
            {"name": "销售综合统计", "funcs": _view_print("erp.sales.view")},
            {"name": "价格跟踪报表", "funcs": _view_print("erp.reports.view")},
            {"name": "客户分层管理", "funcs": _view_print("erp.customers.view")},
            {"name": "客户分析报表", "funcs": _view_print("erp.customers.view")},
            {"name": "库存预警统计", "funcs": _view_print("erp.inventory.view")},
            {"name": "进货订单跟踪表", "funcs": _view_print("erp.purchase.view")},
            {"name": "销售订单跟踪表", "funcs": _view_print("erp.sales.view")},
        ],
    },
    {
        "group": "基础档案",
        "rows": [
            {"name": "商品规格", "funcs": _arch()},
            {"name": "商品单位", "funcs": _arch()},
            {"name": "商品分类", "funcs": _arch()},
            {"name": "商品性质档案", "funcs": _arch()},
            {"name": "商品", "funcs": {**_arch(), "add": "erp.products.write", "edit": "erp.products.write", "delete": "erp.products.write"}},
            {"name": "商品协议价管理", "funcs": _arch()},
            {"name": "套餐商品", "funcs": _arch()},
            {"name": "客户分类", "funcs": {"view": "erp.customers.view", "add": "erp.customers.write", "edit": "erp.customers.write", "delete": "erp.customers.write"}},
            {"name": "客户", "funcs": {"view": "erp.customers.view", "add": "erp.customers.write", "edit": "erp.customers.write", "delete": "erp.customers.write", "print": "erp.customers.view"}},
            {"name": "供应商", "funcs": {"view": "erp.suppliers.view", "add": "erp.suppliers.write", "edit": "erp.suppliers.write", "delete": "erp.suppliers.write", "print": "erp.suppliers.view"}},
            {"name": "供应商分类", "funcs": {"view": "erp.suppliers.view", "add": "erp.suppliers.write", "edit": "erp.suppliers.write"}},
            {"name": "仓库", "funcs": {"view": "erp.warehouses.view", "add": "erp.warehouses.write", "edit": "erp.warehouses.write", "delete": "erp.warehouses.write"}},
            {"name": "业务员", "funcs": {"view": "erp.operators", "add": "erp.operators", "edit": "erp.operators", "delete": "erp.operators"}},
            {"name": "结算账户", "funcs": _arch("erp.finance.view", "erp.finance.write")},
            {"name": "费用类型", "funcs": _arch("erp.finance.view", "erp.finance.write")},
            {"name": "收入类型", "funcs": _arch("erp.finance.view", "erp.finance.write")},
            {"name": "会计科目", "funcs": _arch("erp.finance.view", "erp.finance.write")},
            {"name": "财务科目", "funcs": _arch("erp.finance.view", "erp.finance.write")},
            {"name": "物流商档案", "funcs": _arch()},
        ],
    },
    {
        "group": "系统管理",
        "rows": [
            {"name": "基础设置", "funcs": {"view": "erp.workbench", "edit": "erp.operators"}},
            {"name": "单据设置", "funcs": {"view": "erp.workbench", "edit": "erp.operators"}},
            {"name": "价格类型", "funcs": _arch()},
            {"name": "设备绑定管理", "funcs": {"view": "erp.operators", "edit": "erp.operators"}},
            {"name": "角色及权限", "funcs": {"view": "erp.operators", "edit": "erp.operators", "add": "erp.operators", "delete": "erp.operators"}},
            {"name": "操作员管理", "funcs": {"view": "erp.operators", "add": "erp.operators", "edit": "erp.operators", "delete": "erp.operators"}},
            {"name": "本地数据重置", "funcs": {"view": "erp.operators", "delete": "erp.operators"}},
            {"name": "今日收入", "funcs": _view_print("erp.reports.view")},
            {"name": "今日利润", "funcs": _view_print("erp.reports.view")},
            {"name": "今日库存", "funcs": _view_print("erp.inventory.view")},
        ],
    },
    {
        "group": "会员业务",
        "rows": [
            {"name": "会员", "funcs": _arch("erp.customers.view", "erp.customers.write")},
        ],
    },
    {
        "group": "概况（新版）",
        "rows": [
            {"name": "经营情况", "funcs": _view_print("erp.workbench")},
            {"name": "经营走势", "funcs": _view_print("erp.reports.view")},
            {"name": "账户余额", "funcs": _view_print("erp.finance.view")},
            {"name": "应收", "funcs": _view_print("erp.finance.view")},
            {"name": "应付", "funcs": _view_print("erp.finance.view")},
            {"name": "销售情况", "funcs": _view_print("erp.sales.view")},
            {"name": "销售走势", "funcs": _view_print("erp.sales.view")},
            {"name": "客户销售排行", "funcs": _view_print("erp.sales.view")},
            {"name": "商品销售分布", "funcs": _view_print("erp.sales.view")},
            {"name": "进货情况", "funcs": _view_print("erp.purchase.view")},
            {"name": "进货走势", "funcs": _view_print("erp.purchase.view")},
            {"name": "库存情况", "funcs": _view_print("erp.inventory.view")},
            {"name": "库存预警", "funcs": _view_print("erp.inventory.view")},
        ],
    },
    {
        "group": "报表中心（新版）",
        "rows": [
            {"name": "利润表", "funcs": _view_print("erp.reports.view")},
            {"name": "销售明细表", "funcs": _view_print("erp.sales.view")},
            {"name": "销售分析", "funcs": _view_print("erp.sales.view")},
            {"name": "销售日报", "funcs": _view_print("erp.sales.view")},
            {"name": "客户对账", "funcs": _view_print("erp.finance.view")},
            {"name": "现金流量表", "funcs": _view_print("erp.finance.view")},
            {"name": "进货明细表", "funcs": _view_print("erp.purchase.view")},
            {"name": "进货分析", "funcs": _view_print("erp.purchase.view")},
            {"name": "供应商对账", "funcs": _view_print("erp.finance.view")},
            {"name": "库存查询", "funcs": _view_print("erp.inventory.view")},
            {"name": "库存分布表", "funcs": _view_print("erp.inventory.view")},
            {"name": "库存周转率报表", "funcs": _view_print("erp.inventory.view")},
        ],
    },
    {
        "group": "数据看板（新版）",
        "rows": [
            {"name": "利润", "funcs": _view_print("erp.reports.view")},
            {"name": "收入", "funcs": _view_print("erp.finance.view")},
            {"name": "销售成本", "funcs": _view_print("erp.reports.view")},
            {"name": "费用", "funcs": _view_print("erp.finance.view")},
            {"name": "实际销售额", "funcs": _view_print("erp.sales.view")},
            {"name": "毛利", "funcs": _view_print("erp.reports.view")},
            {"name": "销售回款", "funcs": _view_print("erp.finance.view")},
            {"name": "应收", "funcs": _view_print("erp.finance.view")},
            {"name": "实际进货额", "funcs": _view_print("erp.purchase.view")},
            {"name": "应付", "funcs": _view_print("erp.finance.view")},
        ],
    },
    {
        "group": "管家婆AI",
        "rows": [
            {"name": "AI智能开单", "funcs": {"view": "erp.workbench", "add": "erp.sales.write", "edit": "erp.sales.write"}},
            {"name": "MYI-Ai数智天团", "funcs": _view_print("erp.workbench")},
            {"name": "MYI-Ai知识库", "funcs": _view_print("erp.workbench")},
        ],
    },
    {
        "group": "其他功能",
        "rows": [
            {"name": "消息中心", "funcs": _view_print("erp.workbench")},
            {"name": "审核中心", "funcs": {"view": "erp.workbench", "audit": "erp.sales.write", "edit": "erp.sales.write"}},
        ],
    },
    {
        "group": "个性化设置",
        "rows": [
            {"name": "商品-自定义字段", "funcs": {"view": "erp.archives.view", "edit": "erp.operators"}},
            {"name": "单据-自定义字段", "funcs": {"view": "erp.workbench", "edit": "erp.operators"}},
        ],
    },
]


def all_perm_codes_in_catalog() -> set[str]:
    out: set[str] = set()
    for g in PERM_MATRIX:
        for row in g["rows"]:
            for v in (row.get("funcs") or {}).values():
                if v:
                    out.add(str(v))
    return out
