# 左侧栏菜单闭环审计

> 生成：2026-07-26 07:41 · `python scripts/menu_closure_audit.py`

## 汇总

| 等级 | 数量 | 含义 |
|------|------|------|
| ok | 111 | 真页面/真单据/真报表 |
| partial | 0 | 能进但借用别的屏或文案页 |
| routed | 0 | 有路由待人工确认强度 |
| fake | 0 | live 但点开落空 |
| soon | 28 | 骨架占位（含不计分 SaaS） |

计入分 live 项：111 · 其中 ok≈111

## 明细

| 导航 | 分组 | id | 标题 | 菜单状态 | 闭环 | 可开单 | doc_type |
|------|------|-----|------|----------|------|--------|----------|
| 商品 | 商品业务 | `goods_list` | 商品信息 | live | **ok** | 是 |  |
| 商品 | 商品业务 | `goods_category` | 商品分类 | live | **ok** |  |  |
| 商品 | 商品业务 | `brand` | 品牌管理 | live | **ok** |  |  |
| 商品 | 价格 | `price_level` | 价格等级 | live | **ok** |  |  |
| 商品 | 价格 | `price_adjust` | 调价单 | live | **ok** | 是 | stock_adjust |
| 客户 | 客户业务 | `customer_list` | 客户 | live | **ok** | 是 |  |
| 客户 | 客户业务 | `customer_category` | 客户分类 | live | **ok** |  |  |
| 客户 | 供应商业务 | `supplier_list` | 供应商 | live | **ok** | 是 |  |
| 客户 | 供应商业务 | `supplier_category` | 供应商分类 | live | **ok** |  |  |
| 进货 | 进货业务 | `po` | 进货订单 | live | **ok** | 是 | po |
| 进货 | 进货业务 | `inbound` | 进货单 | live | **ok** | 是 | inbound |
| 进货 | 进货业务 | `purchase_return` | 进货退货单 | live | **ok** | 是 | purchase_return |
| 进货 | 进货报表 | `supplier_recon` | 供应商对账 | live | **ok** |  |  |
| 进货 | 进货报表 | `purchase_analysis` | 进货分析 | live | **ok** |  |  |
| 进货 | 进货报表 | `po_exec` | 进货订单执行表 | live | **ok** |  |  |
| 销售 | 销售业务 | `so` | 销售订单 | live | **ok** | 是 | so |
| 销售 | 销售业务 | `outbound` | 销售单 | live | **ok** | 是 | outbound |
| 销售 | 销售业务 | `sales_return` | 销售退货单 | live | **ok** | 是 | sales_return |
| 销售 | 销售业务 | `return_rate` | 退换货率设置 | live | **ok** |  |  |
| 销售 | 销售报表 | `customer_recon` | 客户对账 | live | **ok** |  |  |
| 销售 | 销售报表 | `sales_analysis` | 销售分析 | live | **ok** |  |  |
| 销售 | 销售报表 | `so_exec` | 销售订单执行表 | live | **ok** |  |  |
| 库存 | 库存业务 | `stock_transfer` | 移仓单 | live | **ok** | 是 | stock_transfer |
| 库存 | 库存业务 | `asm_doc` | 拆装单 | live | **ok** | 是 | stock_adjust |
| 库存 | 库存业务 | `stock_check` | 盘点单 | live | **ok** | 是 | stock_check |
| 库存 | 库存业务 | `stock_adjust` | 库存调整单 | live | **ok** | 是 | stock_adjust |
| 库存 | 库存业务 | `cost_adjust` | 成本调整单 | live | **ok** | 是 | stock_adjust |
| 库存 | 库存业务 | `other_in` | 其他入库单 | live | **ok** | 是 | other_in |
| 库存 | 库存业务 | `other_out` | 其他出库单 | live | **ok** | 是 | other_out |
| 库存 | 库存业务 | `batch_check` | 分量盘点单 | live | **ok** | 是 | stock_check |
| 库存 | 库存报表 | `stock_query` | 库存查询 | live | **ok** |  |  |
| 库存 | 库存报表 | `stock_history` | 历史库存查询 | live | **ok** |  |  |
| 库存 | 库存报表 | `stock_dist` | 库存分布表 | live | **ok** |  |  |
| 库存 | 库存报表 | `rfid` | RFID报表 | soon | **soon** |  |  |
| 库存 | 库存报表 | `turnover` | 库存周转率报表 | live | **ok** |  |  |
| 库存 | 数据处理 | `cost_recalc` | 成本重算 | live | **ok** |  |  |
| 库存 | 数据处理 | `closing` | 结存 | live | **ok** |  |  |
| 财务 | 财务业务 | `receipt` | 收款单 | live | **ok** | 是 | receipt |
| 财务 | 财务业务 | `payment` | 付款单 | live | **ok** | 是 | payment |
| 财务 | 财务业务 | `other_expense` | 其他费用单 | live | **ok** | 是 | other_expense |
| 财务 | 财务业务 | `other_income` | 其他收入单 | live | **ok** | 是 | other_income |
| 财务 | 财务业务 | `voucher` | 会计凭证 | live | **ok** | 是 | voucher |
| 财务 | 财务业务 | `transfer` | 账户转账单 | live | **ok** | 是 | transfer |
| 财务 | 财务业务 | `acct_adjust` | 账户调整单 | live | **ok** | 是 | acct_adjust |
| 财务 | 财务业务 | `pre_receipt` | 预收款单 | soon | **soon** |  |  |
| 财务 | 财务业务 | `pre_payment` | 预付款单 | soon | **soon** |  |  |
| 财务 | 财务业务 | `writeoff` | 核销单 | soon | **soon** |  |  |
| 财务 | 财务报表 | `r_balance` | 资产负债表 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_pl` | 利润表 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_cf` | 现金流量表 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_partner_stats` | 往来统计 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_overdue` | 超期应收应付查询 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_expense` | 费用报表 | live | **ok** |  |  |
| 财务 | 财务报表 | `r_income` | 收入报表 | live | **ok** |  |  |
| 财务 | 单据报表 | `doc_stats` | 单据综合统计 | live | **ok** |  |  |
| 财务 | 单据报表 | `drafts` | 业务草稿 | live | **ok** |  |  |
| 财务 | 单据报表 | `history` | 经营历程 | live | **ok** |  |  |
| 报表 | 进货 | `supplier_recon` | 供应商对账 | live | **ok** |  |  |
| 报表 | 进货 | `r_purchase_trend` | 进货走势 | live | **ok** |  |  |
| 报表 | 进货 | `purchase_analysis` | 进货分析 | live | **ok** |  |  |
| 报表 | 进货 | `r_purchase_detail` | 进货明细表 | live | **ok** |  |  |
| 报表 | 进货 | `r_po_exec` | 进货订单执行表 | live | **ok** |  |  |
| 报表 | 进货 | `r_inbound_stats` | 进货单统计 | live | **ok** |  |  |
| 报表 | 进货 | `r_po_track` | 进货订单跟踪表 | live | **ok** |  |  |
| 报表 | 销售 | `customer_recon` | 客户对账 | live | **ok** |  |  |
| 报表 | 销售 | `r_sales_daily` | 销售日报 | live | **ok** |  |  |
| 报表 | 销售 | `sales_analysis` | 销售分析 | live | **ok** |  |  |
| 报表 | 销售 | `r_sales_rank` | 销售排行报表 | live | **ok** |  |  |
| 报表 | 销售 | `r_sales_detail` | 销售明细表 | live | **ok** |  |  |
| 报表 | 销售 | `r_so_exec` | 销售订单执行表 | live | **ok** |  |  |
| 报表 | 销售 | `r_sales_perf` | 业务员业绩分析 | live | **ok** |  |  |
| 报表 | 销售 | `r_repurchase` | 复购率统计 | live | **ok** |  |  |
| 报表 | 销售 | `r_dist_analysis` | 铺货分析 | live | **ok** |  |  |
| 报表 | 销售 | `r_so_track` | 销售订单跟踪表 | live | **ok** |  |  |
| 报表 | 库存 | `r_stock` | 库存查询 | live | **ok** |  |  |
| 报表 | 库存 | `r_stock_hist` | 历史库存查询 | live | **ok** |  |  |
| 报表 | 库存 | `r_transfer` | 移仓单统计 | live | **ok** |  |  |
| 报表 | 库存 | `r_other_in_stats` | 其他入库单统计 | live | **ok** |  |  |
| 报表 | 库存 | `r_other_out_stats` | 其他出库单统计 | live | **ok** |  |  |
| 报表 | 库存 | `r_dist` | 库存分布表 | live | **ok** |  |  |
| 报表 | 库存 | `r_turn` | 库存周转率报表 | live | **ok** |  |  |
| 报表 | 库存 | `rfid` | RFID报表 | soon | **soon** |  |  |
| 报表 | 财务 | `r_balance` | 资产负债表 | live | **ok** |  |  |
| 报表 | 财务 | `r_pl` | 利润表 | live | **ok** |  |  |
| 报表 | 财务 | `r_cf` | 现金流量表 | live | **ok** |  |  |
| 报表 | 财务 | `r_partner_stats` | 往来统计 | live | **ok** |  |  |
| 报表 | 财务 | `r_profit_analysis` | 利润分析 | live | **ok** |  |  |
| 报表 | 财务 | `r_acct_io_old` | 账户收支分析(旧) | live | **ok** |  |  |
| 报表 | 财务 | `r_overdue` | 超期应收应付查询 | live | **ok** |  |  |
| 报表 | 财务 | `r_expense` | 费用报表 | live | **ok** |  |  |
| 报表 | 财务 | `r_income` | 收入报表 | live | **ok** |  |  |
| 报表 | 财务 | `r_paytong` | 支付通对账单 | soon | **soon** |  |  |
| 报表 | 业务报表 | `drafts` | 业务草稿 | live | **ok** |  |  |
| 报表 | 业务报表 | `history` | 经营历程 | live | **ok** |  |  |
| 报表 | 业务报表 | `doc_stats` | 单据综合统计 | live | **ok** |  |  |
| 报表 | 业务报表 | `r_psi` | 进销存综合分析 | live | **ok** |  |  |
| 报表 | 业务报表 | `r_op_daily` | 操作员日报 | live | **ok** |  |  |
| 报表 | 业务报表 | `r_price_track` | 价格跟踪报表 | live | **ok** |  |  |
| 报表 | 业务报表 | `r_tier` | 客户分层管理 | live | **ok** |  |  |
| 报表 | 业务报表 | `r_share_hist` | 分享历史 | soon | **soon** |  |  |
| 报表 | 业务报表 | `r_gift` | 赠品报表 | soon | **soon** |  |  |
| 报表 | 业务报表 | `r_customer_analysis` | 客户分析报表 | live | **ok** |  |  |
| 报表 | 组装 | `asm_stats` | 拆装单统计 | live | **ok** |  |  |
| 档案 | 科目档案 | `a_settle` | 结算账户 | live | **ok** |  |  |
| 档案 | 科目档案 | `a_expense` | 费用科目 | live | **ok** |  |  |
| 档案 | 科目档案 | `a_income` | 收入科目 | live | **ok** |  |  |
| 档案 | 科目档案 | `a_acct` | 会计科目 | live | **ok** |  |  |
| 档案 | 其他档案 | `a_wh` | 仓库档案 | live | **ok** |  |  |
| 档案 | 其他档案 | `a_logistics` | 物流商档案 | live | **ok** |  |  |
| 档案 | 其他档案 | `a_addr` | 地址管理 | live | **ok** |  |  |
| 员工 | 员工管理 | `operator` | 操作员 | live | **ok** |  |  |
| 员工 | 员工管理 | `salesperson` | 业务员 | live | **ok** |  |  |
| 设置 | 系统设置 | `s_basic` | 基础设置 | live | **ok** |  |  |
| 设置 | 系统设置 | `s_doc` | 单据设置 | live | **ok** |  |  |
| 设置 | 系统设置 | `s_device` | 设备管理 | soon | **soon** |  |  |
| 设置 | 系统设置 | `s_migrate` | 跨账套迁移及打印模板 | soon | **soon** |  |  |
| 设置 | 其他管理 | `s_init` | 系统初始化 | live | **ok** |  |  |
| 设置 | 其他管理 | `s_backup` | 数据备份/还原 | live | **ok** |  |  |
| 设置 | 个性化设置 | `s_fields` | 自定义字段 | soon | **soon** |  |  |
| 服务 | 服务 | `svc_buy` | 购买/续期/加用户 | soon | **soon** |  |  |
| 服务 | 服务 | `svc_mall` | 官方商城 | soon | **soon** |  |  |
| 服务 | 服务 | `svc_guide` | 新手入门 | live | **ok** |  |  |
| 会员 | 会员 | `member_levels` | 全部会员等级 | soon | **soon** |  |  |
| 网店 | 网店业务 | `ws_order` | 网店订单 | soon | **soon** |  |  |
| 网店 | 网店业务 | `ws_after` | 网店售后单 | soon | **soon** |  |  |
| 网店 | 网店业务 | `ws_out` | 网店出库单 | soon | **soon** |  |  |
| 网店 | 网店业务 | `ws_in` | 网店入库单 | soon | **soon** |  |  |
| 网店 | 基础设置 | `ws_list` | 网店列表 | soon | **soon** | 是 |  |
| 网店 | 基础设置 | `ws_map` | 商品下载与对应 | soon | **soon** |  |  |
| 组装 | 组装业务 | `asm_doc` | 拆装单 | live | **ok** | 是 | stock_adjust |
| 组装 | 组装报表 | `asm_stats` | 拆装单统计 | live | **ok** |  |  |
| 短信 | 短信业务 | `sms_mass` | 群发短信 | soon | **soon** | 是 |  |
| 短信 | 短信业务 | `sms_push` | 短信推送 | soon | **soon** |  |  |
| 短信 | 短信业务 | `sms_sign` | 签名管理 | soon | **soon** | 是 |  |
| 短信 | 短信业务 | `sms_tpl` | 正文模板管理 | soon | **soon** | 是 |  |
| 短信 | 短信业务 | `sms_pkg` | 短信套餐 | soon | **soon** |  |  |
| 短信 | 短信业务 | `sms_set` | 短信设置 | soon | **soon** |  |  |
| 短信 | 短信报表 | `sms_vol` | 短信发送量统计 | soon | **soon** |  |  |
| 短信 | 短信报表 | `sms_detail` | 短信发送明细 | soon | **soon** |  |  |

## 假 live（优先修）

（无）

## 半接通（下一轮啃）

