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
npm run e2e      # 列表卡片化 e2e（需后端 :8765 + npm run dev；Chrome 路径用 CHROME_PATH）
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

- `src/components/list/AppList.vue`：`mode=auto`，视口 ≥1024 表格、<1024 卡片流；列配置 `card: 'title' | 'sub'` 决定上卡片的字段（1 标题 + 2 副字段 + 状态 Tag）。纯函数在 `cardModel.js`（有单测）。
- 已接入：商品 `ProductList`、销售订单 `SaleOrderList`；窄屏商品分类改为顶部下拉，编辑入口在商品详情弹窗里。客户/供应商/采购/库存/报表/设置仍是「即将上线」占位页。
- `scripts/e2e-cards.mjs`（`playwright-core` + 本机 Chrome）：窄屏截图 390×844、宽屏 1920×1080。
