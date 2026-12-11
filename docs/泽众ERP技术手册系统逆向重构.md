# 泽众 ERP 技术手册 · 系统逆向重构

> **地位**：公司**应用技术指南唯一本源（SSOT）**——泽众智管 / 管家婆吸收 / 停租口径 / 开放 API / 压力测试结论 / 功能数量，都以本文为准。  
> **维护文件（Git SSOT）**：仓库内 `docs/泽众ERP技术手册系统逆向重构.md`（本机绝对路径：`/Users/admin/AI_Workspace/zezong-zhiguan/docs/泽众ERP技术手册系统逆向重构.md`）  
> **资料库同步副本（不进 Git）**：`/Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md`（每日维护后必须 `cp` 对齐）  
> **来源底稿**：微信《ERP系统逆向重构与技术实现手册.docx》（2026-07-26）  
> **实现仓库**：`/Users/admin/AI_Workspace/zezong-zhiguan`（GitHub：`zzjt168/ZZERP`）  
> **资料库（不进 Git）**：`config.json` → `data_hub`（本机：`/Users/admin/ai-hq/泽众人效管理系统/`）  
> **维护节奏**：**每日维护**（有改动就当天写进本文；无改动也在当日结束前核对文首日期与 §7）  
> **最近修订**：2026-12-12（合并 main：保留 sticky/ErpTable 与探活 HEAD。此前 2026-12-10：线上 vps-new 经 Mac SSH 反向隧道访问本机 Qwen：`127.0.0.1:11234`→`:1234`；合同 `docs/LOCAL_LLM_API.md`「线上 VPS 经反向隧道访问」；商店 `docs/vps-qwen-tunnel.md`。2026-12-09：本地 LLM 统一网关 `LocalLlmClient` 默认 `:18080`，回退 Unsloth `:1234`；探活 HEAD：`do_HEAD` 修复 `/`·`/api/*` 不再 501；`/api/health` 增 `accepts_head`；电子继承 vps-new `:8877` KeepAlive + ICU export return + HEAD。分册见商店 `docs/zzerp-einherit-strengthen.md`）

本文是**可执行技术手册**：战略路径来自底稿，细节以本仓库真实代码与当日落地为准。  
「还不能停租」的尺子见 `docs/REPLACE_READY_GATE.md`。  
专题文档（压力测试、Open API、停租门槛等）是**分册**，不得另起第二份「总手册」与本文打架。  
分册数字与本文冲突时：**以本文 + 当日 `sim_pollution catalog` 刷新结果为准**，并回头改分册。

---

## 0. 一页纸复盘（核心洞察 · 给老板/新人）

> 公司内部 ERP 技术复盘摘要。细节见后文章节；本页只钉**背景、亮点、避坑**，避免口头传说漂移。

### 0.1 项目背景（清晰四条）

| 项 | 口径 |
|----|------|
| **痛点** | 管家婆 iShop 是封闭 SaaS，官方不卖断完整 API，数据所有权与自家系统脱节 |
| **策略** | 逆向协议层 → 自建 **泽众智管（ZZERP）** → 顶栏「吸收管家婆」由老板节奏逐步切换 |
| **终局灵魂（V2.0）** | 不是「单公司 ERP / 多公司拼接」，而是 **Group Operating System（集团经营操作系统）**：一套经营团队 · 多主体独立核算合规 · 共享仓与所有权库存 · AI 五流检查（见 §1.0 · `docs/GROUP_OPERATING_SYSTEM.md`） |
| **里程碑** | **P1** 先把管家婆能力蒸馏到可停租 → **P2** 再全面落地 Group OS；`replace_ready=50`→真人试用无翻车→`100` 才建议正式停租 |

### 0.2 技术亮点

| 模块 | 方案 | 亮点 |
|------|------|------|
| **协议逆向** | 直连 HTTP + CDP 页内 `fetch` | 绕过网关 **405**；复用浏览器登录态（`JWTModelToken` + `esn`） |
| **多单位** | 品名解析 `/R` `/D` `/X`（盘/包/箱） | 自动拆包装单位；库存与成本一律按「个 / PCS（个）」 |
| **库存公式** | 实际 − 订单占用 = 可用 | 对齐管家婆可销口径，降低超卖 |
| **概况四卡** | `zezong/gjp_kpi.py` | 偷师 BusinessRealTimeSurvey：收入含其他入库、成本净退货、费用=费用科目+其他出库；**列表合计≠首页卡片** |
| **红冲** | 生成负数单 + 原单保留 | 禁止物理删账；业财一体 |
| **Open API** | `/api/erp/*` | 给人效 / 盖章 / 司令台等自家系统调用 |

### 0.3 避坑清单（强制记住）

| # | 坑 | 正确做法 |
|---|----|----------|
| 1 | **405 ≠ 封 IP** | 多为缺浏览器会话头 / 非浏览器指纹；先换 CDP 页内 fetch、核对 `gjp_web_session.local.json`，**勿盲换出口 IP** |
| 2 | **侧栏 150 ≠「上万功能」** | 对外只报 catalog 主口径：**约 150 个飞出叶子已接通**；勿夸大 |
| 3 | **Token 无刷新接口** | 泽众服务重启 → 全员重新登录；管家婆网页会话过期 → 微信重登再吸收 |
| 4 | **分类 `TRIAL-*` / `SIM-*` 是测试污染** | **不是**管家婆生产分类；侧栏出现怪分类 → `PYTHONPATH=. python -m zezong.sim_pollution purge`（已含分类清理） |
| 5 | **API token 必须用 `JWTModelToken`** | `sessionStorage.loginInfo` 里的 `jwtToken` 会列表空回；扫码后以 `JWTModelToken` 写入会话 |
| 6 | **详情同步勿把已过账降成草稿** | 缺 `StateText` 时曾误标草稿 → 销售分析本月变负、成本为 0；吸收路径已禁止降级，详见 §3.1.1 / `gjp_bill_sync` |
| 7 | **概况 KPI ≠ 销售单列表合计** | `SaleBillPC.costtotal` 未净退货；费用单勿把 `AdditionalList`（现金）加进金额；详见 `docs/gjp-learning/OVERVIEW_KPI_SSOT.md` |

### 0.4 管家婆概况算法（一句话）

**概况四卡** = 经营全景（含其他入/出库、退货冲成本）；**销售分析** = 纯销货。完整公式、对拍样本、运维排查见 **§3.5**。

展开见：§1 战略、§2 协议与 405、§3 业务逻辑（含 §3.5 概况 KPI）、§5 运维、§6 FAQ、`REPLACE_READY_GATE.md`。

---

## 1. 项目概述与战略路径

### 1.0 ZZERP V2.0 核心战略：Group Operating System（集团经营操作系统）

> **TASK-ZZERP-0010** · 2026-07-28 老板定稿。  
> **旧称废弃**：勿再把本项目叫「ERP 多公司」。正式灵魂名 = **集团经营操作系统（Group Operating System, GOS）**。  
> **全文分册**：`docs/GROUP_OPERATING_SYSTEM.md`（背景 / 三层模型 / 双层库存 / 内部交易 / 五流 / AI / 驾驶舱）。

#### 1.0.1 使命（一句话）

**一套经营团队，管理多个公司主体：统一经营 + 独立核算 + 独立纳税 + 独立合规；AI 持续检查五流一致性。**

#### 1.0.2 阶段锁（强制 · 防飘）

| 阶段 | 做什么 | 验收尺子 |
|------|--------|----------|
| **P1 · 当前** | **完全理解、消化、学习管家婆**，把管家婆能力 **100% 集成**进 ZZERP（1:1 对拍 + 能力矩阵 + 停租闸门） | `GJP_*` 台账 · `replace_ready` · Customer Zero 替代率 |
| **P2** | 落地 GOS：物理库存 ≠ 主体所有权库存；内部交易自动链；集团驾驶舱；五流（含所有权流） | `group-business/` + GOS 分册验收项 |
| **P3** | AI 集团经营协调器（发现/建议；主体与税务仍人工确认） | Exception Center · 五流日检 |

**P1 未完成前**：可以预留 `legal_entity_id` / ownership 字段，**禁止**用「先做集团架构」跳过管家婆蒸馏与页面 1:1。

#### 1.0.3 三层 + 双层库存（钉死）

```text
Group（泽众集团）→ Company Entity（泽众/泽连/港源/香港/包装…）→ Business（业务属集团，再挂主体）

Physical Inventory（仓里有多少）＝ Σ Company Ownership Inventory（货属于谁）
```

不相等 → AI 报警。共享物理仓、分清所有权——这是 GOS 相对「单公司 ERP」的分水岭。

#### 1.0.4 开发原则（P2 起强制；P1 以蒸馏为准）

新模块默认：多主体 · 集团经营 · 共享团队 · 共享物理仓 · 主体所有权库存 · 内部交易可自动生成 · AI 五流检查。  
**不允许**新模块按「单公司 ERP」思维设计（P2+）。

---

### 1.1 目标

原系统为 **管家婆 iShop SaaS**（`web.graspishop.com` / `*.graspishop.com`），官方不愿把完整 API 卖断给我们。泽众路径：

1. **协议层偷师**：抓登录态与业务接口，把主数据 + 单据灌进本地库。  
2. **自建 ERP（P1）**：泽众智管（ZZERP）先做到管家婆能力可替代；自带开放 API，给人效 / 盖章 / 司令台调用。  
3. **完全替代（P1 末）**：团队无感切换后，停点「吸收管家婆」，日常只开泽众。  
4. **Group OS（P2+）**：在可停租的真系统上，升级为集团经营操作系统（§1.0）。

### 1.2 三阶段（底稿 + 现状 · 对齐 GOS）

| 阶段 | 目标 | 当前口径（2026-07-28） |
|------|------|------------------------|
| **逻辑复制（P1 主航道）** | 菜单、单据、库存、分类、权限 **100% 消化管家婆** | 侧栏 **150** live；蒸馏明白度 / 能力矩阵见 `GJP_DISTILL_SCORE.md`；**未宣称 100%** |
| **优化超越** | 性能、自家 API、手机/Mac/网页一套壳；预留 GOS 字段 | `docs/OPEN_API.md`；`legal_entity` / 四流填写位已起步 |
| **完全替代 → Group OS** | 停租管家婆后，全面落地双层库存 / 内部交易 / 五流 / 集团驾驶舱 | **尚未正式停租**：`replace_ready≈50`；GOS 全文见分册 |

### 1.2.1 功能数量口径（防打架 · 强制）

历史上曾出现 **87 / 135 / 150** 三种写法，根因是「不同脚本、不同时点」的快照被当成同一指标。

| 指标 | 权威来源 | 2026-07-26 当日 | 含义 |
|------|----------|-----------------|------|
| **侧栏飞出叶子（主口径）** | `PYTHONPATH=. python -m zezong.sim_pollution catalog` → `docs/FEATURE_CATALOG.md` | **150** live / 0 soon | `FULL_MENU` 各导航飞出层 `items[]` 叶子数 |
| 原子检查点预算 | 同上 catalog | ≈**130** | 深测拆开的检查点，**不是**「上万功能」 |
| 可「＋新增」开单入口 | 同上 catalog | **44** | 带 `can_new` 的叶子 |
| 菜单闭环审计 ok | `scripts/menu_closure_audit.py` → `docs/MENU_CLOSURE_AUDIT.md` | 历史快照曾写 **135** | 闭环分级审计；**数量以 catalog 为准**，审计文只谈「是否假 live」 |

**对外 / 对老板只报主口径**：侧栏约 **150** 个入口已接通；细测再啃约 **130** 个原子点。  
改菜单后必须重跑 catalog，并同步改本文 §1.2 与 `CAPABILITY_TRUTH.md`。

### 1.3 老板节奏（近三日定稿）

> 🔴 **2026-07-27 张总下令（写进手机 / MEMORY）**：下个月**停止租用管家婆**，全部过渡到自研泽众ERP。  
> **先 1:1 复制精髓（架构·样式·交互·口径）→ 团队无感切换 → 熟悉后再升级。**  
> 现阶段禁止自创交互；每个页面须浏览器对拍管家婆，未到 100% 不算完成。

- **第一步 = 完全一样**：单据与状态能覆盖进泽众；页面布局与管家婆一致。  
- **「吸收管家婆」按钮**：只能 **老板岗** 点，节奏由老板把握；某一天全员无感切换后不再点。  
- **顶栏右侧**：只显示员工姓名（如「张正博」），不带岗位。  
- **终局**：自己的 ERP + 正式 API；不再绑死管家婆。

### 1.4 重要事实：没有「官方开发手册」

**管家婆 iShop 从未对外公开 API 接口文档或技术开发手册。**  
它是封闭 SaaS，核心逻辑与数据结构保密。网上所谓「教程」多为：

- 最终用户操作指南（如何开单 / 盘点）→ 对逆向帮助有限  
- 第三方插件商（聚水潭、万里牛等）对接说明 → 易误导，不是 iShop 私有协议真相  

因此策略不是「找官方手册」，而是：**把 Cursor / 泽众代码当成「写了系统但没写文档的离职员工」**——用提问、压力测试、对照通用 ERP 规范，逼出逻辑，写进本白皮书。

#### 三类更有价值的替代信息源

