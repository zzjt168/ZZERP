# 泽众智管 · UI 设计规范（DESIGN.md）

> **唯一视觉依据**：改任何 UI（列表 / 开单 / 报表壳 / 静态页）前先读本文，严格遵守。禁止自行发挥样式。  
> Token 实现 SSOT：`zezong/static/tokens.css`（变量名必须一致，禁止另造一套命名）。

## 布局铁律

| 项 | 值 |
|---|---|
| 列表主区 | **全宽**：禁止内容卡 `max-width`、禁止白卡片包住表格 |
| 页面左右 padding | `0` 垂直 / 水平 `var(--zz-page-pad-x)` = **16px** |
| 侧栏宽 | 展开 **200px** / 收起 **64px** |
| 顶栏高 | **50px**（`web/` 新版壳以此为准） |
| 侧栏配色 | 深色 `#2b333e`（子菜单底 `#252933`，文字 `#d1d5db`，选中 `--zz-primary`）；`web/` 里为 `--zz-nav-bg` 等壳层变量 |
| 菜单项高 | 一级 `--zz-nav-item-h`（**56px**），二级子项 `--zz-tap-min`（**48px**） |
| 列表表格区 | `flex: 1; overflow: auto`；分页条贴底 sticky |

## 表格密度

| 项 | Token / 值 |
|---|---|
| 行高 | `--row-h: 48px` |
| 表头高 | `--head-h: 44px` |
| 单元格 padding | `--cell-pad: 0 12px` |
| 表头 | sticky `top: 0`，底色 `--zz-head-bg` |
| 左侧冻结 | 最多 **2** 列：复选框 + 单据编号；`position: sticky` + 白底；最右左冻列 `--zz-left-sticky-shadow` |
| 右侧操作列 | **不冻结**：跟表一起横滑（一列一列显示）；禁止 `sticky right` / `--zz-ops-shadow` 叠层以免表头与单元格错位 |
| 横滑容器 | `.table-wrap` / `.ms-docs-table-wrap`：`overflow-x: auto`、`-webkit-overflow-scrolling: touch`、隐藏滚动条；左冻列钉住，操作列随中间列一起滚 |
| 触感 | 见下节「触感（可选参考 HIG）」；行高 ≥ `--row-h`；操作列触控热区仍 ≥ `--zz-tap-min`，但不右钉 |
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
| `--zz-head-bg` | `#fafafa` | 表头底 |
| `--zz-border` | `#e8e8e8` | 边框 |
| `--zz-text` | `#333333` | 正文 |
| `--zz-text-secondary` | `#999999` | 次文 / 表头字 |
| `--zz-row-hover` | `#f5f5f5` | 行悬停 |

### 字号

`--zz-fs-12` / `--zz-fs-13` / `--zz-fs-14` / `--zz-fs-16` → 12 / 13 / 14 / 16px。表体默认 13；表头 / Tag 12。

### 间距

`--zz-space-4` / `8` / `12` / `16` / `24` → 4 / 8 / 12 / 16 / 24px。禁止魔法数字间距。

## 组件约定

| 能力 | 实现 | 规则 |
|---|---|---|
| 密度表 | `window.ErpTable.renderTable`（`zezong/static/erp_table.js`） | 新单据列表优先接此 API，勿手拼 `<tr>` 行高样式 |
| 金额 | `ErpTable.fmtMoney` | 右对齐、千分位 |
| 状态 Tag | `ErpTable.statusTag` | 绿/橙/灰/蓝语义与 tokens 一致 |
| 更多菜单 | `ErpTable.showActionSheet` / `closeActionSheet` | 底部滑出；选项 ≥ `--zz-tap-min`；点遮罩/取消关闭；so/po 列表「更多」已接 |
| 表头排序 | 列 `sortKey` / `sortType` → `renderTable` 出 ↑↓ 钮 | 点击三态升/降/取消；业务侧 `localStorage`（`docsPreferenceStorageKey('sort')`）；so/po 已接 |
| 列配置 | 表头左侧 ⚙（`#docsColGear`）→ `#docsColumnsPanel` | 勾选显隐，存 `hidden-cols`；冻结列（选择/单据编号/操作）不可隐藏 |
| 样式壳 | `zezong/static/erp_table.css` | 列表页用 `#panelDocs.docs-type-*` 密度壳 |
| 按钮 / 输入 | 工具栏控件高度 **32px**，圆角 **≤ 4px**（默认 2px）；侧栏/表格行触控热区走 `--zz-tap-min` | 禁止大圆角胶囊钮 |

