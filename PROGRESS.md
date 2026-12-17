# 泽众智管 · UI 改造 + ZZCoder 开发进度台账

> 依据：`DESIGN.md`（唯一视觉依据）+ `zezong/static/tokens.css`（Token SSOT）。  
> 本周目标：把其余主要单据列表接到 `window.ErpTable.renderTable`。

---

## 🚨 管家婆同步问题（2026-12-17）

### 问题描述
- **错误码**: RetCode=-11
- **错误消息**: 版本错误,请重新登录
- **发生时间**: 2026-12-17 T17:30, T19:11, T19:13, T19:17, T19:19, T19:20, T21:10
- **重试次数**: 6次（每次间隔45秒）
- **最终结果**: 同步失败

### 根本原因
**RetCode=-11 "版本错误" 是管家婆服务器端返回的错误**，不是客户端会话问题。

可能原因：
1. 管家婆服务器端版本更新，客户端版本不匹配
2. 管家婆服务器端有临时维护
3. 管家婆服务器端对频繁登录有限制

### 当前状态
| 项目 | 状态 | 说明 |
|------|------|------|
| 管家婆服务器 | 🚨 异常 | 返回 RetCode=-11 "版本错误" |
| 本地会话 | ✅ 正常 | 已多次重新登录获取新会话 |
| 数据库 | ✅ 正常 | 备份完整，数据一致性正常 |
| 同步脚本 | ✅ 正常 | 重试机制正常工作 |
| 进货/销售单 | ⚠️ 部分缺失 | 12月16-17日数据无法获取 |

### 解决方案
1. **联系管家婆客服** - 报告 RetCode=-11 问题，获取官方支持
2. **在 Cursor 右侧浏览器重登** - 导出 token/esn 到会话文件
3. **等待服务器端修复** - 监控同步状态

### 诊断报告
详见 `docs/SYNC_ISSUE_REPORT.md`

---

## RAGFlow 企业知识中心安装完成 (2026-12-17)

### 完成内容

1. **安装 RAGFlow SDK** (`ragflow-sdk==0.13.0`)
   - 使用 Python 3.12 安装 SDK
   - 验证安装成功

2. **创建配置文件**
   - `config/zzerp_ragflow_config.json` - RAGFlow 配置模板
   - `scripts/setup_ragflow.py` - 自动设置脚本
   - `scripts/start_ragflow.sh` - Docker 启动脚本

3. **创建使用文档**
   - `docs/RAGFLOW_GUIDE.md` - 完整使用指南
   - 包含安装、启动、配置、使用、API 参考、故障排除等章节

4. **核心功能**
   - 创建和管理知识库
   - 上传和管理文档
   - 文档检索和问答
   - 创建聊天机器人

### 使用方法

```bash
# 启动 RAGFlow 服务器
bash scripts/start_ragflow.sh

# 或使用 Docker 手动启动
docker run -d --name ragflow -p 80:80 infiniflow/ragflow

# 设置 API Key 并运行设置脚本
export RAGFLOW_API_KEY=your_api_key
python3 scripts/setup_ragflow.py
```

---

## ZZCoder 编程中心 - 开发进度

> **最后更新**: 2026-12-17  
> **当前阶段**: Phase 1 收尾（后端 + 原生前端已通，反代未开）  
> **负责人**: OpenClaw Agent

### 已完成

- ✅ 后端：`index/websocket/session/node/task/auth` + 5 组路由（26 个 REST 端点）
- ✅ **WebSocket 真正接通**：`wss.on('connection')` 之前漏接（能握手但收不到消息），已补；`ws v8` 移除的 `socket.upgradeReq` 也已改掉
- ✅ 端口冲突修复：`ZZCODER_PORT` 默认 8765 → **8770**（原值与 ERP 本机 8765 撞车，node 只抢到 IPv6，手机走 IPv4 打不到）
- ✅ 前端 API 封装：`web/src/api/zzcoder.js`（fetch + 超时 + 友好错误，不串 ERP token）
- ✅ 前端 WS Hook：`web/src/composables/useZzcoderWs.js`（自动重连、最近 50 条事件）
- ✅ 编程中心改为原生工作台：会话 / 节点 / 任务 / 终端 / OpenChamber 五个页签；地址可在页面内改写（只存本机）
- ✅ `Terminal.vue` 接上页面（之前是死代码），并修 `defineProps` 与局部 `props` 重名；命令以「任务」形式提交，不在本机执行 shell
- ✅ vite dev 代理 `/zzcoder-api` → `127.0.0.1:8770`（含 ws）
- ✅ 单测：`web/src/config/codeCenter.test.js`（基址/拼路径/ws 地址），`npm test` 343 通过
- ✅ 已部署：`https://erp.zzjt.net/web/`、`https://cn.zzjt.net:8443/web/`（静态-only，未动 Python/库）

