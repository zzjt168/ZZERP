# 触控审计（US-001）

390×844 触屏视口（Playwright / playwright-core，已在 devDependencies）下量化三类触控违规 + 「新建销售单」路径成本，输出 JSON，用于后续 US-002…US-018 前后对比。

```bash
cd web
# 前置：后端 + 前端可访问；默认前端 :5173（npm run dev），后端 :8765
npm run audit:touch
# 对 /web/ 构建产物 + 一次性后端（推荐用来出基线；AUDIT_SAVE=1 才真保存销售订单）
BASE=http://127.0.0.1:8766/web API=http://127.0.0.1:8766 AUDIT_SAVE=1 LABEL=after-US-002 npm run audit:touch
```

环境变量：`BASE` `API` `CHROME_PATH`（默认探测 macOS/Linux Chrome）`OUT_JSON`（默认 `baseline.json`）`OUT_DIR`（截图，默认 `out/`，已 gitignore）`LABEL` `AUDIT_SAVE`。

**默认不点最后的「保存」**（该步仍计 1 次点击），避免往真实库写单；只对一次性后端（config.json 指向 /tmp + `scripts/seed-demo.mjs`）设 `AUDIT_SAVE=1`。

## 口径

- 逐屏沿主滚动容器扫描；只算当前屏「点得到」的元素（中心点 `elementFromPoint` 命中；被抽屉遮罩/固定栏盖住的不算）。
- 嵌在 select / 日期 / 数字框 / 复选框 / 按钮 / 菜单项内的内层元素并入外层。
- `smallTargets`：宽或高 <44px 的可点元素数（跨页面状态累加，同一元素在不同状态可能重复出现）。
- `tightPairs`：同一屏上互不嵌套的可点元素边到边距离 <8px 的对数（含 0px 贴合、重叠）；`tightPairsWithSmallTarget` 为其中至少一方 <44px 的子集（误触风险最高；整行菜单/标签的 44+ 贴合另计在差值里）。
- `numericMissingInputmode`：数量/单价/价格/金额/折扣/条码、`type=number`、`el-input-number` 的可编辑输入缺 `inputmode=decimal|numeric` 的个数（搜索框不计）。
- 流程 `flowNewSaleOrder`：从首页起，☰ → 销售 → 销售订单 → 新增订单 → 选客户 → 选商品 → 数量 → 保存；`taps` 为 tap 次数，`keyboardFocuses` 为「可编辑文本输入获得焦点」次数（相邻同一元素不重复；readonly / `inputmode=none` 不计），即会弹出软键盘的次数。

页面状态：首页、商品列表、新增商品弹窗、销售订单列表、新增销售订单（空/已选客户商品）、侧栏抽屉（销售展开）。
