# 管家婆 iShop 蓝图 → ZZERP 页面复刻审计

> 审计时间：2026-07-28 18:50（Asia/Shanghai）· 销售单已做编码+截图第二轮  
> 蓝图入口：`/Users/admin/.qclaw/workspace/gjp-blueprints/index.html`  
> 蓝图形态：**11 个 `.full.html` singlefile 捕获**（CSS/图片全内联，无外部 CSS/JS 文件引用）  
> ZZERP 实现仓库：`/Users/admin/AI_Workspace/zezong-zhiguan`（正式产品壳）  
> 资料库：`/Users/admin/ai-hq/泽众人效管理系统`（**数据枢纽 / 手册副本，不是独立前端工程**）  
> 正式运行地址：`http://127.0.0.1:8765/`（`zezong/seal_mobile_server.py` 托管 `static/gjp_web.html`）

## 0. 架构澄清（验收前提）

| 误解 | 事实 |
|------|------|
| 「不要改 gjp_web.html，要改另一套组件」 | 当前 ZZERP **没有**独立 Vue/React 销售单路由。正式业务 UI = **单页壳** `zezong/static/gjp_web.html` + `gjp_web.css` + `erp_api.py` / `erp_store.py` |
| 「泽众人效管理系统是目标前端」 | 该目录是 **data_hub**（库、手册、汇报），不是可部署的第二套 ERP 前端 |
| 「erp-clone/generated 算正式页」 | 那是 Clone 流水线草稿，**未挂到 :8765 路由**，不能冒充产品 |

本审计对照的是：**蓝图 HTML ↔ 正式壳 panelDocs / panelHome / panelOverview / panelReport 等已接线页面**。  
「完成复刻」= 进入正式壳 + 真实 `/api/erp/*`，不是另起静态演示页，也不是 iframe 嵌蓝图。

---

## 1. 蓝图总表（11 页）

| # | 蓝图名称 | 蓝图 HTML | 内联图 | ZZERP 对应表面 | 路由/入口 | 列/结构粗匹配 | 建议优先级 |
|---|----------|-----------|--------|----------------|-----------|---------------|------------|
| 1 | 销售单 | `sell_bill_list.full.html` | 93 | `panelDocs` `docsType=outbound` | 销售 → 销售单 | **列齐 ~100% / 综合 ~88%** | **P0 本轮收口中** |
| 2 | 进货单 | `purchase_bill_list.full.html` | 87 | `panelDocs` `inbound` | 进货 → 进货单 | ~83% | P1 |
| 3 | 收款单 | `received_list.full.html` | 87 | `panelDocs` `receipt` | 财务 → 收款单 | ~60%（缺分摊明细列） | P1 |
| 4 | 付款单 | `payment_list.full.html` | 84 | `panelDocs` `payment` | 财务 → 付款单 | ~60% | P1 |
| 5 | 业务概况 | `businessOverview.full.html` | 95 | `panelOverview` | 概况 | 结构级（KPI 卡）非表列 | P1 |
| 6 | 工作台 | `workSpace.full.html` | 102 | `panelHome` | 我的工作台 | 结构级 | P2 |
| 7 | 销售订单 | `sell_order_list.full.html` | 93 | `panelDocs` `so` | 销售 → 销售订单 | ~84% | P2 |
| 8 | 采购订单 | `purchase_order_list.full.html` | 88 | `panelDocs` `po` | 进货 → 进货订单 | ~84% | P2 |
| 9 | 商品列表 | `goods_list.full.html` | 18 | `panelGoods` | 商品信息 | 需二次 DOM 抽列 | P2 |
| 10 | 销售分析 | `sell_analysis_deep.full.html` | 83 | `panelReport` analysis | 销售分析 | 报表壳已有，深维差 | P3 |
| 11 | 业务员业绩 | `salesperson_performance_deep.full.html` | 78 | `biz-report` / operators | 业务员相关报表 | 未 1:1 | P3 |

资产机器可读清单：`docs/GJP_BLUEPRINT_ASSETS.json`。

---

## 2. 逐页面对照

### 2.1 销售单（P0）

