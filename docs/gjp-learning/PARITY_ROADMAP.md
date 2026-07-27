# 泽众智管 × 管家婆 · 路线图（老板口径 2026-07-25）

## 退货明细灌库（2026-07-25 晚）

- 登录态：微信登录工作台 OK（页内 fetch，避免 WAF 405）
- 确认 API：`Bill.SaleReturnPC` + `/apc/bill/salereturn/detail`；`Bill.BuyReturnPC` + `/apc/bill/buyreturn/detail`
- 结果：销售退货 **580/580** 有明细；进货退货 **91/91** 有明细
- SSOT：`docs/gjp-learning/return_api_live.json`
## 策略（不变）

一边偷师管家婆网页 API，一边做成我们自己的、带开放 API 的 ERP——最终彻底取代。

## 阶段一（当前）：先 100% 复制管家婆

目标：菜单、单据、公式、状态、转单、库存规则与管家婆网页一致，公司可并行使用，最终能替掉管家婆日常操作。

已对齐要点：

- 菜单结构（进货/销售/财务等）；收款单在财务，不在销售
- 折扣公式：`折后单价 = 单价 × 折扣系数`
- 订单不过账动库存；进货单/销售单过账才动库存；退货方向已编码
- **订单转正式单** = 新建正式单 + `OBillNO`/备注关联原订单号 + **过账**；原单「部分调用」
- 商品档案、四类主单详情 API 镜像吸收
- 单号字头判定修复：`JHTD`/`XSTH` 不再误判成进货单/销售单

缺口（继续啃）：

| 优先级 | 项 | 状态 |
|--------|----|------|
| P0 | 销售退货 / 进货退货明细 | **进货退货 / 销退 100%**（API 已钉死） |
| P0 | 销售单历史空明细 | **100%** |
| P1 | 收款/付款 | **真实详情 100%**（`RecvBillPC`/`PayBillPC`；账户+核销行） |
| P1 | 其他费用单 | **详情 100%**（`/apc/bill/feebill/detail`；科目+账户行；列表 report 待钉） |
| P1 | 其他入/出库 | **已灌满 100%**（104+113）；详情 `otherinbill`/`otheroutbill` |
| P2 | 移仓/盘点/调整 | **已灌满 100%**（10+2+12）；详情 `transbill` / `checkstockbill` / `stockadjustbill` |
| P2 | 报表 | **推进中** · 真路由+深挖见 `docs/GJP_1TO1_BATTLE_PLAN.md`；销售分析/日报列对齐管家婆 deep 表头 |

## 阶段二（后面做）：一键吸收管家婆新数据 → 公司应用

目标：顶栏快捷按钮（现有「吸收管家婆」升级）——一点就把管家婆**增量新数据**灌进泽众，并可供人效/盖章/司令台等公司其它应用通过开放 API 取数。

计划能力：

1. 自动登录/复用管家婆会话，拉列表+详情增量（比 Excel 导出优先）
2. 商品 / 订单 / 正式单 / **退货** / 往来 / 库存 增量合并（按单号幂等）
3. 完成后弹「吸收了多少条新单」；失败可重试
4. 其它应用只调泽众 `OPEN_API.md`，不再绑管家婆

**2026-07-25 晚已落地：**

- 退货 / 其它出入库 API 钉死；明细覆盖进销退货费用 **100%**
- 顶栏「吸收管家婆」= 真正一键（`zezong/gjp_one_click.py`）
- 每小时定时增量：`python -m zezong.gjp_auto_sync`（crontab 每时 :15）

## 本轮操作口令

```bash
# 1. Chrome 调试口已开时，微信登录管家婆网页（不要停在登录页）
# 2. 探测退货 API
PYTHONPATH=. python -m zezong.gjp_web_client --discover-returns
# 3. 拉退货列表+详情灌库
PYTHONPATH=. python -m zezong.gjp_web_client --live \
  --kinds sales_return,purchase_return --pagesize 200 --detail-limit 200
```