已接密度表：`docsType === 'so'`（销售订单）、`docsType === 'po'`（进货订单）。其它单据列表逐页迁入，一次只改一页。

## 响应式：触控优先（Vue `web/`）

**视口 `<1024px` 列表默认「触控表格」（管家婆手机同款：横向左滑、首列组 设置齿轮序号 + 勾选 左冻结），可用列表上方「表格｜卡片」开关切到卡片流（偏好存 `localStorage['zz:list-view']`）；`≥1024px` 保持桌面表格（对标管家婆 B/S，列配置不动）。控件视觉按管家婆实测（按钮 ≈28、正文 14 / 次要 12），热区靠 `::after` 外扩到 `--tap-min`（40），`:active` 反馈、无 hover 依赖；移动端不得推翻宽屏布局。**

| 窄屏新增（`web/`） | 规则 |
|---|---|
| 触控表格 | `AppList` 窄屏默认 `table`：`BaseTable frozen`——首列「齿轮（列配置）+ 序号」40 宽、勾选 40 宽，两列 `fixed=left`；编号列**不再钉住**，随中间列横滑；**操作列右 sticky**（12-13 起，见「12-13 触控 Top5」）；列定义里带 `index: true` 的「序号」列在冻结表里由冻结组代替。行高 / 表头沿用桌面 `--row-h`/`--head-h`（34，实测 35），字 14 |
| 卡片开关 | `AppList` 窄屏顶部 32 高细条：左「左右滑动查看更多列」（12px 次要色）、右「表格｜卡片」；`useListView()` 全局共享；`mode="table"/"card"` 仍可强制 |
| 按钮视觉 28 | `--zz-btn-h`（28×`--zz-size-k`）：`<1024` 的 `.el-button`（非 link）、`.zz-op`、`.zz-batch-btn`、筛选芯片/回显标签视觉高 28；`::after { inset: calc(-1 * max(0px, (var(--tap-min) - 100%) / 2)) }` 把热区外扩到 ≥40，不撑大视觉。横滑容器（`overflow-x:auto`）会裁越界热区，所以 `.lfb-group/.lfb-tags` 上下留 6 内边距。表格行距 35 < 40，相邻行热区咬合（各自覆盖到行边界）。输入框 / 下拉 / 日期仍 `--tap-min`（它们没有伪元素热区） |
| 侧栏弹层 | `<1024` 侧栏抽屉里一级项 40 高（选中：底色加深 + 左红条），点有子项的一级项 → 右侧白卡片弹层（挂 `body`，`z-index:2200`）：红字标题（`crumb`）+ 子项行（视觉 28、行距 6、浅灰底）+ 红色加粗「+ 新增」（有 `quick` 的项）；点外部 / 再点同项 / 选子项关闭；`≥1024` 仍是 `el-menu` 手风琴 |

