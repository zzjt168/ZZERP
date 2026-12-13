# 新版侧栏 ↔ 旧版菜单对照表

旧版（管家婆 iShop 骨架）菜单 SSOT 是 `zezong/erp_menu.py` 的 `FULL_MENU`，新版侧栏 SSOT 是 `web/src/config/menu.js`，两边逐项对齐（`npm test` 里的 `menu.test.js` 校验：旧版每个一级组 / 每一项 / 每个「+ 新增」新版都有）。

入口类型：**Vue 页** = 新版已重写、直达；**内嵌旧版** = 新版壳内 iframe 同源打开旧版对应面板（`/?embed=1#open=<id>`，免登录，只露内容区）；**+** = 带「+ 新增」（内嵌项的 + 开 `…/new` 标签，旧版里直接进开单/新建）。
旧版后端按岗位裁剪菜单（`/api/erp/menu`），新版侧栏按同一份结果显示 / 隐藏，所以「员工」组只有有操作员权限的账号能看到。

**当前内嵌旧版项：0 个**（第十三批起，侧栏每一项都是新版 Vue 页；`views/legacyStub.js` + `LegacyHost.vue` 的 iframe 机制只作为未来新增菜单项还没迁时的占位兜底保留）。

## 常用（`favorites`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 常用功能 | 经营历程 | `history` | `/history` | Vue 页 |  |
| 常用功能 | 价格跟踪报表 | `r_price_track` | `/reports/price-track` | Vue 页 |  |
| 常用功能 | 库存查询 | `stock_query` | `/stock` | Vue 页 |  |
| 常用功能 | 超期应收应付查询 | `r_overdue` | `/reports/overdue` | Vue 页 |  |
| 常用功能 | 毛利排行报表 | `r_gross_rank` | `/reports/gross-rank` | Vue 页 |  |
| 常用功能 | 未完成订单表 | `r_open_orders` | `/reports/open-orders` | Vue 页 |  |
| 常用功能 | 销售订单跟踪表 | `r_so_track` | `/reports/so-exec` | Vue 页 |  |
| 常用功能 | 客户分层管理 | `r_tier` | `/reports/tier` | Vue 页 |  |
| 常用功能 | 操作员日报 | `r_op_daily` | `/reports/op-daily` | Vue 页 |  |
| 常用功能 | 商品信息 | `goods_list` | `/goods` | Vue 页 | + → `/goods?add=1` |
| 常用功能 | 进销存综合分析 | `r_psi` | `/reports/psi` | Vue 页 |  |
| 常用功能 | 利润分析 | `r_profit_analysis` | `/reports/profit` | Vue 页 |  |
| 常用功能 | 历史库存查询 | `stock_history` | `/stock/history` | Vue 页 |  |
| 常用功能 | 进货订单执行表 | `po_exec` | `/reports/po-exec` | Vue 页 |  |

## 概况（`overview`）

- 新版入口：`/overview`（Vue 页）

## 商品（`goods`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| — | 商品信息 | `goods_list` | `/goods` | Vue 页 | + → `/goods?add=1` |
| — | 套餐商品 | `goods_combo` | `/goods/combo` | Vue 页 | + → `/goods/combo?add=1` |
| 商品管理 | 商品分类 | `goods_category` | `/goods/category` | Vue 页 |  |
| 商品管理 | 品牌管理 | `brand` | `/goods/brand` | Vue 页 |  |
| 商品管理 | 价格等级 | `price_level` | `/goods/price-level` | Vue 页 |  |
| 商品管理 | 调价单 | `price_adjust` | `/goods/price-adjust` | Vue 页 | + → `/goods/price-adjust?add=1` |
| 商品管理 | 商品单位 | `goods_unit` | `/goods/unit` | Vue 页 |  |
| 商品管理 | 商品规格 | `goods_spec` | `/goods/spec` | Vue 页 |  |
| 商品管理 | 价格类型 | `price_type` | `/goods/price-type` | Vue 页 |  |
| 商品管理 | 商品性质档案 | `goods_nature` | `/goods/nature` | Vue 页 |  |
| 条码管理 | 条码管理 | `barcode_mgr` | `/goods/barcode` | Vue 页 | + → `/goods/barcode?add=1` |
| 条码管理 | 条码对照表 | `barcode_map` | `/goods/barcode-map` | Vue 页 |  |
| 条码管理 | 条码方案 | `barcode_plan` | `/goods/barcode-plan` | Vue 页 |  |
| — | 商品协议价格管理 | `goods_agree` | `/goods/agree` | Vue 页 | + → `/goods/agree?add=1` |