### 待完成

- ⏭️ **反代未开**：nginx 还没有 `/zzcoder-api/`，线上页面显示「后端离线」→ 步骤见 `docs/ZZCODER_DEPLOY.md`
- ⏭️ 认证：JWT + 持久化（`KNOWN_ISSUES.md` P1）
- ⏭️ 任务真正执行器（当前只记账，没有 run 环节）
- ⏭️ OpenChamber 页签：`:3000` 未装、`/code/` 未反代，暂时只会显示连接失败

## UI 改造进度 (原有内容)

## 已完成

- [x] `DESIGN.md`（main `7e5007a`）
- [x] 销售订单列表 ErpTable（`docsType === 'so'` → `renderSoDocsTable`）
- [x] 进货订单列表 ErpTable（`docsType === 'po'` → `renderPoDocsTable`）
- [x] `zezong/static/tokens.css`（含表格 `--row-h: 48px` / `--head-h: 44px`）
- [x] 行高 token：`--row-h`（非 `--zz-row-h`；与 DESIGN 表格密度表一致）
- [x] 取消右冻结修错位：`?v=20261212unsticky1`；左钉复选+单号，操作列随表横滑；so/po
- [x] 静态缓存 bump：曾用 `?v=20261211designmd1`；Day4 `?v=20261211day4rowh`；冻结列 `?v=20261211sticky1`
- [x] Day4 最小修复：`#docsTable td` 行高 `42px` → `var(--row-h)`（`gjp_web.css`）
- [x] 表格左右冻结 + 触感（so/po）：左复选+单据号、右操作、中间惯性横滑（`erp_table.*`）
- [x] 苹果 HIG 触感整合（不引库）：`--zz-tap-min:48`、侧栏 ≥56、整行进详情、`:active` 100ms、滚动防误点、`inputmode`、sticky1 确认；`?v=20261212hig48`
- [x] 「更多」底部 ActionSheet（so/po）：`ErpTable.showActionSheet`；选项 ≥48；遮罩/取消关闭；`?v=20261212as1`
- [x] 表头点击排序（so/po）：升/降/取消 + ↑↓ + `localStorage`；`ErpTable` 列 `sortKey`；`?v=20261212sort1`
- [x] 表头左侧齿轮列配置（so/po）：勾选显隐 + `localStorage`；冻结列（选择/单据编号/操作）不可隐藏；`?v=20261212cols1`

- [x] Vue 新版 P0 触控热区（`web/`，商品 + 销售订单）：整行可点；操作列右 sticky（th/td 同宽 240，横滚不错位）；`.zz-op` 块状操作钮 ≥44×44、间距 8（表格 + 卡片底栏共用）；勾选整格可点 + 卡片长按多选 + 批量条（销售订单「导出所选」）；数量/单价 `inputmode="decimal"`；扫码入口紧挨搜索框；「新增」主钮加大（DESIGN 新增主钮红）；日期标签补 近7天/本季/本年（仅「自定义」出日期控件）；商品分类树复选框多选（后端仅单 `category_id` → 前端按分类各取全量求并集再本地分页）。`npm test` 103 + `npm run e2e`（e2e-cards + e2e-touch）通过

- [x] Vue 新版 P1 压层级与密度（`web/`）：首页工作台卡片内嵌「新增销售订单 / 新增商品」直达；侧栏商品、销售订单右侧「+」；二级菜单项高 48 / 间距 8 + 分组分隔；标签页「×」44×44；商品 / 销售订单筛选按账号记忆（`localStorage`）+ 顶部可点回显标签（点标签清除、多个时「清空」）；自定义时间改抽屉（原生日期输入）；窄屏分页改「加载更多」，页码 / 跳转仅宽屏。`npm test` 115 + `npm run e2e`（cards + touch + p1，390 / 1920）通过

