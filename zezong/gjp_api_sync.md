# 管家婆网页 API 同步（甩开管家婆的数据通道）

登录后浏览器请求带 `token` + `esn` + `client-src: pcweb`。

## 关键接口

| 用途 | 方法 | 路径 |
|------|------|------|
| 销售单列表 | POST | `/apc/report540/summary?reportname=Bill.SaleBillPC&pageindex=&pagesize=` |
| 销售单合计 | POST | `/apc/report540/total?reportname=Bill.SaleBillPC` |
| 销售单列表 | POST | `reportname=Bill.SaleBillPC` |
| 销售订单列表 | POST | `reportname=Bill.SaleOrderPC` |
| 进货单列表 | POST | `reportname=Bill.BuyBillPC` |
| 进货订单列表 | POST | `reportname=Bill.BuyOrderPC` |
| 销售单详情 | GET | `/apc/bill/salebill/detail?billId=` |
| 销售订单详情 | GET | `/apc/bill/saleorder/detail?billId=` |
| 进货单详情 | GET | `/apc/bill/buybill/detail?billId=` |
| 进货订单详情 | GET | `/apc/bill/buyorder/detail?billId=` |
| 商品列表 | POST | `reportname=BaseInfo.GoodsListPC` |
| 商品详情 | GET | `/apc/BaseInfo/Goods/GoodsDetail?goodsid=` |
| 首页四卡 | POST/GET | `BusinessOverview.BusinessRealTimeSurvey` |

列表 POST body 常用：`billdate_f`/`billdate_t`（可扩到 1970–2035）+ `filter`（单号模糊）。

## 泽众落库

- `POST /api/erp/gjp/bill_headers` — `{kind, rows}` 列表灌表头（仓库/业务员/billId）
- `POST /api/erp/gjp/bill_detail` — `{detail: RetObject}` 整单详情灌明细
- `POST /api/erp/gjp/apply_headers` — 回填成本/毛利/状态
- `POST /api/erp/gjp/apply_detail` — 按行数组替换明细
- `POST /api/erp/docs/convert` — 订单转正式单并过账

开放 API 给其它应用：`docs/OPEN_API.md`。公式见 `docs/gjp-learning/FORMULA_SSOT.md`。
