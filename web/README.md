# web/ — 泽众智管 Vue 新版（Phase 1 脚手架）

Vite + Vue 3 + vue-router + pinia + axios + Element Plus（unplugin 按需引入）。已有登录页与 Layout 壳层（侧栏 / 顶栏 / 标签页），业务页面均为占位，尚未迁移。

## 双轨说明

| 轨道 | 位置 | 说明 |
|---|---|---|
| 旧版（线上主力） | `zezong/static/gjp_web.html` / `gjp_web.js`，由 `python -m zezong.seal_mobile_server`（:8765）直接托管 | **本阶段不改、不部署** |
| 新版（本目录） | `web/`，`npm run dev`（:5173）开发；`npm run build` 产出 `web/dist/` | 开发期通过 proxy 复用旧后端 API，两边共用同一套数据 |

迁移期间两轨并行，旧版保持可用；新版页面逐步补齐后再讨论切流与部署（不在 Phase 1 范围）。

## 使用

```bash
cd web
npm install
npm run dev      # http://localhost:5173
npm run build    # 输出 web/dist
npm test         # 纯函数单测（node --test）
npm run e2e      # cards + touch + p1 + picks + narrow + filterbar + top5（另 `e2e-chat.mjs` 沟通 e2e 单跑；需后端 :8765 + npm run dev；Chrome 路径用 CHROME_PATH）；p1 会往一次性库补灌 ≥30 条商品/订单，重跑前重置数据目录
```

先在本机启动旧后端：`python -m zezong.seal_mobile_server`（:8765）。

## 配置

复制 `.env.example` 为 `.env`（已忽略，不入库）：

- `VITE_API_TARGET`：dev 代理目标，默认 `http://127.0.0.1:8765`
- `VITE_BASE`：构建后的挂载路径，默认 `/`

`vite.config.js`：

- dev proxy：`/api`、`/static` → `VITE_API_TARGET`
- `manualChunks`：`vendor-vue`（vue / vue-router / pinia）、`vendor-axios`、其余 `vendor`
- 别名 `@` → `src/`

## 壳层（Phase 2）

- 登录：沿用旧后端 `GET /api/users`（账号列表 + `require_password`）、`POST /api/login`（`{user, password}` → `{token, user}`）、`GET /api/me`（校验会话）。token 存 `localStorage.zezong_token`，请求头 `X-Zezong-Token`，与旧 gjp_web 同源共用。后端无 logout 接口，退出 = 清本地会话。
- 菜单与路由同源：`src/config/menu.js`；占位页组件 name = 路由 cacheName，供 `<KeepAlive :include>`；标签状态在 `stores/tabs.js`（右键：刷新 / 关闭其他）。
- 样式：`styles/theme.css` 直接 `@import zezong/static/tokens.css`（DESIGN.md 的 SSOT），并把 Element Plus 变量映射到这些 token。顶栏 50px 按任务要求（DESIGN.md 写 56px，待统一）。

## 商品资料页（Phase 3）

- 视图 `views/ProductList.vue`（+ `views/product/` 弹窗）；适配层 `api/adapters/product.js`（纯函数，有单测）+ `api/products.js`（请求）。
- 真实接口：`GET /api/erp/product-categories`、`GET /api/erp/products?q&category_id|category&limit&offset`、`GET /api/erp/products/{id}`、`POST /api/erp/products`、`POST /api/erp/products/delete`。
- 来源判定：`gjp_id` 有值 = 管家婆同步，只读（编辑/删除置灰并提示「来自管家婆，只读」）；无值 = 泽众自有，需 `erp.products.write` 或 `erp.archives.write`。
- 分类后端无增删改接口（只有管家婆同步 upsert），树为只读。导入后端无接口，按钮置灰。导出为前端按当前过滤条件生成 CSV。

## 销售订单（Phase 4）

- 路由：列表 `/sales/orders`（`views/SaleOrderList.vue`，组件名 `SalesOrders`）；新增 `/sales/orders/new`、详情/编辑 `/sales/orders/:id`（`views/SaleOrderEdit.vue`）——都是标签页，每张单据一个标签，未保存修改关标签/ESC 会确认。快捷键本步只有 F2 保存、ESC 取消。
- 适配层 `api/adapters/saleOrder.js`（纯函数，有单测）+ `utils/calc.js`（金额：行金额=数量×折后单价，取整到分）+ `api/saleOrders.js`（请求）。
- 真实接口（`zezong/erp_api.py`，type=so）：`GET /api/erp/docs?type=so&d0&d1&partner&status&q&limit`（**无 offset/total，分页在前端**，一次最多取 2000 张）、`GET /api/erp/docs/{id}`、`POST /api/erp/docs`（新建草稿）、`POST /api/erp/docs/update`（仅草稿，**不处理 salesperson**）、`POST /api/erp/docs/confirm`（审核=过账，可能要二次确认 need_confirm）、`POST /api/erp/docs/recall`（弃审）、`POST /api/erp/docs/force-delete`（删除）。下拉：`/api/erp/partners?kind=customer`、`/api/erp/warehouses`、`/api/erp/salespeople`（需 erp.operators，无权限回落为当前用户）、`/api/erp/products?q`、`/api/erp/last-price`。
- 没有真实库时联调：`config.json`（已 gitignore）里把 `data_hub` / `database_path` 指到 `/tmp` 下的空目录，起 `python -m zezong.seal_mobile_server`，再 `node scripts/seed-demo.mjs` 灌演示客户/商品/订单。**只对一次性目录运行，别对真实库。**

## 全局交互与表格（Phase 5/6）

- **加载状态**：`api/http.js` 请求拦截器统一计数，`utils/loading.js`（纯逻辑，有单测）——请求超过 150ms 才显示顶部进度条（`components/GlobalLoading.vue`），显示后至少停留 300ms，快请求不闪。联想/探测类请求加 `silentLoading: true` 不计入。表格首次加载显示骨架屏（`BaseTable` 的 empty 槽），有数据时刷新用遮罩。
- **错误提示**：拦截器里用 `utils/errors.js` 把 HTTP 层错误翻成人话——断网「网络异常…」、超时、401 清会话回登录并提示「登录已过期」、403/404/5xx、后端 `error` 字段原文优先；弹过的错误带 `e.handled`，页面 catch 里用 `utils/notify.js` 的 `notifyError(e)` 不会重复弹。后端业务错误是 HTTP 200 + `ok:false`，由各 api 模块 `unwrap` 成 Error 后同样走 `notifyError`。请求加 `silent: true` 可不弹（登录、探测）。
- **确认框**：`utils/confirmAction.js` 统一封装（`confirmAction({ message, title, confirmText, danger })` → true/false，危险操作红色确定钮，不可点遮罩关闭）；删除/弃审/放弃修改/审核都走它。
- **快捷键**：`utils/hotkeys.js`（栈式登记，纯逻辑有单测）+ `composables/useHotkeys.js`，Layout 里 `installHotkeys()` 全局挂一次。页面登记 `{F1,F2,F5,Escape}`，栈顶生效；F1/F5 一律拦截浏览器默认（帮助页 / 整页刷新），F5 只刷新当前标签数据；弹窗（`modal:true`）压在页面之上；下拉/日期面板/对话框打开时页面的 Esc 让给它们。已接：销售订单列表（F1 新增、F5 刷新）、销售订单编辑（F1 新增、F2 保存、F5 重取本单、Esc 取消）、商品页（F1 新增、F5 刷新）、商品弹窗（F2 保存，Esc 关闭）。
- **BaseTable**（`components/BaseTable.vue`）：el-table 封装——固定表头、列排序（`sortable: true` 本页排序 / `'custom'` 交给页面）、拖拽列宽、列显隐/顺序面板（最后一列表头的 ⚙，「恢复默认」）、骨架屏；配置按 `tableKey` 存 `localStorage['zz:table:<key>']`，计算逻辑在 `utils/tableConfig.js`（有单测）。列定义 `{prop,label,width|minWidth,align,sortable,locked:'left'|'right'}`，`locked` 列不可隐藏/移动；单元格用具名槽 `col-<prop>`。销售订单列表（`sale-orders`）与商品列表（`products`）已改用。
- **容错**：`utils/safe.js`（`toNum/toStr/asArray/asObj/objList`）+ 两个适配层对缺字段/null/异常类型/脏子表/成环分类树全部兜底，`adapters/compat.test.js` 覆盖。
- **e2e**（`web/e2e/`，需另装 playwright：`npm i --no-save playwright`；对一次性库运行）：`sale-order` / `tabs` / `product` / `ux` / `edge` / `perf`，公共部分 `lib.mjs`；环境变量见 `lib.mjs` 头注释。大数据：`node scripts/seed-edge.mjs --orders 2500 --products 3000`。

## 上线挂载（/web/，试用）

新版构建后由旧后端 `:8765` **只读托管在 `/web/`**，旧壳（`/`、`/static`、`/api`、`/m` …）完全不受影响：

- **构建**：`bash scripts/build_web.sh [--test]`（`VITE_BASE=/web/`，产物 `web/dist`，会自检资源路径；没有 node 退出码 2）。本地开发仍是 `npm run dev`（base `/`）。
- **路由**：history 模式（`createWebHistory(BASE_URL)`）；`zezong/web_mount.py` 做 SPA 回退——无扩展名的路径回退 `index.html`，刷新子路由不 404；有扩展名的缺失文件 404（不把 HTML 当 JS 返回）。
- **缓存**：`index.html` `no-cache`；`/web/assets/*`（文件名带 hash）`max-age=31536000, immutable`；其余 `no-cache`；文本类按 `Accept-Encoding` gzip。
- **安全**：拒绝 `..`、`%2e%2e`、反斜杠、NUL、点文件、symlink 逃逸（`resolve()` 后必须仍在 dist 内）。
- **兼容**：没有 `web/dist/index.html` 时整体不生效，`/web/` 仍是旧壳别名（与改动前一致）；`/web`（无斜杠）始终是旧壳别名。目录可用 `ZZERP_WEB_DIST` 覆盖。
- **部署**：`bash scripts/deploy_zzerp_dual.sh` 新增一步（`ZZERP_SYNC_WEB=0` 可关）：有 node 先构建、没有 node 跳过构建；`web/dist` 存在且是 `/web/` 基路径则 rsync 到 `${ZZERP_VPS_ROOT}/web/dist/`（静态，不需重启；首次需连同 `zezong/web_mount.py` 一起推，即 `ZZERP_SYNC_CODE=1`）。
- **入口**：顶栏与登录页有「返回旧版」（链到 `/`，登录态与旧版同源共用）；dev 下在 `.env` 设 `VITE_LEGACY_URL`。
- **验证**：`BASE=http://127.0.0.1:8765/web node e2e/mount.e2e.mjs`（另可用同一 BASE 跑 `sale-order` / `tabs` / `product`）；后端单测 `python -m pytest tests/test_web_mount.py`。