## 客户（`customer`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 客户 | 客户 | `customer_list` | `/customers` | Vue 页 | + → `/customers?add=1` |
| 客户 | 客户分类 | `customer_category` | `/archives/customer-category` | Vue 页 |  |
| 供应商 | 供应商 | `supplier_list` | `/suppliers` | Vue 页 | + → `/suppliers?add=1` |
| 供应商 | 供应商分类 | `supplier_category` | `/archives/supplier-category` | Vue 页 |  |

## 进货（`purchase`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 进货业务 | 进货订单 | `po` | `/purchase/orders` | Vue 页 | + → `/purchase/orders/new` |
| 进货业务 | 进货单 | `inbound` | `/purchase/inbound` | Vue 页 | + → `/purchase/inbound/new` |
| 进货业务 | 进货退货单 | `purchase_return` | `/purchase/returns` | Vue 页 | + → `/purchase/returns/new` |
| 进货业务 | 付款单 | `payment` | `/payments` | Vue 页 | + → `/payments?add=1` |
| 进货报表 | 供应商对账 | `supplier_recon` | `/reports/supplier-recon` | Vue 页 |  |
| 进货报表 | 进货分析 | `purchase_analysis` | `/reports/purchase` | Vue 页 |  |
| 进货报表 | 进货订单执行表 | `po_exec` | `/reports/po-exec` | Vue 页 |  |

## 销售（`sales`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 销售业务 | 销售订单 | `so` | `/sales/orders` | Vue 页 | + → `/sales/orders/new` |
| 销售业务 | 销售单 | `outbound` | `/sales/outbound` | Vue 页 | + → `/sales/outbound/new` |
| 销售业务 | 销售退货单 | `sales_return` | `/sales/returns` | Vue 页 | + → `/sales/returns/new` |
| 销售业务 | 收款单 | `receipt` | `/receipts` | Vue 页 | + → `/receipts?add=1` |
| 销售业务 | 退换货率设置 | `return_rate` | `/sales/return-rate` | Vue 页 |  |
| 销售业务 | 合同盖章new | `contract_seal_new` | `/sales/seal` | Vue 页 |  |
| 销售报表 | 客户对账 | `customer_recon` | `/reports/customer-recon` | Vue 页 |  |
| 销售报表 | 销售分析 | `sales_analysis` | `/reports/sales` | Vue 页 |  |
| 销售报表 | 销售订单执行表 | `so_exec` | `/reports/so-exec` | Vue 页 |  |

## 库存（`inventory`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 库存业务 | 移仓单 | `stock_transfer` | `/stock/transfer` | Vue 页 | + → `/stock/transfer/new` |
| 库存业务 | 盘点单 | `stock_check` | `/stock/check` | Vue 页 | + → `/stock/check/new` |
| 库存业务 | 库存调整单 | `stock_adjust` | `/stock/adjust` | Vue 页 | + → `/stock/adjust/new` |
| 库存业务 | 成本调整单 | `cost_adjust` | `/stock/cost-adjust` | Vue 页 | + → `/stock/cost-adjust?add=1` |
| 库存业务 | 其他入库单 | `other_in` | `/stock/other-in` | Vue 页 | + → `/stock/other-in/new` |
| 库存业务 | 其他出库单 | `other_out` | `/stock/other-out` | Vue 页 | + → `/stock/other-out/new` |
| 库存业务 | 分量盘点单 | `batch_check` | `/stock/batch-check` | Vue 页 | + → `/stock/batch-check/new` |
| 库存报表 | 库存查询 | `stock_query` | `/stock` | Vue 页 |  |
| 库存报表 | 库存预警 | `stock_warning` | `/stock/warning` | Vue 页 |  |
| 库存报表 | 库存预警统计 | `stock_warn_stats` | `/stock/warning-stats` | Vue 页 |  |
| 库存报表 | 负库存查询 | `negative_stock` | `/stock/negative` | Vue 页 |  |
| 库存报表 | 零库存查询 | `zero_stock` | `/stock/zero` | Vue 页 |  |
| 库存报表 | 历史库存查询 | `stock_history` | `/stock/history` | Vue 页 |  |
| 库存报表 | 库存分布表 | `stock_dist` | `/stock/dist` | Vue 页 |  |
| 库存报表 | 仓库库存汇总 | `warehouse_summary` | `/stock/warehouse-summary` | Vue 页 |  |
| 库存报表 | RFID报表 | `rfid` | `/stock/rfid` | Vue 页 |  |
| 库存报表 | 库存周转率报表 | `turnover` | `/stock/turnover` | Vue 页 |  |
| 库存报表 | 库存库龄分析 | `stock_aging` | `/stock/aging` | Vue 页 |  |
| 库存报表 | 库存ABC分析 | `stock_abc` | `/stock/abc` | Vue 页 |  |
| 库存报表 | 滞销/未销售分析 | `slow_moving` | `/stock/slow-moving` | Vue 页 |  |
| 数据处理 | 成本重算 | `cost_recalc` | `/stock/cost-recalc` | Vue 页 |  |
| 数据处理 | 成本重算报告 | `cost_report` | `/stock/cost-report` | Vue 页 |  |
| 数据处理 | 结存 | `closing` | `/stock/closing` | Vue 页 |  |