| # | 来源 | 用法 |
|---|------|------|
| 1 | **通用 ERP 业务逻辑** | 核对库存（实际/可用/占用）、移动加权成本、单据状态机、红冲≠删除 |
| 2 | **国内 ERP JSON 字段规律** | 抓包应出现 BillID/单据号、Partner、Qty/Price/Discount、Status…；若是 `field1/field2` 则可能是缓存壳 |
| 3 | **压力测试（图灵题）** | 负库存 / 红冲 / 多单位 —— 用真库跑通并写报告 |

#### 通用逻辑核对（摘要 · 与代码对齐）

完整公式见 `docs/ERP_CALC_口径.md`。泽众当前常用可销口径：

```
实际库存 on_hand     = inventory.qty
订单占用 reserved    = max(0, 已过账销订数量 − 已按订单号转出的已过账销售出库数量)
可用库存 available   = 实际 − 订单占用
```

- **草稿不占可用、不进实际**；**已确认销订占可用**；正式出库减实际并释放占用。  
- **成本**：仓维度 `inventory.avg_cost`（移动加权）；进货入库重算；出库过账写 `cost_price` / `cost_total`。  
- **状态机**：草稿（不动账）→ 过账（扣库存/记往来）→ 部分执行 → 结案；**红冲**生成负数单抵消，禁止物理删账。  

#### 已跑压力测试（结论内联 · 详情分册）

详见 **`docs/ERP_LOGIC_PRESSURE_TEST_2026-07-26.md`**（2026-07-26 实跑 + 架构补充）：

1. 负库存过账 → **拦截**  
2. 红冲（未收款）→ **红字新单 + 原单保留 + 库存回滚**  
3. 多单位 → **开单入口中间件强制 ×rate**（不改 `_move_stock`）  
4. 并发超卖（库存=1 / 8 进程）→ **1 成功 7 拦；库存不为负**（SQLite `isolation_level=IMMEDIATE` 写锁，`zezong/erp_store.py`）  
5. 业财：已收款再红冲 → **默认拦截**；`auto_red_cash=True` 时先红冲收付款再冲本单（实现：`ErpStore.red_storno(..., auto_red_cash=)`，**不是** `gjp_one_click.py`）  
6. 性能口径：过账/红冲样例均 ≪ 2s  

脚本：`scripts/erp_arch_pressure_supplement.py` · JSON：`docs/_pressure_arch_supplement.json`

### 1.5 停租量化（与闸门一致）

脚本分 `replace_ready`（见 `docs/REPLACE_READY_GATE.md`）：

| 分 | 含义 |
|----|------|
| **0** | 门槛 1–5 未全绿 |
| **50** | 门槛 1–5 **自动化全绿**，进入「等人试一周」 |
| **100** | 第 6 条人工确认：至少 1 人连续 7 天只开泽众、无致命差错后，才建议停租 |

**「自动化约 50」= 分数 50，不是 50%、不是 50 单/天。**  
建议老板确认真人周时额外盯：连续 7 天无不可解释库存金额差、无紧急被迫回开管家婆开单。

---

## 2. 核心技术方案：协议层逆向与本地服务

### 2.1 协议层逆向（非纯 RPA）

区别于只靠点 UI 的 RPA：直接分析管家婆 H5 / 报表 Network，复用浏览器登录态，向 `graspishop` 网关发合法 JSON。

| 通道 | 模块 | 说明 |
|------|------|------|
| 直连 HTTP | `zezong/gjp_web_client.py` · `gjp_live_pull.py` | 列表/详情灌库；本机 urllib / 非浏览器指纹易被网关 **405** |
| 浏览器页内 fetch | `zezong/gjp_browser_sync.py` | CDP 页内 `fetch`（带页面 Cookie / 同源头），绕过 405 |
| 经营历程倒推 | `docs/ERP_REVERSE_FROM_LEDGER.md` | 全量历程 ≈ 业务事件总账 |
| 一键吸收 | `zezong/gjp_one_click.py` · `absorb.py` | 顶栏「吸收管家婆」 |

接口笔记：`zezong/gjp_api_sync.md` · 公式：`docs/gjp-learning/FORMULA_SSOT.md`。

### 2.2 本机服务（网关 + ERP 壳）

- **统一入口**：`http://127.0.0.1:8765/`（`zezong.seal_mobile_server`）  
- **登录页品牌标语**（`seal_mobile.html` `.sub`）："打造全球首个真正面向集团经营的 AI Native Group Operating System，让一个经营团队管理多个公司主体，实现共享经营、共享仓库、共享 AI，同时保证每个公司主体独立核算、独立纳税、独立合规，并通过 AI 持续检查五流一致性与经营风险。"  
- **电脑 / 手机同 WiFi**：`http://<本机IP>:8765/`（IP 以当日局域网为准，勿写死过期地址）  
- **职责**：进销存网页壳 + 开放 API + 盖章/扫描相关接口 + 管家婆会话复用  
- **仓库根**：开发机默认 `/Users/admin/AI_Workspace/zezong-zhiguan`；克隆后用相对路径 `docs/…`、`PYTHONPATH=.`，资料库路径读 `config.json` 的 `data_hub`

> 底稿写的「纯代理网关 5–60ms」是目标架构描述；当前落地是 **泽众自有 ERP 服务**，同时挂管家婆吸收通道。日志严禁明文 Token/密码。

### 2.3 风控与高可用（已落地要点）

| 机制 | 做法 |
|------|------|
| **405 降级** | 直连失败 → **立刻**改 CDP / 页内 fetch（`gjp_browser_sync`）。405 **≠** 一定封 IP：多为非浏览器环境 / 缺会话头被网关拒；**勿盲换出口 IP**，先换通道、确认 `gjp_web_session.local.json` 仍有效 |
| **登录态复用** | `_系统/gjp_web_session.local.json`；微信扫码后由脚本续用 |
| **限流** | 灌库分页 + pending 限额；高峰勿暴力打满（必要时页间短间隔） |
| **污染隔离** | 测试数据打 `[ZEZONG_SIM]` / `SIM-` 或试用 `[ZEZONG_TRIAL]` / `TRIAL-`，可一键硬删 |

```bash
PYTHONPATH=. python -m zezong.sim_pollution list
PYTHONPATH=. python -m zezong.sim_pollution purge
```

---

## 3. 核心业务逻辑规范

### 3.1 库存