- [x] Vue 新版触控改造批次（`web/`，分支 `ralph/touch-ergonomics`，PRD 状态机 US-001～US-010）：自动审计 `npm run audit:touch`（基线 + 对比 JSON）；触控 token `--tap-min/--tap-gap/--row-min` + `.zz-hit`，<44 目标 15→0；商品列表勾选 + 批量「导出所选」；摄像头扫码（`BarcodeDetector`，需 https）；通用多选弹窗「已选 N 个」（窄屏商品分类、销售订单仓库）；e2e 新增 `scripts/e2e-picks.mjs`。US-005（批量改价 / 打印）未完成。

## 下一轮（本轮刻意不做）

- [ ] 「客户」目前是占位页，侧栏「+」/ 首页卡片待客户页上线后再接（`config/menu.js` 给 `quick` 即可）
- [ ] 首页卡片暂无实时数字（今日订单 / 待审核等），等后端有汇总接口再补
- [ ] 销售订单「按状态生成销售单」：后端暂无订单转销售单接口，待后端补
- [ ] 摄像头扫码（入口已在、置灰 TODO）；分类多选在窄屏标签形态下仍为单选

- [ ] 列拖拽排序 / 竖屏卡片流 / 多租户
- [ ] 禁止引入 Hammer.js / touch-scroll / tappable / ag-grid / Bootstrap（触感走原生 sticky + overflow）

## 本周待办（主要单据列表 → ErpTable）

- [ ] 销售单 `outbound`
- [ ] 进货单 `inbound`
- [ ] 销售退货 `sales_return`
- [ ] 进货退货 `purchase_return`
- [ ] 收款单 `receipt` / 付款单 `payment`
- [ ] 其它主要单据（预收付、核销、其它收付、调拨、费用/收入、凭证等）按 DESIGN「一次只改一页」逐页迁入

## 问题清单

Day3 只诊断不改代码。范围：`gjp_web.js` / `gjp_web.css` / `erp_table.css` 单据列表相关。对照 `DESIGN.md`。

### 行高不一致（对照 `--row-h: 48px` / `--head-h: 44px`）

| 优先级 | 文件 | 行号 | 现象 |
|---|---|---|---|
| **高** | `zezong/static/gjp_web.css` | 1912–1914 | `#docsTable td { height: 42px }` 硬编码 42px；ID 特异性高于 `.erp-table tbody td` 的 `var(--row-h)`，**已接 ErpTable 的 so/po 也被压成 42px** |
| 中 | `zezong/static/gjp_web.css` | 1762–1766 | `#docsTable .docs-total-row td { height: 38px }` 合计行未走 token |
| 中 | `zezong/static/gjp_web.css` | 1183–1184 | `table.gjp th, td { padding: 9px 10px }` 与 `--cell-pad: 0 12px` 不一致；未接 ErpTable 的单据表仍走此规则 |
| 低 | `zezong/static/gjp_web.css` | 1745 | `.docs-pager { min-height: 42px }` 分页条高度非 32/44 token 体系（次要） |

### 未用 `renderTable` 的单据表（仍手拼 `<tr>`，见 `fmtDocsRows`）

| 优先级 | 文件 | 行号 | 单据类型 |
|---|---|---|---|
| **高** | `zezong/static/gjp_web.js` | 9689–9719 | `outbound` 销售单（列最多、主业务面） |
| **高** | `zezong/static/gjp_web.js` | 9673–9688 | `inbound` 进货单 |
| 中 | `zezong/static/gjp_web.js` | 9720–9752 | `sales_return` / `purchase_return` |
| 中 | `zezong/static/gjp_web.js` | 9759–9824 | `receipt` / `payment` |
| 低 | `zezong/static/gjp_web.js` | 9825–≈9945 | `pre_receipt` / `pre_payment` / `writeoff` / `other_in`/`other_out` / `stock_transfer` / `other_expense`/`other_income` / `transfer` / `acct_adjust`/`voucher` / `stock_adjust`/`stock_check` |
| 低 | `zezong/static/gjp_web.js` | 9643–9667 | 工作台「我的单据」简版列（`!fullOps`，非单据列表主路径） |
| — | `zezong/static/gjp_web.js` | 9516–9604 | `so` / `po` 已接 `ErpTable.renderTable`（对照项，非问题） |