| 项 | 规则 |
|---|---|
| 组件 | `web/src/components/list/AppList.vue`（`mode=auto` 用 `matchMedia('(min-width: 1024px)')`）；列配置标 `card: 'title' \| 'sub'`，卡片 = 1 标题 + 2 副字段 + 1 状态 Tag（`StatusTag`） |
| 卡片 | 每行一张，高 ≥ 56px（≥ `--zz-tap-min`），间距 `--zz-space-12`，直角 ≤ 4px、1px 边框、无阴影；整卡可点进详情/编辑 |
| 编辑 | 表格与卡片都**禁止单元格内联编辑**；编辑走路由详情（标签页）或弹窗/底部抽屉 |
| 壳层 | `<1024`：侧栏变抽屉（点顶栏菜单钮），控件高度 `--el-component-size` = `--zz-tap-min`，分页钮 ≥ `--zz-tap-min`，弹窗近满屏 |
| 触控 CSS | `touch-action: manipulation`；卡片 `:active` 底 `--zz-tap-active-bg`（`--zz-tap-feedback-ms`）；滚动后 `--zz-scroll-guard-ms` 内忽略点击 |
| 触控 token（US-002） | `web/src/styles/theme.css`：`--tap-min`（44，最小热区）/ `--tap-gap`（8，相邻可点间距）/ `--row-min`（56，列表行最小高）；`--zz-op-min/gap` 指向它们；`--zz-tap-min`（48）为舒适档。select / 输入 / 日期 / 数字框 / 开关在 `<1024` 抬到 `--tap-min`；小图标用 `.zz-hit` 伪元素外扩热区，不改视觉 |
| 多选筛选（US-008/009） | `MultiSelectSheet`：窄屏底部抽屉 / 宽屏右侧抽屉，整行可点（≥ `--row-min`，行距 `--tap-gap`），底栏「已选 N 个」+ 取消 / 确定（确定才生效）；`ListFilterBar` 的 `pickers` 把它挂成标签行里的一个钮，生效后顶部出回显标签、按账号记忆 |
| 摄像头扫码（US-007） | `CameraScanDialog`：`getUserMedia` 后置镜头 + 浏览器原生 `BarcodeDetector`；需 https / localhost，不支持时给原因并引导扫码枪 / 手输 |
| 触控审计 | `cd web && npm run audit:touch`（`web/e2e/touch-audit/`）：390×844 量化 <44 目标 / 间距 <8 / 数字输入缺 `inputmode` / 新建销售单点击数与键盘聚焦数，基线与对比见该目录 JSON |

## 字体大小三档（`--font-base`）

设置页「字体大小」与顶栏「Aa」切换：**标准 14px / 大 16.1px / 特大 18.2px**（倍率 1 / 1.15 / 1.3），存 `localStorage`（`zezong_font_level`），启动时写入 `:root`。

| 规则 | 说明 |
|---|---|
| 唯一写入口 | JS 只写 `:root` 的 `--font-scale` 与 `--font-base`（`web/src/utils/fontScale.js`）；禁止组件内自行改字号或存第二套 |
| 字号一律用 token | `--zz-fs-12/13/14/16` 全部由 `--font-base` 派生（`12/14·base` 等）；**禁止**写死 `font-size: NNpx`（新代码用 `var(--zz-fs-*)`） |
| 尺寸随字号缩放 | `--row-h`（48）/ `--head-h`（44）/ `--zz-nav-item-h` / 顶栏 / 标签栏 / `--zz-side-w` / `--el-component-size` 乘 `--zz-size-k`（= 1 + (倍率−1)×0.6，避免特大档行高膨胀过度） |
| 触控热区不缩 | `--zz-tap-min`（48）不随字号变小；<1024 时 `--el-component-size` 固定为 `--zz-tap-min` |
| Element Plus | `--el-font-size-*` 全部映射到 `--zz-fs-*`；按钮高度写死 32，需 `--el-button-size: var(--el-component-size)` 才会跟随 |

## 列表筛选条 `ListFilterBar`（Vue `web/`）

列表页顶部固定一条（`web/src/components/list/ListFilterBar.vue`），替换各页零散工具栏：

| 项 | 规则 |
|---|---|
| 搜索 | 只有**一个**搜索框，防抖 300ms，回车 / 清除立即查；复用后端 `q`（商品：编号/名称/条码/助记码；订单：单号/客户/备注/仓库/商品）。后端无拼音全文索引，助记码即拼音首字母 |
| 常用筛选 | 日期（今天/近7天/本周/本月/本季/本年/自定义，**点「自定义」弹抽屉选起止，标签行里不放日期控件**，见「P1」）、状态、分类用**标签按钮点选**，再点取消；**禁止下拉框堆叠** |
| 右上快捷 | 「新增 / 导出」图标 + 文字，「扫码」钮紧挨搜索框；扫码 = USB/蓝牙扫码枪输入框聚焦，摄像头入口占位置灰（TODO，不引扫码库） |
| 新增主钮 | 实心 `--zz-danger`（DESIGN 既定「新增主钮红」）白字加粗，宽 ≥120、高 40（宽屏）/ `--zz-tap-min`（窄屏，占一行 2/3 宽）；每页只有一个，导出/扫码是次级钮 |
| 窄屏 | 搜索与按钮各占一行，筛选标签行**横向滑动**；标签与按钮高度 ≥ `--zz-tap-min` |