- **实际库存**：`inventory.qty`（已入库且未出库），**一律按基本单位「个」(PCS)**。  
- **可用库存**：`实际 − 订单占用`（见 §1.4；占用主要来自已过账销售订单未发量）。  
- **过账才动真库存**；草稿不扣实际、不占可用。  
- **负库存拦截**（2026-07-26 试用挖坑已修）：库存不够禁止出库过账。  
- **默认仓**：快速开单按「库存最多仓」选仓，避免货在鄂州却扣默认仓。  
- **并发**：出库过账走 IMMEDIATE 写锁，避免超卖。  
- 批次 / 加权平均：对齐 `docs/ERP_CALC_口径.md` 与公式 SSOT；与管家婆分差可用期初调整平账。  
- **成本**：元/**个**（对齐管家婆「成本价 … 元/PCS」）；禁止把箱价/盘价写进 `products.cost`。

### 3.1.1 多单位（端子 / 胶壳 · 品名解析 SSOT）

管家婆「单位信息」是权威；品名里的 `/R` `/D` `/X` 是可解析提示。泽众写入 `product_units`，开单入口 `_normalize_qty_to_base` 折成个再扣库。

| 品类 | 品名片段 | 管家婆单位信息 | 箱/中包装/个 |
|------|----------|----------------|--------------|
| 端子 | `13K/R 52K/X` | 1盘=13000个，1箱=52000个 | **1 / 4 / 52000** |
| 端子 | `6500/R 26K/X` | 1盘=6500，1箱=26000 | **1 / 4 / 26000** |
| 胶壳 | `100/D 1200/X`（如 **174262-2**） | **1包=100个，1箱=1200个** | **1 / 12 / 1200** |
| 胶壳 | `1500/X` | 1箱=1500个 | **1 / — / 1500** |
| 胶壳 | `450/D 2700/X` | 1包=450，1箱=2700 | **1 / 6 / 2700** |

硬规则：

1. **`/R` → 盘**；**`/D` → 包**（管家婆辅助单位名是「包」，不是「袋」）；**`/X` → 箱**。  
2. `K` 后缀 ×1000（`13K`=13000）。  
3. 比例第三位永远是**每箱个数**（X）。  
4. 回填：`PYTHONPATH=. python -m zezong.pack_unit_backfill --apply --force --fix-cost`  
5. 验收：`tests/test_pack_unit_parse.py`（含 174262-2 与管家婆详情对拍）。

### 3.2 单据状态机（泽众实现口径）

主路径：草稿 → 过账（确认）→ 可红冲留痕（正式单不用「已作废」作列表档）。  
单号字头对齐管家婆（见经营历程倒推）：

| 字头 | 含义 |
|------|------|
| XSDD / XSD | 销售订单 / 销售单（出库） |
| JHDD / JHD | 进货订单 / 进货单（入库） |
| XSTH / JHTD | 销售退货 / 进货退货 |
| SKD / FKD | 收款 / 付款 |
| QTRK / QTCK / YCD / PDD / KCTZ | 其它入出 / 移仓 / 盘点 / 调整 |

**高级查询「单据状态」必须分列表（管家婆原样，勿混）：**

| 列表 | 状态勾选 |
|------|----------|
| 进货订单 / 销售订单 | 草稿 · 已过账 · **部分调用** · 已完成 |
| 进货单 | 草稿 · 已过账 · 已结算 · 已红冲（**无**部分调用） |
| 销售单 | 草稿 · 已过账 · 已结算 · 已红冲 · **超期单据** |

说明：「部分调用」只属于**订单转单执行态**（一单可分多次转进货单/销售单）；进货单/销售单是按批次入库/出库的正式单，没有「半成品」状态。  
悬停备注（泽众口径）：**已红冲**＝「该单据已通过退货单或红字单据进行冲销」；**超期单据**＝「超过3个月未收到款的单据」（筛选按业务日≥3个月且未结算）。

红冲：账务抵消；退货：物理回库 + 应收冲减——勿混用。

权限：仓管才能出入库过账；销售多半开销订——故意分岗，见 `docs/ERP_RBAC_FROM_GRASP.md`。

### 3.3 商品分类（管家婆真源）

分类以管家婆为准，本地表 `product_categories`。**正式分类清单**（2026-07-26 老板核对）：

```
端子类 → TE / JAE / MOLEX / 国产
胶壳类
义仓备灾储备类
住宅用品
线材类 · 线束类
提成加项 · 提成减项
辅材类 → 包装箱 / 标签碳带墨盒 / 盘子盘面 / 盘环 / 胶带；胶水
防水塞类 · 名酒类 · 烟草类 · 水果类
百货类 → 绣花
办公用品类 · 电商箱子 · 电商选品
未分类
绣花成品类 · 绣花辅材类 · 包装成品类 · 包装辅料类
绣花/刺绣图案 · 帽子辅材类 · 帽子成品类
```

**「未分类」**：管家婆侧存在的兜底桶，仅用于导入/暂挂；正式商品应尽快归入业务类，避免报表与提成统计脏数据。  
**坑（已修）**：试用深测会建 `TRIAL-分类-YYYYMMDD-…`；旧清理只删单据/商品、**不删分类**。  
已修：`sim_pollution.purge_pollution` / `purge_pollution_categories` 同步清 `SIM-`/`TRIAL-` 分类。  
**坑（已修 · 分类点选过滤）**：库里「未分类」常为 `id=0, parent_id=0`。前端建树若对 `id=0` 再取 `parent_id=0` 的子列表，会把全部根分类当子孙并自引用，侧栏可炸到数十万节点，点击后主线程卡死、列表仍显示全库。对齐管家婆：点叶子只看该叶（如 TE→6），点父类含子类（端子类→143）；`id=0` 禁止再展开根列表。筛选参数：`category` + `category_id`。

### 3.4 财务期初

- 应收 / 应付：按未结销售 / 采购汇总。  
- 库存期初：库存快照 → 期初入库（或 Excel 吸收，见近三日「实时库存0.xlsx」）。  
- 现金银行：资金模块期末作期初。  
细节：`docs/OPENING_AND_COST_ACCEPTANCE.md`。

### 3.5 经营概况四卡（管家婆偷师 · 运维必读）

> **目的**：把 2026-07 本月与管家婆截图对拍学到的算法，固化成公司应用口径，避免后人又拿「销售单列表合计」当首页。  
> **代码 SSOT**：`zezong/gjp_kpi.py`  
> **分册**：`docs/gjp-learning/OVERVIEW_KPI_SSOT.md` · `docs/ERP_CALC_口径.md` §3 · `docs/gjp-learning/FORMULA_SSOT.md`  
> **回归**：`tests/test_gjp_kpi.py`

#### 3.5.1 管家婆值得学的六点（优点 / 计算方法）

| # | 优点 / 方法 | 运维含义 | 泽众怎么落地 |
|---|-------------|----------|--------------|
| 1 | **列表合计 ≠ 概况卡片** | `SaleBillPC` 列表的 `costtotal` 是「未净退货」的销货成本；管家婆首页 `CostTotal` 会再冲回退货成本 | 概况只走 `overview_kpi`；**禁止**把销售单列表合计贴到首页四卡 |
| 2 | **复式分录只计损益侧** | 费用单里 `FeeDetailList`=费用科目，`AdditionalList`=现金/银行（付钱账户），金额相同不能加两次 | 吸收：`gjp_bill_sync` 账户行 `amount=0`；抬头用详情 `Total` / FeeDetail 合计 |
| 3 | **首页是经营全景** | 其他入库进「收入」、其他出库进「费用」（如混料调整），不是狭义「销售收入」 | 概况：`+other_in`、`+other_out` |
| 4 | **退货双向冲回** | 退货既减销售额，也减销售成本；详情 API 常把退货 `CostTotal` 置 0，概况仍按内部成本净额 | 成本=`出库成本−退货成本`；缺成本用 `estimate_return_line_cost`（SKU 历史出库成本率×退货额） |
| 5 | **只认已过账** | 草稿不进四卡 | `documents.status='confirmed'` |
| 6 | **利润恒等式极简** | `利润 = 收入 − 销售成本 − 费用`（四卡不含「其他收入单」） | 同构；利润表可另行列「其他收入单」 |

#### 3.5.2 两套口径（不要混）

| 场景 | 口径名 | 公式要点 | 代码 |
|------|--------|----------|------|
| 首页概况四卡、利润表主卡、环比/日趋势 | **经营全景** | 收入含其他入库；费用含其他出库；成本净退货 | `gjp_kpi.overview_kpi` ← `ErpStore.dashboard` |
| 销售分析（业务员/客户/商品）、销售日报 | **纯销货** | 实际销售=出库−销退（**不含**其他入/出库）；成本仍净退货 | `gjp_kpi.sales_pure_kpi` |

口诀：**「实际销售」≠「概况收入」**。混料入库会抬概况收入，但不应出现在商品销售排行。

#### 3.5.3 概况四卡公式（强制）

```
收入     = Σ已过账销售出库 − Σ已过账销售退货 + Σ已过账其他入库
销售成本 = Σ已过账销售出库.cost_total − Σ已过账销售退货.cost_total
费用     = Σ已过账其他费用单(仅 FeeDetail/头 Total) + Σ已过账其他出库
利润     = 收入 − 销售成本 − 费用
```

界面提示：概况页灰字会显示 `kpi_formula`（接口 `/api/erp/overview` → `kpi.kpi_formula`）。

#### 3.5.4 2026-07 本月对拍样本（海南润邦 · 可回归）

管家婆截图 / `BusinessRealTimeSurvey` 口径：

| 卡 | 管家婆 | 拆解 |
|----|--------|------|
| 收入 | **2,489,549.17** | 销净 2,488,809.17 + 其他入库 `QTRK2607110001`（混料）**740** |
| 销售成本 | **1,887,572.11** | 销售单成本合计 1,943,782.16 − 退货成本冲回 **56,210.05** |
| 费用 | **5,600** | 费用科目 5,040（`FYD` 40+5000）+ 其他出库 `QTCK2607110001`（混料）**560** |
| 利润 | **596,377.06** | 收入 − 成本 − 费用 |

泽众对齐后：四卡应与上表一致。销退详情常无 `CostTotal` 时先按 SKU 历史成本率估算，再按「销售单成本 − 管家婆概况成本」对当期销退成本做一次比例校准（本月已校准至差 < 0.02）。服务改代码后须重启 `com.zezong.seal-mobile`（或 `launchctl kickstart -k gui/$UID/com.zezong.seal-mobile`），浏览器 **Cmd+Shift+R**。

验算（不连库）：

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan && source .venv/bin/activate
PYTHONPATH=. python -m pytest tests/test_gjp_kpi.py -q
```

#### 3.5.5 费用单吸收铁律（运维）

```
单据金额 = FeeDetailList 合计 = 详情字段 Total
AdditionalList（现金/银行）→ 仅展示「用哪边钱付」，禁止计入 total_amt / KPI
```

若发现费用 KPI 约为管家婆的 **2 倍**：多半是历史双计。处理：

1. 确认代码已是「账户行 amount=0」版本；  
2. 对该费用单重新吸收详情，或手工把 `documents.total_amt` 改为详情 `Total`；  
3. 刷新概况（Cmd+Shift+R）。

#### 3.5.6 退货成本补数（运维）

管家婆销退详情经常 `CostTotal=0`，但概况仍冲成本。泽众：

| 时机 | 动作 |
|------|------|
| 吸收销退详情 | `apply_bill_detail` 自动 `estimate_return_line_cost` |
| 历史单缺成本 | 见下方命令 `backfill_sales_return_costs` |
| 对拍仍差一点 | 属管家婆内部成本未暴露；先核收入/费用是否已对齐，再查销退行是否仍有 `cost_total=0` |

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan && source .venv/bin/activate
PYTHONPATH=. python - <<'PY'
from zezong.config import load_config
from zezong.erp_store import ErpStore
store = ErpStore(load_config())
print(store.backfill_sales_return_costs(date_from="2026-07-01", date_to="2026-07-31", force=True))
d = store.dashboard(period="month")
for k in ("sales_amt", "sales_cost", "expense_amt", "profit_amt", "kpi_formula"):
    print(k, d.get(k))
PY
```

#### 3.5.7 运维对照表（KPI 对不上时）

| 现象 | 先查 |
|------|------|
| 收入比管家婆少一截（常见几百～几千） | 当期是否有 **其他入库** 未进概况；是否误用「纯销货」当概况 |
| 费用约为管家婆 2 倍 | 费用单是否把 **现金账户行** 加进了金额（§3.5.5） |
| 费用比管家婆少一截 | 是否漏计 **其他出库**（报损/混料出库） |
| 成本比管家婆高一截（常见数万） | 是否只加总了销售单成本、**未减退货成本**；销退 `cost_total` 是否仍为 0 |
| 本月销售/利润为负、成本为 0 | 大量出库被标成草稿 → 见避坑 #6；查 `status` / 重新吸收详情 |
| 销售分析与概况收入不一致 | **正常**：分析是纯销货，概况含其他入库 |

#### 3.5.8 销售分析页（统计软实力 · 对齐管家婆）

| 项 | 要求 |
|----|------|
| **默认期间** | **本月**（独立 `reportPeriod`，不再强制「全部」） |
| **期间切换** | 页内：今日 / 本周 / 本月 / 本季 / 本年 / 全部 |
| **维度** | 概况 · 客户 · 业务员（默认）· 商品 |
| **KPI 卡** | 实际销售 / 销售成本 / 销售毛利（含毛利率）/ 销售笔数 |
| **布局** | **竖排对齐管家婆**：期间旁日期；维度页**不堆 KPI 四卡**；排行在上（红条 TOP5 + 指标切换）；明细全宽：表头筛选、导出/打印、分页、数字右齐、蓝链姓名；业务员列=笔数/数量/金额/毛利/**应收**/**折扣**/操作 |
| **客户维表头（1:1）** | 笔数 / 实际销售数量 / 实际销售金额 / **销售金额** / **退货金额** / 销售数量 / 退货数量 / 销售毛利 / **应收** / **销售回款**（对拍 `sell_analysis_deep.md`） |
| **销售日报表头（1:1）** | 时间 / 实际销售数量 / 实际销售金额 / 销售毛利 / 应收（对拍 `sell_daily_deep.md`） |
| **口径** | `sales_pure_kpi`（出库−销退，成本净退货）；与 §3.5.2 一致 |
| **代码** | `static/gjp_web.html` 报表区 · `ErpStore.analysis_summary` · CSS `.sa-*` |
| **作战计划** | `docs/GJP_1TO1_BATTLE_PLAN.md`（总指挥；QClaw 挖页 / Cursor 落码） |

打开销售分析若仍见「全部」巨额：强制刷新（Cmd+Shift+R）；确认顶栏期间段为「本月」。

### 3.6 商品列表操作列（对齐管家婆）

| 项 | 要求 |
|----|------|
| **编辑** | 打开编辑页（原已通） |
| **更多** | 下拉：**复制 / 分享 / 停用·启用 / 详情 / 删除**（与管家婆同序） |
| **复制** | 打开新增稿，货号加 `-COPY`，改后保存 |
| **分享** | 复制「货号+品名」到剪贴板（网店分享后续接） |
| **停用** | `is_stop=1`；默认「仅启用」列表不再显示 |
| **删除** | 库存≠0 或有单据引用 → 拒绝，提示先停用；`POST /api/erp/products/delete` |
| **代码** | `gjp_web.html` `goodsMoreAction` · CSS `.goods-more-*` · `GoodsStore.delete_product` |

差距根因（2026-07-27）：列表只渲染了「更多」按钮，**未绑点击与下拉菜单**（单据列表的 `.doc-more-*` 已有，商品未复用）。

---

## 4. 数据迁移与接口规范

### 4.1 迁移 / 吸收

| 内容 | 做法 |
|------|------|
| 主数据 | 商品 / 客户 / 供应商 / 仓库 / 分类 / 员工权限 |
| 历史单据 | 经营历程 + 列表/详情 pending 灌库（优先缺口大的销售单） |
| 库存 Excel | 老板导出 → 泽众吸收（近三日：约 1100 行 → ~970 商品 / ~287 万） |
| 字段映射 | 管家婆 `gjp_bill_id` 等进本地单据；见 `gjp_bill_sync` |

覆盖率：`GET /api/erp/gjp/coverage`

### 4.2 开放 API（自家 ERP）

Base：`http://127.0.0.1:8765`（或 `http://<本机IP>:8765`）  
鉴权：`POST /api/login` → 响应 `token` → 后续请求头 `X-Zezong-Token: <token>`

**Token 诚实口径（勿臆造刷新接口）**：

- Token 存在 **进程内** `SealMobileHandler.sessions`（内存字典），**无** `/api/token/refresh`。  
- **服务重启 / 进程退出 → Token 全部失效**，需重新 `POST /api/login`。  
- 当前**无固定「30 天过期」**；以进程生命周期为准。  
- `<a>` / `<img>` 无法带自定义头时可用 `?token=`（仅已登录场景）。

常用：

| 方法 | 路径 |
|------|------|
| GET | `/api/erp/products` · `/api/erp/product-categories` |
| GET | `/api/erp/partners` · `/api/erp/docs` · `/api/erp/inventory` |
| GET | `/api/erp/overview` · `/api/erp/gjp/coverage` |
| POST | `/api/erp/gjp/live_sync`（吸收相关） |
| POST | `/api/erp/sim/purge`（仅老板 · 清测试污染） |
| POST | `/api/erp/docs/red-storno`（可带 `"auto_red_cash": true`） |

完整契约：`docs/OPEN_API.md`。

---

## 5. 运维、备份、回退与故障排查

### 5.1 故障排查

| 现象 | 处理 |
|------|------|
| Token / 泽众登录失效 | 服务是否重启过 → 重新 `POST /api/login` |
| 管家婆会话失效 | **只在 Cursor 右侧**重新登录管家婆 → 如需吸收再导出刷新 `gjp_web_session.local.json`；勿另开浏览器扫码（会挤下线） |
| HTTP 405 | 改走 CDP / `gjp_browser_sync`，勿盲换 IP（见 §2.3） |
| 手机无商品 | 确认访问本机 `:8765` 且同库；验证见下 |
| 侧栏怪分类 `TRIAL-…` | `python -m zezong.sim_pollution purge`（已含分类清理） |
| 服务掉线 | `bash scripts/install_seal_mobile_daemon.sh`（LaunchAgent 保活） |
| 丢 Mac | 代码看 GitHub；**库/章/密钥必须有资料库备份** → `docs/DATA_NOT_ON_GITHUB.md` |
| 概况 KPI 与管家婆对不上 | 按 §3.5.7 对照表查：其他入/出库、费用双计、退货成本、草稿误标 |
| 费用约为管家婆 2 倍 | §3.5.5：账户行误计入；重吸费用详情 |
| 成本偏高一大截 | §3.5.6：销退 `cost_total` 是否为 0；跑 `backfill_sales_return_costs` |

**同库连通快速验证**（资料库主库）：

```bash
sqlite3 "/Users/admin/ai-hq/泽众人效管理系统/_系统/zezong_erp.db" \
  "SELECT COUNT(*) AS products FROM products;"
```

手机与电脑看到的商品数应一致；不一致先查是否连错 IP / 起了第二份空库。

日志脱敏：禁止 Token、密码、Cookie 明文落盘进 Git。

### 5.2 备份（每日建议）

GitHub **不**含生产库。最低备份：

```bash
HUB="/Users/admin/ai-hq/泽众人效管理系统"
STAMP=$(date +%Y%m%d)
mkdir -p "$HUB/_系统/backups"
cp -a "$HUB/_系统/zezong_erp.db" "$HUB/_系统/backups/zezong_erp.$STAMP.db"
# 可选：整包资料库（库+章+密钥）打到外置盘 / 云盘冷备 —— 详见 DATA_NOT_ON_GITHUB.md
```

丢机复原清单：`docs/DATA_NOT_ON_GITHUB.md`。

### 5.3 回退（停租前 / 翻车时）

- **未到 `replace_ready=100`**：日常仍可开管家婆；泽众故障 → 回管家婆开单，再择机吸收。  
- **吸收按钮仅老板**：避免误覆盖。  
- **测试污染**：只 purge `SIM-`/`TRIAL-`，勿手删生产单据。  
- 可执行停租操作：`docs/CUTOVER_EXECUTABLE.md` · 冒烟：`python -m zezong.cutover_smoke`

### 5.4 部署同步链路（三端一致）

