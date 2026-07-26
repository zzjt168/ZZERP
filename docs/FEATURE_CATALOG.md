# 泽众功能清单（对照管家婆侧栏）

> 生成：2026-07-26T15:14:48 · `python -m zezong.sim_pollution catalog`

## 给老板一句话

侧栏一共 87 个功能入口（已接通 87，还在占位 0），不是上万个；细测再拆成约 121 个检查点逐项啃。

若把每个字段、权限勾、打印模板、网店/短信 SaaS 都算「功能」，商业软件可以说到上千；但能替代管家婆干活的主路径是侧栏+单据+档案+报表这批。

## 数量汇总

| 口径 | 数量 |
|------|------|
| 侧栏功能入口（合计） | **87** |
| 已接通（live，能进能办） | **87** |
| 占位（soon，骨架未做完） | **0** |
| 可「＋新增」开单入口 | 32 |
| 单据类型（进销存/财务） | 21 |
| 细测原子检查点预算 | ≈121 |

## 按导航拆分

| 导航 | 合计 | 已接通 | 占位 |
|------|------|--------|------|
| 商品 | 6 | 6 | 0 |
| 客户 | 4 | 4 | 0 |
| 进货 | 6 | 6 | 0 |
| 销售 | 8 | 8 | 0 |
| 库存 | 10 | 10 | 0 |
| 财务 | 9 | 9 | 0 |
| 报表 | 20 | 20 | 0 |
| 档案 | 6 | 6 | 0 |
| 员工 | 2 | 2 | 0 |
| 设置 | 4 | 4 | 0 |
| 服务 | 2 | 2 | 0 |
| 会员 | 1 | 1 | 0 |
| 网店 | 3 | 3 | 0 |
| 组装 | 2 | 2 | 0 |
| 短信 | 4 | 4 | 0 |

## 单据类型明细

| 代码 | 名称 |
|------|------|
| `po` | 进货订单（采购合同） |
| `inbound` | 进货单（入库单） |
| `purchase_return` | 进货退货单 |
| `so` | 销售订单（销售合同） |
| `outbound` | 销售单（出库单） |
| `sales_return` | 销售退货单 |
| `receipt` | 收款单 |
| `payment` | 付款单 |
| `pre_receipt` | 预收款单 |
| `pre_payment` | 预付款单 |
| `writeoff` | 核销单 |
| `other_expense` | 其他费用单 |
| `other_income` | 其他收入单 |
| `voucher` | 会计凭证 |
| `transfer` | 账户转账单 |
| `acct_adjust` | 账户调整单 |
| `other_in` | 其他入库单 |
| `other_out` | 其他出库单 |
| `stock_transfer` | 移仓单 |
| `stock_check` | 盘点单 |
| `stock_adjust` | 库存调整单 |

## 侧栏全表

