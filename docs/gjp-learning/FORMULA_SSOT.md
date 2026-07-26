# 管家婆公式 SSOT（直播 API 对照 2026-07-25）

公司：海南润邦电子有限公司 · API 域 `v9754api.graspishop.com`

## 1. 明细行金额

| 字段 | 含义 | 公式 |
|------|------|------|
| `Price` | 折前单价 | 录入/取价 |
| `Discount` | 折扣**系数**（不是减项百分比） | 例 `1.16` / `0.75` |
| `DiscountPrice` | 折后单价 | `Price × Discount` |
| `Total` | 行金额（权威） | 默认 `Qty × DiscountPrice`；允许整单/分摊后微调 |
| `DisBeforeTotal` | 折前金额 | `Qty × Price` |
| `DisAfterTotal` | 折后金额 | 通常等于 `Total` |
| `CostPrice` / `CostTotal` | 成本单价 / 成本额 | 出库成本；毛利用 |

验算：

- 销售订单 `XSDD2607230012`：`2028 × 1.16 = 2350.4`；`2 × 2350.4 = 4700.8`
- 进货单 `JHD2607240003`：`640 × 0.75 = 480`；`8 × 480 = 3840`
- 销售单 `XSD2605180019`：`2592 × 1.26 = 3265.92`；行 `Total=3254.4`（可有分摊/改价）

## 2. 单据金额 / 结算

- 销售订单：`BillNeedRecvTotal` ≈ Σ行 `Total`；**不影响库存**
- 销售单：`BillTotal` = 实际销售额；`MaoLi/ProfiTotal ≈ BillTotal − CostTotal`；**过账出库**
- 进货单：应付 ≈ 实际进货金额 − 订金 − 整单优惠；**过账入库**
- 转换：`销售订单转销售单` / `进货订单转进货单`（关联 `OBillNO`）
  - **行为（先 100% 复制管家婆）**：新建正式单 → `ref_doc_no`/`OBillNO`=原订单号 → **立即过账**动库存 → 原订单 `部分调用`
  - **含义**：等同仓库新建进货单/销售单并备注关联原订单编号（不是把订单改名成正式单）
  - **后续**：一键吸收管家婆增量数据到公司应用（见 `docs/gjp-learning/PARITY_ROADMAP.md`）

## 3. 首页实时概况四卡

接口：`BusinessOverview.BusinessRealTimeSurvey`  
偷师全文：`OVERVIEW_KPI_SSOT.md` · 代码：`zezong/gjp_kpi.py`

| 卡 | 字段 | 口径 |
|----|------|------|
| 收入 | `InCome` | **销售单 − 销售退货 + 其他入库**（非销售订单；混料入库会进收入） |
| 销售成本 | `CostTotal` | **销售单成本 − 退货成本**（列表 `SaleBillPC.costtotal` 是未净退货的；概况会冲回） |
| 费用 | `Expense` | **费用单（FeeDetail）+ 其他出库**（不是付款单；账户行不计入） |
| 利润 | `Profit` | `InCome − CostTotal − Expense` |

2026-07 本月验算：`2489549.17 − 1887572.11 − 5600 = 596377.06`  
拆解：收入 `2488809.17(销净) + 740(QTRK混料)`；费用 `5040(FYD) + 560(QTCK混料)`；成本差 `1943782.16 − 56210.05(退货成本冲回)`。

进货合计另见 `BuyConditionsPC.BuyTotal`（本月 `1809060.81` = 泽众 inbound）。

## 4. 状态机（销售订单列表）

`草稿` → `已过账` → `部分调用` → `已完成`；作废单独。

FlowState `4` = 已过账（详情 `BillFlowState.FlowStateText`）。

## 5. 泽众落地映射

| 管家婆 | 泽众 `doc_type` | 字头 |
|--------|-----------------|------|
| 销售订单 | `so` | XSDD |
| 销售单 | `outbound` | XSD |
| 进货订单 | `po` | JHDD |
| 进货单 | `inbound` | JHD |
| 收款单 | `receipt` | SKD |
| 付款单 | `payment` | FKD |
| 其他费用单 | `other_expense` | FYD |
| 销售退货单 | `sales_return` | XSTH |

明细：`amount = qty × discount_price`（`discount_price = price × discount`）；有权威 `Total` 时以之为准。