## 财务（`finance`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 财务业务 | 收款单 | `receipt` | `/receipts` | Vue 页 | + → `/receipts?add=1` |
| 财务业务 | 付款单 | `payment` | `/payments` | Vue 页 | + → `/payments?add=1` |
| 财务业务 | 其他费用单 | `other_expense` | `/finance/other-expense` | Vue 页 | + → `/finance/other-expense?add=1` |
| 财务业务 | 其他收入单 | `other_income` | `/finance/other-income` | Vue 页 | + → `/finance/other-income?add=1` |
| 财务业务 | 会计凭证 | `voucher` | `/finance/voucher` | Vue 页 | + → `/finance/voucher?add=1` |
| 财务业务 | 账户转款单 | `transfer` | `/finance/transfer` | Vue 页 | + → `/finance/transfer?add=1` |
| 财务业务 | 账户调整单 | `acct_adjust` | `/finance/acct-adjust` | Vue 页 | + → `/finance/acct-adjust?add=1` |
| 单据报表 | 单据综合统计 | `doc_stats` | `/reports/doc-stats` | Vue 页 |  |
| 单据报表 | 业务草稿 | `drafts` | `/drafts` | Vue 页 |  |
| 单据报表 | 经营历程 | `history` | `/history` | Vue 页 |  |

