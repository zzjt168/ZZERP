# web/ — 泽众智管 Vue 新版（Phase 1 脚手架）

Vite + Vue 3 + vue-router + pinia + axios。当前只有脚手架：没有 Element Plus，没有 Layout，业务页面尚未迁移。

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
npm test         # utils 纯函数单测（node --test）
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
