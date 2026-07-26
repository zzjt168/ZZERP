# 边角单据 API（2026-07-25）

| 泽众类型 | 列表 reportname | 详情 | 状态 |
|----------|-----------------|------|------|
| other_in 其它入库 | `Bill.OtherInBillPC` | `/apc/bill/otherinbill/detail` | 已钉死 |
| other_out 其它出库 | `Bill.OtherOutBillPC` | `/apc/bill/otheroutbill/detail` | 已钉死 |
| other_expense 其他费用单 | 列表 `Bill.FeeBillPC` 偶发「系统繁忙」 | `/apc/bill/feebill/detail` | 详情可用；表头已有 36 单 |

灌法：
```bash
PYTHONPATH=. python -m zezong.gjp_web_client --live --kinds other_in,other_out --pagesize 50 --detail-limit 30
PYTHONPATH=. python -m zezong.gjp_web_client --pending --kinds other_in,other_out --limit 200
```