## 报表（`reports`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 进货 | 供应商对账 | `supplier_recon` | `/reports/supplier-recon` | Vue 页 |  |
| 进货 | 进货走势 | `r_purchase_trend` | `/reports/purchase-trend` | Vue 页 |  |
| 进货 | 进货分析 | `purchase_analysis` | `/reports/purchase` | Vue 页 |  |
| 进货 | 商品进货分析 | `product_purchase_analysis` | `/reports/purchase` | Vue 页 |  |
| 进货 | 进货排行报表 | `r_purchase_rank` | `/reports/purchase-rank` | Vue 页 |  |
| 进货 | 供应商排行报表 | `r_supplier_rank` | `/reports/supplier-rank` | Vue 页 |  |
| 进货 | 进货退货排行 | `r_purchase_return_rank` | `/reports/purchase-return-rank` | Vue 页 |  |
| 进货 | 进货明细表 | `r_purchase_detail` | `/reports/purchase-detail` | Vue 页 |  |
| 进货 | 进货订单执行表 | `r_po_exec` | `/reports/po-exec` | Vue 页 |  |
| 进货 | 未完成订单表 | `r_open_orders` | `/reports/open-orders` | Vue 页 |  |
| 进货 | 进货单统计 | `r_inbound_stats` | `/reports/inbound-stats` | Vue 页 |  |
| 进货 | 进货订单跟踪表 | `r_po_track` | `/reports/po-exec` | Vue 页 |  |
| 销售 | 客户对账 | `customer_recon` | `/reports/customer-recon` | Vue 页 |  |
| 销售 | 销售日报 | `r_sales_daily` | `/reports/sales-daily` | Vue 页 |  |
| 销售 | 销售分析 | `sales_analysis` | `/reports/sales` | Vue 页 |  |
| 销售 | 商品销售分析 | `product_sales_analysis` | `/reports/product-sales` | Vue 页 |  |
| 销售 | 客户销售分析 | `customer_sales_analysis` | `/reports/customer-sales` | Vue 页 |  |
| 销售 | 销售排行报表 | `r_sales_rank` | `/reports/sales-rank` | Vue 页 |  |
| 销售 | 客户排行报表 | `r_customer_rank` | `/reports/customer-rank` | Vue 页 |  |
| 销售 | 毛利排行报表 | `r_gross_rank` | `/reports/gross-rank` | Vue 页 |  |
| 销售 | 销售退货排行 | `r_return_rank` | `/reports/return-rank` | Vue 页 |  |
| 销售 | 进货退货排行 | `r_purchase_return_rank` | `/reports/purchase-return-rank` | Vue 页 |  |
| 销售 | 销售明细表 | `r_sales_detail` | `/reports/sales-detail` | Vue 页 |  |
| 销售 | 销售单统计 | `r_outbound_stats` | `/reports/outbound-stats` | Vue 页 |  |
| 销售 | 销售订单执行表 | `r_so_exec` | `/reports/so-exec` | Vue 页 |  |
| 销售 | 未完成订单表 | `r_open_orders` | `/reports/open-orders` | Vue 页 |  |
| 销售 | 业务员业绩分析 | `r_sales_perf` | `/reports/sales-perf` | Vue 页 |  |
| 销售 | 销售利润分析 | `r_sale_profit` | `/reports/profit` | Vue 页 |  |
| 销售 | 销售综合统计 | `r_sale_multi` | `/reports/profit` | Vue 页 |  |
| 销售 | 复购率统计 | `r_repurchase` | `/reports/repurchase` | Vue 页 |  |
| 销售 | 铺货分析 | `r_dist_analysis` | `/reports/dist-analysis` | Vue 页 |  |
| 销售 | 销售订单跟踪表 | `r_so_track` | `/reports/so-exec` | Vue 页 |  |
| 库存 | 库存查询 | `r_stock` | `/stock` | Vue 页 |  |
| 库存 | 库存预警 | `stock_warning` | `/stock/warning` | Vue 页 |  |
| 库存 | 库存预警统计 | `stock_warn_stats` | `/stock/warning-stats` | Vue 页 |  |
| 库存 | 负库存查询 | `negative_stock` | `/stock/negative` | Vue 页 |  |
| 库存 | 零库存查询 | `zero_stock` | `/stock/zero` | Vue 页 |  |
| 库存 | 历史库存查询 | `r_stock_hist` | `/stock/history` | Vue 页 |  |
| 库存 | 移仓单统计 | `r_transfer` | `/reports/transfer-stats` | Vue 页 |  |
| 库存 | 其他入库单统计 | `r_other_in_stats` | `/reports/other-in-stats` | Vue 页 |  |
| 库存 | 其他出库单统计 | `r_other_out_stats` | `/reports/other-out-stats` | Vue 页 |  |
| 库存 | 库存分布表 | `r_dist` | `/stock/dist` | Vue 页 |  |
| 库存 | 库存周转率报表 | `r_turn` | `/stock/turnover` | Vue 页 |  |
| 库存 | 库存库龄分析 | `stock_aging` | `/stock/aging` | Vue 页 |  |
| 库存 | 库存ABC分析 | `stock_abc` | `/stock/abc` | Vue 页 |  |
| 库存 | 滞销/未销售分析 | `slow_moving` | `/stock/slow-moving` | Vue 页 |  |
| 库存 | RFID报表 | `rfid` | `/stock/rfid` | Vue 页 |  |
| 库存 | 成本重算报告 | `cost_report` | `/stock/cost-report` | Vue 页 |  |
| 财务 | 资产负债表 | `r_balance` | `/reports/finance-balance` | Vue 页 |  |
| 财务 | 利润表 | `r_pl` | `/reports/finance-pl` | Vue 页 |  |
| 财务 | 现金流量表 | `r_cf` | `/reports/finance-cf` | Vue 页 |  |
| 财务 | 往来统计 | `r_partner_stats` | `/reports/partner-stats` | Vue 页 |  |
| 财务 | 利润分析 | `r_profit_analysis` | `/reports/profit` | Vue 页 |  |
| 财务 | 销售利润分析 | `r_sale_profit` | `/reports/profit` | Vue 页 |  |
| 财务 | 账户收支分析(旧) | `r_acct_io_old` | `/reports/finance-cf` | Vue 页 |  |
| 财务 | 超期应收应付查询 | `r_overdue` | `/reports/overdue` | Vue 页 |  |
| 财务 | 收款统计 | `r_receipt_stats` | `/reports/receipt-stats` | Vue 页 |  |
| 财务 | 付款统计 | `r_payment_stats` | `/reports/payment-stats` | Vue 页 |  |
| 财务 | 费用报表 | `r_expense` | `/reports/expense` | Vue 页 |  |
| 财务 | 收入报表 | `r_income` | `/reports/income` | Vue 页 |  |
| 财务 | 支付通对账单 | `r_paytong` | `/reports/paytong` | Vue 页 |  |
| 业务报表 | 业务草稿 | `drafts` | `/drafts` | Vue 页 |  |
| 业务报表 | 经营历程 | `history` | `/history` | Vue 页 |  |
| 业务报表 | 单据综合统计 | `doc_stats` | `/reports/doc-stats` | Vue 页 |  |
| 业务报表 | 进销存综合分析 | `r_psi` | `/reports/psi` | Vue 页 |  |
| 业务报表 | 操作员日报 | `r_op_daily` | `/reports/op-daily` | Vue 页 |  |
| 业务报表 | 价格跟踪报表 | `r_price_track` | `/reports/price-track` | Vue 页 |  |
| 业务报表 | 客户分层管理 | `r_tier` | `/reports/tier` | Vue 页 |  |
| 业务报表 | 分享历史 | `r_share_hist` | `/reports/share-history` | Vue 页 |  |
| 业务报表 | 赠品报表 | `r_gift` | `/reports/gift` | Vue 页 |  |
| 业务报表 | 客户分析报表 | `r_customer_analysis` | `/reports/customer-analysis` | Vue 页 |  |
| 业务报表 | 拆装单统计 | `asm_stats` | `/reports/asm-stats` | Vue 页 |  |