> **维护**：2026-07-29 建立，Marvis 主责。  
> **目标**：Mac 本机开发 → GitHub → VPS 生产，一次改动三端生效（桌面端 erp.zzjt.net / 手机端 / 全国电脑端）。

#### 5.4.1 完整链路

```
Mac 开发机（本机）
  ├── /Users/admin/AI_Workspace/zezong-zhiguan/  ← Git 仓库（SSOT）
  │   ├── git push origin main → GitHub zzjt168/ZZERP
  │   └── scp 直推 VPS（实时生效，无需 git pull）
  │
  ├── /Users/admin/ai-hq/泽众人效管理系统/  ← 资料库副本（不进 Git）
  │   └── cp 对齐 Git 仓库（每次改完代码后执行）
  │
  └── Cloudflared Tunnel: mac-studio → erp.zzjt.net → localhost:8080 (nginx → 127.0.0.1:8765)

VPS 生产机（新机 · 72.60.232.173 · SSH Host `vps-new`；公网 erp.zzjt.net）
  ├── SSH: ssh vps-new（可用 NEW_VPS_HOST 覆盖）；旧机 Host `vps`=31.220.60.129 仅冷备，勿当生产
  ├── /srv/zzerp/zezong/static/gjp_web.*  ← deploy_zzerp_dual 默认同步
  ├── /srv/zzerp/data/_系统/{zezong_erp.db,last_auto_sync.json,gjp_web_session.local.json}
  ├── 服务: zzerp.service（systemctl） → /srv/zzerp/venv/bin/python -m zezong.seal_mobile_server
  └── 一键：bash scripts/deploy_zzerp_dual.sh（静态+代码；默认推库：backup→停服→WAL checkpoint→rsync→启服）

Tailscale 信任网格
  ├── mac-ts: adminmac-studio.tailea82db.ts.net
  ├── vps-ts: vps-zzjt.tailea82db.ts.net
  └── win-ts: desktop-q3gaqfc.tailea82db.ts.net
```

#### 5.4.2 标准同步命令（Marvis / 团队 AI 执行）

```bash
# 1. Git 提交并推送（代码权威）
cd /Users/kk/AI_Workspace/zezong-zhiguan   # 或本机权威根
git add -A && git commit -m "feat: xxx" && git push origin main

# 2. 双端上映（默认 → vps-new；含静态+zezong 代码+库三文件）
bash scripts/deploy_zzerp_dual.sh

# 只要代码/静态、不推库：
ZZERP_PUSH_DB=0 bash scripts/deploy_zzerp_dual.sh

# 3. 验证
ssh vps-new "systemctl is-active zzerp; head -1 /srv/zzerp/zezong/static/gjp_web.html"
```

对照水位说明见项目 sync-waterline 文档；会话/密码勿写入仓库。

#### 5.4.3 同步纪律

| 规则 | 说明 |
|------|------|
| **目标机** | 生产 = `vps-new`（或 `NEW_VPS_HOST`）；旧机 `vps` 拒绝除非 `ZZERP_ALLOW_OLD_VPS=1` |
| **先 Git，后 deploy** | 代码以 GitHub 为权威；`deploy_zzerp_dual.sh` 负责上映 |
| **静态可不单独重启** | 仅静态改动可 `ZZERP_SYNC_CODE=0 ZZERP_PUSH_DB=0`；强刷即可 |
| **Python / 推库需服务周期** | 脚本默认同步代码会 restart；推库会 stop→rsync→start |
| **库文件可推、不进 Git** | 默认推 `zezong_erp.db` + `last_auto_sync.json` + `gjp_web_session.local.json` 到 `/srv/zzerp/data/_系统/`（先远端 backup）；**永不 commit** |

#### 5.4.4 网络拓扑

```
用户浏览器 → erp.zzjt.net (Cloudflare DNS → 新源站 72.60.232.173 / vps-new)
  ├── 正式 ERP：erp.zzjt.net → 新 VPS nginx → zzerp.service :8765
  ├── 官网 / 应用站：zzjt.net · rbjtglobal.com 等同机
  └── 部分子域仍走本机 Cloudflare Tunnel（如 gen / wechat-ai；zzerp 视当期 DNS）
```

### 5.5 运维一键巡检

```bash
bash scripts/ops_health_check.sh
```

检查：公网 erp / zzjt / 应用站 HTTP、新 VPS（`vps-new`）systemd/pm2、管家婆同步水位（今日 so/outbound）、隧道子域 gen/wechat-ai/zzerp。输出白话报告与末行 `RESULT: OK|WARN|FAIL`。零密钥；不改 CF DNS。跳过段：`OPS_SKIP_SSH=1` / `OPS_SKIP_LOCAL_DB=1`。

---

## 6. FAQ

**Q1：为什么协议逆向而不是纯 RPA？**  
RPA 怕改版、秒级慢；协议层毫秒级、可批灌。405 时再用浏览器通道补刀。

**Q2：库存为何不在「审核」扣、而在过账扣？**  
审核是业务确认；货未必已出。过账扣实际库存，账实更贴。

**Q3：405 等于封 IP 吗？**  
不一定。多为非浏览器环境拦截；切页内 fetch 即可。

**Q4：迁移后金额差几分钱？**  
浮点 / 加权平均差异常见；期初调整单平账。

**Q5：现在能停管家婆吗？**  
**还不能正式停。** 见 `REPLACE_READY_GATE.md`：`replace_ready≈50` + 真人一周 → 100。

**Q6：功能是不是「上万个」？**  
不是。侧栏飞出叶子约 **150**（以当日 `FEATURE_CATALOG.md` 为准）；深测原子点约 **130**。旧文「87 / 135」是过期快照，已作废混用。

**Q7：有 Token 刷新接口吗？**  
没有。重新登录即可；服务重启后旧 Token 全部失效。

**Q8：概况收入和销售分析「实际销售」为什么对不上？**  
**正常。** 概况是经营全景（含其他入库等）；销售分析是纯销货（出库−销退）。见 §3.5.2。

**Q9：费用怎么比管家婆多一倍？**  
费用单把「现金账户」和「费用科目」加了两次。正确只计科目侧。见 §3.5.5；重新吸收该费用单详情。

**Q10：销售成本和管家婆差几千～几万？**  
先确认是否已 **减退货成本**（§3.5.3）；再跑销退成本回填（§3.5.6）。管家婆退货详情常不给成本，估算与内部账可残留千元级差。

---

## 7. 近三日对话沉淀（2026-07-24 → 07-29）
- **2026-12-10 线上 VPS ↔ 本机 Qwen 反向隧道**：Mac `com.zz.qwen-tunnel` 将 vps-new `127.0.0.1:11234` 转到本机 Unsloth `:1234`；不暴露公网、不动 Cloudflare/DNS/nginx。zzerp `llm.base_url` 指向隧道；断线回退规则录单。详见 `docs/LOCAL_LLM_API.md` 与商店 `docs/vps-qwen-tunnel.md`。
- **2026-12-09 本地 LLM 统一网关**：新增 `zezong/local_llm_client.py`；默认优先 llama-swap `:18080`（避让 ERP `:8080` 反代），回退已常驻 Unsloth Qwen4 `:1234`；默认不自动起 oMLX。接口合同 `docs/LOCAL_LLM_API.md`；96GB 落地清单见项目商店 `docs/m3-96gb-mac-ai-kit-landing.md`。
- **2026-07-29 基础设置全树（SET-001）**：按管家婆截图落地 `panelOsSettings`——左侧五页（基础设置/商品参数/任我行打印/行业特性/公司信息）+ 档案·进销存·通用三标签；API `/api/erp/settings/os` 可保存；「带入上次价」与 last-price 闸门接通；公司名称驱动侧栏品牌。**闸门接通**：负库存 / 金额为0 / 低于成本出库 / 品名条码重复（允许并提示可强制）/ 开单同行合并 / 开单查询字段 / 复购异常天数进复购报表。
- **2026-07-29 价格跟踪报表（RPT-006）**：去掉「暂借价格等级」占位；独立页 `panelPriceTrack`，进货/销售双页签、往来方·商品筛选、分页、查看明细、本机隐藏删除、导出；API `/api/erp/price-track`（列表/明细/hide）。口径=已过账进货单/销售单按往来方+商品取最近单价。
- **2026-07-29 所有权全权 + PWA**：`委外审计` 铁定为 `owner` 全权限（含左侧「员工」/操作员），不再并上只读 `audit` 岗；网页端补齐 manifest + `/sw.js` + Apple meta，手机可「添加到主屏幕」。
- **2026-07-29 岗位 IT部**：岗位码 `it`，操作员页独立卡片；本机 AI（Cursor 总指挥 + 14 协助）全部挂 IT 部，全模块施工权、非所有权；开通脚本 `scripts/seed_ai_agent_operators.py`。
- **2026-07-28 管家婆登录唯一入口**：账号只能一处在线，互开会挤下线。定案：**只在 Cursor 右侧浏览器登录管家婆**；禁止 Chrome/Safari/微信浏览器/`:9226` CDP 窗扫码。对拍用 `cursor-ide-browser`。规则：`.cursor/rules/gjp-single-login-cursor-side.mdc`；`gjp_chrome_cdp.sh` 默认拒绝启动登录窗。
- **2026-07-28 四流合一填写位**：销售订单/销售单详情按管家婆附件样式，分出合同流（订单合同/月结对账单）、资金流（打款流水）、发票流（发票）、服务流（物流商+物流单号）；附件 `kind` 入库；`four_flow.complete` 可检是否齐套。
- **2026-07-28 财务诚实**：管家婆财务数据薄；泽众三大表按进销存经营轧差计分，不追伪完整总账；双 KPI 重心在进销存+收付。
- **2026-07-28 双 KPI**：`erp-clone/` Clone Accuracy 与 `customer-zero/replace/` 并行推进；销售日报/明细 KPI 已出真实环比/同比；MENU_CATALOG 标题污染已修。对拍与抓取优先复用 Cursor 右侧已登录态（勿另开 Chrome 登录）。

按老板原话与落地结果归档，便于手册续写。

### 2026-07-24 · 倒推 + 吸收 + 壳

| 议题 | 结论 / 动作 |
|------|-------------|
| 经营历程 = 流水总账 | 拉全量历程倒推单据字头、主数据、链路 → `ERP_REVERSE_FROM_LEDGER.md` |
| 商品分类 / 布局 / 库存查询导出 | 对照管家婆截图补商品页与分类树 |
| `实时库存0.xlsx` 录入 | 吸收进泽众库；商品页应可见 ~970 SKU |
| 清除历史测试脏数据 | 走 sim 污染标清理 |
| 盖章「按王小刚来盖」 | 印章链路按样张对齐 |
| 微信记录过一遍 | 资料库密度化（工作汇报 / 台账） |
| 手机无商品 | 查同库连通；推进三端同壳 |

### 2026-07-25 · 双轨取代 + UI 统一

| 议题 | 结论 / 动作 |
|------|-------------|
| 视频拆解管家婆 | `GJP_VIDEO_*` · 分段复刻网页端 |
| Mac / 手机 / 网页一套壳 | 侧栏行为统一；Mac 默认可显侧栏，点内容区可收 |
| 100% 复制 + 自有 API | 策略文：`GJP_REPLACE_STRATEGY.md` / `REPLACE_GJP_STRATEGY.md` |
| 可停租尺子 | `REPLACE_READY_GATE.md`；长跑 `marathon_6h` |
| 偷师 + 自建双轨 | 覆盖率 API + pending 灌明细 |

### 2026-07-26 · 试用、吸收按钮、分类污染、手册 SSOT 加固

| 议题 | 结论 / 动作 |
|------|-------------|
| 模拟 / 代理人试用 | 负库存拦截、待过账口径、默认仓、权限人话提示；`TRIAL_SIM_FINDINGS.md` |
| 张永昊试用一周 | `trial_week`：帐号保留、测试单可清；自动化试用绿 ≠ 正式停租 |
| 「吸收管家婆」 | 全量覆盖单据+状态；**仅老板可点**；右侧姓名不带岗 |
| 商品分类 `TRIAL-*` | 非管家婆；purge 已含分类清理 |
| **无官方 API 手册** | 不浪费时间找；用通用 ERP 核对 + 压力测试写白皮书 → §1.4 · `ERP_LOGIC_PRESSURE_TEST_2026-07-26.md` |
| 能力真相 | `CAPABILITY_TRUTH.md`：仍不可正式停租 |
| 架构级压力补测 | 并发防超卖 / 业财红冲闸门 / 多单位开单中间件 / 性能口径 → 压力测试报告已升格 |
| **本手册 = 公司应用技术指南 SSOT** | 每日维护；Git 本源 + `_系统/` 同步副本；Agent 会话默认先读本文 |
| **修口径打架** | 功能数以 catalog=**150** 为准；`replace_ready=50` 释义；库存公式 / Token / 405 / 备份回退写入本文 |

### 2026-07-27 · 外部 GitHub「ssm-ishop」名称撞车

| 议题 | 结论 / 动作 |
|------|-------------|
| https://github.com/userkdg/ssm-ishop | **不是管家婆**。SSM 教学 B2C（`tb_item`/`tb_order` 淘淘系），Tomcat7/Redis SSO 实训仓 |
| 对公司应用 | **无直接用处**；不迁 Java 栈、不并入业务代码、不当协议真相 |
| 已下载 | **完整 clone**：`/Users/admin/AI_Workspace/refs/ssm-ishop`；摘录：`docs/refs/ssm-ishop/` |
| 裁决分册 | `docs/refs/SSM_ISHOP_GITHUB_VERDICT.md`；可对照笔记：订单时间戳拆分、头/明细/收货三分表（泽众已有等价结构） |

