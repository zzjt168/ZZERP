# 泽众功能清单（对照管家婆侧栏）

> 生成：2026-07-26T23:33:15 · `python -m zezong.sim_pollution catalog`

## 给老板一句话

侧栏一共 150 个功能入口（已接通 150，还在占位 0），不是上万个；细测再拆成约 130 个检查点逐项啃。

若把每个字段、权限勾、打印模板、网店/短信 SaaS 都算「功能」，商业软件可以说到上千；但能替代管家婆干活的主路径是侧栏+单据+档案+报表这批。

## 数量汇总

| 口径 | 数量 |
|------|------|
| 侧栏功能入口（合计） | **150** |
| 已接通（live，能进能办） | **150** |
| 占位（soon，骨架未做完） | **0** |
| 可「＋新增」开单入口 | 44 |
| 单据类型（进销存/财务） | 24 |
| 细测原子检查点预算 | ≈130 |

## 按导航拆分

| 导航 | 合计 | 已接通 | 占位 |
|------|------|--------|------|
| 商品 | 14 | 14 | 0 |
| 客户 | 4 | 4 | 0 |
| 进货 | 7 | 7 | 0 |
| 销售 | 9 | 9 | 0 |
| 库存 | 14 | 14 | 0 |
| 财务 | 10 | 10 | 0 |
| 报表 | 46 | 46 | 0 |
| 档案 | 7 | 7 | 0 |
| 员工 | 2 | 2 | 0 |
| 设置 | 7 | 7 | 0 |
| 服务 | 3 | 3 | 0 |
| 会员 | 1 | 1 | 0 |
| 网店 | 6 | 6 | 0 |
| 组装 | 2 | 2 | 0 |
| 短信 | 8 | 8 | 0 |
| AI智管 | 10 | 10 | 0 |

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
| `opening_stock` | 期初库存单 |
| `opening_ar` | 期初应收单 |
| `opening_ap` | 期初应付单 |

## 侧栏全表