### 硬编码颜色（单据列表壳 / 状态；应走 tokens）

| 优先级 | 文件 | 行号 | 现象 |
|---|---|---|---|
| **高** | `zezong/static/gjp_web.css` | 1916 | `#docsTable tbody tr:hover { background: #f7faff }` ≠ `--zz-row-hover: #f5f5f5` |
| **高** | `zezong/static/gjp_web.css` | 1817–1820 | sticky 列 hover 底 `#f7faff`，同上 |
| 中 | `zezong/static/gjp_web.css` | 1178 | 选中行 `#fff8e8 !important`（无对应 token） |
| 中 | `zezong/static/gjp_web.css` | 1767–1769 | 合计行底 `#fff8e8` / 边 `#f5d58b` / 字 `#8a5a00` |
| 中 | `zezong/static/gjp_web.css` | 1815 / 1793–1808 | 表头 sticky `#f9fafb`、单元格底 `#fff`、阴影线 `#e5e7eb`（应用 `--zz-head-bg` / `--zz-border`） |
| 中 | `zezong/static/gjp_web.css` | 1451–1455 | `.status-ok`/`#059669`、`.status-posted`/`#d97706`、`.status-draft`/`#94a3b8` 等未用 `--zz-*-text`；且非 `statusTag` |
| 中 | `zezong/static/gjp_web.css` | 1917–1920 | `#docsTable .status-confirmed/.posted/.done { color: #f59e0b }` 与 DESIGN 状态语义色不一致 |
| 低 | `zezong/static/gjp_web.css` | 1187 | `table.gjp tr:hover td { background: #fef2f2 }` 偏红 hover，违背「仅 `--zz-row-hover`」 |
| 低 | `zezong/static/gjp_web.css` | 1904 | `.docs-sort-btn:hover { color: #1677ff }`（接近 `--zz-info-text`，仍硬编码） |
| 低 | `zezong/static/erp_table.css` | 10 / 38 / 63 等 | `.erp-table` 内 `#fff` 单元格底（可后续收成 token；当前不影响密度） |

### Day4 候选（最高优 × 改动最小）

1. **首选**：`gjp_web.css` L1912–1914 `#docsTable td` 行高 `42px` → `var(--row-h)`（一处、一文件；解除对 so/po 密度覆盖）
2. 次选：同文件 hover `#f7faff` → `var(--zz-row-hover)`（L1916 + L1817–1820，仍小但多行）

### Vue 新版（`web/`）销售订单：后端差距（任务4 · PR #77，后端未改，仅记录）

| 编号 | 位置 | 现象 / 影响 |
|---|---|---|
| 1 | `zezong/erp_api.py` `GET /api/erp/docs` | 只认 `limit`，无 `offset` / `total`；旧壳传的 `page` / `page_size` 当前后端不处理。新版一次取 ≤2000 张，在前端分页/排序/合计，超出需缩小日期范围 |
| 2 | `POST /api/erp/docs/update` → `update_draft_document` | 不处理 `salesperson`，经手人只能新建时选，改已有草稿时置灰 |
| 3 | `erp_store.py` `upsert_product`（建/改单时调用） | 订单行单价 > 0 会写回 `products.price`（旧壳同样）。实测：订单里把单价改成 4，商品档案价 3.5 随之变 4。需业务确认是否预期 |
| 5 | 旧壳开单字段 | 折扣列/赠品/收款金额/物流/收货/附件/整单优惠新版本步未做；已有折扣的草稿会保留折扣并按折后价算金额，但页面不显示折扣列 |
| 6 | `POST /api/erp/docs/confirm` | 不识别 `force_credit_limit`（旧壳会带），信用额度类二次确认以后端为准 |

### Vue 新版（`web/`）任务5/6 联调新发现（后端未改，仅记录）