### 2026-07-27 · 停租倒计时 3 天 · 吸收冲刺

| 议题 | 结论 / 动作 |
|------|-------------|
| 目标 | 3 天内把管家婆该吸收的尽量灌进泽众主库，再谈停租 |
| **本轮已跑通** | 会话修好后 `cutover_3day_absorb.sh`：**主单据明细覆盖率 100%**（进销退货/收付款/费用/其它出入库） |
| 主库快照（约） | 商品 ~2855 · 往来 ~913 · 单据 ~32524 · 明细 ~49403 · 库存行 ~3033 |
| 与管家婆对齐 | 销售出库最新到 **2026-07-24**（接口侧亦无更新单）；收款最新 **2025-11-24**（接口如实，非漏吸） |
| 库存调整 | 12 单头已齐；约 7 单详情接口回空/解析失败，不影响主路径 |
| 备份 | `_系统/backups/zezong_erp.pre_cutover_*.db` + 每日 `zezong_erp.daily_*.db` |
| 自动任务 | LaunchAgent `com.zezong.cutover3day.absorb` 每天 **10:00 / 22:00**；`gjp-auto-sync` 冲刺期已卸避免抢库 |
| 会话 | CDP 读 `sessionStorage.loginInfo` → 必须落盘 **`JWTModelToken`**（`jwtToken` 会 RetCode -1）；`auth_from_cdp` 已按此修 |
| 注意 | 跳过慢 Excel；**勿开** `do_refresh_states=True`（全量订单状态刷新易 98% CPU 卡死） |

### 2026-07-29 · 岗位「IT部」正式挂牌

| 议题 | 结论 / 动作 |
|------|-------------|
| 岗位码 | **`it`** · 显示名 **IT部**（操作员页独立卡片，紧挨老板/CEO） |
| 权限 | 全模块施工权（含操作员分权、吸收管家婆）= OWNER 能力；**非所有权帐号**（可删/可重置，所有权仍仅委外审计） |
| 名册（15） | Cursor（总指挥）· Codex · QClaw · OpenClaw · ChatGPT · Claude · Marvis · WorkBuddy · Hermes · Kodee · oMLX · Gemini · DeepSeek · Qwen · Ollama |
| 开通 | `PYTHONPATH=. python scripts/seed_ai_agent_operators.py` · 口令仅写 `_系统/zezong_ai_agents.local.txt` |

### 2026-07-27 · 本机 AI = 公司 IT 部（操作员账号）

| 议题 | 结论 / 动作 |
|------|-------------|
| 口径 | **Cursor 总指挥**；其余协助；**2026-07-29 起挂岗位 IT部（it）**（此前临时挂老板/owner） |
| 名册 | 见上节 07-29（由 11 → 15，补 Gemini/DeepSeek/Qwen/Ollama） |
| 账号 | `agent-*` / 姓名 `AI·*`；施工日志 + 操作员页「岗位：IT部」 |
| **每日评比** | `python -m zezong.ai_daily_score` · 每晚 21:00 LaunchAgent `com.zezong.ai-daily-score` · 报告 `_系统/ai_daily_scores/latest.md` |
| **调度** | `python scripts/ai_dispatch.py` · `--broadcast-accounts` 全员 ZZERP 自用账号铁律 · 任务包 `mailbox/inbox/{agent}/` · 客观产出 `zezong/agent_activity.py` |
| **定成果** | **铁律（2026-07-27）**：进 `:8765` / 改 `zezong-zhiguan` 必用各自 `agent-*` / `AI·*`；禁止混用 Codex/Cursor/老板账号；单据 `created_by` + 施工日志 + 强度日报按真名记账 |
| 计分 | 在线15 + 能力30 + 今日贡献30 + 稳定15 + 好用10 + 协同10 = 100 |
| 口令 | 首次/重置开通时为每个 AI 账号生成独立随机口令，仅写 `_系统/zezong_ai_agents.local.txt`（`0600`，勿进 Git）；禁止可猜默认口令 |
| WorkBuddy | 沃克：今日产出 `GJP_PARITY_GAP_AUDIT.md` + `DEEP_COMPARE_REPORT.md`（10 页 deep 对拍）；后续回归审计 |
| Marvis | 浏览器自动化：泽众/管家婆页面截图取证；定时任务（如 GitHub AI 热榜）；计入客观产出探测 |

### 2026-07-27 · Codex 参与集成收尾

| 议题 | 结论 / 动作 |
|------|-------------|
| P0 报表兼容 | 新版销售排行、利润表、现金流、资产负债表保留旧 API 字段；旧库缺 `product_units` 或商品增强列时降级展示，不再 500 |
| 排行口径 | 补回 `share_pct`，单商品样本占比为 100%；多单位/库存 19 列继续保留 |
| 岗位回归 | 测试按当前任职表：周加余为采购经理；饶小川现为财务部，不再错误授予采购开单权限 |
| AI 账号安全 | 移除仓库内固定 AI 明文默认口令；开通脚本用 `secrets.token_urlsafe(18)` 独立生成并只落本地资料库 |
| 超期应收应付 | 原实现把“未结算金额”直接等于原单全额，回款后仍可能误报；已改为按往来方 **FIFO（最早单据优先）** 抵扣退货/收付款，并覆盖部分回款与结清回归 |
| 停租冒烟 | 2026-07-27 20:22 实跑 **43/43 全绿**；沙箱 33/33，污染数据自动清除；备份 `zezong_erp.pre_codex_cutover_20260727_202222.db` |
| 网页实机 | 以 `AI·Codex` 登录运行中 `:8765`，概况四卡、本月数据、报表飞出菜单、超期应收应付 8 列与 FIFO 提示均正常，浏览器控制台 0 error/warn |
| 验证 | `compileall`、前端 JavaScript `node --check`、`pytest -q`（**41 passed**）、`GET /api/health`（`ok=true`） |

### 2026-07-27 · 一页纸复盘写入手册 + 销售分析修复

| 议题 | 结论 / 动作 |
|------|-------------|
| **§0 一页纸复盘** | 背景 / 技术亮点表 / 避坑清单（405、150 口径、Token、`TRIAL-*`、`JWTModelToken`、勿降级已过账）写入本文文首 |
| 销售分析失真 | 大量出库被误标草稿 → 本月 KPI 变负、成本 0；根因在详情缺状态文案时降级 |
| 单据重建 | 先备份 → 清空单据 → 经营历程重建（confirmed）→ 备份回填明细成本 → Google 会话续吸 7 月单 |
| 本月对拍（初） | 收入差约 740；成本/费用口径未齐 |

### 2026-07-27 · 概况四卡偷师落地（运维口径定稿）

| 议题 | 结论 / 动作 |
|------|-------------|
| **根因拆解** | 收入差=其他入库 740；费用差=费用双计+漏其他出库 560；成本差=未净退货成本 |
| **偷师六点** | 列表≠概况 / 费用复式只计科目 / 概况含其他入出库 / 退货双向冲回 / 仅过账 / 利润恒等式 → 写入 **§3.5** |
| **代码** | `zezong/gjp_kpi.py`；`dashboard` / 销售分析 / 日报 / 费用吸收统一口径；`tests/test_gjp_kpi.py` |
| **分册** | `docs/gjp-learning/OVERVIEW_KPI_SSOT.md` · 更新 `FORMULA_SSOT.md` / `ERP_CALC_口径.md` / `calc_ssot.json` |
| **对拍结果** | 四卡与管家婆本月截图一致（服务重启后生效） |

### 2026-07-27 · 销售分析统计软实力

| 议题 | 结论 / 动作 |
|------|-------------|
| 问题 | 打开分析强制 `period=all` → 显示上亿；页内无期间段；布局松散 |
| 定稿 | 默认**本月**；顶栏期间段；四 KPI 卡 + 左 TOP/右表；占比/毛利率；负值标红 |
| 口径 | 纯销货 `sales_pure_kpi`（与概况四卡分离）→ §3.5.8 |

### 2026-07-27 · 管家婆 1:1 总攻 + 工具链 + 商品「更多」

| 议题 | 结论 / 动作 |
|------|-------------|
| **crawl4ai / Mano-P** | QClaw 已验通；Cursor 接 MCP + skill；安装记录 `install-crawl4ai-manop_2026-07-27.md` |
| **Vue 路由全表** | CDP 读出 **341** 条；可爬 172；钉死销售分析/日报/排行/明细/利润表等真路径 → `gjp_routes_vue_all.json` |
| **报表深挖** | `*_deep.md` 含真表头与样例行；作战计划 `docs/GJP_1TO1_BATTLE_PLAN.md` |
| **销售分析/日报列** | 按管家婆 deep 表头补销售金额/退货/应收/回款等 → 推 `ZZERP` |
| **商品「更多」无反应** | 根因：只画了按钮未绑下拉；已复用单据「更多」模式，菜单=复制/分享/停用/详情/删除 → **§3.6** |
| **删除 API** | `POST /api/erp/products/delete`；有库存或单据引用则拒绝 |
| **销售分析长得不像** | 功能齐但左右分栏+蓝条；已改竖排：排行在上/明细在下、红条、斑马纹、排行指标切换、查看详情 → **§3.5.8** |
| **明细表仍不够像** | 业务员列改 1:1（应收/折扣）；去销售金额·退货·占比噪音；表头筛选/导出/打印/分页；维度页隐藏 KPI 四卡 |
| **分工** | Cursor 落码推 GitHub；QClaw 继续 W4 深挖剩余报表（mailbox 已下单） |

### 2026-07-27 · UI 无感切换 sprint（金额已对、壳层对齐）

| 议题 | 结论 / 动作 |
|------|-------------|
| **目标** | 单据金额已与管家婆对拍；员工切换 `:8765` 与 graspishop **布局/样式/按钮** 无感 |
| **全局壳** | 标题/登录改「进销存」；顶栏消息/资金/帮助；页签白底蓝下划线；侧栏深色品牌随公司名 |
| **员工视角** | `applyNativeSkin()`：开发口径（parityHint、吸收按钮、订单/退货长提示）**仅老板可见** |
| **经营概况** | `#panelOverview`：概况｜智能分析、期间段、四 KPI、趋势图、账户分布、应收应付排行；接线刷新/自定义/对账明细 |
| **单据列表** | 销售/进货订单沿用「过账·编辑·更多」；**正式单**（销售单/进货单等）补齐同款三钮 |
| **单据详情** | 操作栏改「过账→编辑→…→打印→刷新」；文案改管家婆用语（过账/编辑） |
| **验证** | `node --check` 内联 JS · `pytest -q` **42 passed** · 改壳后重启 `com.zezong.seal-mobile` + 浏览器强刷 |
| **后续** | WorkBuddy/Marvis 截图回归；P1 报表体验（走势图/KPI 卡）稳定后再逐步升级 |

### 2026-07-27 · 全员账号铁律（定成果）

| 议题 | 结论 / 动作 |
|------|-------------|
| **老板要求** | 各 AI 进 ZZERP 修改时必须用**各自账号**，便于定谁干了啥 |
| **广播** | `python scripts/ai_dispatch.py --broadcast-accounts` → 11 人 mailbox `*_zzerp-own-account.md` |
| **登录** | `http://127.0.0.1:8765` 选好「我是谁」自动进入；账号见 `_系统/zezong_ai_agents.local.txt` |
| **记账** | 单据 `created_by`、施工日志 `agent`、强度日报贡献分 — 一律 `AI·xxx` 真名 |
| **禁止** | 借用 Codex/Cursor/老板真人账号顶替（日报失真） |

### 2026-07-27 · AI 组织接口（ai-center）

| 议题 | 结论 / 动作 |
|------|-------------|
| **问题** | 老板不当传话筒；要像开发组织，不是多个聊天机器人 |
| **方案** | 仓库内 **`ai-center/`**：BOARD / AGENTS / architecture / knowledge / reviews / **risk** / memory / tasks / templates |
| **角色** | Cursor=施工 · Codex=本地执行 · **ChatGPT=CAO**（Architecture/Knowledge/Review/Risk/Memory）· Claude=Research · Marvis=Automation · QClaw=Crawler |
| **调度** | `scripts/ai_center.py`：`board` / `review` / `memory` / `risk` + new/claim/finish/review-done/test-done |
| **网页** | **`/ai`** · 面板「AI组织中枢」· 菜单 AI智管→决策组织；**AI·ChatGPT 登录默认落地此处** |
| **API** | 只读 `GET /api/erp/ai-center/{index,board,doc}`（白名单 md）；写任务仍走文件/`ai_center.py` |
| **任务** | `TASK-CHATGPT-0001` 组织层 · `TASK-CHATGPT-0002` **Runtime**（context/graph/guard/lessons/decisions） |
| **Git hook** | 可选 `bash scripts/install_ai_center_git_hooks.sh` + `AI_CENTER_HOOK=1`；Guard：`bash scripts/ai_center_guard.sh` |
| **裁决** | `DEC-0001` 组织接口 · `DEC-0002` Runtime · 原则：判断建立在工程质量上，不建立在「老板喜欢」 |

### 2026-07-27 · AI Organization Runtime（TASK-CHATGPT-0002）