## 目录

```
src/
  api/http.js        axios 实例，自动带 X-Zezong-Token（localStorage: zezong_token）
  router/index.js
  stores/app.js
  utils/             从旧 gjp_web.js / erp_table.js 抽出的纯函数（无 DOM 依赖）
    money.js  fmtMoney, sumNum
    html.js   escapeHtml, escAttr
    date.js   fmtDate, getDateRange, fmtDocCreatedAt
    size.js   fmtAttachSize
  views/HomeView.vue
```

抽取是复制而非替换：旧文件原样保留。

## 列表卡片化（触控优先）

- `src/components/list/AppList.vue`：`mode=auto`，视口 ≥1024 桌面表格；<1024 默认**触控表格**（管家婆手机同款：横向左滑，首列组「齿轮序号 + 勾选」左冻结，`BaseTable frozen`），顶部「表格｜卡片」开关可切卡片流（`useListView()`，存 `localStorage['zz:list-view']`）；列配置 `card: 'title' | 'sub'` 决定上卡片的字段（1 标题 + 2 副字段 + 状态 Tag），`index: true` 标记被冻结序号列取代的「序号」列。纯函数在 `cardModel.js`（有单测）。
- 窄屏按钮视觉 28（`--zz-btn-h`）、热区靠 `::after` 外扩到 40；侧栏抽屉里一级项点开是右侧弹层（`SideMenu.vue` + `.zz-fly`）。验证：`scripts/e2e-narrow.mjs`（390×844、820×1180、桌面回归），量尺 `scripts/measure-narrow.mjs`，热区量测 `scripts/hit.mjs`。
- 已接入：商品 `ProductList`、销售订单 `SaleOrderList`；窄屏商品分类改为顶部下拉，编辑入口在商品详情弹窗里。其余菜单项见下文「侧栏」：未重写的内嵌旧版面板。
- `scripts/e2e-cards.mjs`（`playwright-core` + 本机 Chrome）：窄屏截图 390×844、宽屏 1920×1080。

## 筛选条 / 字号 / 开单窄屏

- `components/list/ListFilterBar.vue`（纯逻辑 `filterBar.js` 有单测）：单搜索框防抖 300ms + 标签点选 + 新增/导出/扫码；商品、销售订单已接入，替换原工具栏（商品页原置灰的「导入」按钮随之去掉，后端本就没有导入接口）。**<1024 窄屏条上只留「搜索 + 新增主钮 + 高级查询」一行**，日期 / 状态 / 仓库（picker）/ 扫码 / 导出收进「高级查询」底部抽屉（草稿态，「确定」才生效、「重置」清空，按钮上徽标显示已筛项数）；手机横屏（高 ≤520）再把顶栏 / 标签条 / 合计栏压成一行，874×402 下表格露出 ≥5 行；≥1024 仍是标签条不变。销售订单加载失败时合计栏写「加载失败 + 重试」，加载中写「加载中…」，不再误显示「0 张」。**<1024 窄屏条上只留「搜索 + 新增主钮 + 高级查询」一行**，日期 / 状态 / 仓库（picker）/ 扫码 / 导出收进「高级查询」底部抽屉（草稿态，「确定」才生效、「重置」清空，按钮徽标显示已筛项数）；手机横屏（高 ≤520）再把顶栏 / 标签条 / 合计栏压成一行，874×402 下表格露出 ≥5 行；≥1024 仍是标签条不变。销售订单加载失败时合计栏写「加载失败 + 重试」、加载中写「加载中…」，不再误显示「0 张」。
- 字体大小三档：`utils/fontScale.js` + `stores/settings.js` 写 `:root` 的 `--font-scale` / `--font-base`；设置页（`/settings`）与顶栏「Aa」可切；规则见 DESIGN.md。
- `SaleOrderEdit` 窄屏：明细折叠卡片、底部合计与按钮固定栏；宽屏不变。
- `npm run e2e` 覆盖：窄屏表格 / 左冻结 / 侧栏弹层 / 按钮热区（e2e-narrow）、窄屏筛选条/防抖/扫码、字号三档、开单窄屏；截图在 `E2E_OUT`（默认 `e2e/out`）。

## 侧栏 = 管家婆全量菜单（第十三批起内嵌旧版 = 0）

> 下面讲的「内嵌旧版面板」是第一批到第十二批的过渡机制；第十三批把最后 4 项（成本重算 / 结存 / 系统初始化 / 数据备份还原）和「概况」都迁成了 Vue 页，现在侧栏没有任何内嵌旧版项，iframe 机制只保留作占位兜底，见文末「迁移第十三批」。

- 骨架对齐旧版 `zezong/erp_menu.py` 的 `FULL_MENU`（常用 / 概况 / 商品 / 客户 / 进货 / 销售 / 库存 / 财务 / 报表 / 档案 / 员工 / 设置 / 服务 / 会员 / 网店 / 组装 / 短信 / 信息 / AI智管），分「列」（业务 / 报表 / 数据处理…）；桌面手风琴里列标题是小标题，窄屏右侧弹层同样分段。完整对照表：[`docs/sidebar-legacy-map.md`](docs/sidebar-legacy-map.md)（`node scripts/gen-sidebar-map.mjs` 重新生成）。
- 菜单项 `id` 就是旧版菜单项 id。已重写的 Vue 页（商品信息 `/goods`、客户 `/customers`、供应商 `/suppliers`、销售订单 / 销售单 / 销售退货单 `/sales/{orders,outbound,returns}`、进货订单 / 进货单 / 进货退货单 `/purchase/{orders,inbound,returns}`、收款单 `/receipts`、付款单 `/payments`、库存查询 `/stock`、移仓单 / 盘点单 / 库存调整单 / 其他入库单 / 其他出库单只读列表 `/stock/{transfer,check,adjust,other-in,other-out}`、客户对账 / 供应商对账 / 超期应收应付 `/reports/{customer-recon,supplier-recon,overdue}`、仓库档案 / 结算账户 / 物流商档案 / 费用科目 / 收入科目 / 业务员 `/archives/{warehouse,settle,logistics,expense,income,salesperson}`、客户分类 / 供应商分类 `/archives/{customer,supplier}-category`、界面设置 `/settings`）直达；其余全部**新版壳内嵌旧版对应面板**：`/l/<id>` → `layouts/components/LegacyHost.vue` 里的 iframe，地址 `/?embed=1#open=<id>`（同源，`zezong_token` 共用，免登录）。每个旧版标签一个常驻 iframe（切标签不重载，右键「刷新」才重载，关标签卸载）。
- 「+ 新增」：Vue 页走原来的直达；内嵌项开 `…/new` 标签（`#open=<id>&new=1`，旧版直接进开单 / 新建）。是否显示以旧版后端 `/api/erp/menu` 按岗位裁剪的 `can_new` 为准。
- 权限同旧版：`stores/menu.js` 取 `/api/erp/menu`，旧版没给的组 / 项（如无操作员权限的「员工」）新版不显示；取不到时退回完整静态菜单。
- 旧版端 embed 约定（`zezong/static/gjp_web.js` 的 `embedReq` / `openEmbedReq` / `openItemNew`、`gjp_web.css` 的 `html.zz-embed`）：只留内容区，隐藏顶栏 / 侧栏 / 标签 / 手机底栏；窄屏也走桌面布局；不请求全屏。旧版菜单增减后跑 `python3 web/scripts/dump-legacy-menu.py` 更新快照，`npm test` 会校验新版没有漏项。
- 联调：`VITE_BASE=/web/ npm run build` 后由后端 `/web/` 托管，与旧版 `/` 同源；`node scripts/e2e-sidebar.mjs <站点根>` 跑侧栏 e2e 并把每个旧版项在内嵌页里打开一遍（`SWEEP=0` 跳过全量巡检）。

## 迁移第一批：客户 / 进货订单 / 库存查询 / 收款单

对标商品页、销售订单页的同一套件（`AppList` + `BaseTable` + `ListFilterBar`；字号 14/12；窄屏默认表格 + 一行筛选条 + 高级查询抽屉；≥1024 表格 + 分页不回退）。**只走现有 `/api/erp/*`，不写管家婆。**

