# 泽众智管 · 开放 API（给公司其它应用用）

> 目标：我们自己的 ERP **有正式 API**，其它系统（人效、盖章、薪酬、司令台）可直接取数，不必再绑管家婆。  
> 终局：彻底取代管家婆 —— 见 `docs/REPLACE_GJP_STRATEGY.md`。

## 鉴权

1. `POST /api/login`  
   Body: `{ "user": "张正博", "password": "" }`  
   → `{ "ok": true, "token": "..." }`
2. 后续请求头：`X-Zezong-Token: <token>`

Base（本机）：`http://<服务器>:8765`

## 业务读接口（稳定优先）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/erp/overview?period=month` | 首页 KPI：收入/销售成本/费用/利润 |
| GET | `/api/erp/products?q=&category=&limit=&offset=` | 商品列表（含库存） |
| GET | `/api/erp/products/{id}` | 商品详情（多单位/价格/预警） |
| GET | `/api/erp/product-categories` | 商品分类树 |
| GET | `/api/erp/partners?kind=customer\|supplier` | 往来单位 |
| GET | `/api/erp/docs?type=po\|inbound\|so\|outbound&limit=` | 单据列表 |
| GET | `/api/erp/docs/{id}` | 单据详情（含明细行、折扣） |
| GET | `/api/erp/search?q=` | 全局搜：单据 / 商品 / 客户 |
| GET | `/api/erp/low-stock` | 库存预警 |
| POST | `/api/erp/webhooks/test` | Webhook 试推（骨架） |

### Webhook（事件订阅骨架）

配置写入 ERP 设置 `webhooks`：`{ "enabled": true, "endpoints": [{ "url": "...", "events": ["doc.confirmed","stock.changed"], "secret": "" }] }`  
过账成功会尝试推送；日志在数据中枢 `_系统/webhooks/last_event.json`。  
产品策略：`docs/ISHOP_SAAS_STRATEGY.md`（移动优先、演进不重写）。

| GET | `/api/erp/order-exec?type=po\|so` | 订单执行表 |
| GET | `/api/erp/analysis?kind=sales\|purchase&period=&dim=` | 进销分析；`dim=overview\|salesperson\|partner\|product`（销售毛利） |
| GET | `/api/erp/sales-report?kind=daily\|rank\|detail&period=&limit=` | 销售日报 / 商品排行 / 行级明细（已过账口径） |
| GET | `/api/erp/finance-statements?kind=pl\|cf\|balance&period=` | 利润表 / 现金流量表 / 资产负债表（进销存口径，含上期对比） |
| GET | `/api/erp/inventory?q=` | 库存 |
| GET | `/api/erp/gjp/coverage` | 各单别明细覆盖率（取代进度） |
| GET | `/api/erp/gjp/pending_details?kind=&limit=` | 待补明细单据列表 |

> 终局目标：API 做到像 Odoo 一样「外人按文档就能接」——借鉴清单见 `docs/ODOO_BORROW.md`（**等管家婆抄明白后再开**）。

## Agent 工具面（助手调用优先 · UI 是壳）