| 议题 | 结论 / 动作 |
|------|-------------|
| **目标** | 静态文档 → **活的** Organization Runtime；AI 可自治开发 |
| **双轨** | Markdown 给人；`ai-center/runtime/*.json` 给 AI |
| **启动** | 所有 AI 第一调用：`python scripts/ai_center.py context --agent <me>`（或 `GET /api/erp/ai-center/context`） |
| **图** | `knowledge/graph.json` · `architecture/dependency_graph.json` · CLI `graph` / `impact` |
| **Review** | Object：`reviews/objects/*.json`（files/risk/impact/need_tests） |
| **记忆** | `memory/lessons.json` Lessons Learned |
| **决策** | `decisions/DECISION_LOG.json`；Cursor 不得违反 must_not_violate |
| **Guard** | `ai_center.py guard`；违反 Architecture → Review Fail（exit 2） |
| **BOARD** | **禁止手改**；仅 `board` 命令自动重生 |
| **Brain** | ChatGPT = 唯一 Architecture Brain |

### 2026-07-28 · AI Native Engineering（TASK-CHATGPT-0003）

| 议题 | 结论 / 动作 |
|------|-------------|
| **评价文化** | Architecture Review 看「能否长期演进」；0002 = **PASS (Conditional)** |
| **目标** | Runtime → **AI Native**；共享机器可理解知识，不是 Markdown |
| **Entity** | 稳定 UUID（uuid5）· `knowledge/entities.json` |
| **Arch Index** | File→Layer→Domain→Entity · `architecture/architecture_index.json` |
| **Ownership** | `ownership.json`；乱改归属 Guard Fail |
| **Semantic Review** | `ai_center.py semantic-review`（影响面，非 Diff） |
| **Impact Score** | 模块数 + 风险 + 建议；老板一句话 `boss_one_liner` |
| **Timeline** | `ai-center/timeline/*.jsonl` |
| **Project Brain** | `brain/brain.json` · 启动第一步 · Layer 5 Intelligence |
| **五层** | Business / Platform / Presentation / Organization / **Intelligence** |
| **铁律** | Merge 前四问：Architecture · Knowledge(UUID) · Module · Decision |
| **裁决** | `DEC-0003` |

### 2026-07-28 · 终极定位：AI Native Business OS（TASK-CHATGPT-0004）

| 议题 | 结论 / 动作 |
|------|-------------|
| **重定位** | 不是「做/卖 ERP」；是 **AI Native Business OS**；卖 **AI 员工** |
| **分册** | `docs/VISION.md`（战略愿景 · 非第二总手册） |
| **口号** | 今天给泽众做 ERP；五年后卖 AI 员工与 AI 原生企业操作系统 |
| **三原则** | ①永远先服务泽众 ②能力可封装 ③AI 可替代真实岗位 |
| **五年** | Serve Ourselves → AI Company → Multi Company → Plugin → Monetize AI |
| **AI First** | 订单 → Context → Knowledge → AI → 数据库（禁止 ERP First 思维定式） |
| **六层** | Business / Platform / Presentation / Organization / Project Brain / **AI Employees** |
| **裁决** | `DEC-0004`；Layer 5 懂工程，Layer 6 顶岗位 |
| **防飘** | 愿景拉五年；交付仍按阶段 1 + `REPLACE_READY_GATE` 验收 |

### 2026-07-28 · Product Native（TASK-CHATGPT-0005）

| 议题 | 结论 / 动作 |
|------|-------------|
| **阶段** | 能跑 → AI Native → **Product Native** |
| **口号** | 泽众是第一位客户，而不是唯一客户 |
| **百企拷问** | 卖给 100 家企业还成立吗？否 → 不做泽众专用死结 |
| **目录** | `product/`（规格+Registry）· `plugins/`（行业骨架） |
| **宪法** | `product/CONSTITUTION.md` · Guard AG-CONST-* · `DEC-0005` |
| **Feature Registry** | `FEATURE_REGISTRY.json`（edition / ai / plugin） |
| **Tenant** | 模型先定：Tenant→Company→Department→User；写库渐进 |
| **Marketplace / License / Billing** | 目录与模型已立；收款/安装 UI **未实现**（诚实） |
| **Migration** | 规格：`product/MIGRATION.md`；泽众吸收=Tenant#1 实现 |
| **CLI** | `ai_center.py product` · `feature --id brain` |

### 2026-07-28 · PHASE 4 Customer Zero（TASK-CHATGPT-0006）

| 议题 | 结论 / 动作 |
|------|-------------|
| **风险** | 为了未来设计未来 / 平台开发平台 — **停止堆架构层** |
| **角色** | ChatGPT = **CPO + CAO**；任务必问成交/续费/降交付成本 |
| **定位** | Measurable AI Native ERP（可量化价值） |
| **Customer Zero** | 泽众 = 第一家正式客户；目录 `customer-zero/` |
| **ROI** | 每模块五字段 + `roi/*.json`；无 ROI → Guard Fail |
| **Dashboard** | 老板看节约小时/$；CLI `roi`；`/ai` 默认 ROI |
| **Adoption / AI Usage** | 种子已立；菜单打点后续 |
| **优先级** | 1 Customer Zero · 2 ROI · 3 Productization · 4 Marketplace |
| **裁决** | `DEC-0006` |

### 2026-07-28 · Group Business Engine（TASK-CHATGPT-0007）

| 议题 | 结论 / 动作 |
|------|-------------|
| **痛点** | 一个老板多法人（泽众/泽连/港源/香港/包装）；靠备注「泽连发」易开错票 |
| **纠偏** | **不是** Multi Tenant；**是** Multi Legal Entity（业务共享、财务主体不同） |
| **层级** | Group → Legal Entity → Department → Warehouse → User |
| **中心** | **Business Case**（不是订单/发票）；再挂 Legal Entity；最后才凭证 |
| **四流** | 合同 / 资金 / 交付(物流单号) / 发票 —— 单据详情已留填写位；不一致进 Exception Center |
| **单据落地** | `attachments_json.kind`=`contract|payment|invoice`；`waybill_no`/`logistics_name`=服务流；UI=`buildFourFlowHtml` |
| **路由** | Entity Routing + AI 拦截（历史泽连、本次泽众 → 阻） |
| **宪法** | §13 Business Case 优先；§2 修订集团法人 |
| **分水岭** | 管家婆管账记对；ZZERP 管业务走对 |
| **入口** | `group-business/` · CLI `group` · `/ai` Group |
| **裁决** | `DEC-0007` |
| **诚实** | 写库字段渐进；法人全称待核 |

### 2026-07-28 · Project Rule-001 / Replace 管家婆（TASK-CUSTOMER-0001）

| 议题 | 结论 / 动作 |
|------|-------------|
| **拐点** | 底层（Org/Runtime/Brain/Product/CZ/Group）已够；**不下 TASK-0008** |
| **精力** | **70% Customer Zero / 30% 产品+平台** |
| **泳道** | A=今天能干 · B=100家都要 · C=A/B无阻塞才做 |
| **主 KPI** | 管家婆替代率 + Business Coverage（不是 Smoke 叙事） |
| **原则** | 替换经营方式 → 复制兄弟公司 → 再对外卖 |
| **Q3** | 泽众集团不依赖管家婆稳定跑 ZZERP |
| **入口** | `docs/PROJECT_RULE_001.md` · `customer-zero/replace/` · CLI `replace` · `/ai` Replace |
| **裁决** | `DEC-0008` · 宪法 §14 |
| **诚实** | 替代率≠停租；闸门仍见 `REPLACE_READY_GATE`（当前 50） |

### 2026-07-28 · Group Operating System（TASK-ZZERP-0010）

| 议题 | 结论 / 动作 |
|------|-------------|
| **更名** | 废弃「ERP 多公司」口头叫法；正式灵魂 = **Group Operating System（集团经营操作系统）** |
| **使命** | 一套经营团队管理多主体：统一经营 + 独立核算/纳税/合规 |
| **库存** | 物理库存 ≠ 主体所有权库存；两者总和必须相等，否则 AI 报警 |
| **五流** | 合同 / 资金 / 物流服务 / 发票 / **主体库存所有权流** |
| **阶段锁** | **P1＝管家婆 100% 蒸馏（当前）** → P2＝GOS 骨架 → P3＝AI 协调器 |
| **分册** | `docs/GROUP_OPERATING_SYSTEM.md`；总手册 §1.0 |
| **防飘** | 未完成 P1 前，禁止用 GOS 跳过管家婆 1:1 |

### 2026-07-28 · AI 战时生产线（DEC-0009）

| 议题 | 结论 / 动作 |
|------|-------------|
| **原则** | 同一目标（替代管家婆）、不同工位；禁止多 AI 抢同一活 |
| **工位** | ChatGPT CPO/CAO · Cursor 实现→90% · Codex 验证 · Claude 业务分析 · Gemini 竞品 · Qwen 中文库 · DeepSeek 路由推理 · OpenClaw 编排 · Ollama 值班 · **Marvis 硬件安装+对拍** |
| **KPI** | 谁推动 Customer Zero 最快（不是谁写码最多） |
| **日报/周报** | `ai-center/daily/` · `ai-center/weekly/`（老板看替代率曲线） |
| **Rule-002** | 24h 无任务 → 自动领 `customer-zero/backlog/` 最高优 |
| **硬件** | M3 Ultra 96GB 分车道：`HARDWARE_CAPACITY.md` · `wartime --hardware`；禁 oMLX+Wan 叠载 |
| **入口** | `ai-center/WARTIME_Q3.md` · CLI `wartime` · `/ai` Wartime |
| **裁决** | `DEC-0009` · 宪法 §15 |

### 2026-07-28 · AI Factory 算力工厂（DEC-0010）

| 议题 | 结论 / 动作 |
|------|-------------|
| **升级** | 工位 → **算力工厂**；硬件与 AI 皆不可无目标空闲 |
| **四层** | 云端思考 / 本地生产 / 视觉独立 / 自动化+AIOps |
| **新工位** | RAG · Benchmark · **AIOps（永久）**；Marvis=Automation Engineer |
| **老板看** | `/ai` Factory · Hardware Daily · 可用率/利用率/延迟/CZ支撑率 |
| **禁** | oMLX + Comfy Wan 同载；固定模型教条拒绝动态推荐 |
| **入口** | `ai-center/AI_FACTORY.md` · CLI `factory` |
| **裁决** | `DEC-0010` · 宪法 §16 |

### 2026-07-28 · ERP Clone Pipeline（DEC-0011）

| 议题 | 结论 / 动作 |
|------|-------------|
| **弃** | 截图 → AI 猜布局（默认主路径） |
| **统一** | Render HTML → page_assets（fields/components/prompt）→ Vue3 |
| **目录** | `erp-clone/` · `PAGE_INDEX.json` · Clone Accuracy |
| **Marvis** | ERP Clone Engineer：日抓包打包 |
| **KPI** | Clone Accuracy 与替代率并行 |
| **入口** | `python3 scripts/erp_clone_pipeline.py` |
| **裁决** | `DEC-0011` · 宪法 §17 |

### 2026-07-27 · Codex / ChatGPT 身份拆清

| 议题 | 结论 / 动作 |
|------|-------------|
| **老板口径** | 进销存落码功劳归 **AI·Codex**；另新开 **AI·ChatGPT** 独立服务项目 |
| **Codex** | `agent-codex` · Codex.app · 落码主责（UI/停租/冒烟） |
| **ChatGPT** | `agent-chatgpt` · ChatGPT Classic · Work 项目模式 · 战略/文档/一页纸 |
| **脚本** | `python scripts/fix_chatgpt_codex_split.py` |
| **入职卡** | `docs/CHATGPT_ONBOARDING.md` · mailbox `inbox/chatgpt/*chatgpt-join-zzerp.md` |
| **首份任务** | 产出 `docs/CHATGPT_BOSS_BRIEF_YYYY-MM-DD.md`（能不能停租 + 还差 3 件 + 明天三人做什么） |

### 2026-07-27 · 向停租前进（50→100）

| 议题 | 结论 / 动作 |
|------|-------------|
| **进度** | `replace_ready=50` 复验：**cutover_smoke 43/43 全绿** · capability_audit 开单/仓存 OK · 菜单 live 100% |
| **已完成** | 代理人张永昊试用 **7/7 绿**；主库吸收覆盖率明细 **100%**；UI 无感切换 sprint 进行中 |
| **下一关** | **真人一周**：`docs/CUTOVER_LIVE_WEEK.md` · 07-28 起 李荣/林凤娟/裴衣非 日常只走泽众 |
| **日检** | `bash scripts/cutover_forward.sh` → `_系统/cutover_forward/latest_boss.txt` |
| **双轨** | `dual_track_recon` 每日快照；填管家婆昨销/库存数后连跑 7 天误差为 0 |
| **吸收** | 会话需 `JWTModelToken`；有效时 `cutover_forward.sh --absorb` 或 LaunchAgent 10:00/22:00 |
| **未到 100** | 勿对外宣布停租；管家婆双开保险保留 |

---

## 8. 关键命令速查