| 页 | 路由 | 接口 | 要点 |
|---|---|---|---|
| 客户 | `/customers`（`?add=1` 直接弹新增） | `GET/POST /api/erp/partners`、`GET /api/erp/partner-balances`（应收，取不到按 0） | 前端持有整批客户：搜索 / 类型 / 有欠款 / 排序 / 翻页都在前端。新建 / 改名前先查全部往来（含供应商）同名——后端 `upsert` 会按名合并覆盖，所以同名一律拦。行内「开单」→ `/sales/orders/new?partner=<名>` 带入客户 |
| 进货订单 | `/purchase/orders`、`/purchase/orders/new`、`/purchase/orders/:id` | `/api/erp/docs`（`type=po`）、`/docs/confirm\|recall\|force-delete`、`/partners?kind=supplier`、`/last-price?side=buy` | 与销售订单**共用** `SaleOrderList` / `SaleOrderEdit`（`kind` 参数，配置在 `adapters/saleOrder.js` 的 `DOC_KINDS`）：往来方=供应商、仓库=入库仓库、默认单价=档案采购价（再换成该供应商最近进价）、权限 `erp.purchase.write` |
| 库存查询 | `/stock`（只读） | `GET /api/erp/inventory` | 商品 × 仓库全量，前端筛选（关键字 / 负库存 / 有订单占用 / 可用不足 / 仓库多选）+ 排序 + 翻页；成本 / 金额列受 `cost_view` 控制 |
| 收款单（简化） | `/receipts`（`?add=1`） | `/api/erp/docs`（`type=receipt`）、`/partner-balances` | 新增 / 编辑走弹窗：客户 + 金额 + 备注，选客户时提示当前应收，可「保存」草稿或「保存并审核」。后端收款类单据创建时不收业务日期 / 结算账户，所以这两项本批不做；草稿可改 / 审核 / 删除（沿用订单同一套接口）；已过账的不能弃审或删（后端只有订单支持弃审），更正走「红冲」（`/api/erp/docs/red-storno`，生成负数对冲单） |

- 公共：`composables/useClientPage.js` + `utils/tableSort.js`（排序 / 分页 / 关键字，有单测）。
- 验证：`npm test`；`node scripts/e2e-batch1.mjs <前端> <后端>`（客户 / 进货订单 / 库存 / 收款单主路径 + 窄屏一行筛选条，只写一次性库）。

## 迁移第二批：供应商 / 进货单 / 销售单 / 两种退货单

- **供应商 `/suppliers`**：与客户共用 `PartnerList` / `PartnerFormDialog`（`kind=supplier`，配置在 `adapters/partner.js` 的 `PARTNER_PAGES`）；余额列是「应付」（`partner-balances?kind=supplier`），权限 `erp.suppliers.write`，行内「开单」→ 新增进货订单并带入供应商。同名拦截覆盖全部往来（客户 / 供应商 / 客商）。
- **进货单 `/purchase/inbound`、进货退货单 `/purchase/returns`、销售单 `/sales/outbound`、销售退货单 `/sales/returns`**：与订单共用 `SaleOrderList` / `SaleOrderEdit`，在 `DOC_KINDS` 里各加一项（`order:false`）。路由 / 菜单 / 「+」全部由 `DOC_KINDS` 派生，具名壳在 `views/docViews.js`（壳名 = keep-alive 缓存名）。
- 与订单的差别：**没有弃审**（后端只有订单支持）；草稿可改 / 审 / 删，**已过账走「红冲」**（`/api/erp/docs/red-storno`：生成数量金额取反的红字单，原单标「已红冲」，库存 / 往来同步冲回；红字单和已红冲的单不再给红冲）。状态筛选是 草稿 / 已过账 / 已红冲（后端 `status=red`），「已结算」也算完成态。默认单价：进货类取采购价、销售类取销售价，再换成该往来最近成交价。
- 权限：进货单 / 进货退货单 `erp.purchase.receive`，销售单 `erp.sales.ship`，销售退货单 `erp.sales.return`（同后端 `DOC_WRITE_PERM`）。
- 验证：`node scripts/e2e-batch2.mjs <前端> <后端>`（供应商新增 / 同名拦截、四种单据开单审核并核对库存增减、红冲、草稿删除、窄屏一行筛选条；只写一次性库）。

## 迁移第二批 B：付款单 / 库存业务单据只读列表

- **付款单 `/payments`**：与收款单共用 `ReceiptList` / `ReceiptFormDialog`（`kind=payment`，配置 `adapters/receipt.js` 的 `CASH_KINDS`）：往来方是供应商，选中后提示「当前应付」（`partner-balances?kind=supplier`），可保存草稿 / 保存并审核，已过账走「红冲」。权限同收款单 `erp.finance.write`。
- **移仓单 / 盘点单 / 库存调整单 / 其他入库单 / 其他出库单**：`DocReadList` + `docread/DocReadDialog`（配置 `adapters/docRead.js` 的 `READ_KINDS`），**只读**：日期 / 状态 / 仓库多选 / 搜索，点行看明细（盘点单多「账面数量 / 盈亏」，移仓单多「调入仓库」）。列表页没有新增钮；侧栏「+」仍进旧版内嵌的新建面板（`router` 里对 `view` 项保留 `legacyNew` 的 `/…/new` 路由）。
- 验证：`node scripts/e2e-batch2b.mjs <前端> <后端>`（付款单开单 / 审核 / 红冲 / 草稿，五种只读列表看明细，侧栏「+」仍进内嵌新建，窄屏一行筛选条）。

## 迁移第二批 C：应收应付查询（只读）

- **客户对账 `/reports/customer-recon`、供应商对账 `/reports/supplier-recon`**：`ReconList`（`kind`，配置 `adapters/arap.js` 的 `RECON_KINDS`），数据 `GET /api/erp/partner-balances`（只认已过账：客户应收 = 期初应收 + 销售单 − 销售退货 − 收款；供应商应付同理）。前端持有整批，搜索 / 有欠款 / 有预收预付 / 排序 / 翻页都在前端。点行（或「对账明细」）开 `recon/StatementDialog`：`/api/erp/docs?type=…&status=confirmed&partner=…` 取该往来已过账单据，按名称精确过滤后排成流水，借 + 贷 −、逐笔累计余额（最后一行 = 总表余额；红冲的原单与红字单都列、互相抵消）。
- **超期应收应付 `/reports/overdue`**：`OverdueList`。对象（默认 应收 + 应付 两者，可只看一边）× 视图（默认按往来 `partner-aging`，可切按单据 `overdue-bills`，未结金额按往来方 FIFO 抵扣收付款）× 账龄（默认 ≥30 天，可选 60 / 90 / 180）。对象 / 视图 / 账龄变了才重新取数，搜索只在前端过滤。
- 验证：`node scripts/e2e-batch2c.mjs <前端> <后端>`（灌 销售 1000 / 收款 200 / 进货 500 / 付款 100 的一次性数据，核对余额 800 / 400、对账明细累计余额、超期两种视图与筛选、窄屏一行筛选条）。

## 迁移：操作员 / 岗位分权

- **入口 `/operators`**（菜单「员工 → 操作员」，名称 `Operators`，`views/OperatorList.vue`）：不再走旧版内嵌（旧版 `#open=operator` 在 iframe 里会落回旧版首页，标签页就成了宣传卡）。侧栏 / 首页的「+」直达 `/operators?add=1` 弹新增。菜单可见性仍由旧版后端 `/api/erp/menu` 按 `erp.operators` 裁剪。
- **列表**：`GET /api/erp/operators` 一次返回全量（`rows` + `role_options`），搜索 / 角色 / 状态筛选 / 排序 / 翻页都在前端；形态同商品页（≥1024 表格 + 分页；<1024 触控表格 + 一行筛选条 + 高级查询抽屉）。列表上方一排「岗位分权」按钮，点哪个岗位开哪个岗位的权限矩阵。
- **新增 / 编辑弹窗**（`operator/OperatorFormDialog.vue`）：账号（编辑时只读）/ 姓名 / 所属角色 / 手机 / 默认仓库 / 绑定业务员 / 入职日期 / 启用 / 备注，加账号级权限（查看成本价、查看销售价、改客户信用、他人制单据、仓库权限）。保存 `POST /api/erp/operators`（账号为键 upsert，账号级 perms 后端一层嵌套合并，不冲掉页面没展示的项）；底部重置密码 `/operators/reset-password`、删除 `/operators/delete`（所有权帐号「委外审计」不可删）。
- **岗位权限矩阵**（`operator/PostPermDialog.vue`）：`GET /api/erp/posts/{code}/permissions` 取矩阵，`POST …/permissions {held:[权限码…]}` 保存，保存后该岗全员立即生效（保存前会提示影响人数）。**同一权限码会出现在多个模块行**，保存只认权限码，所以切一个芯片 / 模块开关会把所有同码芯片一起切（旧版面板没做联动，界面灰了保存后权限还在）。无 `erp.operators` 时只读。
- 适配层 `api/adapters/operator.js`（纯函数，有单测）+ `api/operators.js`（请求）。
- 验证：`npm test`；`node scripts/e2e-operators.mjs <前端> <后端>`（侧栏直达无 iframe、搜索 / 角色筛选、新增 / 重名拦截 / 编辑角色与账号权限落库、岗位权限改勾选保存并还原、删除、无权账号只读、窄屏弹窗不超屏）。只写一次性库。
## 迁移第三批：档案类 / 分类 / 订单转单

- **档案类 `/archives/<kind>`**（仓库档案、结算账户、物流商档案、费用科目、收入科目、业务员）：`ArchiveList` + `archive/ArchiveFormDialog`，**一份配置驱动**（`adapters/archive.js` 的 `ARCHIVE_KINDS`：每个 field 同时决定列、表单项、校验、导出）。新增一种档案只要加一项配置 + 路由 / 菜单自动派生。数据 `/api/erp/archives/{kind}`（业务员 `/api/erp/salespeople`，需 `erp.operators`，销售岗打开会提示「无业务员档案权限」）；搜索 / 状态 / 排序 / 翻页在前端；名称同名前端先拦；结算账户合计期初 / 余额；费用 / 收入科目按 `depth` 缩进。无写权限（`erp.archives.write`）时按钮变「详情」、弹窗只读。仓库档案保存会同步进开单用的仓库列表。
- **客户分类 / 供应商分类 `/archives/{customer,supplier}-category`**：`CategoryList` + `category/CategoryDialog`（`adapters/partnerCategory.js`）。树形缩进，新增一级 / 下级、改名 / 改上级（不能挪进自己的下级）、同级上下移、删除。**后端删除会级联删除所有下级**，所以确认框写明会连带删除几个下级；系统分类「未分类」不能改名 / 删除。权限 `erp.customers.write` / `erp.suppliers.write`。
- **订单转单**：销售订单 → 销售单、进货订单 → 进货单（`ConvertDialog`，订单列表行内按钮与详情页底栏）。后端 `POST /api/erp/docs/convert`（`convert_qtys`）会**直接生成并过账正式单（动库存 / 往来）**，确认框写明；订单转后状态「部分调用 / 已完成」。接口缺口：详情里没有逐行「已转出数量」，所以本次数量默认 = 订货数量（后端按剩余截断）；要显示逐行剩余需后端补字段。
- 部分页面骨架由本机 Qwen3-Coder 起草后人工评审修正（ArchiveList / ArchiveFormDialog / CategoryList / CategoryDialog；修掉了漏 import、重复列、`v-for` + `v-if` 同元素、`disabled=""` 被当成 true 等）。
- 验证：`node scripts/e2e-batch3.mjs <前端> <后端>`（档案增删改与落库、同名拦截、分类树与级联删除、转单部分 / 剩余、窄屏一行筛选条）。