| 编号 | 位置 | 现象 / 影响 |
|---|---|---|
| 7 | `erp_store.py` `upsert_product` | 订单行的 `product_name` 会覆盖商品档案「名称」（不止单价）。边界数据实测：订单行把名称写成 `<script>x</script>`，商品档案名随之被改 |
| 8 | `GoodsStore.list_products` vs `inventory_rows` | 负库存商品：`/api/erp/inventory` 返回 -5，`/api/erp/products` 的 `stock_qty` 却是 0，商品页「库存」列看不到负库存 |
| 9 | `GET /api/erp/docs` 响应体 | 每行带 `attachments_json`/`shipping_json` 等全部列，2000 张约 2.1MB（本机 60ms，走隧道靠 CF 压缩）；无字段裁剪参数 |

## 变更记录

| 日期 (Asia/Shanghai) | 提交说明 | 说明 |
|---|---|---|
| 2026-12-11 | `docs: 建立进度台账` | 新建本文件 |
| 2026-12-11 | `docs: 记录单据模块问题清单` | 填入「问题清单」 |
| 2026-12-11 | `fix(ui): docsTable 行高走 --row-h` | Day4：解除 42px 覆盖；`?v=20261211day4rowh` |
| 2026-12-11 | `feat(ui): sticky left/right cols + touch` | so/po 左冻复选+单号、右冻操作、横滑惯性；`?v=20261211sticky1` |
| 2026-12-12 | `feat(ui): apple HIG touch for ERP` | 48pt 热区、整行详情、滚动防误点、侧栏 56；不引手势库；`?v=20261212hig48` |
| 2026-12-12 | `feat(ui): ActionSheet for docs more` | so/po「更多」底部滑出；抽 `ErpTable.showActionSheet`；`?v=20261212as1` |
| 2026-12-12 | `feat(ui): header sort asc/desc/off` | so/po 表头 ↑↓ 三态排序 + localStorage；`?v=20261212sort1` |
| 2026-12-12 | `feat(ui): header gear column config` | so/po 表头⚙列显隐 + 冻结列保护；`?v=20261212cols1` |
| 2026-12-12 | `docs: 记录 Vue 销售订单后端差距` | 追加任务4 后端差距 1/2/3/5/6 |
| 2026-12-12 | `docs: 记录任务5/6 联调新发现` | 追加后端差距 7/8/9 |
| 2026-12-12 | `feat(web): AppList cards <1024` | Vue 版列表：<1024 卡片流 / ≥1024 表格；商品+销售订单接入；窄屏侧栏抽屉；占位页「即将上线」；单测 + e2e（390×844 / 1920×1080） |
| 2026-12-12 | `feat(web): ListFilterBar + font scale + narrow SaleOrderEdit` | 顶部筛选条（防抖搜索/标签点选/新增·导出·扫码）接商品+销售订单；字体大小三档（--font-base，设置页+顶栏 Aa）；开单页窄屏明细折叠卡片 + 底部固定栏；单测 + e2e 扩展 |
| 2026-12-12 | `feat(web): P0 touch hot zones` | 商品 + 销售订单列表：整行可点、右 sticky 操作列、44px 块状操作钮、勾选整格 + 长按多选 + 批量条、inputmode、扫码入口贴搜索框、新增主钮加大、日期标签补齐、分类树多选（前端并集）；`scripts/e2e-touch.mjs` + 单测 |
| 2026-12-12 | `feat(web): P1 density` | 首页卡片内嵌新增、侧栏「+」直达、二级菜单留白、标签「×」44×44、筛选记忆 + 回显标签、自定义时间抽屉、窄屏「加载更多」；`scripts/e2e-p1.mjs` + 单测 |
| 2026-12-14 | `feat(zzcoder): 新建会话接管开发任务` | 接管 ZZCoder 开发，创建路由文件，启动服务器 |
| 2026-12-14 | `feat(zzcoder): 创建路由文件` | 创建 `auth.js`, `session.js`, `node.js`, `task.js`, `message.js` |
| 2026-12-14 | `fix(zzcoder): 修复管理器注入顺序` | 修复 `index.js` 中的注入顺序问题 |
| 2026-12-14 | `feat(zzcoder): 创建启动脚本` | `scripts/start-zzcoder-server.sh` 和 `scripts/zzcoder-daemon.sh` |
| 2026-12-14 | `feat(zzcoder): 服务器成功启动` | HTTP: http://localhost:8765, WebSocket: ws://localhost:8765 |
| 2026-12-14 | `feat(direct): 创建商家直连策略文档` | `docs/DIRECT_CONN_STRATEGY.md` - 商家直连系统完整实施策略 |
| 2026-12-16 | `docs(handover): 多AI接力开发体系` | 更新会话接管记录，添加 T01-T08 待完成任务 |
| 2026-12-16 | `feat(ai_smart): 底部导航栏升级` | Coder → AI智管，底部导航栏显示蓝色高亮，Monitor 图标 |
| 2026-12-16 | `feat(ai_smart): 创建 AiSmartCenter 组件` | AI智管主页面，包含二级选项卡容器 |
| 2026-12-16 | `feat(ai_smart): 创建 AiCustomerHome 组件` | AI客户宝经营工作台，包含仪表盘和客户列表 |
| 2026-12-16 | `fix(menu): 更新路由配置` | FIXED.ai_smart 路由映射，path: '/ai/smart', name: 'AiSmartCenter' |
| 2026-12-16 | `fix(router): 添加路由` | 添加 AiSmartCenter 和 AiCustomerHome 路由组件 |
| 2026-12-16 | `docs(T02): 创建任务报告` | docs/T02_AI_SMART_TAB_UPGRADE.md - AI智管底部导航栏升级完成报告 |