## 开单页窄屏（`SaleOrderEdit`，<1024）

表头字段单列；商品明细折叠成**可展开卡片**（摘要 ≥ 64px：序号 / 品名 / 数量×单价 / 行金额），默认收起、点一行展开编辑（同时只展开一行，新增行自动展开）；底部**固定栏**放合计 + 按钮，按钮 ≥ `--zz-op-min`（44）、间距 `--zz-op-gap`（8）、文案不带快捷键（`(Esc)`/`(F2)` 去掉，热键仍在，悬停 `title` 提示），栏贴安全区底。数量 / 单价行：`− [输入] +` 步进（44×44，数量 ±1、单价 ±0.1，不低于 0）+ 数量快捷值 `1 / 5 / 10 / 整箱`（整箱 = 商品多单位里名带「箱」的换算率，没有则置灰；只改数量，不动单位 / 金额口径）。新建单草稿自动保存在本机（`zz:order-draft:<类型>:<账号>`，600ms 防抖 / 切后台即存，7 天过期，保存成功 / 放弃后清掉；进页有草稿就恢复并提示「丢弃，重新开单」）。≥1024 仍是原明细表格与键盘跳格。

## 窄屏壳 · 管家婆 iShop 五屏 + 沟通（12-13，Vue `web/`，<1024；≥1024 桌面壳不变）

郑总定：公司人员要习惯管家婆手机端那套。窄屏六个 Tab 根页（首页 / 客户 / 商品 / 报表 / 沟通 / 我的；其余五个对标管家婆，「沟通」是泽众自加）+ 功能分组页**自带页头**（壳层顶栏 / 标签条隐藏，`.zz-content.is-own` 去内边距），其余二级页（列表 / 报表 / 开单）仍是壳层顶栏 + 标签条，顶栏左侧多一个返回钮（≥1024 不显示）。字号 14 / 12，热区 ≥40（按钮视觉 28~36 靠伪元素外扩），**不放大字号**。配置在 `web/src/config/mobile.js`，样式 `web/src/styles/mobile.css`（类名 `m-*`），组件在 `components/mobile/`、`views/mobile/`。