| 导航 | 分组 | id | 标题 | 状态 | 可开单 |
|------|------|-----|------|------|--------|
| 商品 | 商品业务 | `goods_list` | 商品信息 | live | 是 |
| 商品 | 商品业务 | `goods_combo` | 套餐商品 | live | 是 |
| 商品 | 商品业务 | `goods_category` | 商品分类 | live |  |
| 商品 | 价格管理 | `brand` | 品牌管理 | live |  |
| 商品 | 价格管理 | `price_level` | 价格等级 | live |  |
| 商品 | 价格管理 | `price_adjust` | 调价单 | live | 是 |
| 客户 | 客户业务 | `customer_list` | 客户 | live | 是 |
| 客户 | 客户业务 | `customer_category` | 客户分类 | live |  |
| 客户 | 供应商业务 | `supplier_list` | 供应商 | live | 是 |
| 客户 | 供应商业务 | `supplier_category` | 供应商分类 | live |  |
| 进货 | 进货业务 | `po` | 进货订单 | live | 是 |
| 进货 | 进货业务 | `inbound` | 进货单 | live | 是 |
| 进货 | 进货业务 | `purchase_return` | 进货退货单 | live | 是 |
| 进货 | 进货业务 | `payment` | 付款单 | live | 是 |
| 进货 | 进货报表 | `supplier_recon` | 供应商对账 | live |  |
| 进货 | 进货报表 | `purchase_analysis` | 进货分析 | live |  |
| 销售 | 销售业务 | `so` | 销售订单 | live | 是 |
| 销售 | 销售业务 | `outbound` | 销售单 | live | 是 |
| 销售 | 销售业务 | `sales_return` | 销售退货单 | live | 是 |
| 销售 | 销售业务 | `receipt` | 收款单 | live | 是 |
| 销售 | 销售业务 | `contract_seal_new` | 合同盖章new | live |  |
| 销售 | 销售报表 | `customer_recon` | 客户对账 | live |  |
| 销售 | 销售报表 | `sales_analysis` | 销售分析 | live |  |
| 销售 | 销售报表 | `return_rate` | 退换货设置 | live |  |
| 库存 | 库存业务 | `stock_transfer` | 移仓单 | live | 是 |
| 库存 | 库存业务 | `stock_check` | 盘点单 | live | 是 |
| 库存 | 库存业务 | `stock_adjust` | 库存调整单 | live | 是 |
| 库存 | 库存业务 | `other_in` | 其他入库单 | live | 是 |
| 库存 | 库存业务 | `other_out` | 其他出库单 | live | 是 |
| 库存 | 库存报表 | `stock_query` | 库存查询 | live |  |
| 库存 | 库存报表 | `stock_dist` | 库存分布表 | live |  |
| 库存 | 库存报表 | `turnover` | 库存周转率报表 | live |  |
| 库存 | 数据处理 | `cost_recalc` | 成本重算 | live |  |
| 库存 | 数据处理 | `closing` | 结存 | live |  |
| 财务 | 财务业务 | `receipt` | 收款单 | live | 是 |
| 财务 | 财务业务 | `payment` | 付款单 | live | 是 |
| 财务 | 财务业务 | `other_expense` | 其他费用单 | live | 是 |
| 财务 | 财务业务 | `other_income` | 其他收入单 | live | 是 |
| 财务 | 财务业务 | `transfer` | 账户转账单 | live | 是 |
| 财务 | 财务业务 | `writeoff` | 核销单 | live | 是 |
| 财务 | 单据报表 | `doc_stats` | 单据综合统计 | live |  |
| 财务 | 单据报表 | `drafts` | 业务草稿 | live |  |
| 财务 | 单据报表 | `history` | 经营历程 | live |  |
| 报表 | 进货 | `supplier_recon` | 供应商对账 | live |  |
| 报表 | 进货 | `purchase_analysis` | 进货分析 | live |  |
| 报表 | 进货 | `r_purchase_detail` | 进货明细表 | live |  |
| 报表 | 销售 | `customer_recon` | 客户对账 | live |  |
| 报表 | 销售 | `r_sales_daily` | 销售日报 | live |  |
| 报表 | 销售 | `sales_analysis` | 销售分析 | live |  |
| 报表 | 销售 | `r_sales_rank` | 销售排行报表 | live |  |
| 报表 | 销售 | `r_sales_perf` | 业务员业绩分析 | live |  |
| 报表 | 库存 | `r_stock` | 库存查询 | live |  |
| 报表 | 库存 | `r_dist` | 库存分布表 | live |  |
| 报表 | 库存 | `r_turn` | 库存周转率报表 | live |  |
| 报表 | 财务 | `r_balance` | 资产负债表 | live |  |
| 报表 | 财务 | `r_pl` | 利润表 | live |  |
| 报表 | 财务 | `r_cf` | 现金流量表 | live |  |
| 报表 | 财务 | `r_overdue` | 超期应收应付查询 | live |  |
| 报表 | 财务 | `r_expense` | 费用报表 | live |  |
| 报表 | 业务 | `drafts` | 业务草稿 | live |  |
| 报表 | 业务 | `history` | 经营历程 | live |  |
| 报表 | 业务 | `doc_stats` | 单据综合统计 | live |  |
| 报表 | 业务 | `r_customer_analysis` | 客户分析报表 | live |  |
| 档案 | 科目档案 | `a_settle` | 结算账户 | live |  |
| 档案 | 科目档案 | `a_expense` | 费用科目 | live |  |
| 档案 | 科目档案 | `a_income` | 收入科目 | live |  |
| 档案 | 科目档案 | `a_acct` | 会计科目 | live |  |
| 档案 | 其他档案 | `a_wh` | 仓库档案 | live |  |
| 档案 | 其他档案 | `a_logistics` | 物流商档案 | live |  |
| 员工 | 员工管理 | `operator` | 操作员 | live |  |
| 员工 | 员工管理 | `salesperson` | 业务员 | live |  |
| 设置 | 系统设置 | `s_basic` | 基础设置 | live |  |
| 设置 | 系统设置 | `s_doc` | 单据设置 | live |  |
| 设置 | 系统设置 | `s_backup` | 数据备份/还原 | live |  |
| 设置 | 系统设置 | `s_init` | 系统初始化 | live |  |
| 服务 | 服务 | `svc_guide` | 新手入门 | live |  |
| 服务 | 服务 | `svc_buy` | 购买/续期/加用户 | live |  |
| 会员 | 会员 | `member_levels` | 全部会员等级 | live | 是 |
| 网店 | 网店业务 | `ws_order` | 网店订单 | live | 是 |
| 网店 | 网店业务 | `ws_after` | 网店售后单 | live | 是 |
| 网店 | 网店业务 | `ws_list` | 网店列表 | live | 是 |
| 组装 | 组装业务 | `asm_doc` | 拆装单 | live | 是 |
| 组装 | 组装业务 | `asm_stats` | 拆装单统计 | live |  |
| 短信 | 短信业务 | `sms_mass` | 群发短信 | live | 是 |
| 短信 | 短信业务 | `sms_push` | 短信推送 | live | 是 |
| 短信 | 短信业务 | `sms_tpl` | 正文模板管理 | live | 是 |
| 短信 | 短信业务 | `sms_detail` | 短信发送明细 | live |  |

## 怎么测

```bash
PYTHONPATH=. python -m zezong.sim_pollution catalog   # 刷新本清单
PYTHONPATH=. python -m zezong.sim_pollution deep      # 细枝末节深测（默认测完清污染）
```
