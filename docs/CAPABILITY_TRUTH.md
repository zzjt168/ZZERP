# 泽众 vs 管家婆 · 能力真相（持续啃停租）

> 「库齐了」≠「能干管家婆所有事」。停租尺子：`docs/REPLACE_READY_GATE.md`。

## 一句话给老板

| 问题 | 答案 |
|------|------|
| 现在能停租吗？ | **还不能正式停。** 自动化门槛约 50（可安排试用一周）；员工实战一周无翻车才到 100。 |
| 这轮在干什么？ | **左侧栏半接通清零**：商品分类真报表、调价/拆装/成本/分量带业务标签开单、设置页加固。 |

## 菜单闭环（2026-07-26 07:41）

跑：`python scripts/menu_closure_audit.py` → `docs/MENU_CLOSURE_AUDIT.md`

| 等级 | 数量 |
|------|------|
| ok 真闭环 | **111** |
| partial 半接通 | **0** |
| soon 占位 | 28（含不计分 SaaS） |
| fake 假 live | **0** |

## 分数（2026-07-26 诚实体检）

跑：`python -m zezong.capability_audit` → `_系统/capability_audit_latest.json`  
停租冒烟：`python -m zezong.cutover_smoke` → `_系统/cutover_smoke_latest.json`  
**计算口径 SSOT：** `docs/ERP_CALC_口径.md`

| 维度 | 分 | 含义 |
|------|-----|------|
| data_mirror | 90 | 历史镜像 |
| menu_live_pct | **100.0**（计入分；SaaS/成本重算等 soon 不刷分） |
| self_billing_ops | 80 | 开单+仓存闭环（含移仓/盘点） |
| **replace_ready** | **50** | **0=别停 · 50=可试用一周 · 100=可停租** |

## 本轮已接通（半接通清零批次）

- 商品分类：`/api/erp/product-category-report` + 报表页（36 类可点进商品）
- 调价 / 拆装 / 成本调整 / 分量盘点：走库存调整或盘点，备注自动打 `[调价]` `[拆装]` `[成本调整]` `[分量盘点]`，列表按标签筛
- 设置：基础/单据枢纽页；初始化与备份显示账套健康状态（禁止一键清空）
- 明细见 `docs/MENU_CLOSURE_AUDIT.md`（**fake=0 · partial=0**）

## 过渡期铁律

**双开；replace_ready&lt;100 别停租。**  
试用清单：`docs/TRIAL_WEEK_CHECKLIST.md`  
**产品定调：** 对标 iShop = 移动优先、购物车开单；**不推倒重写**（见 `docs/ISHOP_SAAS_STRATEGY.md`）。  
后手：Odoo 借鉴见 `docs/ODOO_BORROW.md`（管家婆抄明白后再开）。