## 迁移第四批：财务单据 / 商品侧档案 / 移仓单新建

- **其他费用单 `/finance/other-expense`、其他收入单 `/finance/other-income`、账户转款单 `/finance/transfer`**：与收款 / 付款共用 `ReceiptList` / `ReceiptFormDialog`，`CASH_KINDS` 里 5 种资金单据一份配置（`partnerMode`：`select` 选往来档案并提示应收 / 应付；`text` 对方自由填、选填；`none` 无往来）。费用 / 收入带「付款 / 收款账户」（选自结算账户档案，可手填），转款是「转出 / 转入账户」（必填、不能相同）。收款单 / 付款单也加了「收款 / 付款账户」。已过账同样走红冲。
  - **后端接口缺口**：建单接口（`POST /api/erp/docs` 的资金类分支）不收结算账户 / 转出转入账户，所以新单保存 = 先建单再紧跟一次 `/docs/update` 补写 `settle_account` / `warehouse` / `warehouse_to`（同旧版做法）；补写失败会明确提示「已保存为草稿，请打开重新保存」。
- **商品侧档案** `/goods/{unit,price-type,spec,nature,brand,price-level}`：沿用 `ArchiveList` 的配置驱动（`adapters/archive.js`）。商品单位 / 价格类型走通用扩展接口 `/api/erp/addon`（可增删改，同名拦截）；商品规格 / 商品性质档案是后端从商品档案汇总出来的（只读）；价格等级是 `biz-report?kind=price_level`（只读，最多 500 个在售商品，成本列受 `cost_view` 控制）；**品牌管理**：后端 `biz-report?kind=brand` 的分支是死代码（恒返回「未知报表」），所以由前端按商品列表汇总（品牌空用供应商，都空算「未填品牌」），只读。
- **移仓单新建** `/stock/transfer/new`：复用 `SaleOrderEdit`，`DOC_KINDS.stock_transfer`（`editOnly` / `noPartner` / `noPrice` / `toWarehouse` / `deletePosted`）：没有往来方和单价，多「调入仓库」（≠调出仓库），权限 `erp.stock_moves.write`。库存业务只读列表里移仓单的「新增 / 点行」改进这个开单页；已过账不能红冲 / 弃审，只能「删除」（后端会先反冲库存再删）。盘点单 / 库存调整 / 其他入库 / 其他出库 的「+」仍进旧版内嵌。
- 验证：`node scripts/e2e-batch4.mjs <前端> <后端>`（e2e 脚本骨架由本机 Qwen3-Coder 起草，人工修正选择器 / 数据污染 / 重复运行问题）。

## 迁移第五批：报表（只读，`REPORT_KINDS` 一份配置驱动 `ReportList`）

销售分析 `/reports/sales`、进货分析 `/reports/purchase`、销售明细表 `/reports/sales-detail`、进货明细表 `/reports/purchase-detail`、销售日报 `/reports/sales-daily`、销售排行报表 `/reports/sales-rank`、仓库库存汇总 `/stock/warehouse-summary`、利润分析 `/reports/profit`。

- 配置（`adapters/report.js`）同时决定接口与参数、维度切换（销售分析：客户 / 商品 / 业务员 / 客户分类；日报：日 / 周 / 月 / 季 / 年；排行、利润各自的维度）、列、合计栏、导出；新增一种报表只加一项配置，路由 / 菜单自动派生。
- **期间只有命名区间**（今天 / 昨天 / 本周 / 上周 / 本月 / 上月 / 本季 / 本年 / 去年 / 不限日期，默认本月）——后端 `period_date_range` 不支持自定义起止日期，这是接口缺口。期间 / 维度变了才重新请求，搜索 / 排序 / 翻页在前端。
- 只含已过账单据；成本类列 / 合计项（销售成本、毛利、毛利率、存货金额）受「成本查看」权限控制；明细表最多 2000 行，触顶会提示缩小期间。
- 骨架：`ReportList.vue` 由本机 Qwen3-Coder 起草，评审修掉了：合计栏把 ref 当值用导致永远显示「加载失败」、模板里多写 `.value`、重复加载（`onMounted` + `onActivated`）、期间为空被误当成「不限日期」等；e2e-batch5 脚本骨架同样由 Qwen 起草，选择器（`.lfb-chip`）和侧栏分组归属由我修正。
- 验证：`node scripts/e2e-batch5.mjs <前端> <后端>`（灌进货 100 / 销售 20×1 + 10×1.2，核对每页数字：销售额 32.00、成本 15.00、毛利 17.00、毛利率 53.12%）。

## 迁移第六批：订单执行 / 库存预警三件套 / 历史库存 / 经营历程（只读）

- **复用 `ReportList` + `REPORT_KINDS`（`adapters/report.js`）新增 7 项**：销售订单执行表 `/reports/so-exec`、进货订单执行表 `/reports/po-exec`（旧版 `r_so_track` / `r_po_track` / `r_so_exec` / `r_po_exec` 都指向它们；接口 `/api/erp/order-exec`，「执行」标签筛选未完成 / 已完成，点行进订单详情）、未完成订单表 `/reports/open-orders`（`biz-report?kind=r_open_orders`，销售 + 进货订单里没转完的，点行进订单）、库存预警 `/stock/warning`（`/api/erp/low-stock`，前端算「缺口」）、库存预警统计 `/stock/warning-stats`（按仓库汇总同一份预警数据）、负库存查询 `/stock/negative`、零库存查询 `/stock/zero`（`biz-report`）。新增 `chips`（前端标签筛选）、`rowPath`（点行跳转）、`transform`（前端二次加工）、`extraProps` 配置项。
  - **后端接口缺口**：库存预警阈值固定 10、没有按商品设置预警线，最多 2000 行；`biz-report` 明细最多 500 行（触顶会提示）；订单执行表没有日期筛选。
- **经营历程 `/history`**：`DocReadList` 的第六种 kind（`READ_KINDS.history`，`type` 为空 = `/api/erp/docs` 不带单据类型，全部类型混排）。多一列「单据类型」、一个「类别」标签组（订单 / 进货·销售 / 退货 / 资金 / 库存，前端过滤）；点行按单据类型进对应页面（开单类进详情，资金类 / 库存业务类进各自列表）。合计栏只显示张数（不同类型的数量 / 金额相加没有意义）。
- **历史库存查询 `/stock/history`**（`views/StockHistory.vue`，`adapters/stockHistory.js`）：搜索框输入商品编号 / 名称 / 条码，回车（或防抖）后：编号 / 条码完全相等或唯一候选直接查，多个候选在表头下列出按钮点选；日期（含自定义）+ 仓库标签筛选；显示期初 / 入库 / 出库 / 期末 + 逐笔流水（变动前 / 后库存），可导出。后端 `/api/erp/sku-stock-history` 必须带 sku，只含已过账单据，最多 2000 笔。
- 骨架：`e2e-batch6.mjs` 由本机 Qwen3-Coder 起草（落盘路径不对、销售 / 进货订单没审核导致未完成订单表为空、候选按钮文本含商品名、空态选择器、窄屏抽屉断言只测了一个页），人工修正；页面 / 适配层本批直接手写（改动都是在已有骨架上加配置）。
- 验证：`node scripts/e2e-batch6.mjs <前端> <后端>`。

## 迁移第七批：A 档剩余 + B 档高频报表（只读，20 页）

全部复用 `ReportList` + `REPORT_KINDS`（`adapters/report.js`），路由 / 菜单 id 自动派生，没有新增页面组件。

- **排行类**：毛利排行 `/reports/gross-rank`、客户排行 `/reports/customer-rank`、进货排行 `/reports/purchase-rank`、供应商排行 `/reports/supplier-rank`、销售退货排行 `/reports/return-rank`、进货退货排行 `/reports/purchase-return-rank`。
- **分析类**：进销存综合分析 `/reports/psi`、业务员业绩 `/reports/sales-perf`、复购率统计 `/reports/repurchase`、铺货分析 `/reports/dist-analysis`、客户分层管理 `/reports/tier`、操作员日报 `/reports/op-daily`、单据综合统计 `/reports/doc-stats`。
- **库存报表（B 档）**：库存分布表 `/stock/dist`、库存周转率 `/stock/turnover`、库存库龄分析 `/stock/aging`、库存 ABC 分析 `/stock/abc`、滞销 / 未销售分析 `/stock/slow-moving`（旧版别名 `r_dist` / `r_turn` 合并到这些页）。
- **价格跟踪报表 `/reports/price-track`**：「进货价 / 销售价」两个维度，接口（`/api/erp/price-track`）自己分页（每页最多 200），前端连续取最多 10 页；点行打开那一笔单据。旧版的「隐藏」操作（写 `price_track_hide`）本批**没迁**，仍在旧版。
- **业务草稿 `/drafts`**：`DocReadList` 的第七种 kind（`READ_KINDS.drafts`，全部类型 + `status=draft` 固定，去掉状态筛选组），点行进对应单据。
- 配置层新增：`bizKind()`（`/api/erp/biz-report` 通用，行是 `{字段: 值}`、列标题在配置里）、`paged`（多页连取）、`nullable` 列（`null` 显示空而不是 0，如「未销售天数」「库龄」）、`price` 列类型（单价最多 4 位小数）。
- **后端接口缺口 / 口径提示**：`biz-report` 没有日期参数（各报表口径写在页面提示里，如进销存综合分析固定本自然月、操作员日报固定今天）、明细最多 500 行；**复购率统计把草稿也算成交**（成交单数 / 金额含未审核单，与「仅统计已过账」的其他报表口径不一致）；`r_sale_profit` / `r_sale_multi` / `r_customer_analysis` 后端 `biz-report` 返回「未知报表」，这三页本批没迁（旧版也打不开）。
- 骨架：`e2e-batch7.mjs` 由本机 Qwen3-Coder 起草（98 秒），人工修正：标签点击要用 `.lfb-chip`（不是 `.el-button`）、复购率口径（草稿计入）、导出前要回到毛利排行页；报表配置本身是我照后端实际返回字段手写的。
- 验证：`node scripts/e2e-batch7.mjs <前端> <后端>`。

