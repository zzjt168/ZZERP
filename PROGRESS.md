# 泽众智管 · UI 改造进度台账

> 依据：`DESIGN.md`（唯一视觉依据）+ `zezong/static/tokens.css`（Token SSOT）。  
> 本周目标：把其余主要单据列表接到 `window.ErpTable.renderTable`。

## 已完成

- [x] `DESIGN.md`（main `7e5007a`）
- [x] 销售订单列表 ErpTable（`docsType === 'so'` → `renderSoDocsTable`）
- [x] 进货订单列表 ErpTable（`docsType === 'po'` → `renderPoDocsTable`）
- [x] `zezong/static/tokens.css`（含表格 `--row-h: 48px` / `--head-h: 44px`）
- [x] 行高 token：`--row-h`（非 `--zz-row-h`；与 DESIGN 表格密度表一致）
- [x] 静态缓存 bump：`?v=20261211designmd1`（`gjp_web.html` 内 tokens / erp_table / gjp_web）

## 本周待办（主要单据列表 → ErpTable）

- [ ] 销售单 `outbound`
- [ ] 进货单 `inbound`
- [ ] 销售退货 `sales_return`
- [ ] 进货退货 `purchase_return`
- [ ] 收款单 `receipt` / 付款单 `payment`
- [ ] 其它主要单据（预收付、核销、其它收付、调拨、费用/收入、凭证等）按 DESIGN「一次只改一页」逐页迁入

## 问题清单

（待 Day3 诊断填入。）

## 变更记录

| 日期 (Asia/Shanghai) | 提交说明 | 说明 |
|---|---|---|
| 2026-12-11 | `docs: 建立进度台账` | 新建本文件 |
