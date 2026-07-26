# 单据 API SSOT（管家婆 → 泽众）

更新：2026-07-25 20:50（库存三类详情钉死并灌满）

## 详情接口（已验证）

| 单别 | 前缀 | 列表 reportname | 详情 GET |
|------|------|-----------------|----------|
| 进货订单 | JHDD | `Bill.BuyOrderPC` | `/apc/bill/buyorder/detail?billId=` |
| 进货单 | JHD | `Bill.BuyBillPC` | `/apc/bill/buybill/detail?billId=` |
| 销售订单 | XSDD | `Bill.SaleOrderPC` | `/apc/bill/saleorder/detail?billId=` |
| 销售单 | XSD | `Bill.SaleBillPC` | `/apc/bill/salebill/detail?billId=` |
| 销售退货 | XSTH | `Bill.SaleReturnPC` | `/apc/bill/salereturn/detail?billId=` |
| 进货退货 | JHTD | `Bill.BuyReturnPC` | `/apc/bill/buyreturn/detail?billId=` |
| 收款单 | SKD | `Bill.RecvBillPC` | `/apc/bill/recvbill/detail?billId=` |
| 付款单 | FKD | `Bill.PayBillPC` | `/apc/bill/paybill/detail?billId=` |
| 其他费用单 | FYD | （列表 report 待钉） | `/apc/bill/feebill/detail?billId=` |
| 其他入库 | QTRK | `Bill.OtherInBillPC` | `/apc/bill/otherinbill/detail?billId=` |
| 其他出库 | QTCK | `Bill.OtherOutBillPC` | `/apc/bill/otheroutbill/detail?billId=` |
| 移仓单 | YCD | `Bill.TransBillPC`（待列表实测） | `/apc/bill/transbill/detail?billId=` |
| 库存调整 | KCTZ | `Bill.StockAdjustBillPC`（待列表实测） | `/apc/bill/stockadjustbill/detail?billId=` |
| 盘点单 | PDD | `Bill.CheckStockBillPC`（待列表实测） | `/apc/bill/checkstockbill/detail?billId=` |

鉴权头：`token`（`loginInfo.JWTModelToken`）+ `esn` + `client-src: pcweb`  
会话本机：`_系统/gjp_web_session.local.json`（勿提交）

## 收付款 / 费用详情结构

无 `GoodsList`。泽众落库规则：

1. **`FeeDetailList`**（费用单）→ 科目行（`FEE-{AccID}`）
2. **`AdditionalList`** → 账户行（`ACC-{AccID}`）
3. **`DetailList`**（收付款）→ 核销关联单据行（`ref_doc_no`=关联单号）

样例：`docs/gjp-learning/api_samples/receipt_detail.json`、`payment_detail.json`、`other_expense_detail.json`

## 其他入/出库 · 移仓 · 调整 · 盘点

均有 `GoodsList`（同进销货字段），直接走 `line_from_gjp_goods`。  
样例：`api_samples/other_in_detail.json`、`other_out_detail.json`、`stock_transfer_detail.json`、`stock_adjust_detail.json`、`stock_check_detail.json`

前端对应：`TransBill`(移仓 billType=7)、`StockAdjustBill`、`CheckStockBill`(盘点 billType=9)。门店调拨 `AllotBill` 走 `/mstore/bill/allotbill/detail`，与本账套 YCD 移仓不同。

## 灌库命令

```bash
PYTHONPATH=. python -m zezong.gjp_web_client --pending --kinds other_in,other_out,stock_transfer,stock_adjust,stock_check --limit 300 --workers 8
# 若直连被阿里云 WAF 405 阻断，改走浏览器通道：
PYTHONPATH=. python -m zezong.gjp_browser_sync --kinds other_in,other_out,stock_transfer,stock_adjust,stock_check
```

覆盖率：`GET /api/erp/gjp/coverage`
