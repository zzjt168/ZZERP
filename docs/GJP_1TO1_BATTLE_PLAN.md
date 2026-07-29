# 管家婆 1:1 精确复刻 · 作战计划（总指挥 SSOT）

> 老板授权：Cursor 总指挥；QClaw/OpenClaw 用 crawl4ai + Mano-P 挖页；ZZERP GitHub 为代码权威源。  
> 工具：`crawl4ai`（MCP/CLI+CDP）已验；`mano-cua` 已验。  
> 参考库：`/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/`

## 总目标

泽众智管在**菜单 / 开单 / 公式 / 报表列与口径 / 观感**上 1:1 对齐管家婆 iShop，公司可双开→停租。

> 🔴 **【战略级 — 2026-07-27 张总下令】下个月停止租用管家婆，全部过渡到自研泽众ERP。**
> 
> **1:1 精准复制架构、样式、交互——无感切换。团队所有人熟悉后再升级。**
> 
> 现阶段禁止自创功能或优化交互。先一模一样，再想更好。所有 AI 工作围绕对齐管家婆。

停租分数另算：`docs/REPLACE_READY_GATE.md`（真人一周无翻车才 100）。本作战是「长得像、算得准」，不替代真人试用。

## 已拿下的弹药（2026-07-27 刷新）

| 项 | 状态 |
|----|------|
| Vue Router 全表 | **341** 条（`gjp_routes_vue_all.json`），可爬静态路由 **~191**（去 :id 详情/编辑） |
| 参考 Markdown | **179** 页已落盘（2026-07-28 全量爬取完成）；目录 `gjp-learning/crawl4ai/` · 索引 `INDEX.md` / 仓库 `docs/gjp-learning/CRAWL4AI_INDEX.md` |
| 报表深挖（CDP 等表体） | **11 份** `*_deep.md`：销售分析/日报/排行/明细、利润表、资产负债、现金流、客户分析、进货分析、超期应收、**业务员业绩** |
| **沃克对拍审计** | `docs/GJP_PARITY_GAP_AUDIT.md`（10 份 deep vs 泽众现状逐页差距，P0→P3） |
| 关键路由（老板痛点） | 见下表 |
| 泽众已做 | 首页 KPI 对齐经营概况；销售日报/排行/明细独立页；财务三表加厚；销售分析竖排布局 |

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

1. **源码优先（DEC-0011）**：统一走 `erp-clone/` — Render HTML → `page_assets`（fields/components/prompt）→ Vue。**禁止**截图猜布局当主路径。  
2. **先挖后抄**：每页先有参考再改泽众。  
   - **md** = 数据字典（字段名、按钮文案、样例行）  
   - **page_assets** = 长期图纸（HTML/CSS/JSON/prompt）  
   - **html-skeletons** = 抓取暂存，须 `erp_clone_pipeline.py pack` 入库  
3. **投喂优先级**：`page_assets/*/prompt.md` + `fields.json` ≫ outerHTML ≫ deep.md ≫ 普通 md。  
4. **一次一条主线**：本周主线 = **报表 1:1** + Clone Pipeline 日更打包高优页。  
5. **合法路径**：只用老板已登录 CDP / Playwright 同路；禁止打网安类工具。  
6. **改完必推** `zzjt168/ZZERP`。  
7. **Marvis**：日抓 capture+pack；**Cursor**：读 prompt 写 Vue；**Codex**：HTML vs Vue → Clone Accuracy。

### 图纸工具（2026-07-28）

| 脚本 | 作用 |
|------|------|
| `scripts/erp_clone_pipeline.py` | **主入口**：capture / pack / index / accuracy |
| `scripts/gjp_md_to_menu_catalog.py` | ~180 md + Vue 路由 → `MENU_CATALOG.json` |
| `scripts/gjp_capture_page_html.py` | CDP 抓页（pipeline 底层调用） |
| 进度看板 | `erp-clone/PAGE_INDEX.json` · `CLONE_ACCURACY.md` |
| 资料库 | `_系统/gjp-learning/crawl4ai/MENU_CATALOG.json` |
| 仓库摘要 | `docs/gjp-learning/MENU_CATALOG.json` |

```bash
# 1) 刷新菜单 JSON
python3 scripts/gjp_md_to_menu_catalog.py

# 2) 开管家婆专用 Chrome（:9226）→ 登录工作台
bash scripts/gjp_chrome_cdp.sh 9226

# 3) 抓核心页图纸（SingleFile 级：HTML+内联 CSS）
python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226 --batch-priority --mode singlefile
```

说明：`docs/gjp-learning/HTML_SKELETON_CAPTURE.md`  
不碰泽众调试窗（:9222）；管家婆专用 :9226。

## 本周任务板（沃克审计后刷新 · 2026-07-27）

> **差距清单 SSOT**：`docs/GJP_PARITY_GAP_AUDIT.md`（沃克逐页对拍 10 份 deep 文件产出，P0→P3 排序，每条附文件位置+修复建议）

| # | 任务 | 谁 | 验收 | 级别 |
|---|------|----|------|------|
| W1 | 销售分析列补齐（销售金额/退货/应收/回款） | Cursor | 与 `sell_analysis_deep.md` 表头一致 | 已做，待补回款合计 |
| **W1a** | **销售分析缺「客户分类」列** | Cursor | 见 GAP_AUDIT P0 | **P0** |
| W2 | 销售日报列对齐（数量/金额/毛利/应收） | Cursor | 与 `sell_daily_deep.md` 一致 | 已做，待补走势图+合计 |
| **W3** | **利润表改经营情况式（项目编号/名称/上期/本期/结余）** | Cursor | 对照 `profit_statement_deep.md` | **P0** |
| **W3a** | 利润表四卡（利润/收入/成本/费用+环比） | Cursor | 对照 deep | P2 |
| **W6** | **销售排行报表 18 列对齐（品牌/规格/型号/多单位/库存）** | Cursor | 对照 `sell_ranking_deep.md` | **P1** |
| **W7** | 销售分析合计行补「销售回款」 | Cursor | 见 GAP_AUDIT P1 | P1 |
| **W8** | 销售日报走势图+粒度切换+合计行 | Cursor | 对照 deep | P2 |
| **W9** | 补报表入口（业务员业绩/销售利润/销售订单执行/费用/收入） | Cursor | 见 GAP_AUDIT P2 | P2 |
| W4 | 剩余报表路由深挖 + **资产负债表 deep 补挖** | QClaw | 每页一份 `*_deep.md` | P2 |
| W5 | 菜单飞出叶子与 Vue 路由对拍清单 | 双方 | `docs/MENU_L2_L3_GJP_PARITY_*.md` 更新 | P3 |
| **W10** | 商品「更多」下拉人工验证 | 沃克/老板 | 复制/分享/停用/详情/删除五项 | P3 |

## 分工口令

- 老板对 QClaw：「按 `docs/GJP_1TO1_BATTLE_PLAN.md` 深挖下一批报表」
- 老板对 Cursor：「按 `docs/GJP_PARITY_GAP_AUDIT.md` P0 两条先收」
- 老板对 沃克：「跑对拍回归 + 跟进 Cursor 落码后逐条验收」
- 总指挥默认：**Cursor 啊 P0→P2 代码；QClaw 啃 W4 挖页；沃克审计+回归**