| 屏 | 路由 | 规则 |
|---|---|---|
| 首页 | `/`（窄屏 `MobileHome`） | 搜索（功能下拉 + 搜商品 / 搜客户，带 `?q=` 进列表）+ 扫码 + AI 智管 / 信息；蓝色块「今日实际销售金额」32px 大字（眼睛可隐藏，存本机）+ 应收 / 实际销售数量（**概况接口 `/api/erp/overview`** 的 `sales_today` / `ar_total`）；四宫格 进货 / 销售 / 库存 / 财务 → `/m/group/:id`；快捷功能：行 = 标题 + 「最近进货 / 批发 / 预订：¥」（**单据接口 `/api/erp/docs`** 最近一张非草稿单据合计）+ 右侧红「+」直达开单；「编辑」自选（`MultiSelectSheet`，按账号存本机）。取不到的数不显示，不造数 |
| 客户 | `/customers`、`/suppliers`（`PartnerMobile`） | 页头「批量操作｜客户/供应商分段｜＋新增」；搜索；「分类（`partners.category`）/ 应收（应付）排序高↔低 / 筛选（类型、有欠款）」；汇总条「共 N 个｜应收客户 N｜应收 ¥」；行：头像、名称（客商带标签）、分类、应收红字、打电话（`tel:`）；批量 = 勾选后「导出所选」。**没有批发价等级字段，不显示「xx 批发价」标签** |
| 商品 | `/goods`（`ProductMobile`） | 页头「批量操作｜商品/套餐分段（套餐 → `/goods/combo`）｜＋新增」；搜索 + 扫码 + 详细/紧凑布局；「分类 / 仓库 / 库存数量排序 / 筛选（含停用）」；汇总「库存总数量｜库存总金额（无成本权限不显示）」；行：缩略占位、`[编码]名称`、性质、零售 / 批发价、库存（含箱盘拆分，如 `1,503,000PCS(38箱)`）、品牌、规格、型号，右上「…」→ 详情 / 编辑 / 删除。后端 `GET /api/erp/products` 新增只读参数 `warehouse`、`order=stock_desc|stock_asc`、响应 `stock_value`（老后端没有 `stock_value` 时前端本页本地排序、隐藏仓库筛选） |
| 报表中心 | `/reports`（`MobileReportCenter`） | 经营概况 / 进货 / 销售 / 库存 / 财务分组（灰带），行 = 图标 + 标题 + 一句说明 + 右箭头，进现有报表页；项取自岗位裁剪后的菜单，无权限的不出现；末尾「全部报表」→ `/m/group/reports` |
| 我的 | `/me`（`MobileMe`） | 企业名（概况接口 `company`）+「当前企业」；泽众信息卡（账号 / 部门，替代管家婆订阅卡，不编套餐 / 到期日）；入口列表：员工账号/权限（需权限）、基础档案、系统设置、字体与账号安全（`/settings`）、帮助中心、AI 智管、服务；退出登录 |
| 沟通 | `/chat`（`ChatHome`）、`/chat/report`（`ChatReport`）、`/chat/dm/:peer`（`ChatRoom`） | 轻量 IM，**不做语音 / 视频，不引 Java IM 栈**：数据在泽众 SQLite（`_系统/zezong_chat.db` + `zezong_chat_files/`，不在推库三件套里，部署不会冲掉），后端 `zezong/work_chat.py`，接口 `/api/chat/*`（登录会话鉴权，不碰管家婆）。首页：置顶「今日汇报」+ 同事列表（登录名册，不含自己和 AI· / Local· 账号；按最近会话排序、未读红点）。「今日汇报」频道：每人当天可发多条文字 + 图，可见范围「全员 / 本部门」（高管 / 审计管理员全可见，本人永远可见），日期条可翻前几天（补报写 `date`）。私信：文字 + 图，仅双方可见（总经理也看不到）。气泡微信式（自己靠右绿底 `#95ec69`、别人靠左白底，相隔 ≥5 分钟插时间条）；图发送前前端压到长边 ≤1600、JPEG 0.82，后端按文件头校验 JPG / PNG / GIF / WebP、单张 ≤6MB、一次 ≤6 张，文字 ≤4000；图片 `<img>` 走 `?token=` 并校验可见性。首版 **短轮询**：房间 3 秒、汇报 5 秒、会话列表 15 秒、底栏红点 30 秒（页面在后台暂停），WebSocket 后置。进房间 / 汇报频道时底栏隐藏（路由 `meta.hideTabs`，自带输入条）；底栏「沟通」右上角红点 = 未读汇报 + 私信总数 |
| 功能分组页 | `/m/group/:id`（`MobileGroup`） | 菜单某一组的全部项（按列分段），带「＋ 新增」的项右侧红「+」；底部 Tab 高亮：进货 / 销售 / 库存 / 财务 → 首页，报表 → 报表，档案 / 设置 / 服务 → 我的 |

## 12-13 触控 Top5（Vue `web/`，<1024；≥1024 不回退）

按外部复核（开单主链路 ≈82 / 列表 72 / PWA·底部壳 25）的性价比 5 条 + 2 风险做；原则是「做得比管家婆好的保持，不追求 100% 像」。

