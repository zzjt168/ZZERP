# 泽众智管 · UI 设计规范（DESIGN.md）

> **唯一视觉依据**：改任何 UI（列表 / 开单 / 报表壳 / 静态页）前先读本文，严格遵守。禁止自行发挥样式。  
> Token 实现 SSOT：`zezong/static/tokens.css`（变量名必须一致，禁止另造一套命名）。

## 布局铁律

| 项 | 值 |
|---|---|
| 列表主区 | **全宽**：禁止内容卡 `max-width`、禁止白卡片包住表格 |
| 页面左右 padding | `0` 垂直 / 水平 `var(--zz-page-pad-x)` = **16px** |
| 侧栏宽 | 展开 **200px** / 收起 **64px** |
| 顶栏高 | **56px** |
| 列表表格区 | `flex: 1; overflow: auto`；分页条贴底 sticky |

## 表格密度

| 项 | Token / 值 |
|---|---|
| 行高 | `--row-h: 48px` |
| 表头高 | `--head-h: 44px` |
| 单元格 padding | `--cell-pad: 0 12px` |
| 表头 | sticky `top: 0`，底色 `--zz-head-bg` |
| 左侧冻结 | 最多 **2** 列：复选框 + 单据编号；`position: sticky` + `var(--zz-surface)`；最右左冻列 `--zz-left-sticky-shadow` |
| 右侧操作列 | sticky `right: 0` + `var(--zz-surface)`；中间仍可横滑时用 `--zz-ops-shadow` 渐隐提示 |
| 横滑容器 | `.table-wrap` / `.ms-docs-table-wrap`：`overflow-x: auto`、`-webkit-overflow-scrolling: touch`、隐藏滚动条；**禁止**整表把冻结列一起滚走 |
| 触感 | 可点 ≥ `--zz-tap-min`（44px）；`html { touch-action: manipulation }`；按钮 `:active` 背景 + `scale(0.97)`；行高 ≥ `--row-h` |
| 首屏 | 桌面可视区 **≥ 8 行** 数据行 |
| 长文案 | `ellipsis` + `title` 悬停全文 |
| 数字 | 右对齐；金额用 `fmtMoney`（千分位、2 位小数） |
| 状态 | 用 `statusTag`，禁止纯文字堆状态 |

## 颜色 / 字号 / 间距（与 tokens.css 对齐）

### 色

| Token | 值 | 用途 |
|---|---|---|
| `--zz-primary` | `#1890ff` | 链接、主操作强调 |
| `--zz-danger` | `#ff4d4f` | 危险 / 新增主钮红 |
| `--zz-success-bg` / `--zz-success-text` | `#e8f8ee` / `#00b578` | 已完成等 |
| `--zz-warn-bg` / `--zz-warn-text` | `#fff7e6` / `#fa8c16` | 已过账等 |
| `--zz-info-bg` / `--zz-info-text` | `#e6f4ff` / `#1677ff` | 待审核等 |
| `--zz-muted-bg` / `--zz-muted-text` | `#f5f5f5` / `#8c8c8c` | 草稿等 |
| `--zz-page-bg` | `#f0f2f5` | 页面底 |
| `--zz-surface` | `#ffffff` | 表体 / 冻结列底（禁硬编码 `#fff`） |
| `--zz-head-bg` | `#fafafa` | 表头底 |
| `--zz-border` | `#e8e8e8` | 边框 |
| `--zz-text` | `#333333` | 正文 |
| `--zz-text-secondary` | `#6b6b6b` | 次文 / 表头字（WCAG AA；勿回退 `#999`） |
| `--zz-row-hover` | `#f5f5f5` | 行悬停 |

暗色：`tokens.css` 经 `prefers-color-scheme: dark` 与 `:root[data-theme="dark"]` 覆写上述表面/文字 token；亮色强制可用 `data-theme="light"`。

### 字号

`--zz-fs-12` / `--zz-fs-13` / `--zz-fs-14` / `--zz-fs-16` → 12 / 13 / 14 / 16px。表体默认 **14**（HIG 正文下限）；表头 / Tag 12；`--zz-fs-13` 仅兼容旧引用。

### 间距

`--zz-space-4` / `8` / `12` / `16` / `24` → 4 / 8 / 12 / 16 / 24px。禁止魔法数字间距。

## 组件约定

| 能力 | 实现 | 规则 |
|---|---|---|
| 密度表 | `window.ErpTable.renderTable`（`zezong/static/erp_table.js`） | 新单据列表优先接此 API，勿手拼 `<tr>` 行高样式 |
| 金额 | `ErpTable.fmtMoney` | 右对齐、千分位 |
| 状态 Tag | `ErpTable.statusTag` | 绿/橙/灰/蓝语义与 tokens 一致 |
| 样式壳 | `zezong/static/erp_table.css` | 列表页用 `#panelDocs.docs-type-*` 密度壳 |
| 按钮 / 输入 | 高度 **32px**，圆角 **≤ 4px**（默认 2px） | 禁止大圆角胶囊钮 |

已接密度表：`docsType === 'so'`（销售订单）、`docsType === 'po'`（进货订单）。其它单据列表逐页迁入，一次只改一页。

## 禁止

- 硬编码色值 / 行高（必须走 `tokens.css` 变量）
- 列表区 `max-width`、白卡片圆角大阴影包表格
- 大圆角（>4px）、多层阴影、渐变背景当主视觉
- 斑马纹默认开启（仅 hover 行底）
- 为「好看」加宽行高、砍列、把操作列滚出视口
- 明文密钥 / Token / 密码进本文件或静态资源

## 改 UI 检查清单

1. 已读本文件 + 对照 `tokens.css` 变量名  
2. 列表：全宽、48/44、sticky 表头+左（复选/单号）+右操作列、横滑惯性、ellipsis+title  
3. 复用 `renderTable` / `fmtMoney` / `statusTag`  
4. 静态改完 bump `gjp_web.html` 里 `?v=`  
5. 双端上映（本机 :8765 + 线上），勿把密码写进 git  

## 参考（仅密度 / 表格条款）

摘自 [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) 与公开企业后台模式，**只取 ERP 表格密度，不抄营销风**：

- **Ant Design Table**：企业中后台默认字号 14px 量级、信息优先；行悬停高亮、**不做默认斑马纹**；表头与操作列可固定；`size="small"` 用于更高密度列表。  
- **Stripe Dashboard 数据面**：金额/数字用 **tabular figures**（`font-variant-numeric: tabular-nums` / `tnum`）；仪表盘区比营销页更紧（控件与行距收束）；分隔用细线而非厚卡片。  

本仓库落地时以本文表格密度表与 `tokens.css` 为准；参考仅解释「为何 48px / sticky / 无卡片」。

## 数字大脑 / Apple HIG 对齐

全局规则见根目录 [`DIGITAL_BRAIN_RULES.md`](DIGITAL_BRAIN_RULES.md)（人格镜像 + apple-design-skill）。

- **不推翻本文已定决策**：全宽列表、48/44 密度、左冻最多 2 列、右操作列 sticky、`ErpTable.renderTable` / `fmtMoney` / `statusTag`、圆角 ≤4px、无默认斑马纹。
- **HIG 叠加校验**：正文 ≥14px、辅助 ≥12px、WCAG AA、8px 间距网格、亮/暗变量、软阴影。
- ErpTable 已对齐项：表体 `--zz-fs-14`、次文 `#6b6b6b`、亮/暗 token、冻结列 `--zz-surface`（勿再硬编码 `#fff`）。未改：`ErpTable` JS API、48/44 密度、冻结列行为。