```bash
cd /Users/admin/AI_Workspace/zezong-zhiguan
source .venv/bin/activate

# 起服务
PYTHONPATH=. python -m zezong.seal_mobile_server

# 吸收 / 覆盖率
PYTHONPATH=. python -m zezong.gjp_web_client --from-pull
PYTHONPATH=. python -m zezong.gjp_web_client --pending --kinds outbound --limit 500

# 功能清单（改菜单后必跑 · 刷新 FEATURE_CATALOG.md）
PYTHONPATH=. python -m zezong.sim_pollution catalog

# 污染
PYTHONPATH=. python -m zezong.sim_pollution deep      # 默认测完清
PYTHONPATH=. python -m zezong.sim_pollution list
PYTHONPATH=. python -m zezong.sim_pollution purge

# 停租冒烟
PYTHONPATH=. python -m zezong.cutover_smoke

# 概况四卡算法回归（§3.5）
PYTHONPATH=. python -m pytest tests/test_gjp_kpi.py -q

# 本月 KPI 快照 / 销退成本回填（§3.5.6）
PYTHONPATH=. python - <<'PY'
from zezong.config import load_config
from zezong.erp_store import ErpStore
s = ErpStore(load_config())
print(s.backfill_sales_return_costs(date_from="2026-07-01", date_to="2026-07-31", force=False))
d = s.dashboard(period="month")
print({k: d.get(k) for k in ("sales_amt","sales_cost","expense_amt","profit_amt","kpi_formula")})
PY

# 手册 → 资料库副本（每日维护收尾）
cp docs/泽众ERP技术手册系统逆向重构.md \
   /Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md

# 主库日备份（建议）
HUB="/Users/admin/ai-hq/泽众人效管理系统"
mkdir -p "$HUB/_系统/backups"
cp -a "$HUB/_系统/zezong_erp.db" "$HUB/_系统/backups/zezong_erp.$(date +%Y%m%d).db"
```

---

## 9. 相关文档索引（分册 · 非第二总手册）

| 文档 | 用途 |
|------|------|
| `docs/VISION.md` | **战略愿景**：AI Native Business OS → 灵魂升级为 **Group Operating System** |
| `docs/GROUP_OPERATING_SYSTEM.md` | **TASK-ZZERP-0010** 集团经营操作系统全文（P1=管家婆 100% 蒸馏优先） |
| `product/PRODUCT_SPEC.md` | **产品化层**规格 |
| `product/CONSTITUTION.md` | **产品宪法**（Guard 强制） |
| `customer-zero/README.md` | **Customer Zero** 运营与 ROI |
| `group-business/README.md` | **集团经营引擎**（GOS 落地契约；Multi Legal Entity，非多租户） |
| `docs/PROJECT_RULE_001.md` | **三泳道 70/30** · Q3 替换管家婆 |
| `ai-center/WARTIME_Q3.md` | **AI 战时生产线** · 工位 KPI · Rule-002 |
| `ai-center/AI_FACTORY.md` | **AI 算力工厂** 四层 · AIOps · Hardware Daily |
| `erp-clone/README.md` | **ERP Clone** 数字孪生流水线 · PAGE_INDEX · Clone Accuracy |
| `ai-center/HARDWARE_CAPACITY.md` | **M3 Ultra 96GB 内存车道** · Marvis 装机 |
| `customer-zero/replace/README.md` | Replace Checklist / 替代率 / Business Coverage |
| `README.md` | 仓库总览 / 资料库边界 / 指向本 SSOT + VISION |
| `docs/REPLACE_READY_GATE.md` | 停租门槛与 `replace_ready` 分数 |
| `docs/CUTOVER_EXECUTABLE.md` | 停租可执行操作 |
| `docs/CAPABILITY_TRUTH.md` | 能力诚实口径（须跟本文数字） |
| `docs/FEATURE_CATALOG.md` | 侧栏叶子清单（catalog 生成） |
| `docs/MENU_CLOSURE_AUDIT.md` | 菜单闭环分级（假 live 排查） |
| `docs/ERP_REVERSE_FROM_LEDGER.md` | 经营历程倒推 |
| `docs/OPEN_API.md` | 开放 API（含 `/api/agent/v1/*` Agent 只读工具面索引） |
| `docs/LOCAL_LLM_API.md` | **本机 LLM 接口合同**（`:18080` 网关 / Unsloth `:1234` 回退；禁公网） |
| 项目商店 `docs/agent-api.md` | **Agent 工具说明**（路径/参数/示例/红线；UI 是壳） |
| `docs/ERP_CALC_口径.md` | 实际/可用/成本 / **概况四卡公式** |
| `docs/OPENING_AND_COST_ACCEPTANCE.md` | 期初与成本验收 |
| `docs/GJP_REPLACE_STRATEGY.md` · `REPLACE_GJP_STRATEGY.md` | 双轨取代 |
| `docs/GJP_ZZERP_PAGE_AUDIT.md` | **蓝图 11 页 → ZZERP 逐页复刻审计**（完成度表；禁止口头「已抄进」） |
| `docs/GJP_BLUEPRINT_ASSETS.json` | 蓝图页资产清单（html/css/images/targetRoute） |
| `docs/GJP_SELL_BILL_VISUAL_DIFF.md` | **销售单**截图对拍差异清单（本轮 P0） |
| `docs/GJP_FEATURE_BACKLOG.md` | **发现即记录** Feature 台账（每轮只认领一个编号） |
| `docs/GJP_CAPABILITY_MATRIX.md` | **能力矩阵**（老板一眼：模块深度% + 回合更新规矩） |
| `docs/audit-screenshots/` | 蓝图/ZZERP 销售单验收截图 |
| `docs/TRIAL_SIM_FINDINGS.md` | 试用挖坑 |
| `docs/DATA_NOT_ON_GITHUB.md` | 丢机复原 / 备份边界 |
| `docs/ERP_LOGIC_PRESSURE_TEST_2026-07-26.md` | 压力测试实报 |
| `docs/refs/SSM_ISHOP_GITHUB_VERDICT.md` | 外部仓 ssm-ishop 裁决（≠管家婆，勿迁栈） |
| `docs/ERP_RBAC_FROM_GRASP.md` | 分岗权限 |
| `zezong/gjp_api_sync.md` | 管家婆接口表 |
| `docs/gjp-learning/FORMULA_SSOT.md` | 行金额 / 概况公式对照 |
| `docs/gjp-learning/OVERVIEW_KPI_SSOT.md` | **概况四卡偷师全文**（与本文 §3.5 同主题分册） |
| `docs/gjp-learning/calc_ssot.json` | 2026-07 对拍数字快照 |
| `zezong/gjp_kpi.py` | 概况 / 纯销货 KPI 实现 |
| `ai-center/README.md` | **AI Organization Layer / Runtime**（组织中枢 · 非 ERP 模块） |
| `ai-center/architecture/SYSTEM_MAP.md` | 新人/新 AI 30 分钟架构图 |
| `ai-center/runtime/` | 机器可读组织状态（agents/tasks/context/…） |
| `ai-center/brain/brain.json` | **Project Brain（Layer 5）** · AI 启动第一步 |
| `ai-center/knowledge/entities.json` | Entity UUID Knowledge Graph |
| `zezong/ai_org_runtime.py` | Context Engine · Guard · graph/impact |
| `zezong/ai_native.py` | AI Native · Semantic Review · Impact Score · Timeline |

---

## 10. 维护约定（每日 · 强制）

### 10.1 地位

- 本文 = **公司应用技术指南 SSOT**（泽众智管 / ZZERP）。  
- 路径：`docs/泽众ERP技术手册系统逆向重构.md`（仓库）↔ `_系统/泽众ERP技术手册系统逆向重构.md`（资料库副本）。  
- **禁止**再新建「总手册 v2 / 逆向说明终版」等平行总文档；专题只做分册并在 §9 挂链。  
- 仓库 `.cursorrules`、`README.md`、AI-HQ L2 指针 `53-zezong-erp-handbook-ssot.md` 均指向本文。

### 10.2 每日清单（Agent / 人）

1. **有业务或代码改动的当天**：改完代码/测完 → **先改本文**（口径、命令、陷阱、§7 当日行）→ 再改专题 doc。  
2. **改文首「最近修订」日期**；重大结论写入对应章节，勿只留聊天记录。  
3. **菜单有变**：先 `python -m zezong.sim_pollution catalog`，再改本文 §1.2 / `CAPABILITY_TRUTH.md`。  
4. **同步资料库副本**：
   ```bash
   cp /Users/admin/AI_Workspace/zezong-zhiguan/docs/泽众ERP技术手册系统逆向重构.md \
      /Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md
   ```
5. **无改动日**：快速扫 §1.2 阶段口径、§1.5 停租、§5 备份、§8 命令是否仍真；有漂移就改。  
6. **测完必 purge**（含分类）；试用 `--keep` 后必须补清。  
7. **密钥与会话**只在 `_系统/*.local.json`，永不进 GitHub / 永不写进本文正文。  
8. **建议**：主库日备份（§5.2）。

### 10.3 写入优先级

| 变化类型 | 必须更新 |
|----------|----------|
| 战略 / 停租 / 吸收权限 | 本文 §1 + `REPLACE_READY_GATE.md` |
| 库存 / 红冲 / 业财 / 多单位逻辑 | 本文 §1.4–§3 + 压力测试报告 |
| **概况 / 销售分析 KPI 口径** | 本文 **§3.5** + `gjp_kpi.py` + `OVERVIEW_KPI_SSOT.md` + `ERP_CALC_口径.md` |
| 菜单叶子数量 | catalog → 本文 §1.2.1 + `FEATURE_CATALOG.md` + `CAPABILITY_TRUTH.md` |
| 新命令 / 新端口 / 新脚本 | 本文 §8 |
| 老板原话定案 | 本文 §7 当日表 |

### 10.4 其它

1. **老板微信丢来的 docx** → 吸收进本文结构；勿另起多份总手册。  
2. 修订后可选：OrbStack / RAGFlow 开机后，按 L2 指针 `53-zezong-erp-handbook-ssot.md` ingest。  
3. 提交信息建议带 `docs:` 前缀；分册与本文同日改完再 commit，避免「仓里两套数」。

---

*底稿版权说明：微信版《ERP系统逆向重构与技术实现手册》为战略/规范提纲；本 Markdown 为泽众智管落地维护版（公司应用技术指南 SSOT，每日维护）。*
### 2026-07-27 · Codex 销售单工作面 1:1 收口

| 项 | 结果 |
|---|---|
| 权限链 | 修复操作员页 `role_post` 与 RBAC 脱节；旧任职表未登记的新员工/AI 按操作员角色兜底，`AI·Codex` 已从 `security` 恢复为 `owner` |
| 销售单布局 | 对齐管家婆列序：单据编号、备注、业务日期、状态、客户、业务员、实际销售数量、实际销售金额、操作 |
| 工具栏 | 对齐批量操作、打印物流单、打印列表、导出列表、刷新、销售分析；全部连接现有真实能力，不放假按钮 |
| 实机验证 | `AI·Codex` 登录 `:8765`，销售菜单与销售单列表真实数据加载正常；首行 `XSD2607240001` 的备注、客户、业务员、数量、金额与行操作正确呈现 |
| 自动验证 | 全量 `pytest` **42 passed**；JS `node --check` 通过；`/api/health` 返回 ok |

### 2026-07-27 · Codex 第二轮：销售收款与 CSV 单据导入

| 项 | 结果 |
|---|---|
| 销售单收款 | 已实现管家婆同款“收款｜打印｜更多”；收款自动带入客户、销售单金额和来源单号，只预填不自动过账 |
| 岗位适配 | 财务/老板显示收款；无财务权限但有销退权限的仓库仍显示退货；退货也保留在“更多” |
| 单据导入 | 新增真实 CSV 草稿导入，按导入单号合并明细，导入前确认，逐单调用权限与业务校验，失败明确报单号 |
| 安全边界 | 导入只生成草稿；收款必须人工核对后保存/过账；本轮浏览器验证未向正式账套写单 |
| 回归 | JS 语法检查通过；全量测试 42/42；销售单浏览器实机显示“单据导入”和“收款｜打印｜更多” |

### 2026-07-27 · Codex 第三轮：列表合计、分页、导入模板

| 项 | 结果 |
|---|---|
| 列表合计 | 单据列表底部固定显示当前筛选张数、数量、金额合计 |
| 分页 | 支持 20/50/100 条每页、上下页、总条数；真实销售单从第 1 页翻到第 2 页，序号 50→51 连续 |
| 历史数据 | 单次读取上限 500→2000，降低历史单据漏显风险 |
| 导入闭环 | 商品类与资金类分别提供 CSV 下载模板，表头与现有导入校验完全一致 |
| 实机观测 | 销售单筛选共 500 张时显示 1/10 页、合计数量 72,324、合计金额 3,971,126.23；翻页正常，控制台 0 error/warning |
| 验证 | JS 检查通过；全量测试 42/42；停租冒烟 43/43；模拟污染全部清除；健康检查正常 |

### 2026-07-27 · Codex 停租冲刺：订单执行表多单位归一

| 项 | 结果 |
|---|---|
| 发现 | 采购执行表 600 张抽查中，3 张超转警告；其中两张显示 50 万/6.08 万，员工无法据此判断执行进度 |
| 根因 | 管家婆历史订单用辅助数量、进货单用基本数量，但导入后单位文字相同；金额与 SKU 关联实际正确 |
| 修复 | 仅当同 SKU 数量倍率 ≥100 且金额倍率 ≤10 时，按金额比例折回订单数量；普通超收不归一、不掩盖 |
| 修后 | 两张假超转恢复 100%；保留 `JHDD2606020004` 真实 4025→5025 超收警告，交采购人工核 |
| 停租日检 | `cutover_forward` 已跑：全量测试 43/43、停租冒烟 43/43、菜单 live 100%、`replace_ready=50` |
| 唯一硬门槛 | 07-28 起销售/仓库/财务真人连续 7 天只走泽众；未完成前不把分数写成 100、不正式停租 |