| 项 | 规则 |
|---|---|
| 整行可点 + 操作列 sticky | 列表单击行进详情（勾选格 / 操作列例外）。操作列（`locked: 'right'`）窄屏也右 sticky（`BaseTable.fixedOf`）；≥768 平板内联块状钮；**<768 手机**只留一个 44×44「操作」钮，点开底部面板（`RowActionSheet`，渲染同一份 `col-ops` 插槽，钮通栏 ≥44、间距 8，点任一可用钮自动收起）。由 `AppList` 的 `opsMode()` 决定（`inline | sticky | sheet`） |
| 行内操作按钮化 | `.zz-op` <1024：有背景块（`plain` 浅底 + 边框）、≥44×44、间距 ≥8；`--zz-op-min:44px` / `--zz-op-gap:8px` 脱钩于 `--tap-min/--tap-gap`（其余控件仍 40/6）。**例外**：手机横屏（视口高 ≤520）表格内的 `.zz-op` 视觉回 28 + `::after` 外扩热区到 44（否则整屏只剩 2 行，沿用「横屏 ≥5 行」条款）；卡片 / 面板里的不受影响。窄屏表格行高因此随操作列 ≥44（e2e 已改） |
| 保存栏 | 见「开单页窄屏」。表单弹窗（`.zz-dlg`）底部钮 <1024 通栏等分、≥44、间距 8 |
| 底部 Tab + 添加到主屏幕 | `BottomTabBar`（<1024）：**首页 / 客户 / 商品 / 报表 / 沟通 / 我的**（12-13 起对标管家婆 iShop，「沟通」为泽众自加，见下节「窄屏壳」；原「工作台 / 开单 / 查库存 / 我的」作废），放 `.zz-main` 末尾不盖内容，贴安全区；全屏编辑页（路由 cacheName 以 `Edit` 结尾）与手机横屏隐藏。`A2hsGuide`：工作台顶部横幅（「知道了」后 14 天不再弹）+「我的」页常驻说明；iOS 三步手动（分享 → 添加到主屏幕），Android 接 `beforeinstallprompt` 给一键钮；已 standalone 不显示。`web/index.html` 补了 viewport-fit / apple-mobile-web-app-* / manifest（`web/public/manifest.webmanifest`，随 `/web/` 挂载） |
| 步进与快捷值 | 见「开单页窄屏」 |
| 会话 | 服务端 `zezong/session_store.py`：登录会话原先是进程内存 dict、无 TTL，**进程一重启（部署 / systemctl restart / 推库停服 / 崩溃拉起）全员 401 掉登录**；现改为滑动续期（空闲 7 天，自创建最长 30 天，`ZZERP_SESSION_IDLE_SEC/MAX_SEC` 可调）+ 落盘 `data/zz_sessions.local.json`（0600、已被 `*.local.json` 忽略，`ZZERP_SESSION_FILE` 可改路径），重启后读回。前端 401 仍清本地会话并带 redirect 跳登录；新建单草稿在本机，掉线不丢 |
| 对手品牌 | 商品列表名称旁 / 卡片 Tag / 详情「来源」/ 只读提示 / 分类树脚注不再显示「管家婆」：同步档案显示「同步」（卡片 Tag）、「同步档案（ID）」（详情）、「同步档案，只读」；自建显示「自建」。数据字段（`source: 'gjp'`、`gjpId`）保留不动 |

## 触感（可选参考 HIG；只补可点性与反馈，不抄营销风）

**泽众智管以本仓 DESIGN 密度与自家产品决策为先**：不强制套用苹果标准。下表是郑总已定案的触感条款（热区、反馈等），Apple HIG 仅作可选参考。ERP 视觉以本文其余章节 + `tokens.css` 为准；管家婆是其他公司产品，仅作外部对标参考。禁止把壳改成苹果营销页（大圆角、大阴影、渐变 hero、`max-width` 卡片回潮）。

| 硬条款 | Token / 落地 |
|---|---|
| 可点热区 | ≥ `--zz-tap-min`（**48×48**；已定案，无需再对照 HIG 44） |
| 侧栏菜单项 | 高度 ≥ `--zz-nav-item-h`（48～60，默认 56） |
| 无廉价灰闪 | 全局 `-webkit-tap-highlight-color: transparent` |
| 按下反馈 | 可点控件 `:active` 在 `--zz-tap-feedback-ms`（100ms）内变底色；操作钮可 `scale(0.97)` |
| 连点不缩放 | `html { touch-action: manipulation }` |
| 惯性滚动 | 列表横滑容器原生 `overflow` + `-webkit-overflow-scrolling: touch`；**禁止**引入 Hammer.js / touch-scroll / tappable / ag-grid / Bootstrap |
| 冻结列 | 左最多 2（复选+单号）；Vue `web/` 操作列右 sticky（见下「P0 触控热区」）；旧壳 so/po 另有规则 |
| 整行进详情 | 单据列表行整行可点开详情；操作钮 / 复选 / 链接 `stopPropagation` |
| 滚动防误点 | 表格宿主滚动后 `--zz-scroll-guard-ms` 内忽略行点击 |
| 键盘适配 | 搜索框 `type="search"`；数量/金额等用 `inputmode`（`numeric` / `decimal`） |

