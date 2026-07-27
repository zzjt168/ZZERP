# 管家婆 1:1 精确复刻 · 作战计划（总指挥 SSOT）

> 老板授权：Cursor 总指挥；QClaw/OpenClaw 用 crawl4ai + Mano-P 挖页；ZZERP GitHub 为代码权威源。  
> 工具：`crawl4ai`（MCP/CLI+CDP）已验；`mano-cua` 已验。  
> 参考库：`/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/`

## 总目标

泽众智管在**菜单 / 开单 / 公式 / 报表列与口径 / 观感**上 1:1 对齐管家婆 iShop，公司可双开→停租。

停租分数另算：`docs/REPLACE_READY_GATE.md`（真人一周无翻车才 100）。本作战是「长得像、算得准」，不替代真人试用。

## 已拿下的弹药（2026-07-27）

| 项 | 状态 |
|----|------|
| Vue Router 全表 | **341** 条（`gjp_routes_vue_all.json`），可爬静态路由 **172** |
| 参考 Markdown | **~49** 页（含列表/概况等） |
| 报表深挖（CDP 等表体） | 销售分析/日报/排行/明细、利润表、资产负债、现金流 → `*_deep.md` |
| 关键路由（老板痛点） | 见下表 |
| 泽众已做 | 首页 KPI 对齐经营概况；销售日报/排行/明细独立页；财务三表加厚 |

### 报表真路由（勿再猜）

| 管家婆页面 | 路由 |
|------------|------|
| 销售分析 | `#/sell/analysis/:id*`（实跳 `#/sell/analysis/0`） |
| 销售日报 | `#/sell/report/every/:id*` |
| 销售排行 | `#/sell/ranking` |
| 销售明细 | `#/sell/detail/:id*` |
| 利润表 | `#/new/operation/situation/:id*`（列：项目编号/名称/上期结余/本期增加/结余） |
| 资产负债表 | `#/balance/sheet` |
| 现金流量表 | `#/account/expenditure/analysis` |

### 销售分析列（管家婆真表头 · 对拍用）

`客户分类 | 客户名称 | 销售笔数 | 实际销售数量 | 实际销售金额 | 销售金额 | 退货金额 | 销售数量 | 退货数量 | 销售毛利 | 应收 | 销售回款`

### 销售日报列

`时间 | 实际销售数量 | 实际销售金额 | 销售毛利 | 应收`

## 啃法（铁律）

1. **先挖后抄**：每页先有 `*_deep.md`（表头+样例行）再改泽众 UI/公式。  
2. **一次一条主线**：本周主线 = **报表 1:1**（销售分析→日报→排行→明细→财务三表观感）。  
3. **合法路径**：只用老板已登录 CDP / 开放吸收 API；禁止打网安类工具。  
4. **改完必推** `zzjt168/ZZERP`。  
5. **QClaw**：负责批量 crwl / Mano 点懒加载菜单；Cursor：负责落到 `zezong/` 代码。

## 本周任务板

| # | 任务 | 谁 | 验收 |
|---|------|----|------|
| W1 | 销售分析列补齐（销售金额/退货/应收/回款） | Cursor | 与 `sell_analysis_deep.md` 表头一致 |
| W2 | 销售日报列对齐（数量/金额/毛利/应收） | Cursor | 与 `sell_daily_deep.md` 一致 |
| W3 | 利润表观感对齐「上期结余/本期增加/结余」经营情况式 | Cursor | 对照 `profit_statement_deep.md` |
| W4 | 剩余报表路由深挖（进货分析、业务员业绩、复购等） | QClaw | 每页一份 `*_deep.md` |
| W5 | 菜单飞出叶子与 Vue 路由对拍清单 | 双方 | `docs/MENU_L2_L3_GJP_PARITY_*.md` 更新 |

## 分工口令

- 老板对 QClaw：「按 `docs/GJP_1TO1_BATTLE_PLAN.md` 深挖下一批报表」  
- 老板对 Cursor：「按作战计划 W1 对齐销售分析列」  
- 总指挥默认：**Cursor 啃 W1–W3 代码；QClaw 啃 W4 挖页**
