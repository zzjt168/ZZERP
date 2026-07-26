# 管家婆「实时概况」四卡算法（偷师 SSOT）

> 实现：`zezong/gjp_kpi.py` · 口径分册：`docs/ERP_CALC_口径.md` §3  
> 对拍样本：海南润邦电子 · 2026-07 本月（截图 + API）

## 1. 管家婆值得学的六点

| # | 优点 / 方法 | 含义 | 泽众落地 |
|---|-------------|------|----------|
| 1 | **列表合计 ≠ 概况卡片** | `SaleBillPC.costtotal` 是未净退货的销货成本；概况 `CostTotal` 再冲回退货 | 概况走 `overview_kpi`；勿直接拿列表合计当首页 |
| 2 | **复式分录只计损益侧** | 费用单 `FeeDetailList`=费用，`AdditionalList`=现金账户，同额不能加两次 | 吸收费用只认 FeeDetail / 头 `Total` |
| 3 | **经营概况含库存调整** | 其他入库进「收入」、其他出库进「费用」（如混料） | 概况：`+other_in` / `+other_out` |
| 4 | **退货双向冲回** | 减销售额 **且** 减销售成本；详情 API 常把退货 `CostTotal=0`，概况仍净内部成本 | 成本=`out_cost−return_cost`；缺成本则按 SKU 历史成本率估算 |
| 5 | **只认已过账** | 草稿不进四卡 | `status='confirmed'` |
| 6 | **利润恒等式极简** | `利润 = 收入 − 销售成本 − 费用` | 同构，无税、四卡不加「其他收入单」 |

## 2. 公式（概况）

```
收入     = Σ销售出库 − Σ销售退货 + Σ其他入库
销售成本 = Σ销售出库.cost_total − Σ销售退货.cost_total
费用     = Σ其他费用单(FeeDetail) + Σ其他出库
利润     = 收入 − 销售成本 − 费用
```

2026-07 验算：

```
收入 2,489,549.17 = 2,488,809.17(销净) + 740(QTRK混料入库)
费用     5,600.00 = 5,040(FYD科目) + 560(QTCK混料出库)
成本 1,887,572.11 = 1,943,782.16(SaleBill成本) − 56,210.05(退货成本冲回)
利润 596,377.06 = 收入 − 成本 − 费用
```

## 3. 两套口径（不要混）

| 场景 | 口径 | 模块 |
|------|------|------|
| 首页概况四卡 / 利润表主卡 | **经营全景**（含其他入/出库） | `gjp_kpi.overview_kpi` |
| 销售分析 / 销售日报 | **纯销货**（出库−销退，成本净退货） | `gjp_kpi.sales_pure_kpi` |

「实际销售」≠「概况收入」。混料入库会抬概况收入，但不应出现在商品销售排行。

销售分析 UI（2026-07-27）：默认期间 **本月**；页内可选今日/本周/本月/本季/本年/全部；KPI 卡 + TOP 排行并排 + 明细表（占比/毛利率）。见手册 §3.5.8。

## 4. 费用单吸收铁律

```
单据金额 = FeeDetailList 合计 = 详情 Total
AdditionalList（现金/银行）→ 仅展示结算，amount 记 0，禁止进 KPI
```

## 5. 退货成本

管家婆退货详情 `CostTotal` 常为 0，但概况仍冲成本。泽众策略：

1. 同步/过账时用 `estimate_return_line_cost`（SKU 历史出库成本率 × 退货额）  
2. 可跑 `store.backfill_sales_return_costs(force=True)` 修补历史  
3. 与管家婆内部账可能残留千元级差（接口不暴露精确退货成本）

## 6. 回归检查

```bash
PYTHONPATH=. python -c "
from zezong.gjp_kpi import overview_kpi
k=overview_kpi(outbound_amt=2562491.08, sales_return_amt=73681.91, other_in_amt=740,
               outbound_cost=1943782.1631, sales_return_cost=56210.05,
               other_expense_amt=5040, other_out_amt=560)
assert abs(k['sales_amt']-2489549.17)<0.02
assert abs(k['sales_cost']-1887572.11)<0.02
assert abs(k['expense_amt']-5600)<0.02
assert abs(k['profit_amt']-596377.06)<0.02
print('ok', k['formula'])
"
```