## 档案（`archive`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 科目档案 | 结算账户 | `a_settle` | `/archives/settle` | Vue 页 |  |
| 科目档案 | 费用科目 | `a_expense` | `/archives/expense` | Vue 页 |  |
| 科目档案 | 收入科目 | `a_income` | `/archives/income` | Vue 页 |  |
| 科目档案 | 会计科目 | `a_acct` | `/archives/acct` | Vue 页 |  |
| 其他档案 | 仓库档案 | `a_wh` | `/archives/warehouse` | Vue 页 |  |
| 其他档案 | 物流商档案 | `a_logistics` | `/archives/logistics` | Vue 页 |  |
| 其他档案 | 地址管理 | `a_addr` | `/archives/address` | Vue 页 |  |

## 员工（`staff`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 员工管理 | 操作员 | `operator` | `/operators` | Vue 页 | + → `/operators?add=1` |
| 员工管理 | 业务员 | `salesperson` | `/archives/salesperson` | Vue 页 |  |

## 设置（`settings`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 系统设置 | 基础设置 | `s_basic` | `/settings/basic` | Vue 页 |  |
| 系统设置 | 单据设置 | `s_doc` | `/settings/doc` | Vue 页 |  |
| 系统设置 | 设备管理 | `s_device` | `/settings/devices` | Vue 页 | + → `/settings/devices?add=1` |
| 系统设置 | 跨账套迁移及打印模板 | `s_migrate` | `/settings/migrate` | Vue 页 | + → `/settings/migrate?add=1` |
| 系统设置 | 界面设置（字号）（新版独有） | `ui_settings` | `/settings` | Vue 页 |  |
| 其他管理 | 系统初始化 | `s_init` | `/settings/init` | Vue 页 |  |
| 其他管理 | 数据备份/还原 | `s_backup` | `/settings/backup` | Vue 页 |  |
| 个性化设置 | 自定义字段 | `s_fields` | `/settings/fields` | Vue 页 | + → `/settings/fields?add=1` |

## 服务（`service`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 服务 | 购买/续期/加用户 | `svc_buy` | `/services/buy` | Vue 页 |  |
| 服务 | 官方商城 | `svc_mall` | `/services/mall` | Vue 页 |  |
| 服务 | 新手入门 | `svc_guide` | `/service/guide` | Vue 页 |  |