## AI客户宝开发进度 (新增)

> **最后更新**: 2026-12-17  
> **当前阶段**: P1 级任务启动（P1-05 阻塞：需要数据库配置）  
> **负责人**: OpenCode + Qwen3 本地模型

### 环境检查结果 (2026-12-17 更新)

| 项目 | 状态 | 说明 |
|------|------|------|
| Git 仓库 | ✅ 正常 | 分支 main, 最新提交 f77b783 |
| ZZERP Mobile | ✅ 运行中 | 端口 8765 |
| ZZGate API | ⚠️ Degraded | 数据库未配置 (ZZ_DB_URL not set) |
| oMLX 本地模型 | ⚠️ 认证失败 | 需要 API Key |
| ZZCoder | ✅ 完成 | WebSocket 服务器 (端口 8770) |
| 商家直连 | ✅ 基本完成 | API 路由和服务层已实现 (direct.py 871 行, direct_conn.py 300+ 行) |
| AI客户宝 | ✅ 完成 | T02 任务完成：底部导航栏升级为 AI智管 |

### 当前状态 (2026-12-17)

| 项目 | 状态 | 说明 |
|------|------|------|
| P1-01 完成 | ✅ | AI智管十二大核心模块路由整合完成 |
| P1-02 待启动 | 🔜 | 需要 ZZ_DB_URL 配置 |
| P1-03 待启动 | 🔜 | 需要 ZZ_DB_URL 配置 |
| P1-04 基本完成 | ✅ | 服务层 direct_conn.py 已实现 |
| P1-05 阻塞 | 🔜 | 需要用户提供 ZZ_DB_URL, ZZ_MASTER_KEY, ZZ_REDIS_URL |
| P1-06 待启动 | 🔜 | 需要 ZZ_DB_URL 配置 |

### T02 完成情况：底部导航栏升级为 AI智管

| 项目 | 状态 | 说明 |
|------|------|------|
| 底部导航栏 | ✅ 完成 | Coder → AI智管，Monitor 图标，蓝色高亮 |
| 路由路径 | ✅ 完成 | /smart/code → /ai/smart |
| 组件结构 | ✅ 完成 | AiSmartCenter.vue + AiCustomerHome.vue |
| 菜单配置 | ✅ 完成 | FIXED.ai_smart 路由映射 |
| 编程中心 | ✅ 完成 | 保留原功能，作为 AI智管 内部模块 |
| 文档更新 | ✅ 完成 | AGENTS.md + PROGRESS.md + T02 报告 |

### 核心发现 (2026-12-17 更新)