| 导航 | 分组 | id | 标题 | 状态 | 可开单 |
|------|------|-----|------|------|--------|
| 商品 |  | `goods_list` | 商品信息 | live | 是 |
| 商品 |  | `goods_combo` | 套餐商品 | live | 是 |
| 商品 | 商品管理 | `goods_category` | 商品分类 | live |  |
| 商品 | 商品管理 | `brand` | 品牌管理 | live |  |
| 商品 | 商品管理 | `price_level` | 价格等级 | live |  |
| 商品 | 商品管理 | `price_adjust` | 调价单 | live | 是 |
| 商品 | 商品管理 | `goods_unit` | 商品单位 | live |  |
| 商品 | 商品管理 | `goods_spec` | 商品规格 | live |  |
| 商品 | 商品管理 | `price_type` | 价格类型 | live |  |
| 商品 | 商品管理 | `goods_nature` | 商品性质档案 | live |  |
| 商品 | 条码管理 | `barcode_mgr` | 条码管理 | live | 是 |
| 商品 | 条码管理 | `barcode_map` | 条码对照表 | live |  |
| 商品 | 条码管理 | `barcode_plan` | 条码方案 | live |  |
| 商品 |  | `goods_agree` | 商品协议价格管理 | live | 是 |
| 客户 | 客户 | `customer_list` | 客户 | live | 是 |
| 客户 | 客户 | `customer_category` | 客户分类 | live |  |
| 客户 | 供应商 | `supplier_list` | 供应商 | live | 是 |
| 客户 | 供应商 | `supplier_category` | 供应商分类 | live |  |
| 进货 | 进货业务 | `po` | 进货订单 | live | 是 |
| 进货 | 进货业务 | `inbound` | 进货单 | live | 是 |
| 进货 | 进货业务 | `purchase_return` | 进货退货单 | live | 是 |
| 进货 | 进货业务 | `payment` | 付款单 | live | 是 |
| 进货 | 进货报表 | `supplier_recon` | 供应商对账 | live |  |
| 进货 | 进货报表 | `purchase_analysis` | 进货分析 | live |  |
| 进货 | 进货报表 | `po_exec` | 进货订单执行表 | live |  |
| 销售 | 销售业务 | `so` | 销售订单 | live | 是 |
| 销售 | 销售业务 | `outbound` | 销售单 | live | 是 |
| 销售 | 销售业务 | `sales_return` | 销售退货单 | live | 是 |
| 销售 | 销售业务 | `receipt` | 收款单 | live | 是 |
| 销售 | 销售业务 | `return_rate` | 退换货率设置 | live |  |
| 销售 | 销售业务 | `contract_seal_new` | 合同盖章new | live |  |
| 销售 | 销售报表 | `customer_recon` | 客户对账 | live |  |
| 销售 | 销售报表 | `sales_analysis` | 销售分析 | live |  |
| 销售 | 销售报表 | `so_exec` | 销售订单执行表 | live |  |
| 库存 | 库存业务 | `stock_transfer` | 移仓单 | live | 是 |
| 库存 | 库存业务 | `stock_check` | 盘点单 | live | 是 |
| 库存 | 库存业务 | `stock_adjust` | 库存调整单 | live | 是 |
| 库存 | 库存业务 | `cost_adjust` | 成本调整单 | live | 是 |
| 库存 | 库存业务 | `other_in` | 其他入库单 | live | 是 |
| 库存 | 库存业务 | `other_out` | 其他出库单 | live | 是 |
| 库存 | 库存业务 | `batch_check` | 分量盘点单 | live | 是 |
| 库存 | 库存报表 | `stock_query` | 库存查询 | live |  |
| 库存 | 库存报表 | `stock_history` | 历史库存查询 | live |  |
| 库存 | 库存报表 | `stock_dist` | 库存分布表 | live |  |
| 库存 | 库存报表 | `rfid` | RFID报表 | live |  |
| 库存 | 库存报表 | `turnover` | 库存周转率报表 | live |  |
| 库存 | 数据处理 | `cost_recalc` | 成本重算 | live |  |
| 库存 | 数据处理 | `closing` | 结存 | live |  |
| 财务 | 财务业务 | `receipt` | 收款单 | live | 是 |
| 财务 | 财务业务 | `payment` | 付款单 | live | 是 |
| 财务 | 财务业务 | `other_expense` | 其他费用单 | live | 是 |
| 财务 | 财务业务 | `other_income` | 其他收入单 | live | 是 |
| 财务 | 财务业务 | `voucher` | 会计凭证 | live | 是 |
| 财务 | 财务业务 | `transfer` | 账户转款单 | live | 是 |
| 财务 | 财务业务 | `acct_adjust` | 账户调整单 | live | 是 |
| 财务 | 单据报表 | `doc_stats` | 单据综合统计 | live |  |
| 财务 | 单据报表 | `drafts` | 业务草稿 | live |  |
| 财务 | 单据报表 | `history` | 经营历程 | live |  |
| 报表 | 进货 | `supplier_recon` | 供应商对账 | live |  |
| 报表 | 进货 | `r_purchase_trend` | 进货走势 | live |  |
| 报表 | 进货 | `purchase_analysis` | 进货分析 | live |  |
| 报表 | 进货 | `r_purchase_detail` | 进货明细表 | live |  |
| 报表 | 进货 | `r_po_exec` | 进货订单执行表 | live |  |
| 报表 | 进货 | `r_inbound_stats` | 进货单统计 | live |  |
| 报表 | 进货 | `r_po_track` | 进货订单跟踪表 | live |  |
| 报表 | 销售 | `customer_recon` | 客户对账 | live |  |
| 报表 | 销售 | `r_sales_daily` | 销售日报 | live |  |
| 报表 | 销售 | `sales_analysis` | 销售分析 | live |  |
| 报表 | 销售 | `r_sales_rank` | 销售排行报表 | live |  |
| 报表 | 销售 | `r_sales_detail` | 销售明细表 | live |  |
| 报表 | 销售 | `r_so_exec` | 销售订单执行表 | live |  |
| 报表 | 销售 | `r_sales_perf` | 业务员业绩分析 | live |  |
| 报表 | 销售 | `r_repurchase` | 复购率统计 | live |  |
| 报表 | 销售 | `r_dist_analysis` | 铺货分析 | live |  |
| 报表 | 销售 | `r_so_track` | 销售订单跟踪表 | live |  |
| 报表 | 库存 | `r_stock` | 库存查询 | live |  |
| 报表 | 库存 | `r_stock_hist` | 历史库存查询 | live |  |
| 报表 | 库存 | `r_transfer` | 移仓单统计 | live |  |
| 报表 | 库存 | `r_other_in_stats` | 其他入库单统计 | live |  |
| 报表 | 库存 | `r_other_out_stats` | 其他出库单统计 | live |  |
| 报表 | 库存 | `r_dist` | 库存分布表 | live |  |
| 报表 | 库存 | `r_turn` | 库存周转率报表 | live |  |
| 报表 | 库存 | `rfid` | RFID报表 | live |  |
| 报表 | 财务 | `r_balance` | 资产负债表 | live |  |
| 报表 | 财务 | `r_pl` | 利润表 | live |  |
| 报表 | 财务 | `r_cf` | 现金流量表 | live |  |
| 报表 | 财务 | `r_partner_stats` | 往来统计 | live |  |
| 报表 | 财务 | `r_profit_analysis` | 利润分析 | live |  |
| 报表 | 财务 | `r_acct_io_old` | 账户收支分析(旧) | live |  |
| 报表 | 财务 | `r_overdue` | 超期应收应付查询 | live |  |
| 报表 | 财务 | `r_expense` | 费用报表 | live |  |
| 报表 | 财务 | `r_income` | 收入报表 | live |  |
| 报表 | 财务 | `r_paytong` | 支付通对账单 | live |  |
| 报表 | 业务报表 | `drafts` | 业务草稿 | live |  |
| 报表 | 业务报表 | `history` | 经营历程 | live |  |
| 报表 | 业务报表 | `doc_stats` | 单据综合统计 | live |  |
| 报表 | 业务报表 | `r_psi` | 进销存综合分析 | live |  |
| 报表 | 业务报表 | `r_op_daily` | 操作员日报 | live |  |
| 报表 | 业务报表 | `r_price_track` | 价格跟踪报表 | live |  |
| 报表 | 业务报表 | `r_tier` | 客户分层管理 | live |  |
| 报表 | 业务报表 | `r_share_hist` | 分享历史 | live |  |
| 报表 | 业务报表 | `r_gift` | 赠品报表 | live |  |
| 报表 | 业务报表 | `r_customer_analysis` | 客户分析报表 | live |  |
| 报表 | 业务报表 | `asm_stats` | 拆装单统计 | live |  |
| 档案 | 科目档案 | `a_settle` | 结算账户 | live |  |
| 档案 | 科目档案 | `a_expense` | 费用科目 | live |  |
| 档案 | 科目档案 | `a_income` | 收入科目 | live |  |
| 档案 | 科目档案 | `a_acct` | 会计科目 | live |  |
| 档案 | 其他档案 | `a_wh` | 仓库档案 | live |  |
| 档案 | 其他档案 | `a_logistics` | 物流商档案 | live |  |
| 档案 | 其他档案 | `a_addr` | 地址管理 | live |  |
| 员工 | 员工管理 | `operator` | 操作员 | live |  |
| 员工 | 员工管理 | `salesperson` | 业务员 | live |  |
| 设置 | 系统设置 | `s_basic` | 基础设置 | live |  |
| 设置 | 系统设置 | `s_doc` | 单据设置 | live |  |
| 设置 | 系统设置 | `s_device` | 设备管理 | live | 是 |
| 设置 | 系统设置 | `s_migrate` | 跨账套迁移及打印模板 | live | 是 |
| 设置 | 其他管理 | `s_init` | 系统初始化 | live |  |
| 设置 | 其他管理 | `s_backup` | 数据备份/还原 | live |  |
| 设置 | 个性化设置 | `s_fields` | 自定义字段 | live | 是 |
| 服务 | 服务 | `svc_buy` | 购买/续期/加用户 | live |  |
| 服务 | 服务 | `svc_mall` | 官方商城 | live |  |
| 服务 | 服务 | `svc_guide` | 新手入门 | live |  |
| 会员 | 会员 | `member_levels` | 会员 | live | 是 |
| 网店 | 网店业务 | `ws_order` | 网店订单 | live | 是 |
| 网店 | 网店业务 | `ws_after` | 网店售后单 | live | 是 |
| 网店 | 网店业务 | `ws_out` | 网店出库单 | live | 是 |
| 网店 | 网店业务 | `ws_in` | 网店入库单 | live | 是 |
| 网店 | 基础设置 | `ws_list` | 网店列表 | live | 是 |
| 网店 | 基础设置 | `ws_map` | 商品下载与对应 | live | 是 |
| 组装 | 组装业务 | `asm_doc` | 拆装单 | live | 是 |
| 组装 | 组装报表 | `asm_stats` | 拆装单统计 | live |  |
| 短信 | 短信业务 | `sms_mass` | 群发短信 | live | 是 |
| 短信 | 短信业务 | `sms_push` | 短信推送 | live | 是 |
| 短信 | 短信业务 | `sms_sign` | 签名管理 | live | 是 |
| 短信 | 短信业务 | `sms_tpl` | 正文模板管理 | live | 是 |
| 短信 | 短信业务 | `sms_pkg` | 短信套餐 | live |  |
| 短信 | 短信业务 | `sms_set` | 短信设置 | live |  |
| 短信 | 短信报表 | `sms_vol` | 短信发送量统计 | live |  |
| 短信 | 短信报表 | `sms_detail` | 短信发送明细 | live |  |
| AI智管 | 日常办公 | `smart_todo` | 我的待办 | live |  |
| AI智管 | 日常办公 | `smart_report` | 工作汇报 | live |  |
| AI智管 | 经营指挥 | `smart_onboard` | 新手入门 | live |  |
| AI智管 | 经营指挥 | `smart_advisor` | 经营参谋 | live |  |
| AI智管 | 经营指挥 | `smart_ai_order` | AI助手录单 | live |  |
| AI智管 | 经营指挥 | `smart_sales` | 销售作战 | live |  |
| AI智管 | 经营指挥 | `smart_payroll` | 人效薪酬 | live |  |
| AI智管 | 决策组织 | `smart_cash` | 资金风控 | live |  |
| AI智管 | 决策组织 | `smart_command` | 司令台 | live |  |
| AI智管 | 决策组织 | `smart_org` | 组织人才 | live |  |

## 怎么测

```bash
PYTHONPATH=. python -m zezong.sim_pollution catalog   # 刷新本清单
PYTHONPATH=. python -m zezong.sim_pollution deep      # 细枝末节深测（默认测完清污染）
```