## 迁移第八批：单据统计 / 财务统计 / 三大财务报表 / 销售分析别名（只读，20 页）

仍然是 `REPORT_KINDS` 配置驱动的 `ReportList`，没有新页面组件。

- **单据统计（`/api/erp/flow-stats`，一份 `flowKind()` 出 6 页）**：进货单统计 `/reports/inbound-stats`、销售单统计、移仓单统计、其他入库单统计、其他出库单统计、拆装单统计（`stock_adjust` + 备注标签 `[拆装]`）。维度：按商品 / 按仓库 / 按日期，期间沿用命名区间。
- **财务统计**：收款统计 / 付款统计（`biz-report`，按客户 / 供应商）、费用报表（「按月」「按科目 / 摘要」两段，金额各自是全部费用，不能相加）、收入报表（按月收款）、赠品报表、分享历史、成本重算报告 `/stock/cost-report`（只读，重算本身仍在旧版）、往来统计 `/reports/partner-stats`（`partner-balances`，客户应收 / 供应商应付）、客户分析报表 `/reports/customer-analysis`（`/api/erp/customer-analysis`，环比 / 同比）。
- **三大财务报表（`/api/erp/finance-statements`，需 `erp.finance.view`）**：利润表（汇总 + 收入 / 支出构成，`rowsFrom` 把 `rows` 与 `income_items` / `expense_items` 合成一张表，带「内容」标签）、资产负债表、现金流量表（旧版「账户收支分析(旧)」就是它，已并入）。进销存口径，不是完整会计准则总账。
- **别名**：商品销售分析 / 客户销售分析 = 销售分析的固定维度（`/reports/product-sales`、`/reports/customer-sales`，仍可切维度）；商品进货分析并入进货分析；销售利润分析 / 销售综合统计并入利润分析（旧版本来就是同一接口）。第七批里「后端返回未知报表」的判断有误：这三页旧版实际走 `profit-analysis` / `customer-analysis`，已全部迁完。
- 配置层新增：`rowsFrom(接口原样响应)`（行不止来自 `rows`）。
- 骨架：`e2e-batch8.mjs` 由本机 Qwen3-Coder 起草（100 秒），人工修正：资金单重复建单、按日期维度前要清掉搜索词、成本重算报告两个仓两行、侧栏「报表」菜单展开逻辑。
- 验证：`node scripts/e2e-batch8.mjs <前端> <后端>`。

## 迁移第九批：库存业务新建 / 退换货率设置 / 价格跟踪隐藏 / 通用扩展档案（写操作页）

- **其他入库单 `/stock/other-in/new`、其他出库单 `/stock/other-out/new`、库存调整单 `/stock/adjust/new`**：复用 `SaleOrderEdit` + `DOC_KINDS`（`editOnly` + `noPartner`，权限 `erp.inventory.write`）。库存业务只读列表（`DocReadList`）的「新增 / 点行」和侧栏「+」都改进这些开单页（`docOpenPath` 也跟着走，经营历程点行进对应详情）。
  - 其他入库：有单价（影响成本）；其他出库：无单价（成本由后端按库存均价算）；**库存调整单数量可正可负**（`signedQty`：正数调增、负数调减、0 不允许；窄屏「−」步进可减到负数；`isValidLine` / `calcTotals` / `toBackendLines` / `validateOrder` 都带 `signed` 参数）。
  - 已过账走「红冲」（后端对 `other_in` / `other_out` / `stock_adjust` 支持红冲，库存会被反向冲回）；草稿可改可审。没有往来方：后端会记成「未命名往来」。
- **退换货率设置 `/sales/return-rate`**（`ReturnRateSettings.vue` + `adapters/returnRate.js`）：默认退换货率 % / 预警阈值 % / 备注，读写 `/api/erp/settings/return_rate`（写需 `erp.finance.write` 或 `erp.operators`，没有权限时表单只读）。
- **价格跟踪「隐藏所选」**：`REPORT_KINDS` 新增 `batch` 配置（勾选 → 确认 → POST `/api/erp/price-track/hide`，只写一个本机隐藏集合，不动单据）；`ReportList` 在批量栏显示按钮。**暂不支持恢复**：后端列表恒过滤已隐藏行，也没有「已隐藏列表」接口。
- **通用扩展档案 9 页（`/api/erp/addon`，`ARCHIVE_KINDS` 配置）**：套餐商品 `/goods/combo`、条码对照表 `/goods/barcode-map`、条码方案 `/goods/barcode-plan`、商品协议价格 `/goods/agree`、会员等级 `/members/levels`、设备管理 `/settings/devices`、自定义字段 `/settings/fields`、正文模板 `/sms/templates`、签名管理 `/sms/signs`；另有 **条码管理 `/goods/barcode` 只读**。侧栏「+」进列表并弹出新增（`quick`）。这些都是**登记表**（数据存在系统设置里），不会触发真实业务：不会拆套餐出库、不会真发短信、协议价是否带入开单要看取价规则。
  - **后端行为（已核实，页面按它处理）**：① 条码管理列表每次用「商品档案里有条码的商品」整体覆盖，手工新增的行存下了也不显示，所以页面只读、「+」改为去新增商品；② 设备管理的「类型」字段和接口的 `kind` 路由键同名，提交会冲掉路由键，所以「类型」只读展示、不能改；③ 新增的行排在最前，但列表很长时请用搜索框定位。
- 验证：`node scripts/e2e-batch9.mjs <前端> <后端>`——写操作页逐步用 API 回读落库与库存（其他入库 +40 → 红冲回 0；其他出库 50 → 30 → 草稿不动库存 → 审核 25；库存调整 −5 / +8 / 红冲 → 38；退换货率保存 / 刷新；隐藏后单据与库存不变；9 个 addon 页新增 / 编辑 / 删除都用 `GET /api/erp/addon?kind=` 回读）。脚本骨架由本机 Qwen3-Coder 起草（103 秒），人工修正了辅助函数（点标签 vs 点按钮、确认框选择器）、API 回读写成了 POST、addon 循环、选择器等。

## 迁移第十批：盘点单新建 / 账户调整单·会计凭证 / 剩余扩展档案 / 地址管理

- **盘点单新建 `/stock/check/new`**（`DOC_KINDS.stock_check`：`editOnly` / `noPartner` / `stocktake` / `deletePosted`，权限 `erp.stocktake.write`）：复用 `SaleOrderEdit`，数量 = **实盘数量**，多「账面数」「差异」两列（窄屏卡片摘要「账面 → 实盘（差异 ±N）」）。账面数：草稿时取当前库存（`/api/erp/inventory` 按仓库），**过账后用单据上锁定的 `book_qty`**（后端过账瞬间以库存表为准重算账面数并按差额调库存，盘盈入 / 盘亏出）。
  - **导入全仓商品**：按所选仓库一次导入账面 > 0 的全部商品，实盘数量先填账面数（只改有差异的），单价取成本均价；已有明细会先确认。换仓库后重新取账面。
  - 已过账不能红冲（后端不支持），只能「删除」（后端先反冲库存再删）；库存业务只读列表的「新增 / 点行」、侧栏「+」、经营历程点行都改进这个开单页。
  - **后端限制**：盘点明细数量必须 > 0，**盘到 0 录不进去**（请用库存调整单减库存）；页面校验也按这个提示。
- **账户调整单 `/finance/acct-adjust`、会计凭证 `/finance/voucher`**：并入 `CASH_KINDS`（`ReceiptList` / `ReceiptFormDialog`，`partnerMode:'none'`，带结算账户）。账户调整单金额可正可负（`signedAmount`，不能为 0）；会计凭证已过账不支持红冲，只能「作废」（`undo:'void'`，调 `/api/erp/docs/void`）。新单保存后紧跟一次 `/docs/update` 补写结算账户（同其它资金单）。
  - **后端行为（已核实）**：① 这两类单据过账**不影响现金流量表 / 账户余额**（只记单据）；② 对**负数**账户调整单红冲会生成同号（仍为负）的对冲单，等于再减一次，所以页面对负数调整单**不给红冲**，更正请再开一张正数调整；③ 会计凭证只是带金额的单，没有借贷分录 / 平衡校验。
