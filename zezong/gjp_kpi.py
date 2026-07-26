"""管家婆首页「实时概况」四卡算法（偷师 SSOT）。

对拍依据（海南润邦 · 2026-07 本月）：
  InCome 2,489,549.17 = (销售 − 退货) + 其他入库740
  CostTotal 1,887,572.11 = 销售单成本 − 退货成本冲回 56,210.05
  Expense 5,600 = 费用单 FeeDetail 5,040 + 其他出库 560
  Profit = InCome − CostTotal − Expense

管家婆优点（必须学过来）：
1. **列表合计 ≠ 概况卡片**——SaleBillPC.costtotal 是「未净退货」的销货成本；
   概况 CostTotal 会再冲回退货成本。不可拿列表合计当首页。
2. **复式分录不进损益两次**——费用单 FeeDetailList=损益，AdditionalList=资金账户，
   概况费用只认科目侧（及经营性其他出库）。
3. **经营概况含库存调整**——其他入库进「收入」、其他出库进「费用」
  （混料等），不是狭义销售收入；首页是「经营全景」不是纯销货表。
4. **退货双向冲回**——冲收入（减销售额）也冲成本（减 COGS）；
   详情 API 常把 CostTotal 置 0，但概况仍按内部成本净额。
5. **只认已过账**——草稿不进四卡。
6. **利润恒等式极简**——利润 = 收入 − 销售成本 − 费用（无税、无其他收入单混入四卡）。

泽众落地：概况 / 利润表主卡走本模块；销售分析/日报走「纯销货」
（出库−销退，成本净退货），不把其他入/出库算进「实际销售」。
"""
from __future__ import annotations

from typing import Any


# 文档与 UI 共用文案
OVERVIEW_FORMULA_ZH = (
    "收入=销售−退货+其他入库；"
    "成本=销售成本−退货成本；"
    "费用=费用单+其他出库；"
    "利润=收入−成本−费用"
)

SALES_PURE_FORMULA_ZH = (
    "实际销售=销售出库−销售退货；"
    "销售成本=出库成本−退货成本；"
    "毛利=实际销售−销售成本"
)


def overview_kpi(
    *,
    outbound_amt: float,
    sales_return_amt: float,
    other_in_amt: float = 0.0,
    outbound_cost: float = 0.0,
    sales_return_cost: float = 0.0,
    other_expense_amt: float = 0.0,
    other_out_amt: float = 0.0,
) -> dict[str, Any]:
    """计算管家婆 BusinessRealTimeSurvey 同构四卡。"""
    out_a = float(outbound_amt or 0)
    ret_a = float(sales_return_amt or 0)
    oi_a = float(other_in_amt or 0)
    out_c = float(outbound_cost or 0)
    ret_c = float(sales_return_cost or 0)
    fee = float(other_expense_amt or 0)
    oo = float(other_out_amt or 0)

    sales_amt = out_a - ret_a + oi_a
    sales_cost = max(0.0, out_c - ret_c)
    expense_amt = fee + oo
    profit_amt = sales_amt - sales_cost - expense_amt
    cost_missing = bool(sales_amt > 0.005 and sales_cost <= 0.005)

    return {
        "sales_gross": round(out_a, 4),
        "sales_return": round(ret_a, 4),
        "other_in_amt": round(oi_a, 4),
        "sales_amt": round(sales_amt, 4),
        "outbound_cost": round(out_c, 4),
        "sales_return_cost": round(ret_c, 4),
        "sales_cost": round(sales_cost, 4),
        "other_expense_amt": round(fee, 4),
        "other_out_amt": round(oo, 4),
        "expense_amt": round(expense_amt, 4),
        "profit_amt": round(profit_amt, 4),
        "gross_profit": round(sales_amt - sales_cost, 4),
        "cost_missing": cost_missing,
        "cost_basis": (
            "outbound_minus_return_cost"
            if sales_cost > 0.005
            else ("missing" if cost_missing else "zero")
        ),
        "kpi_basis": "gjp_business_realtime_survey",
        "formula": OVERVIEW_FORMULA_ZH,
    }


def sales_pure_kpi(
    *,
    outbound_amt: float,
    sales_return_amt: float,
    outbound_cost: float = 0.0,
    sales_return_cost: float = 0.0,
) -> dict[str, Any]:
    """纯销货口径（销售分析/日报）：不含其他入/出库。"""
    out_a = float(outbound_amt or 0)
    ret_a = float(sales_return_amt or 0)
    out_c = float(outbound_cost or 0)
    ret_c = float(sales_return_cost or 0)
    sales_amt = out_a - ret_a
    sales_cost = max(0.0, out_c - ret_c)
    return {
        "sales_amt": round(sales_amt, 4),
        "sales_cost": round(sales_cost, 4),
        "gross_profit": round(sales_amt - sales_cost, 4),
        "formula": SALES_PURE_FORMULA_ZH,
    }


def fee_bill_amount_from_detail(detail: dict[str, Any]) -> float:
    """费用单金额：只认 FeeDetailList / 头 Total，不计 AdditionalList 账户行。"""
    try:
        total = float(detail.get("Total") or 0)
    except (TypeError, ValueError):
        total = 0.0
    if total > 0.0005:
        return total
    s = 0.0
    for x in detail.get("FeeDetailList") or []:
        if isinstance(x, dict):
            try:
                s += float(x.get("Total") or 0)
            except (TypeError, ValueError):
                pass
    return s