## 会员（`member`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 会员 | 会员 | `member_levels` | `/members/levels` | Vue 页 | + → `/members/levels?add=1` |

## 网店（`webshop`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 网店业务 | 网店订单 | `ws_order` | `/ws/orders` | Vue 页 | + → `/ws/orders?add=1` |
| 网店业务 | 网店售后单 | `ws_after` | `/ws/after` | Vue 页 | + → `/ws/after?add=1` |
| 网店业务 | 网店出库单 | `ws_out` | `/ws/out` | Vue 页 | + → `/ws/out?add=1` |
| 网店业务 | 网店入库单 | `ws_in` | `/ws/in` | Vue 页 | + → `/ws/in?add=1` |
| 基础设置 | 网店列表 | `ws_list` | `/ws/list` | Vue 页 | + → `/ws/list?add=1` |
| 基础设置 | 商品下载与对应 | `ws_map` | `/ws/map` | Vue 页 | + → `/ws/map?add=1` |

## 组装（`assembly`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 组装业务 | 拆装单 | `asm_doc` | `/assembly/doc` | Vue 页 | + → `/assembly/doc/new` |
| 组装报表 | 拆装单统计 | `asm_stats` | `/reports/asm-stats` | Vue 页 |  |

## 短信（`sms`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 短信业务 | 群发短信 | `sms_mass` | `/sms/mass` | Vue 页 | + → `/sms/mass?add=1` |
| 短信业务 | 短信推送 | `sms_push` | `/sms/push` | Vue 页 | + → `/sms/push?add=1` |
| 短信业务 | 签名管理 | `sms_sign` | `/sms/signs` | Vue 页 | + → `/sms/signs?add=1` |
| 短信业务 | 正文模板管理 | `sms_tpl` | `/sms/templates` | Vue 页 | + → `/sms/templates?add=1` |
| 短信业务 | 短信套餐 | `sms_pkg` | `/sms/packages` | Vue 页 |  |
| 短信业务 | 短信设置 | `sms_set` | `/sms/settings` | Vue 页 |  |
| 短信报表 | 短信发送量统计 | `sms_vol` | `/sms/volume` | Vue 页 |  |
| 短信报表 | 短信发送明细 | `sms_detail` | `/sms/detail` | Vue 页 |  |

## 信息（`info`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 单据同步 | 单据同步穿透 | `gjp_sync_passthru` | `/info/sync` | Vue 页 |  |

## AI智管（`ai_smart`）

| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |
|---|---|---|---|---|---|
| 日常办公 | 我的待办 | `smart_todo` | `/smart/todo` | Vue 页 |  |
| 日常办公 | 工作汇报 | `smart_report` | `/smart/report` | Vue 页 |  |
| 经营指挥 | 新手入门 | `smart_onboard` | `/service/guide` | Vue 页 |  |
| 经营指挥 | 经营参谋 | `smart_advisor` | `/smart/advisor` | Vue 页 |  |
| 经营指挥 | AI助手录单 | `smart_ai_order` | `/smart/ai-order` | Vue 页 |  |
| 经营指挥 | 销售作战 | `smart_sales` | `/smart/sales` | Vue 页 |  |
| 经营指挥 | 人效薪酬 | `smart_payroll` | `/smart/payroll` | Vue 页 |  |
| 决策组织 | AI组织中枢 | `smart_ai_center` | `/smart/ai-center` | Vue 页 |  |
| 决策组织 | 资金风控 | `smart_cash` | `/smart/cash` | Vue 页 |  |
| 决策组织 | 司令台 | `smart_command` | `/smart/command` | Vue 页 |  |
| 决策组织 | 组织人才 | `smart_org` | `/smart/org` | Vue 页 |  |
| 快捷入口 | 消息 | `smart_msg` | `/smart/msg` | Vue 页 |  |
| 快捷入口 | 资金周转 | `smart_fund_turn` | `/reports/finance-cf` | Vue 页 |  |
| 快捷入口 | 帮助 | `smart_help` | `/service/guide` | Vue 页 |  |
| 快捷入口 | 吸收管家婆 | `absorb_gjp` | `/smart/absorb` | Vue 页 |  |