- **剩余通用扩展档案 17 页（`ARCHIVE_KINDS` + `/api/erp/addon`，登记表，不触发真实业务）**：网店 6 页（网店列表 `/ws/list`、商品下载与对应 `/ws/map`、网店订单 `/ws/orders`、售后单 `/ws/after`、出库单 `/ws/out`、入库单 `/ws/in`）、短信 6 页（设置 `/sms/settings` 单例只能改、套餐 `/sms/packages`、推送规则 `/sms/push`、群发 `/sms/mass`、发送明细 `/sms/detail` 只读、发送量统计 `/sms/volume` 只读）、跨账套迁移及打印模板 `/settings/migrate`、支付通对账单 `/reports/paytong`、以及只读展示的 购买/续期 `/services/buy`、官方商城 `/services/mall`、RFID 报表 `/stock/rfid`。新增 `noAdd` / `noDelete`（单例）、`createOnly`（群发创建后只读，避免改一次重拆一次明细）、`noDefaultStatus`（网店单据状态是自由文本，不默认「启用」）。「+」只给旧版带「+」的页（条码对照表 / 条码方案 / 短信设置 / 套餐 / 支付通等不带）。
  - **群发联动（e2e 核对）**：新增时后端按手机号拆成逐条明细，并累加短信套餐「已用」量、计入发送量统计；页面不真发短信。
- **地址管理 `/archives/address`**：`REPORT_KINDS.address_book`，往来单位通讯录（`/api/erp/address-book`）只读，带「类型」标签。
- 验证：`node scripts/e2e-batch10.mjs <前端> <后端>`（`SKIP_CHECK=1` 可跳过耗时最长的盘点单一段）。盘点单逐步用 API 回读：盘盈 10→12（`book_qty` 锁 10）→ 详情页账面数仍显示 10 → 删除后库存回 10；盘亏 20→15；数量为空报错不新增；导入全仓行数 = 仓库内账面 > 0 的行数，只改 PC 一行后只有 PC 库存变（8→6）；换二仓导入。脚本骨架由本机 Qwen3-Coder 起草（135 秒），人工修正了不少：臆造的 `[data-cell="0|book"]` 选择器、`memo` 字段（接口里是 `remark`）、`ws_orders` 写错 kind、主按钮点成「保存并审核」、导入后的覆盖确认框、短信设置 / 群发块、窄屏路径。

## 迁移第十一批：先修后端问题（**含 Python 改动，上线需重启 zzerp 服务**）+ 迁商品分类 / 会计科目 / 进货走势

后端改动都在泽众自己的 `zezong/`（不碰管家婆），每项配 pytest（`tests/test_batch11_backend.py`，16 个用例；`pip install pytest` 后在仓库根目录 `python -m pytest tests/test_batch11_backend.py`；整套 `tests/` 里原有的 7 个失败是本批之前就有的，与本批无关）和 e2e（`scripts/e2e-batch11.mjs`）。旧版调用方的行为都不变：

1. **账户调整单红冲符号**（`erp_store.red_storno_document`）：原先对资金类单据一律 `-abs()`，负数调整单红冲会得到同号对冲单（等于再减一次）。现在账户调整单红冲 = 金额取反（`SIGNED_CASH_DOC_TYPES`），表头与明细金额一致；收款 / 付款 / 费用 / 收入的红冲仍是 `-abs()`。页面对负数调整单恢复「红冲」按钮。
2. **addon 的 `kind` 冲突**（`addon_store`）：设备管理「类型」字段改名 `device_kind`（原名 `kind` 与请求体里的模块路由键重名，保存会返回「请指定 kind」）。读取时 `field_alias` 把旧数据里的 `kind` 映射成 `device_kind`，旧字段仍保留在行里，旧调用方照读。旧版前端按 `columns` 生成表单，自动用新字段名。
3. **条码管理合并**（`addon_store.list_kind`）：商品档案里的条码（`from_product:true`，id `p<商品id>`，只读）+ 手工登记的条码（可增删改）合并显示，手工行在前；手工条码必填且全表不重复；商品行改 / 删返回「请到商品信息里修改」。页面恢复新增 / 编辑 / 删除，商品条码行锁定为只读（`locked`）。
4. **盘点单实盘数量允许 0**（`create_document` / `update_draft_document` / `replace_document_lines`）：`stock_check` 数量 ≥ 0（负数仍拒绝），盘到 0 过账会把库存清零；其它单据 0 / 负数的规则不变。页面：盘点单新行实盘数量留空（`null` = 还没盘，填 `0` = 盘到没有了），选商品不再默认填 1；`isValidLine(line, 'count')`；没填的行保存报「请填写实盘数量」；卡片摘要显示「实盘还没填」。
5. **价格跟踪已隐藏列表 / 恢复**：`GET /api/erp/price-track?hidden=1` 只列已隐藏行（返回 `hidden` 标记和 `hidden_total`），恢复用已有的 `POST /api/erp/price-track/hide {hide:false}`。页面「价格」维度新增「已隐藏·进货 / 已隐藏·销售」，批量栏在这两个维度里变成「恢复所选」（`batchByDim`）。
6. **商品分类增删改**（`goods_store` + `POST /api/erp/product-categories[/delete|/move]`，权限 `erp.products.write` / `archives.write` / `operators`）：新增 / 改名 / 换父级 / 同级上下移 / 删除。同级不能重名、不能挂到自己的子孙下；改名会同步子孙 `name_path` 和商品档案里按名称文本记的分类；**删除不级联**——有子分类或有商品挂着都拒绝；「未分类」不可删。本地新增的分类 `source='local'`、id 从 900000 起，避开管家婆同步的小号 id。页面 `/goods/category` 复用树形 `CategoryList`（`CATEGORY_KINDS.goods`）。管家婆同步下来的分类也能改，但下次同步可能按 id 覆盖（页面提示）。
7. **会计科目 `/archives/acct`、进货走势 `/reports/purchase-trend`**：评估时「接口不存在」是我看错了入口——两个接口本来就有（`/api/erp/archives/acct`、`/api/erp/purchase-report?kind=daily`），所以后端不用补，只用 pytest 锁住口径，页面直接迁（会计科目是 `ARCHIVE_KINDS.acct` 树形档案，带科目类别；进货走势是 `REPORT_KINDS.purchase_trend`，按日 / 周 / 月 / 季 / 年）。
- 验证：`node scripts/e2e-batch11.mjs <前端> <后端>`（后端要是**本分支的代码**——e2e 脚本里的回读依赖上述后端修复）。脚本骨架由本机 Qwen3-Coder 起草（167 秒），人工修正了正则被转义成 `\\s`、设备名字段（接口里是 `name`）、全局错误提示不在弹窗里、备注是 textarea 等。

## 迁移第十二批：调价单 / 成本调整单 / 拆装单 / 分量盘点单 + 基础设置 / 单据设置 + AI 智管与信息类全部页（**含 Python 改动，上线需重启 zzerp 服务**）

仍内嵌旧版的页从 30 个降到 **4 个**（`成本重算`、`结存`、`系统初始化`、`数据备份/还原`，按老板口径继续保留旧版，见 `docs/sidebar-legacy-map.md`）。顺带并入了 `cursor/top5-e2e-new-pages-1eaa` 的 44px 触控高度 / 无横向溢出断言（`scripts/e2e-top5.mjs`，无冲突）。

**四种单据（口径：按管家婆同名单据做，只写泽众侧，不碰管家婆原库；成本 / 库存口径涉及的做成「草稿 + 确认」两步，确认前不动任何数据）**

- **调价单 `/goods/price-adjust`、成本调整单 `/stock/cost-adjust`**（新增 `zezong/adjust_store.py` + `GET/POST /api/erp/adjust-docs[/confirm|/revert|/delete]`，`tests/test_batch12_backend.py` 15 个用例）。**与 `documents` 表完全分开**（自己的 `adjust_docs` / `adjust_lines` 两张表，建在泽众自己的 `zezong_erp.db`），不进收发货 / 对账 / 报表口径；旧版里这两种单据是「库存调整单 + 备注标签」的凑合做法，会真的动库存数量，本批改成正经语义：
  - 调价单：每行三个「新价」（零售 / 批发 / 进货）可留空 = 不改；**确认时才写商品档案**，并把确认瞬间的旧价记在行上；不动库存、不动成本。
  - 成本调整单：按「商品 × 仓库」调整库存加权成本（`inventory.avg_cost`），**不改数量**；调整金额 = 数量 ×（新成本 − 旧成本），草稿期间页面按当前库存预估，确认时后端按最新数量 / 旧成本重算并记下。
  - 撤销（`revert`）只在「之后没被别的单据改过」时允许（当前值仍等于本单新值才还原），否则拒绝并提示另开一张——例：调整后又入库，加权成本变了，撤销被拒且库存成本不被覆盖。草稿可「作废」，草稿 / 已作废可删除，已确认不可删除。
  - 权限：调价 `erp.products.write`，成本调整 `erp.inventory.write`（仓库 / 老板），`erp.operators` 也可；查看需库存查看或商品写权限。**确认 / 撤销 / 删除按单据真实类型判权限**（不信请求体里的 `kind`，否则只有商品写权限的人能靠 `kind=price` 去确认成本调整单，评审时补的，pytest 锁住）。
- **顺带修的老 bug（Python，`erp_store.replace_document_lines`）**：库存调整单「改草稿」时，数量为负的行（拆出原料 / 减库存）被静默丢掉——新建一路是对的，只有「改单」和「保存并审核」走到整单替换明细才丢，所以拆装单审核后只加成品不扣原料（评审时 e2e 抓到）。现在库存调整单数量可正可负（0 才丢），其余单据规则不变；pytest 锁住。
- **拆装单 `/assembly/doc`、分量盘点单 `/stock/batch-check`**：不改后端，仍是库存调整单（`[拆装]`）/ 盘点单（`[分量盘点]`）+ 备注标签（拆装单统计 `asm_stats` 就是按 `[拆装]` 统计的，口径保持一致）。页面进出都自动补 / 去标签；用别的单据 id 打开会提示「不是拆装单」。拆装单：拆出原料数量填负数、装出成品填正数，新增「按原料成本分摊成品单价」（拆出行总成本 ÷ 装出行总数量，纯函数 `allocateAsmCost`），过账 / 红冲沿用库存调整单；分量盘点单沿用盘点单的账面 / 差异 / 实盘 0 规则。库存调整单 / 盘点单列表里**仍会看到**这两类单据（它们本质就是），没有做排除，避免影响旧行为。