## P0 触控热区（Vue `web/` 列表：商品 / 销售订单）

对标管家婆 B/S 的单手可操作要求。数值：操作钮 / 批量条钮 ≥ **44×44**（`--zz-op-min`，间距 `--zz-op-gap` 8）；整格 / 整卡点击区 ≥ 44。

| 项 | 规则 |
|---|---|
| 整行可点 | 表格行 `cursor:pointer`、卡片整卡可点，进详情 / 编辑；勾选格、行内按钮、`.col-ops` 内一切点击 `stopPropagation`（AppList 统一判断，页面只需给操作列 `className: 'col-ops'`） |
| 操作列 | 表格最右列 `locked: 'right'` → `el-table-column fixed="right"`（sticky）；**`th`/`td` 同宽（显式 width，当前 240）**，横滚后操作钮始终可见且不挤偏中间列；左固定仍限「勾选 + 单号」最多两列 |
| 行内操作钮 | 全局类 `.zz-op`（`<el-button class="zz-op" plain type="primary\|danger">`）：浅底 + 边框块状钮、≥44×44、间距 8；**禁止** `link` 纯文字小钮；窄屏卡片底栏复用同一份 `col-ops` 插槽，按钮等分整行 |
| 勾选热区 | 勾选列 56 宽，整格（含空白处）点击切换；卡片形态：**长按 450ms 进多选**（移动 >10px 取消），多选时每张卡左侧 48 宽勾选区、点卡切换、顶部批量条（已选 N 项 / 全选 / 取消 + `#batch` 插槽放批量按钮，销售订单已接「导出所选」） |
| 输入键盘 | 数量 / 金额 `el-input-number` 一律 `inputmode="decimal"`；搜索框 `type="search"` |
| 分页 | （P1 已改）窄屏用「加载更多」，页码与跳转输入仅宽屏，见「P1」 |
| 分类树多选 | 商品页左树带复选框（`check-strictly`，后端本就按「含子树」过滤）；后端 `/api/erp/products` 只认单个 `category_id`，勾选 ≥2 个分类时**前端对每个分类各取全量后按商品 id 求并集再本地分页**（≤1 个仍走后端分页）；点「全部商品」/树节点名清空勾选 |

## P1 压层级与密度（Vue `web/`：首页 / 侧栏 / 筛选 / 分页）

目标：高频动作少跳一层、小目标不误触、筛选不用重选。热区数值沿用 P0（`--zz-op-min` 44、`--zz-tap-min` 48）。

| 项 | 规则 |
|---|---|
| 一级直达创建 | 侧栏高频二级项（商品、销售订单）右侧挂「+」（`.zz-menu-plus`，48×48，点它**不触发**菜单项跳转；窄屏点后自动收起抽屉）。目标/权限在 `config/menu.js` 的 `quick` 里配，侧栏与首页共用；无权限不显示。「客户」目前是占位页，没有新增入口，页面上线后再给 `quick` |
| 首页工作台 | 首页是模块卡片：「销售订单」「商品」各一个实心红「新增」主钮（高 ≥44，窄屏 48）直接进开单 / 弹新增商品，旁边次级钮「查看列表」。无权限置灰 + tooltip。商品新增走 `/goods?add=1`，页面消费后立即去掉参数，不留在 URL |
| 二级菜单 | 子菜单项高 **48**（≥44）、项间距 **8**（≥6）、左右各留 8 成圆角块；一级分组之间一条分隔线，当前项仍用 `--zz-primary` 底 |
| 标签页关闭 | 「×」是整块 **44×44** 按钮（紧贴标签右缘，图标仍小）；标签高 = `max(--zz-tabs-h, 44px)`（`--zz-tab-h`），宽屏标签条因此比旧 36 略高 |
| 筛选记忆 | 商品、销售订单列表把筛选存 `localStorage`，键 `zz.web.listFilter.v1:<账号>:<页面>`（按账号隔离，清空即删键），进页自动套用：销售订单 = 日期 + 状态 + 自定义区间；商品 = 勾选的分类 + 点选的节点。关键词**不记**（容易忘了清、以为没数据）。预设日期存的是「本年」这类名字，隔天打开按当天重算 |
| 回显标签 | 筛选条下方「已筛选」一行：`[日期：本年 ×] [状态：草稿 ×]`，**点标签清除该项**，≥2 个时多一个「清空」。窄屏高 ≥48、可横滑。自定义区间显示「起 ~ 止」 |
| 自定义时间 | 点「自定义」→ 抽屉（窄屏自底滑出 340、宽屏自右 360），两个原生 `type=date` 输入（高 48，手机直接弹系统日期轮）；「确定」仅在起止齐全且起≤止时可点，「取消」不改筛选；再点「自定义」带出已选区间。不跳二级页 |
| 分页 | **窄屏**：列表底部通栏「加载更多（已显示 / 共 N）」（高 48），追加不替换（商品服务端分页逐页追加并按 id 去重；销售订单前端每次多露 20 张），载完显示「已显示全部 N 条」，页码与跳转输入都不出现。**宽屏（≥1024）不退化**：页码 + 每页条数 + 跳转输入照旧 |