鉴权同上（`X-Zezong-Token`）。经营查询默认只读；消灭问题人审闸门可写**泽众侧**（`writes_source_erp` 恒 `false`）。禁止写原 ERP。完整说明见项目商店 `docs/agent-api.md`；实现 `zezong/agent_api.py`。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/agent/v1` | 工具发现 + 红线 |
| GET | `/api/agent/v1/issues` | 找方向：紧急问题（齐套/应收/交期等），`id`/`urgency`/`summary`/`evidence_ref` |
| POST | `/api/agent/v1/issues/disposition` | 找方向：采纳 / 忽略（泽众侧） |
| GET | `/api/agent/v1/ar/collection` | 应收超期催款（`partner`/`batch`/`days`） |
| GET | `/api/agent/v1/kitting` | 齐套缺料（`sku`/`doc_no`） |
| GET | `/api/agent/v1/delivery-risks` | 交期风险（逾期 / 三日到期） |
| GET | `/api/agent/v1/data-watermark` | 数据水位（覆盖率 / 上次同步 / 失败原因） |
| GET | `/api/agent/v1/kill/plan` | 消灭问题：批准前只读方案 |
| GET | `/api/agent/v1/kill/status` | 消灭问题：闸门状态 / 进度 |
| GET | `/api/agent/v1/kill/oplog` | 消灭问题：操作日志（含 `export_text`） |
| POST | `/api/agent/v1/kill/approve` | 消灭问题：人批准后才执行（只写泽众） |
| POST | `/api/agent/v1/kill/reject` | 消灭问题：驳回（无执行副作用） |
| POST | `/api/agent/v1/kill/resolve` | 消灭问题：人确认结案 |

复用现有 `/api/erp/essence/*`、`ar-collection-list`、`kitting-shortages`、`delivery-risks`、`gjp/sync_status`，不平行造数。

## 业务写接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/erp/docs` | 新建单据 |
| POST | `/api/erp/docs/confirm` | 过账 |
| POST | `/api/erp/docs/void` | 作废 |
| POST | `/api/erp/docs/convert` | 订单→正式单并过账 |
| POST | `/api/erp/products` | 新建/保存商品 |

## 管家婆吸收通道（迁移期）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/erp/absorb` | **一键全量吸收（仅老板）**：导出 + 全量单据状态覆盖 + 补明细 + 订单状态重算 → `{summary, coverage, full_cover}` |
| POST | `/api/erp/gjp/live_sync` | `{mode:auto\|pull\|live\|pending\|discover_returns, kinds, limit?, force?, workers?}` |
| POST | `/api/erp/gjp/session` | `{token,esn}` 保存网页会话（本机 `*.local.json`） |
| POST | `/api/erp/gjp/bill_headers` | `{ kind, rows }` 列表行灌表头 |
| POST | `/api/erp/gjp/bill_detail` | `{ detail: RetObject }` 整单详情灌明细 |
| POST | `/api/erp/gjp/goods_list` | 商品列表行 |
| POST | `/api/erp/gjp/goods_detail` | 商品详情 |
| POST | `/api/erp/gjp/goods_categories` | 分类 |

CLI：
- 一键：`PYTHONPATH=. python -c "from zezong.gjp_one_click import one_click_absorb; print(one_click_absorb()['summary'])"`
- 定时：`PYTHONPATH=. python -m zezong.gjp_auto_sync`（`bash scripts/install_gjp_auto_sync.sh` 每小时）
- 直拉：`python -m zezong.gjp_web_client --live` / `--pending --kinds other_in,other_out,stock_transfer,stock_adjust,stock_check --limit 200`

策略：`docs/REPLACE_GJP_STRATEGY.md` · 边角：`docs/gjp-learning/EDGE_API.md`。

## 管家婆侧已摸透的详情 API（只读镜像）

登录后请求头：`token` + `esn` + `client-src: pcweb`

| 泽众类型 | 列表 reportname | 详情 |
|----------|-----------------|------|
| 进货订单 po | `Bill.BuyOrderPC` | `GET /apc/bill/buyorder/detail?billId=` |
| 进货单 inbound | `Bill.BuyBillPC` | `GET /apc/bill/buybill/detail?billId=` |
| 销售订单 so | `Bill.SaleOrderPC` | `GET /apc/bill/saleorder/detail?billId=` |
| 销售单 outbound | `Bill.SaleBillPC` | `GET /apc/bill/salebill/detail?billId=` |
| 销售退货 sales_return | `Bill.SaleReturnPC` | `GET /apc/bill/salereturn/detail?billId=` |
| 进货退货 purchase_return | `Bill.BuyReturnPC` | `GET /apc/bill/buyreturn/detail?billId=` |
| 收款单 receipt | `Bill.RecvBillPC` | `GET /apc/bill/recvbill/detail?billId=` |
| 付款单 payment | `Bill.PayBillPC` | `GET /apc/bill/paybill/detail?billId=` |
| 其他费用单 other_expense | `Bill.FeeBillPC`（列表偶发繁忙） | `GET /apc/bill/feebill/detail?billId=` |
| 其他入库 other_in | `Bill.OtherInBillPC` | `GET /apc/bill/otherinbill/detail?billId=` |
| 其他出库 other_out | `Bill.OtherOutBillPC` | `GET /apc/bill/otheroutbill/detail?billId=` |
| 移仓单 stock_transfer | `Bill.TransBillPC`（列表待实测） | `GET /apc/bill/transbill/detail?billId=` |
| 库存调整 stock_adjust | `Bill.StockAdjustBillPC`（列表待实测） | `GET /apc/bill/stockadjustbill/detail?billId=` |
| 盘点单 stock_check | `Bill.CheckStockBillPC`（列表待实测） | `GET /apc/bill/checkstockbill/detail?billId=` |
| 商品 | `BaseInfo.GoodsListPC` | `GET /apc/BaseInfo/Goods/GoodsDetail?goodsid=` |

退货：`docs/gjp-learning/return_api_live.json` · 边角：`docs/gjp-learning/EDGE_API.md`。

公式：`折后单价 = 单价 × 折扣系数`；订单不动库存，正式单过账才动库存。见 `docs/gjp-learning/FORMULA_SSOT.md`。
