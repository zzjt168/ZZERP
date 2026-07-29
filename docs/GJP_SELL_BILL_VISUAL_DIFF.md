# 销售单列表 · 蓝图 vs ZZERP 视觉差异清单

> 验收时间：2026-07-28 18:50（Asia/Shanghai）  
> 浏览器视口：1440×900（Playwright Chromium）  
> 蓝图：`file:///Users/admin/.qclaw/workspace/gjp-blueprints/sell_bill_list.full.html`（title=`iShop-销售单列表`）  
> ZZERP：`http://127.0.0.1:8765/` → 销售 → 销售单（`#panelDocs` / `docsType=outbound`）  
> 截图目录：`docs/audit-screenshots/`

## 证据文件

| 文件 | 内容 |
|------|------|
| `01_blueprint_sell_bill_list.png` | 蓝图滚动到表头+合计+首行（singlefile CSS 部分降级，见下） |
| `01b_blueprint_sell_bill_cols_right.png` | 蓝图表区横向滚动尝试 |
| `01d_blueprint_body_table.png` | 蓝图 vxe **body 表**整表截图（21 行数据可见） |
| `02_zzerp_sell_bill_list.png` | ZZERP 销售单列表左区 |
| `03_zzerp_sell_bill_cols_right.png` | ZZERP 横向滚到右侧列 |

说明：蓝图 `.full.html` 为 vxe-table 双表（header/body 分离）。离线打开时部分布局 CSS 失效，**视觉截图像素级不完全等于在线管家婆**；列名/行数据以 DOM 抽取为准。

## DOM 列对照（权威）

蓝图 thead（过账人表）：

`单据编号, 备注, 业务日期, 状态, 客户, 业务员, 实际销售数量, 实际销售金额(元), 销售成本(元), 费用(元), 应收金额(元), 收款日期, 本单收款(元), 出库仓库, 整单优惠(元), 毛利(元), 制单日期, 单据来源, 收款账户, 来源单号, 制单人, 过账人, 操作`

ZZERP `#docsTableHead`（本轮实测）：

同序 **齐全**；金额列已带 `(元)`；另有勾选列与 `#` 序号列（蓝图亦有选择列）。

| 验收项 | 结论 | 备注 |
|--------|------|------|
| 模块顺序（工具栏→查询→表→合计→分页） | **一致** | 框架同构 |
| 按钮位置 | **大体一致** | ZZERP 多「批量过账」「列表自定义」；蓝图有「销售单转进货单」ZZERP 未接线（见未完成） |
| 输入框宽度 | **接近** | 搜索框占顶栏主宽 |
| 表格列顺序 | **一致** | DOM 证明 |
| 行高/间距/边框 | **接近，未像素级** | 本轮略收紧 outbound padding |
| 分页器位置 | **一致** | 表下右对齐 |
| 合计栏 | **一致（语义）** | 蓝图「合计」数值行；ZZERP「合计（当前筛选 N 张）」+ 数量/金额/成本/费用等 |
| 横向溢出 | **有横向滚动（预期）** | 列多，与蓝图同需 scroll |
| 按钮可点 | **通过** | 新增/导入/高级查询/批量过账/打印列表/导出/刷新/销售分析均有 handler |
| 假数据写死 | **否** | `GET /api/erp/docs?type=outbound` 真库 |

## 本轮已修（相对审计基线）

| ID | 原差异 | 处置 |
|----|--------|------|
| SB-COL-01 | 缺「单据来源」 | 已加列 + `bill_source` API 富化，默认「手工开单」 |
| SB-COL-02 | 缺「收款账户」 | 已加列；空值显示 `-`（对齐蓝图） |
| SB-COL-03 | 缺「过账人」 | 已加列，取 `confirmed_by`/`poster`；空显示 `-` |
| SB-COL-04 | 金额列无「(元)」 | 默认表头已带 |
| SB-TB-01 | 缺「销售分析」入口 | 销售单列表已显示 `#btnDocsSalesAnalysis` |
| SB-VIS-02 | 操作列密度 | 加 `.docs-ops-cell` 横排 + outbound 行 padding 略收 |

## 第二轮截图复核（2026-07-28 18:55）

Playwright 1440×900，`AI·Codex` 登录后 `openItem(outbound)`：

| 实测 | 值 |
|------|-----|
| 标题 | 销售单列表 |
| 行数 | 50 |
| 表头列数 | 25 |
| 单据来源样例 | 自动转入 |
| 收款账户空值 | `-` |
| 过账人样例 | capability_audit |
| 销售分析钮 | `display:block` |
| `docs-ops-cell` | 有 |
| panel class | `… on docs-type-outbound` |

证据：`02_zzerp_sell_bill_list.png` / `03_zzerp_sell_bill_cols_right.png` / `04_zzerp_sell_bill_round2_right.png`。


## 仍未对齐（诚实清单）

| ID | 类型 | 描述 | 严重度 |
|----|------|------|--------|
| SB-TB-03 | 工具栏 | 蓝图「销售单转进货单」：ZZERP 公司流程是订单转单，**未实现销售单→进货单**，故不放空按钮 | 中（业务口径差） |
| SB-TB-02 | 工具栏 | 「批量操作 / 打印列表」下拉菜单项与蓝图不完全同构 | 中 |
| SB-Q-01 | 查询 | 蓝图来源勾选文案「微商城子订单/微商城订单」已有 DOM；筛选后端映射仍偏粗 | 中 |
| SB-DATA-01 | 数据 | 多数历史单 `settle_account` 为空→显示 `-`（蓝图样例亦多为 `-`） | 低 |
| SB-VIS-01 | 视觉 | 蓝图 singlefile 离线皮肤降级，无法做严格像素 diff；在线管家婆对拍需 Cursor 右侧已登录会话 | 中 |
| SB-UX-01 | 交互 | 「打印物流单」需再验是否出真实面单 | 高（下轮点测） |

## 完成度（本轮修订后）

- 结构/列序：**约 92%**
- 工具栏对位：**约 85%**（扣转进货单业务差）
- 视觉像素：**约 75%**（密度接近，非皮肤级）
- **综合（销售单列表）：约 88%** — 未达「口头宣称 100%」；达「可继续收口」门槛，**未**宣布整页完工。