| 项 | 蓝图 | ZZERP 正式壳 | 差异结论 |
|----|------|--------------|----------|
| 蓝图页面名称 | 销售单 / iShop-销售单列表 | 销售单列表（`docsLabel`） | 名称对齐 |
| 蓝图 HTML | `…/sell_bill_list.full.html` | — | singlefile |
| ZZERP 对应 | — | `gjp_web.html` `#panelDocs` + `loadDocs()` when `docsType==='outbound'`；数据 `GET /api/erp/docs?type=outbound` | **真实列表，非演示** |
| 页面结构 | 顶栏工具 → 高级查询折叠 → 表 → 底部分页/合计 | 同构：`docsToolbarMain` → `docsAdvPanel` → `#docsTable` → 分页条 | 框架已对齐 |
| 顶部工具栏 | ＋新增销售单、单据导入、高级查询、批量操作、打印物流单、打印列表、导出列表、销售单转进货单、刷新、销售分析 | 有：新增/导入/高级查询/批量过账/物流/打印列表/导出/刷新/**销售分析**；**无「销售单转进货单」**（泽众流程走订单转单，刻意不放空钮） | 工具栏约 **85%** |
| 查询条件 | 业务/过账/最后修改/制单日期；客户；出库仓；商品；业务员；商品备注；单据备注；状态（草稿/已过账/已结算/已红冲/超期）；来源（手工/微商城子订单/微商城订单）；分摊；筛选/重置 | `docsAdvPanel` 已含日期/往来/仓/商品/业务员/备注/状态/来源/超期/最迟还款；来源勾选对 outbound 显示子订单档 | 查询约 **88%** |
| 表格字段 | 见蓝图 22 业务列 + 操作 | **同序齐全**（含单据来源/收款账户/过账人）；金额列带 `(元)`；空账户/过账人显示 `-` | 列对齐约 **100%** |
| 按钮 | 行：收款/打印/更多；顶：见上 | 行：`buildBillOpsHtml`；顶栏如上 | 行操作约 **90%** |
| 弹窗 | 列表自定义、导出、批量确认等 | 列表自定义面板 + 导出 CSV + 批量过账 | 弹窗约 **75%** |
| 分页 | 条/页、页码、前往页、合计行 | `docsPageSize` + 首末上下页 + `docsTableFoot` 合计 | 分页约 **90%** |
| 状态提示 | 颜色状态字 + 超期说明 | `statusText`/`statusCls` + 超期勾选 | 约 **85%** |
| 交互 | 单号进详情、批量、导入、转单、物流打印 | 真 API；物流打印待点测 | 核心交互有 |
| **当前完成度** | — | — | **综合约 88%**（详见 `GJP_SELL_BILL_VISUAL_DIFF.md`；禁止称「已抄完」） |
| 缺失功能 | — | ①销售单转进货单（业务口径）②批量/打印下拉同构 ③物流打印实单点测 ④像素级皮肤 | — |
| 建议优先级 | — | **下一轮仍只建议：销售单收口到 ≥90% 后再开进货单** | — |

### 2.2 进货单

| 项 | 内容 |
|----|------|
| 蓝图 | `purchase_bill_list.full.html` |
| ZZERP | `panelDocs` `inbound`；列偏「业务日期/备注/单号/状态/供应商/数量金额/付款日期/操作」 |
| 结构差异 | 蓝图列更宽（成本/费用等）；ZZERP 列更短 |
| 完成度 | **约 70%** |
| 缺失 | 多数字段与顶栏「导入」策略（ZZERP 刻意隐藏进货导入） |
| 优先级 | P1（销售单收口后再做） |

### 2.3 收款单 / 付款单

| 项 | 收款单 | 付款单 |
|----|--------|--------|
| 蓝图 | `received_list.full.html` | `payment_list.full.html` |
| ZZERP | `receipt` 列表 | `payment` 列表 |
| 关键差异 | 蓝图有结算分摊明细列（期初应收、结算类型、分摊…） | 对称应付侧 |
| 完成度 | **约 55–60%** | **约 55–60%** |
| 缺失 | 核销分摊表、多账户细节 UI | 同左 |
| 优先级 | P1 | P1 |

### 2.4 业务概况

| 项 | 内容 |
|----|------|
| 蓝图 | `businessOverview.full.html`（卡片/趋势，非单据表） |
| ZZERP | `panelOverview` + `gjp_kpi.py` |
| 差异 | KPI 口径已对拍过手册；布局模块顺序/图表密度仍需 DOM 级 diff |
| 完成度 | **功能口径 ~80%，视觉 1:1 ~55%** |
| 优先级 | P1（销售单后） |

### 2.5 工作台

| 项 | 内容 |
|----|------|
| 蓝图 | `workSpace.full.html` |
| ZZERP | `panelHome` 常用功能 / 审核中心 / 实时概况 / 我的单据 |
| 完成度 | **约 65%** |
| 优先级 | P2 |

### 2.6 销售订单 / 采购订单

| 项 | 销售订单 | 采购订单 |
|----|----------|----------|
| ZZERP | `so` | `po` |
| 完成度 | ~75% | ~75% |
| 优先级 | P2 | P2 |

### 2.7 商品列表 / 销售分析 / 业务员业绩

| 页 | 完成度 | 说明 |
|----|--------|------|
| 商品列表 | ~60% | 档案页，列与筛选待 DOM 深抽 |
| 销售分析 | ~50% | 有分析壳与多维，未证蓝图深页全控件 |
| 业务员业绩 | ~40% | 报表入口分散，未 1:1 |

---

## 3. 「11 页是否已完整迁移」结论

**否。** 没有任何证据表明 11 个蓝图页已完整迁入 ZZERP。  
当前状态是：**同一 SPA 壳内多业务列表/报表已接线**，与蓝图存在不同程度缺口；**不得**用「亮点已抄进」替代本表。

---

## 4. 本轮工程约束（已执行）

1. 先审计、后改代码（本文 + `GJP_BLUEPRINT_ASSETS.json` 为门禁）。  
2. 下一编码回合 **只允许销售单列表/相关 API 字段** 补齐，禁止同时改收款/付款/概况。  
3. 验收必须蓝图截图 + ZZERP 截图 + 差异清单。  
4. 禁止 iframe 嵌蓝图；禁止静态 HTML 冒充正式页。

---

## 5. 销售单差异清单

权威视觉差异表见 **`docs/GJP_SELL_BILL_VISUAL_DIFF.md`**（含截图路径与已修/未修 ID）。

基线已关闭：SB-COL-01/02/03/04、SB-TB-01。  
仍开：SB-TB-02/03、SB-Q-01、SB-UX-01、SB-VIS-01。

---

## 6. 下一轮只建议一个页面

**仍只建议：销售单列表** — 把综合完成度从 ~88% 收到 ≥90%（优先：物流打印点测 + 批量/打印下拉同构）。  
**不要**同时开进货单/收付款/概况。