**基础设置 `/settings/basic` / 单据设置 `/settings/doc`**：同一份设置树（`/api/erp/settings/os`）按页签拆成两页，表单由 `adapters/osSettings.js` 的 schema 驱动（字段 / 选项 / 中文文案逐项对齐旧版面板，共 70 多项）：基础设置 = 档案设置 / 通用设置 / 行业特性 / 公司信息；单据设置 = 进销存设置 / 选择商品参数 / 横排打印。**只提交改动过的路径（补丁树）**，不会覆盖别页或别人刚改的项；写权限 `erp.operators` / `erp.archives.write`，没有权限时只读。

**AI 智管 / 信息类页（接口全是已有的，没补后端）**

- 看板（`SmartBoard`，一份 sections 模型驱动，`adapters/smart.js`）：资金风控 `/smart/cash`、人效薪酬 `/smart/payroll`、销售作战 `/smart/sales`、经营参谋 `/smart/advisor`（带「投喂经营 / 微信汇报」）、司令台 `/smart/command`（KPI + 直达新版页的按钮）、组织人才 `/smart/org`（花名册 / 通讯录 + 搜索）、消息 `/smart/msg`（待关注卡片，点进对应新版页）、AI 组织中枢 `/smart/ai-center`（8 个页签只读）、单据同步穿透 `/info/sync`（覆盖表，点单据类型进对应列表）。
- 可操作页：我的待办 `/smart/todo`（待我批 / 我发起 / 消息，通过 / 驳回，发起请假 / 报销 / 用章；**后端不允许审批自己发起的单据**，所以自己的单据详情里不露通过 / 驳回按钮）、工作汇报 `/smart/report`、新手入门 `/service/guide`（`svc_guide` / `smart_onboard` / `smart_help` 同一页，「去办理」直达新版页，「我已完成」手动勾选）、AI 助手录单 `/smart/ai-order`（只出草稿不过账）、合同盖章 `/sales/seal`（选章 → 导入 PDF / 图片 → 在预览上拖动预放 → 盖章 → 下载 / 删除，含「我的印章 / 签名」去底导入；接口与手机 App 同一套）、吸收管家婆 `/smart/absorb`（同步面板，仅老板 `erp.gjp.sync`，只读管家婆、写泽众本地）。资金周转 = 现金流量表（别名）。
- **旧版有入口但后端没有接口、没迁的**：经营参谋里的「参谋 Agent（跑一轮工具）」调用 `/api/advisor/agent`，后端并不存在（旧版点了也是 404），新版不放这个入口；有需要时请先补后端。「许愿池 / 智能报价 / 滞销驾驶舱」不在当前侧栏里，也没迁。
- 路由注意：直接 `import()` 的页面组件必须 `defineOptions({ name: <路由名> })`，否则 keep-alive 不认、`onActivated` 不触发（新手入门页一度整页空白就是这个原因）。

- 验证：`node scripts/e2e-batch12.mjs <前端> <后端>`（设置 / 调价 / 成本调整 / 拆装 / 分量盘点，逐步 API 回读落库与库存联动）、`node scripts/e2e-batch12b.mjs <前端> <后端>`（AI 智管 / 信息类，审批流用另一个用户发起再由陈犇审批）。**后端要用本分支代码，并装有 `requests`（AI 录单）、`openpyxl`（工作汇报）、`pillow`（盖章）**。`e2e-sidebar` / `e2e-batch2b` 里原来拿「成本调整单 / 分量盘点单」当「仍内嵌旧版」的样本，已换成「成本重算 / 结存」，并改为断言成本调整单的「+」进 Vue 弹窗。两份新 e2e 的骨架由本机 Qwen3-Coder 起草（各约 2.5 分钟），人工改了大半：臆造的选择器（`[data-adjust-stock-info]`、`info_sync`、`dashboard` 页签、`[data-todo-error]`）、`await x.innerText().includes()` 的优先级错误、`check(!d.isVisible())` 漏了 `await`、el-input 的 `data-*` 落在 `<input>` 本身（不是外层）、拆装单漏了「添加行」、审批自己的单据会被后端拒绝等。
- **回归注意**：`e2e-top5` 需要一次性库里 T-0001 有「箱=100」换算、T-0002 / H-0003 有 gjp_id（脚本头注释有写），否则「整箱」快捷值断言失败；vite dev 冷启动首次打开新页面会触发依赖重新优化并 reload，`e2e-batch12` 偶发 `Failed to fetch dynamically imported module`，同一 dev server 重跑即过。
- **已有数据**：线上若已用旧版建过 `[调价]` / `[成本调整]` 标签的库存调整单，它们仍在库存调整单列表里，不会自动转成新单据；新调价 / 成本调整单走新表（`adjust_docs`，上线重启服务时会自动建表，不动旧数据）。

## 迁移第十三批：成本重算 / 结存 / 数据备份还原 / 系统初始化 + 概况（**含 Python 改动，上线需重启 zzerp 服务**）

侧栏「内嵌旧版」从 4 个降到 **0 个**（连同一直是内嵌的「概况」一级项一起迁成 Vue 页）。`docs/sidebar-legacy-map.md` 已重新生成，`menu.test.js` 新增断言：侧栏没有 `/l/<id>` 路径、没有指向旧版的「+ 新增」。`LegacyHost` / `legacyStub` 的 iframe 机制没有删，只当「以后新增菜单项还没迁时」的占位兜底。**只写泽众侧，不写管家婆**；本批的后端在 `zezong/backup_store.py` + `zezong/erp_api.py`，`tests/test_batch13_backend.py` 23 个用例（`python -m pytest tests/test_batch13_backend.py`，全部在 tmp 一次性库里跑）。

**旧版里这四项到底做了什么（接口与行为以此为准）**：成本重算 = 预览 + 确认（`GET/POST /api/erp/stock/cost-recalc`）；结存 = 点一下存快照（`POST /api/erp/stock/closing`，历史只有点完才显示）；**数据备份 / 系统初始化旧版其实只是「状态页」**（显示库名 / 商品数 / 草稿数，文案写「生产由本机定时任务复制资料库目录」「已有业务数据时禁止一键清空」），**后端没有备份、还原、初始化接口**。按老板定案「要迁进来」，这两项后端是新补的，不是搬旧版的。

**高危操作统一口径**（`components/DangerConfirm.vue`，判定逻辑 `dangerReady` 有单测）：先看「会发生什么」→ 勾风险提示 → 输入确认词（初始化还要再输账套库名）→ 全部满足「确认」才可点；Enter 不提交、点遮罩不关、窄屏全屏弹窗、按钮 ≥44px。**后端也各自校验确认词 / 勾选**，不信前端。

| 页 | 路径 | 预览（不写数据） | 二次确认 | 备份点 / 回滚 |
|---|---|---|---|---|
| 成本重算 | `/stock/cost-recalc` | 近一年已过账进货加权平均 vs 现成本，列「变化的 N 个」「不变」，变化最大的前 200 条（后端按 \|差额\| 排序，新增 `changed` 字段） | 勾「已看过预览」+ 输「确认重算」 | 请求带 `backup:true`：先打「成本重算前」备份点，**备份失败就不重算**；撤回 = 整库还原到该备份点 |
| 结存 | `/stock/closing` | 新增 `GET /api/erp/stock/closing`（只读）：当前账面预览 + 历史汇总 + 最近一次明细（旧版只有 POST，历史点了才显示） | 勾「知道会覆盖最近一次明细」 | 只存快照，不改库存 / 成本；覆盖的只是上一次明细，历史汇总保留 |
| 数据备份/还原（仅老板 `erp.operators`） | `/settings/backup` | 还原前「现在 vs 还原后」对照（商品 / 往来 / 单据 / 已过账 / 库存）+ 警告（备份后新增了约 N 张单据会消失） | 勾「覆盖当前账套」+ 输「确认还原」 | 还原前**自动备份当前账套**（失败则不还原）；还原错了再还原到「还原前自动备份」；操作记录 `backups/audit.jsonl` |
| 系统初始化（仅老板） | `/settings/init` | 选范围后列「将清空哪些表 / 多少行」+「保留什么」 | 勾 2~3 项风险提示 + 输「确认初始化」+ 再输账套库名 `zezong_erp.db` | 先自动备份（失败则不清空）；清空在**一个事务**里，中途失败整体回滚；清空后可还原到「初始化前自动备份」 |