### 2026-07-27 · Codex 停租阻塞：转单禁用原生 prompt

| 项 | 结果 |
|---|---|
| 现场症状 | 进货订单点“生成进货单”右下角报 `prompt() is not supported.`，核心转单无法继续 |
| 修复 | 改为应用内居中确认框；默认全部剩余，也可逐行填写本次到货/发货数量 |
| 顺手封堵 | 订单退货数量确认复用同一组件，不再触发原生 `prompt()` |
| 无写入实测 | `JHDD2607270004` 显示剩余 1 和商品明细后取消；数据库确认正式子单数仍为 0 |
| 回归 | JS 语法通过、全量测试 43/43、停租冒烟 43/43、服务健康 |

### 2026-07-27 · Codex 单据列表三态排序

| 项 | 结果 |
|---|---|
| 对齐目标 | 所有通用单据列表的可排序列统一显示管家婆式双箭头，并按“不排序 → 升序 → 降序 → 不排序”循环 |
| 日期语义 | 业务日期/日期首击为“由远到近”，再次点击为“由近到远”，第三次恢复接口原始顺序；当前箭头使用品牌红色提示 |
| 覆盖列 | 单号、仓库、备注、日期、状态、业务员、往来单位/客户/供应商、类型、数量、金额；各单据按实际表头自动启用 |
| 全历史保证 | 列表读取上限由 2000 提升至 50000，排序作用于完整筛选结果而非当前页；页面仍只渲染当前 20/50/100 行 |
| 管家婆对照 | 进货订单实测完整载入 2209 张；由远到近首张 `JHDD2301270001 / 2023-01-27`，由近到远首张 `JHDD2607270005 / 2026-07-27`，与管家婆截图边界一致 |
| 回归 | 内联 JS 语法通过、全量测试 43/43、停租冒烟 43/43；浏览器三态循环及恢复默认通过，无页面异常提示 |

### 2026-07-27 · Codex 单据列宽拖拽

| 项 | 结果 |
|---|---|
| 根因 | 单据表原为自动列布局，超长备注参与浏览器宽度计算，会把备注列和整张表异常撑宽 |
| 默认布局 | 改为固定列布局；备注默认 160px，长内容单行省略；单号、仓库、日期、往来、数量、金额、操作等按业务语义给出独立默认宽度 |
| 管家婆交互 | 除最后一列外，各表头右边界均有短竖线把手；悬浮显示左右拖动光标，按下出现贯穿可视表格的红色参考线，拖动跟随，松开应用新宽度 |
| 记忆与恢复 | 列宽按单据类型写入浏览器本地存储，刷新后保留；双击列边界恢复该列默认宽度；限制 56–720px，防止误拖到不可用 |
| 覆盖范围 | 与通用单据表头生成器绑定，进货订单、进货单、销售订单、销售单、退货、收付款、库存及财务单据共用，无需逐页复制 |
| 验证 | 新版固定布局已在 `:8765` 加载且控制台无错误；内联 JS 语法通过、全量测试 43/43、停租冒烟 43/43、模拟污染清除。共享浏览器被另一任务持续切页，本轮未把完整鼠标拖拽录像列为通过证据 |

### 2026-07-27 · Codex 单据排序偏好记忆

| 项 | 结果 |
|---|---|
| 管家婆行为 | 用户最后一次选择的单据排序字段与方向会在关闭页签、刷新、退出登录后保留，下次进入同一单据页自动恢复 |
| 隔离维度 | 使用“登录用户 + 单据页签”作为存储键；不同员工互不覆盖，不同单据页面互不串状态 |
| 三态完整性 | 升序、降序都会持久化；第三次点击回到“不排序”时也会写入空状态，不会在下次进入时复活旧排序 |
| 同类偏好 | 列宽记忆同步升级为“用户 + 单据页”隔离，避免同一台电脑多人轮班时互相覆盖 |
| 实机验证 | `AI·Codex` 进货订单设为业务日期由近到远；刷新及退出重登后均恢复 `descending`，首行 `2026-07-27`，共 2209 条 |

### 2026-07-28 · Codex 单据三段式横向滚动

| 项 | 结果 |
|---|---|
| 管家婆精髓 | 单据表分为左固定区、中间滚动区、右固定区；底部横向滚动条只控制中间业务内容 |
| 左固定区 | 勾选列和序号列使用粘性定位；横向滚动时始终可见，便于随时选单和核对行号 |
| 右固定区 | 操作列固定在表格右侧；查看备注、供应商、数量、金额等远端字段时，打印、分享、更多仍在原位 |
| 中间区域 | 单号、仓库、备注、日期、状态、业务员、往来、数量、金额随底部滚轮横向移动；滚轮加粗并提升对比度 |
| 兼容性 | 首列改宽时序号列冻结偏移同步更新；不影响列宽拖拽、三态排序、排序记忆、纵向固定表头、合计和分页 |
| 实机证据 | 进货订单横向滚动 `0→260px`：业务日期列 x 坐标 `771→511`；勾选列 `189`、序号列 `245`、操作列 `1061` 均不变 |
| 回归 | 内联 JS 语法、`git diff --check`、全量测试 43/43、停租冒烟 43/43；完整 2209 张进货订单加载，排序记忆仍为 `desc` |

### 2026-07-28 · Codex 管家婆十项列表效率包

| 项 | 结果 |
|---|---|
| 复盘 | 过去偏重金额、字段和按钮是否存在，漏看“用户一天连续操作几百次时是否省动作”。后续对照固定检查视觉、鼠标、键盘、记忆、批量、恢复六个维度 |
| 列表自定义 | 新增显示列配置；选择、序号、操作为保护列，其余列可显隐；配置按员工和单据页隔离保存 |
| 个人视图 | 新增“还原默认值”；同时清除当前页排序、列宽、列显隐、每页条数和高级查询展开偏好，不影响其它员工或其它页面 |
| 记忆 | 每页 20/50/100 条及订单高级查询展开/收起状态，刷新、关页和重新登录后继续沿用 |
| 键盘连续作业 | ↑/↓ 移动当前行；空格勾选/取消；Enter 打开单据；当前行用浅黄色明确标识 |
| 批量效率 | Shift+单击连续选择区间；勾选后工具栏实时显示“已选 N 张”；全选同步支持半选状态 |
| 快速开单 | 双击行的非按钮区域直接打开详情，按钮、链接、复选框仍保持各自行为 |
| 通用覆盖 | 能力挂在通用单据列表渲染器，进销存、退货、收付款、库存及财务类同类列表共用 |
| 实机验证 | 进货订单完整 2209 张；备注列隐藏/恢复成功；勾选一张显示“已选 1 张”；控制台零错误 |
| 回归 | 内联 JavaScript 语法通过、全量测试 43/43、停租冒烟 43/43，模拟污染已清 |

### 2026-07-28 · Codex 百项体验审计与第二批落地

| 项 | 结果 |
|---|---|
| 百项台账 | 新增 `docs/GJP_100_UX_SPARKS.md`，100 项按七类登记证据与落地状态，不用纯视觉装饰凑数 |
| 跨页选择 | 单据选择集合独立于当前页；翻页仍累计“已选 N 张”，回到原页复选框自动恢复 |
| 清空选择 | 点击“已选 N 张”立即清空跨页选择，避免逐页取消 |
| 分页增强 | 增加首页、末页、输入页码直达；保留上/下页、总页数、总条数、每页条数记忆 |
| 键盘效率 | `/` 聚焦搜索；Esc 清空；Home/End 首尾；PageUp/PageDown 翻页；Ctrl/Cmd+A 选择当前页 |
| 实机证据 | 进货订单 2209 张/45 页；第1页选择后第2页仍显示1张；输入45直达末页并自动禁用末页按钮 |

### 2026-07-28 · 蓝图→ZZERP 销售单复刻审计（停散改）

| 项 | 结果 |
|---|---|
| 交付 | `docs/GJP_ZZERP_PAGE_AUDIT.md`（11 页对照）· `docs/GJP_BLUEPRINT_ASSETS.json` · `docs/GJP_SELL_BILL_VISUAL_DIFF.md` · `docs/audit-screenshots/` |
| 正式页 | 改的是 `:8765` 壳 `gjp_web.html` 的 `#panelDocs` outbound，不是另起演示页；资料库只作副本 |
| 销售单列 | 与蓝图同序补齐单据来源 / 收款账户 / 过账人；金额列带 `(元)`；空账户显示 `-` |
| 完成度 | 列 ~100% · 综合 ~88%；**11 页未宣称全部迁移** |
| 下一轮 | **只继续销售单**（物流打印点测 + 批量/打印下拉）；不并行进货/收付款/概况 |


### 2026-08-05 · 管家婆数据全量对齐与同步链路经验

#### 经营历程总数对齐

核心数据（目标 32,804）：

| 层级 | 数值 | 说明 |
|------|------|------|
| 管家婆经营历程（所有类型） | 32,804 | 经营历程页面全类型筛选 |
| 管家婆 API 仪表盘汇总 | 32,650 | one_click_absorb 返回 dashboard 全类型求和 |
| 泽众有效有来源单据 | 32,826 | full_cover 同步后 |
| 泽众总计（含测试/void） | 32,866 | 32,826 + 11 测试有效 + 29 void |
| 差异（经营历程 vs API） | 154 | API 与经营历程计数口径不同，正常偏差 |

关键结论：经营历程 32,804 不等于 API dashboard 32,650，差异 154 条正常（经营历程可能含预收/预付/凭证/转账/会计调整等空值类型）。对齐以 API dashboard 为准，不要死磕经营历程截图。

#### 增量 vs 全量同步策略

| 模式 | 触发 | 耗时 | 场景 |
|------|------|------|------|
| incremental | full_cover=False | ~6s | 日常定时，只拉增量 |
| full_cover | full_cover=True | ~6s（skip refresh_states） | 初次导入/发现缺口时覆盖 |

incremental_sync() 内置 do_refresh_states=True，该阶段对全量单据逐条算执行状态，极慢（500条≈52s，全量约87分钟）。日常跳过（one_click_absorb(do_refresh_states=False, full_cover=True)），刷新留夜间或手动。

发现缺口时不要反复跑增量（始终"没有新数据"），直接 full_cover=True 一次到位。

#### Token 提取与维护

| 项 | 说明 |
|----|------|
| 存储位置 | Chrome localStorage loginInfo → JWTModelToken(172字符) + esn |
| 提取方式 | CDP :9226 → WebSocket → Runtime.evaluate("localStorage.getItem('loginInfo')") |
| 保存 | _系统/gjp_web_session.local.json，格式 {"token":"...","token_timestamp":...} |
| 注入 | os.environ['GJP_TOKEN']=token + SKIP_CDP='1' |
| 失效 | 约一周，重连 :9226 重新提取 |
| 注意 | sessionStorage 可能为空，token 在 localStorage，别只查 sessionStorage |

#### 测试单据识别与清理

| 类型 | 数量 | 特征 | 识别 |
|------|------|------|------|
| 7/27 体检仓测试链 | 32 | 进货/销售/库存调整/盘点/移仓 | gjp_bill_id 为空，客户名含"体检仓""东莞五金厂""测试" |
| 7/29 销售订单 | 6 | XSDD2607290001~0006 | gjp_bill_id 为空 |
| 历史遗留 | 2 | XSDD2607200015/2607150013 | gjp_bill_id 为空 |

清理方法：SELECT doc_no FROM documents WHERE gjp_bill_id IS NULL 列出 → 确认后 DELETE。不要用管家婆同步去"覆盖"测试单（无 gjp_bill_id，同步不会关联）。

#### 模块导入陷阱

zezong/gjp_one_click.py 使用相对导入（from .config import load_config），不能直接 python gjp_one_click.py。正确方式：

```python
import sys
sys.path.insert(0, '/Users/admin/AI_Workspace/zezong-zhiguan')
from zezong.gjp_one_click import one_click_absorb
```

#### 三端同步 checklist

```
cd /Users/admin/AI_Workspace/zezong-zhiguan
git add -A && git commit -m "..." && git push origin main
cp docs/泽众ERP技术手册系统逆向重构.md "/Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md"
```

VPS 175.24.47.69:22 持续超时，SSH/SCP 不可达，待排查。

### 2026-12-09 · 探活 HEAD + 电子继承保活（泳道 A）

| 项 | 说明 |
|----|------|
| **痛点** | 监控/CDN 对泽众、电子继承发 `HEAD` → Python `BaseHTTPRequestHandler` 默认 **501**，误报站点挂了；电子继承曾 `inactive` 致公网不可用 |
| **泽众** | `seal_mobile_server.do_HEAD`；health 带 `accepts_head`；本机 + **vps-new** 已重启验证 GET/HEAD=200 |
| **电子继承** | ICU 导出补 `return`；`do_HEAD`；systemd `Restart=always` + enable；**未改 DNS** |
| **生产 Host** | 公网 erp / einherit 以 **`vps-new`** 为准（旧 Host `vps` 仅备份机） |