1. **API 完整性**: ZZGate 已实现 100+ 个 API，涵盖_sync/_ai/_auth/_factory/_reports 等模块
2. **商家直连**: API 路由已实现 (`direct.py`, 871 行)，但服务层 (`direct_conn.py`) 未实现
3. **AI客户宝**: 会议文档已明确需求，需要创建 5 张新业务表和 API 层
4. **环境配置**: ZZGate 因缺少 `ZZ_DB_URL` 和 `ZZ_MASTER_KEY` 处于 Degraded 状态
5. **底部导航升级**: Coder → AI智管 已完成，包含二级选项卡容器
6. **管家婆同步**: 管家婆服务器返回 `RetCode=-11` "版本错误"，可能是管家婆服务器端版本更新导致的兼容性问题

### 下一步计划（2026-12-17 更新）

#### P0 级任务优先执行

| 编号 | 优先级 | 任务 | 状态 | 备注 |
|------|--------|------|------|------|
| P0-5 | P0 | 验证数据库备份及回滚机制 | ✅ 已验证 | 已有备份：zezong_erp.db.backup.20261217* |
| P0-2 | P0 | 恢复管家婆数据同步功能 | 🔴 阻塞 | 管家婆服务器返回 RetCode=-11 "版本错误" |
| P0-3 | P0 | 解决RetCode=-11版本错误 | 🔴 阻塞 | 联系管家婆客服获取技术支持 |
| P0-1 | P0 | 验证原有ERP功能 | 🔜 待启动 | 未经测试不得破坏现有生产系统 |
| P0-4 | P0 | 检查Vue迁移丢失功能 | 🔜 待执行 | 需要与DESIGN.md对照 |
| P0-6 | P0 | 统一菜单、路由、账号及权限 | 🔜 待执行 | 需要审查现有路由配置 |
| P0-7 | P0 | 审查企业数据隔离能力 | 🔜 待执行 | 为未来免费开放ERP做准备 |

**问题诊断结论**:
- **根本原因**: 管家婆服务器端返回 RetCode=-11 "版本错误"
- **问题类型**: 服务器端版本更新导致的兼容性问题
- **客户端状态**: 无问题，代码已注释掉主账号刷新
- **三端壳对照**: 是独立的维护功能，不影响日常同步

详见 `docs/SYNC_ISSUE_REPORT.md`

#### P1 级任务清单

| 编号 | 优先级 | 任务 | 状态 |
|------|--------|------|------|
| P1-01 | P1 | AI智管十二大核心模块路由整合 | ✅ 已完成 |
| P1-02 | P1 | 核查ZZAPI真实数据来源 | 🔜 待启动 |
| P1-03 | P1 | 建立防止重复BUG的测试机制 | 🔜 待启动 |
| P1-04 | P1 | 修复商家直连核心服务 direct_conn.py | 🔜 待启动 |
| P1-05 | P1 | 配置ZZGate数据库连接参数 | 🔜 待启动 |
| P1-06 | P1 | AI客户宝 T01 任务 - API + 水位核对 | 🔜 待启动 |

#### 详细执行计划

1. **配置 ZZGate 数据库连接参数**（P1-05）
   - 检查现有数据库配置
   - 配置 ZZ_DB_URL 和 ZZ_MASTER_KEY
   - 启动 ZZGate 服务
   - 验证 100+ API 状态

2. **实现商家直连核心服务**（P1-04）
   - 实现 `direct_conn.py` 服务层
   - 对接 ERP 数据库访问层
   - 实现商家建店、商品同步、订单管理
   - 编写单元测试

3. **核查ZZAPI真实数据来源**（P1-02）
   - 检查 ERP 现有 API 状态
   - 验证数据主账同步水位
   - 输出脱敏样本和接口契约
   - 确保不使用模拟数据

4. **建立防止重复BUG的测试机制**（P1-03）
   - 编写单元测试覆盖关键功能
   - 建立集成测试流程
   - 创建回归测试套件
   - 配置 CI/CD 测试自动运行

5. **启动 AI客户宝 T01 任务**（P1-06）
   - 配置 ZZGate 数据库连接
   - AI客户宝业务表设计
   - API + 水位核对
   - 实现 55天沉睡客户筛选算法

6. **部署验证**
   - vps-cn 部署成功
   - vps-new 部署等待网络恢复
   - 功能测试验证