- **备份**：sqlite 在线备份 API（WAL 下一致、不停服务），先写 `.part` 再改名，副本做 `integrity_check` + SHA-256 登记；落在 `<data_hub>/_系统/backups/zezong_erp-YYYYMMDD-HHMMSS-<kind>.db`（+ 同名 `.json` 元数据），kind = 手动 / 还原前 / 初始化前 / 成本重算前。**范围只有 `zezong_erp.db`**（单据、商品、往来、库存、设置、调整单…）；审批库 `zezong_oa.db`、上传文件、登录会话不在内。备份与账套同一块盘，只防误操作、不防坏盘（页面上写明了）。**没有做「删除备份」**（避免再多一个高危口子），备份会累积，清理需运维手工删（每个约等于账套大小，生产库约 25MB）。
- **还原**：校验备份（编号白名单格式、校验和、integrity_check、含核心表）→ 备份当前 → 用 sqlite 备份 API 把备份**原子写回**正在用的库（不是换文件，进行中的连接不会指到被删文件；失败自动回滚，账套不动）→ 重跑 schema 迁移（还原旧版本备份后补齐新列 / 新表）。
- **初始化范围**：`business` = 单据 / 明细 / 库存 / 库存流水 / 分仓库存缓存 / 调价·成本调整单 / 单据分享 + 结存快照；`all` = 再加商品 / 分类 / 单位 / 价格 / 上下限 / 客户供应商。**不动**操作员 / 岗位权限 / 系统设置 / 仓库档案（都在 `erp_settings`）/ 管家婆。清空后单据编号从 0001 重新开始。**与旧版口径的差别**：旧版文案是「已有业务数据时禁止一键清空」，现在改成「老板 + 多重确认 + 自动备份」后允许，已在页面上要求额外勾选「清空已有单据与库存」。
- **概况 `/overview`**（只读，旧版一直是内嵌的一级项）：收入 / 销售成本 / 费用 / 利润四卡（含月环比）、按日趋势（利润 / 收入 / 成本 / 费用 / 毛利率）、结算账户、应收应付排行、今日销售、热销商品，接口是已有的 `/api/erp/overview?period=`，口径文案沿用旧版。旧版「智能分析」页签（热销商品）并入本页最下面一块。
- **权限**：成本重算 `erp.inventory.write` / `erp.products.write`（同旧后端）；结存查看 `erp.inventory.view` / `write` / `erp.stocktake.write`，生成 `erp.inventory.write` / `erp.stocktake.write`；备份 / 还原 / 初始化只认 `erp.operators`（老板），非老板进页面只看到「仅老板」提示，直接打接口也被拒。登录名「委外审计」= 张正博（所有权帐号）。
- 验证：`python -m pytest tests/test_batch13_backend.py`；`node scripts/e2e-batch13.mjs <前端> <后端>` —— **会真的还原 / 初始化，只能对一次性库跑，并且要给它单独起一对后端 + vite（不要和全套回归共用库）**，单据超过 5000 张的后端脚本会拒绝运行；`e2e-sidebar` 改成「0 个内嵌旧版 + 逐个打开每个菜单页」。
- e2e 骨架本想让本机 Qwen3（127.0.0.1:18080）起草，但它需要 API key（无 key 返回 401），我没去读密钥，e2e 由人工直接写；评审 / 修正点见 PR 说明。
- **回归注意**：① vite dev 冷启动会触发依赖重新优化（`504 Outdated Optimize Dep` / `Failed to fetch dynamically imported module`），多个 vite 共用同一个 `node_modules/.vite` 缓存目录会互相踩，临时跑目录要给每个 vite 独立的 `node_modules`（符号链接逐包）；② 开发机上别的会话可能占着常用端口（5198 就被别人的 vite 占着），e2e 前先 `lsof` 确认前端 / 后端端口是自己的，**别让 vite 代理指到生产 8765**。

## 提速一轮（erp-speed）：怎么量、改了什么

**量法（改前改后各跑一遍，同一台机器同一份数据）**

1. 起一个指向「库副本」的后端（`config.json` 的 `data_hub` / `database_path` 指到 `/tmp` 下的副本，别对真实库）：`python -c "from zezong import seal_mobile_server as s; s.main(8790)"`。
2. 起 HTTP/2 + TLS 仿真前端（线上是 nginx HTTP/2，后端自带 :8765 是 HTTP/1.0 无 keep-alive，直接量会把「请求数多」的分包策略量差）：`node scripts/bench-h2-proxy.mjs --dist dist --api http://127.0.0.1:8790 --port 8443`。
3. 跑基准：`PROFILE=mobile RUNS=5 node scripts/bench-speed.mjs https://127.0.0.1:8443/web`（`mobile` = 10Mbps / 60ms RTT / CPU 4x；`lan` = 不限速；`SCENARIOS=login,home,sales,sales390,goods,report,neworder`）。每个场景冷缓存、热缓存各量一次，输出「可操作时刻 / FCP / 请求数 / JS 字节 / 接口明细与重复请求」。
4. 改分包 / 预取这类不改功能的东西，再跑 `node scripts/smoke-routes.mjs https://127.0.0.1:8443/web`：整页逐个打开全部静态路由，记 pageerror / console error / 4xx5xx / 白屏，改前改后对比。

**这一轮改了什么**（数字见 PR 说明）

- 后端 `erp_store.get_setting`：菜单 / 权限 / 操作员名册一次请求会读上千次设置，原先每次新开 SQLite 连接。现在按「库文件 + WAL 的 mtime/size」做读缓存（任何进程写库都立刻失效；刚写过的库不缓存），`/api/me` 与 `/api/erp/menu` 从约 150ms / 440ms 降到约 15ms / 50ms。
- 后端 `list_warehouses` 汇总算了两遍，改为一遍；静态包 gzip 结果按文件版本缓存（原先每个请求重压一遍，`vendor-element` 约 45ms CPU）。
- `index.html` 内联脚本提前发 `/api/me`，和 JS 包下载并行；路由守卫等 `/api/me` 时并行预取目标页的分包（原先 me 回来才开始下载）。
- 构建分包：Rolldown `advancedChunks` + `includeDependenciesRecursively:false`，el-table / 日期选择 / 树不再被卷进入口，登录页少下约 60KB（压缩后）JS。
- 销售订单（及共用本页的进货订单）列表：首次进入先取最近 100 张秒出首屏，首屏画完再取完整 2000 张替换；仓库名单 30 秒内复用。

## 提速第 2 轮：入口瘦身 + 订单列表服务端分页

- **路由 / 菜单不再 import `api/adapters/*`**：它们只要各「单据种类 / 页面」的路径、路由名、标题、权限等几个字段，却把列配置、规范化函数一起拉进了入口（压缩后约 50KB）。现在读脚本生成的 `src/config/kindsMeta.js`（`node scripts/gen-kinds-meta.mjs` 重新生成，`--check` 只校验）；适配器仍是唯一数据源，`src/config/kindsMeta.test.js` 会校验生成文件是最新的、且与适配器逐字段一致。**改了适配器里 `routeName / listPath / path / menuId / title / group / newPath / writePerm(s) / addText / editOnly / quick` 之一，要重新生成**（测试会提醒）。需要新字段就改脚本里的 `FIELDS`。
- **`GET /api/erp/docs` 服务端分页**（向后兼容）：带 `offset` 才走新路径，返回 `rows`（一页）+ `total`（当前筛选的总张数）+ `sums`（`total_qty / total_amt / paid_amt` 合计）；`limit` 每页（上限 500）；`sort`（白名单：`docNo docDate remark statusLabel partner totalAmt warehouse salesperson totalQty paidAmt`）+ `order=asc|desc`，次级排序固定 `id` 倒序，翻页稳定；`q` 在 SQL 里搜单号 / 往来 / 备注 / 仓库 / 明细商品名与货号（`% _` 按字面量），**不再是「取完 limit 条再在内存里搜」**；`warehouses=仓一,仓二` 精确多选。不带 `offset` 的老调用（`limit` 一把取、`q` 在内存里过滤）行为不变，其它列表（收付款单、库存业务单据）仍用老调用。
- **销售订单 / 进货订单列表（`SaleOrderList.vue`）**：宽屏按页翻（每页 20/50/100），窄屏「加载更多」每次追加 20 张；排序、搜索、仓库多选、合计都由后端算；「导出」按当前筛选 + 排序分批取全部（上限 5000 张）。原先「只能看最近 2000 张」的限制取消（13.7k 张可翻）。
- 已知差异：文本列（客户名称、备注、仓库、业务员、状态）后端按字符编码排序，不是前端原来的拼音排序；数字 / 日期 / 单号列无差异。

## 沟通（窄屏底栏第 5 个 Tab：今日汇报 + 同事私信）

- 底栏六 Tab：首页 / 客户 / 商品 / 报表 / **沟通** / 我的（`layouts/bottomTabs.js`），右上角红点 = 未读汇报 + 私信。路由 `/chat`（`views/chat/ChatHome.vue`：置顶「今日汇报」+ 同事列表）、`/chat/report`（`ChatReport.vue`）、`/chat/dm/:peer`（`ChatRoom.vue`）；进房间 / 汇报频道时底栏隐藏（路由 `meta.hideTabs`）。≥1024 无底栏，路径可直达，不进侧栏菜单。
- 后端 `zezong/work_chat.py`，由 `seal_mobile_server` 的 `/api/chat/*` 转发，**只写泽众自己的 SQLite**：`<data_hub>/_系统/zezong_chat.db`（消息 / 图片索引 / 已读水位）+ `zezong_chat_files/<年月>/`（图片文件）。不碰管家婆；独立于 `zezong_erp.db`，推库三件套（`push_zzerp_db_vps.sh`）不会覆盖它。**国内主站与海外备选各有一份聊天库，互不同步**。
- 接口（会话鉴权，`X-Zezong-Token`；图片 `<img>` 用 `?token=`）：`GET /api/chat/contacts`、`GET /api/chat/unread`、`GET|POST /api/chat/reports|report`（`date` / `after`；POST `{text, images:[{data_b64}], scope: all|dept, date?}`）、`GET|POST /api/chat/dm`（`peer` / `after` / `before` / `limit`；POST `{to, text, images}`）、`GET /api/chat/image/<id>`。
- 可见性：汇报 `scope=all` 全员、`scope=dept` 仅发送人所在部门（`access.depts_of` 交集），本人永远可见，高管 / 审计管理员全可见；私信仅双方（总经理也不行），图片读取同样校验。同事列表 = 登录名册去掉自己和 `AI·` / `Local·` 服务账号。
- 限制：文字 ≤4000、一次 ≤6 张图、单张 ≤6MB，按文件头认 JPG / PNG / GIF / WebP（不信 mime）；前端发送前把长边压到 ≤1600。不做撤回 / 删除 / 语音 / 视频；WebSocket 后置，首版短轮询（房间 3s、汇报 5s、会话列表 15s、红点 30s，页面不可见暂停）。
- 与既有「工作汇报」（`/api/report`，写 xlsx 到 `工作汇报/`）互不影响，本版没有把沟通里的汇报回写 xlsx。
- 验证：`npm test`（`utils/chatModel.test.js`、`layouts/bottomTabs.test.js`）；后端 `python -m pytest tests/test_work_chat.py`；e2e `node scripts/e2e-chat.mjs <前端> <后端>`（一次性后端 `scripts/e2e_tmp_server.py --password ''`；两个浏览器上下文验证汇报可见范围、私信、红点、短轮询、刷新仍在、第三人取图 403）。