## 禁止

- 硬编码色值 / 行高（必须走 `tokens.css` 变量）
- 列表区 `max-width`、白卡片圆角大阴影包表格
- 大圆角（>4px）、多层阴影、渐变背景当主视觉
- 斑马纹默认开启（仅 hover 行底）
- 为「好看」加宽行高、砍列；旧壳 so/po 的操作列不右钉；`web/` 新版窄屏表格 / 宽屏表格的操作列按「12-13 触控 Top5」右 sticky（th/td 同宽，已有 e2e 守对齐）
- 为触感引入第三方手势/表格组件库（原生 sticky + overflow 已是路线）
- 明文密钥 / Token / 密码进本文件或静态资源

## 改 UI 检查清单

1. 已读本文件 + 对照 `tokens.css` 变量名  
2. 列表：全宽、48/44、sticky 表头+左（复选/单号）、操作列随表横滑、横滑惯性、ellipsis+title  
3. 触感：热区 ≥48、`:active` 反馈、无灰闪、`touch-action`、滚动防误点、整行可进详情  
4. 复用 `renderTable` / `fmtMoney` / `statusTag`  
5. 静态改完 bump `gjp_web.html` 里 `?v=`  
6. 双端上映（本机 :8765 + 线上），勿把密码写进 git  

## 参考（仅密度 / 表格条款）

摘自 [awesome-design-md](https://github.com/VoltAgent/awesome-design-md) 与公开企业后台模式，**只取 ERP 表格密度，不抄营销风**：

- **Ant Design Table**：企业中后台默认字号 14px 量级、信息优先；行悬停高亮、**不做默认斑马纹**；表头与操作列可固定；`size="small"` 用于更高密度列表。  
- **Stripe Dashboard 数据面**：金额/数字用 **tabular figures**（`font-variant-numeric: tabular-nums` / `tnum`）；仪表盘区比营销页更紧（控件与行距收束）；分隔用细线而非厚卡片。  

本仓库落地时以本文表格密度表与 `tokens.css` 为准；参考仅解释「为何 48px / sticky / 无卡片」。

## 数字大脑 / Apple HIG（可选参考，非强制）

全局规则见根目录 [`DIGITAL_BRAIN_RULES.md`](DIGITAL_BRAIN_RULES.md)。对泽众智管（自家产品；`web/` 新壳与 `gjp_web` / `ErpTable` 旧壳均为内部壳）：**本文密度与自家产品决策优先；Apple HIG 可选参考、非强制；管家婆仅作外部对标参考，不可写成强制规范**；字体、配色、深色模式等待郑总另行指示，未指示前不自动按 apple-design-skill 改。

- **不推翻本文已定决策**：全宽列表、48/44 密度、左冻最多 2 列、操作列不右钉、`ErpTable.renderTable` / `fmtMoney` / `statusTag`、圆角 ≤4px、无默认斑马纹。
- **HIG 仅可选参考**（郑总明确要求时才做）：正文/辅助字号、WCAG AA、8px 网格、亮/暗变量、软阴影等，不作为验收或改 UI 的前置条件。
- 与现有 token（如表体 13px、仅亮色）有差距时不视为缺陷；如需调整，须郑总点头后单开 PR，勿在业务改动里顺手改表样式。
