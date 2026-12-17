# ZZERP · 泽众智管

**可衡量的 AI 原生企业经营操作系统（Measurable AI-Native Business OS）**

以真实 ERP 经营数据为底座，以 AI 总管为指挥中枢，以 AI 客户宝为销售增长引擎，逐步实现智能获客、销售成交、经营提效与可衡量的利润增长。

> GitHub 代码权威来源（SSOT）：[zzjt168/ZZERP](https://github.com/zzjt168/ZZERP)。本 README 是项目总入口，不另建第二份总技术手册。目标架构不等于已交付能力。

## 丢 Mac 了？GitHub 能不能复现现有成果？

**不能单靠 GitHub 完整复现。**

| | GitHub 有没有 | 说明 |
|--|---------------|------|
| 程序源码、网页壳、菜单、盖章逻辑、手机工程 | **有** | clone 后可重新跑起来 |
| 进销存数据库 `zezong_erp.db` | **没有** | 在本机「资料库」 |
| 人效库 / 待办库 `zezong.db` · `zezong_oa.db` | **没有** | 同上 |
| 公司真章、已盖章合同 | **没有**（库里只有界面用缩略章） | 在资料库 `_系统/印章/` |
| `config.json`、登录密码、管家婆会话、独立站密钥 | **没有** | 故意不进库 |
| 工作汇报 Excel、部门台账 | **没有** | 在资料库各子目录 |

**完整复原最低标准 = GitHub 代码 + 资料库整目录备份。**

本机资料库正本（约 1.5GB+，**未进 GitHub**）：

```text
/Users/admin/ai-hq/泽众人效管理系统/
├── _系统/
│   ├── zezong_erp.db          ← 进销存主库（最重要）
│   ├── zezong.db              ← 人效指挥台
│   ├── zezong_oa.db           ← 待办/审批
│   ├── 印章/                  ← 真章 + 已盖章输出
│   ├── gjp_web_session.local.json
│   ├── zezong_login.local.json
│   └── *.local.json           ← 各类密钥
├── 工作汇报/
├── 部门台账/
└── …
```

本机运行配置（**未进 GitHub**）：

```text
/Users/admin/AI_Workspace/zezong-zhiguan/config.json
```

明细清单、丢机复原步骤 → **[`docs/DATA_NOT_ON_GITHUB.md`](docs/DATA_NOT_ON_GITHUB.md)**  
代码远程约定 → [`docs/GITHUB_SSOT.md`](docs/GITHUB_SSOT.md)

> 管家婆云端账号是另一套正本：丢 Mac ≠ 丢管家婆流水；但也 ≠ 自动拥有泽众本地库。两边都要各自有备份意识。

---

- 泽众是第一位客户（Customer Zero），而不是唯一客户；70% 精力服务零号客户，30% 用于产品化与平台建设。
- 保留集团经营操作系统方向；每项能力应可复用、可验证，并服务真实岗位和业务结果。
- 原 Q3（2026）不依赖管家婆是既定战略目标，不代表已经完成停租验收。现阶段双轨运行按实际业务与验收闸门决定。
- 衡量成果以真实客户、订单、利润、人工成本及执行证据为准，而非页面数量或代码行数。

权威依据：[愿景](docs/VISION.md) · [项目规则001](docs/PROJECT_RULE_001.md) · [零号客户](customer-zero/) · [集团业务](group-business/) · [产品规划](PRODUCT_PLAN.md)。

## 2. AI智管目标组织架构

```text
老板 / 经营目标
        ↓
AI总管（统一对话、决策、指挥）
        ↓
AI客户宝（销售增长） ↔ 数据分析中心（经营诊断）
        ↓
任务中心（统一任务、审批、执行、验收）
        ↓
Agents 智能体 / Freefall 电脑操作 / Skills 技能
        ↕
RAGFlow 知识 / Memory 记忆 / Gate 模型能力
        ↓
ZZMCP 工具调用 → ZZAPI 业务开放平台
        ↓
ZZERP Core：现有 ERP 业务服务与权威数据
客户 / 商品 / 订单 / 库存 / 采购 / 财务 / 员工

Coder 编程中心：开发、测试与迭代
系统运行监控：权限、安全、审计与稳定性
```

| 体系 | 十二大核心模块 |
|---|---|
| 核心指挥 | AI总管、AI客户宝 |
| 任务执行 | 任务中心、Agents 智能体中心、Freefall 电脑操作中心 |
| 知识成长 | RAGFlow 知识中心、Memory 记忆中心、Skills 技能中心 |
| 经营决策 | 数据分析中心 |
| 技术基础 | Coder 编程中心、Gate 模型网关、系统运行监控 |

以上为目标组织关系。各模块必须共享任务协议、权限与业务能力，不建设互不兼容的独立系统。底部 AI智管、左侧三级菜单与网页端应复用统一路由及页面。

标准执行闭环：经营目标 → 任务拆解 → 调用知识、记忆、模型与工具 → 权限校验及必要审批 → 实际执行 → 结果验证 → 汇报 → 经验沉淀。

## 3. 系统边界与技术栈

| 资产 | 代码位置 | 职责 |
|---|---|---|
| ZZERP Core | `zezong/erp_store.py`、`zezong/erp_api.py` | 经营数据访问、开单、过账、库存及报表 |
| 菜单与权限 | `zezong/erp_menu.py`、`zezong/erp_rbac.py`、`web/src/config/menu.js` | 菜单权威映射、岗位授权及前端适配 |
| 新版网页 | `web/` | Vue、JavaScript、CSS，主前端演进方向 |
| 传统网页壳 | `zezong/static/` | 兼容现有功能，逐项迁移验证后再淘汰 |
| ZZCoder | `web/src/server/` | Node.js、WebSocket、节点及远程编程 |
| ZZGate / ZZAPI | `zzgate/` | 现有 Python/FastAPI 数据网关及开放 API 基础；业务开放与模型调用应逐步明确边界 |
| AI智管 | `web/src/views/AIGroup/`、`ai-center/`、`zezong/` 现有 AI 模块 | 复用企业业务能力，统一调度 |
| ZZ Direct | `zzgate/src/zzgate/api/v1/direct.py` | 商家直连及商业生态 |
| 手机客户端 | `mobile/ios-zezong/`、`mobile/ios-seal/`、`mobile/harmony-seal/` | 智管、合同签章与扫描；保持现有工程结构 |
| 运维与测试 | `scripts/`、`tests/`、各子项目测试 | 构建、部署、同步、备份与回归 |

不为了减少语言数量而重写稳定系统。保留 Python 业务核心、Vue 前端、Node 实时通信及原生手机工程；新增技术须有明确必要性。

现有 SQLite ERP 数据库继续作为经营权威数据源；PostgreSQL、Redis 等按实际需要承担平台扩展、任务、缓存及审计职责，不得未经设计形成第二套经营正本。

## 4. 建设状态与优先级

以实际源代码、构建测试、部署版本和脱敏业务对账为准。以下为 **2026-12-17 代码审查基准 `d05ecc7` 的历史快照**，并非实时状态；集成时须核对最新提交及 [部署报告](DEPLOYMENT_STATUS.md)。

| 项目 | 审查时状态 |
|---|---|
| 原 ERP 核心 | 已有业务代码及运行基础，不得破坏 |
| AI智管菜单与底部入口 | 十二大模块骨架已建立；底部入口已整改，仍须回归 |
| AI总管、任务中心、新版客户宝 | 多处仍为占位或待接入 |
| ZZAPI 核心业务接口 | 已有十项接口实现；内存存储与真实 ERP 接入仍须核验 |
| ZZGate | 部署报告记录数据库不可达、服务降级；不视为生产验收通过 |
| ZZ Direct | 开发中，功能与收费方案需独立验收 |

- **P0**：真实 ERP 数据接入、接口路由、权限隔离、安全及现有业务稳定性。
- **P1**：统一首页及任务调度、AI总管真实对话、AI客户宝销售闭环。
- **P2**：逐步完善知识、记忆、技能、电脑操作与外部生态。

## 5. API 与数据原则

- ERP 内部业务逻辑为权威；外部应用经授权通过 ZZAPI 调用，不直连生产数据库。
- ZZAPI 是业务开放能力，ZZMCP 是 AI 工具调用规范，Gate 模型能力是模型调用方向。名称不意味着必须拆建独立服务；兼容现有 ZZGate 实现。
- 现有 ERP API、ZZCoder API 和 ZZGate API 应维护统一路由登记及认证映射，避免请求落到错误服务。
- 每个应用独立身份、最小权限、企业隔离、审计及撤销能力；高风险操作必须审批。
- 测试数据与生产数据严格隔离，禁止生产回退到 MemoryUdmStore 或用零值掩盖未接入。
- 55天未成交依据最后有效成交日期计算；账龄不等于沉睡时间，余额不等于利润。
- AI贡献利润及成本须有真实任务、成交和核算证据；未取得渠道回执不得宣称消息已发送。
- 保留现有接口兼容性；新增接口优先遵循 OpenAPI 规范并复用已有业务函数。
- 企业微信等客户沟通渠道须采用官方授权能力，实际发送须遵循权限、审批及渠道规则。

## 6. ZZ Direct 商家直连

定位：面向授权商家的商品目录、库存、价格、订单及 AI 经营能力。当前开发中，商户数据必须与零号客户经营数据隔离。

规划包括 AI 建店、接单、商品描述、营销、财务分析及多门店经营。原收费设想保留为产品规划，非已生效价格：

| 版本 | 规划价格 | 规划能力 |
|---|---:|---|
| 基础开店版 | 免费 | 商家建店、商品目录、基础订单管理 |
| 专业经营版 | 399 元/年 | AI接单、商品描述、订单分析 |
| AI经营版 | 999 元/年 | AI营销、财务分析、客户画像推荐 |
| 连锁企业版 | 2999 元/年起 | 多门店管理及数据看板 |

详见 [实施策略](docs/DIRECT_CONN_STRATEGY.md)、[实施总结](docs/DIRECT_CONN_SUMMARY.md)、[OpenAPI 规范](publish/openapi-direct-v1.json)、[中文说明](publish/README-direct-zh.md)。实际路由以运行服务的 OpenAPI 为准，数据库迁移须先备份并在测试环境验证。

## 7. 本机开发与运行

在本仓库克隆目录内执行（首次配置使用隔离的测试数据；不要覆盖已有配置）：

```bash
cp -n config.example.json config.json
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m zezong.seal_mobile_server
```

- ERP 本机默认入口：`http://127.0.0.1:8765/`；同一可信局域网手机可通过本机 IP 访问（需按现有配置允许局域网连接）。
- 新版网页：进入 `web/`，按 `package.json` 及锁文件安装依赖，并执行 `npm run dev`、`npm run build`、`npm test`。
- ZZCoder 默认 8770；ZZGate 部署报告使用 8000。实际端口、代理和启动方式以当前配置及运维文档为准，不直接暴露内部端口。
- Replace：`python scripts/ai_center.py replace`，网页 `/ai` 默认 Replace；集团：`python scripts/ai_center.py group`。
- LaunchAgent 保活（可选）：`com.zezong.seal-mobile`，按现有运维规范使用。
- 生产配置的 `data_hub` / `database_path` 必须指向经过确认的资料库；不要使用空库替代真实数据。
- iOS 使用现有 Xcode 工程构建，禁止擅改 Bundle ID、签名或证书。

## 8. 数据安全、备份与灾难恢复

## 8.1 双 App 策略

管家婆继续租用（日常开单正本）；泽众智管 = 同款菜单备份壳 + 智管扩展。详见 `docs/DUAL_APP_GUANJIAPO.md`。

**公司应用技术指南 SSOT（每日维护）**：[`docs/泽众ERP技术手册系统逆向重构.md`](docs/泽众ERP技术手册系统逆向重构.md)  
→ 资料库同步副本：`/Users/admin/ai-hq/泽众人效管理系统/_系统/泽众ERP技术手册系统逆向重构.md`（改完必须对齐）。  
专题分册（压力测试、停租门槛、Open API 等）挂在该手册 §9，**不得另起第二份总手册**。

**GitHub 只能恢复代码，不能单独恢复完整经营系统。**

| 资产 | 保存原则 |
|---|---|
| 程序源码、菜单、手机工程 | GitHub 版本控制 |
| `zezong_erp.db` | 进销存主库，独立加密备份 |
| `zezong.db`、`zezong_oa.db` | 人效及待办审批库，独立备份 |
| 工作汇报、部门台账、资料库 | 完整目录备份 |
| 真章、已盖章合同 | 严格授权、独立加密保管 |
| `config.json`、`*.local.json`、会话及密钥 | 安全凭据管理，禁止进 GitHub |

完整恢复需要源码版本、数据库一致性备份、资料库、配置、凭据及部署说明，并进行实际恢复演练。管家婆云端流水与泽众本地库分别备份。

详见 [不在 GitHub 的资产与恢复步骤](docs/DATA_NOT_ON_GITHUB.md)、[代码权威约定](docs/GITHUB_SSOT.md)、[双轨运行策略](docs/DUAL_APP_GUANJIAPO.md)。具体本机路径以受控运维配置为准，不在公开简介中重复列出。

禁止提交生产数据库、真实客户资料、密钥、真章、合同、构建产物及无关备份。检查 `.gitignore` 和历史提交；发现泄露应评估撤销或轮换凭据。代码发布与生产数据库同步必须区分，不得因普通代码更新覆盖生产数据。

## 9. 多 AI 开发、测试与发布

所有 AI 及人工产出严格遵循 [数字大脑规则](DIGITAL_BRAIN_RULES.md)、[AGENTS.md](AGENTS.md)、[DESIGN.md](DESIGN.md)、[项目规则001](docs/PROJECT_RULE_001.md) 和唯一总技术手册，并按数字大脑规则规定的顺序阅读相关母本。

UI 以本仓 DESIGN.md 的密度、组件和 tokens 为准；Apple HIG 可选参考，管家婆仅作外部对标。

开发前先同步最新代码、检查实际实现与依赖；复用成熟组件与现有业务逻辑。涉及多个 AI 时采用独立分支、明确责任、代码审查及测试后合并。

**七层验收：菜单 → 路由 → 组件 → API → 权限 → 真实数据 → 执行结果。** 区分代码完成、测试通过、已部署、真实业务验证。每次交付记录提交编号、测试证据、部署状态、已知问题及回滚方式。

历史对标素材（`erp-clone/`）、自动生成分析文件（`graphify-out/`）与备份（`.codex-backups/`）应先盘点引用和敏感信息，再制定归档方案；不得直接删除仍被使用的资源或未经授权重写历史。

运维使用现有脚本及 AGENTS.md 规定；普通代码部署优先选择不推库模式。禁止未经授权改生产数据、DNS、隧道、签名或执行生产部署。

## 10. 文档导航（唯一总手册）

**[泽众ERP技术手册 · 系统逆向重构](docs/泽众ERP技术手册系统逆向重构.md)** 是公司应用技术指南的唯一权威总手册，每日维护；专题分册挂在其 §9，不另起第二份总手册。总手册更新后须同步本机资料库 `_系统/` 中的对应副本。

| 文档 | 用途 |
|---|---|
| [DESIGN.md](DESIGN.md) | 自家产品 UI 规范 |
| [PRODUCT_PLAN.md](PRODUCT_PLAN.md) | 产品规划 |
| [PROGRESS.md](PROGRESS.md) | 项目进度 |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | 已知问题与故障经验 |
| [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) | 部署报告（非实时监控） |
| [HANDOVER.md](HANDOVER.md) | 开发交接 |
| [ERP岗位权限](docs/ERP_RBAC_FROM_GRASP.md) | 权限映射 |
| [管家婆同步规范](docs/guanjiapo-api.md) | 授权数据迁移与同步 |

---

**一个经营数据底座，一套业务 API 与权限标准，一个 AI 指挥体系，可衡量的企业经营成果。**


- 泽众是第一位客户（Customer Zero），而不是唯一客户；70% 精力服务零号客户，30% 用于产品化与平台建设。
- 保留集团经营操作系统方向；每项能力应可复用、可验证，并服务真实岗位和业务结果。
- 原 Q3（2026）不依赖管家婆是既定战略目标，不代表已经完成停租验收。现阶段双轨运行按实际业务与验收闸门决定。
- 衡量成果以真实客户、订单、利润、人工成本及执行证据为准，而非页面数量或代码行数。

权威依据：[愿景](docs/VISION.md) · [项目规则001](docs/PROJECT_RULE_001.md) · [零号客户](customer-zero/) · [集团业务](group-business/) · [产品规划](PRODUCT_PLAN.md)。

## 2. AI智管目标组织架构

```text
老板 / 经营目标
        ↓
AI总管（统一对话、决策、指挥）
        ↓
AI客户宝（销售增长） ↔ 数据分析中心（经营诊断）
        ↓
任务中心（统一任务、审批、执行、验收）
        ↓
Agents 智能体 / Freefall 电脑操作 / Skills 技能
        ↕
RAGFlow 知识 / Memory 记忆 / Gate 模型能力
        ↓
ZZMCP 工具调用 → ZZAPI 业务开放平台
        ↓
ZZERP Core：现有 ERP 业务服务与权威数据
客户 / 商品 / 订单 / 库存 / 采购 / 财务 / 员工

Coder 编程中心：开发、测试与迭代
系统运行监控：权限、安全、审计与稳定性
```

| 体系 | 十二大核心模块 |
|---|---|
| 核心指挥 | AI总管、AI客户宝 |
| 任务执行 | 任务中心、Agents 智能体中心、Freefall 电脑操作中心 |
| 知识成长 | RAGFlow 知识中心、Memory 记忆中心、Skills 技能中心 |
| 经营决策 | 数据分析中心 |
| 技术基础 | Coder 编程中心、Gate 模型网关、系统运行监控 |

以上为目标组织关系。各模块必须共享任务协议、权限与业务能力，不建设互不兼容的独立系统。底部 AI智管、左侧三级菜单与网页端应复用统一路由及页面。

标准执行闭环：经营目标 → 任务拆解 → 调用知识、记忆、模型与工具 → 权限校验及必要审批 → 实际执行 → 结果验证 → 汇报 → 经验沉淀。

## 3. 系统边界与技术栈

| 资产 | 代码位置 | 职责 |
|---|---|---|
| ZZERP Core | `zezong/erp_store.py`、`zezong/erp_api.py` | 经营数据访问、开单、过账、库存及报表 |
| 菜单与权限 | `zezong/erp_menu.py`、`zezong/erp_rbac.py`、`web/src/config/menu.js` | 菜单权威映射、岗位授权及前端适配 |
| 新版网页 | `web/` | Vue、JavaScript、CSS，主前端演进方向 |
| 传统网页壳 | `zezong/static/` | 兼容现有功能，逐项迁移验证后再淘汰 |
| ZZCoder | `web/src/server/` | Node.js、WebSocket、节点及远程编程 |
| ZZGate / ZZAPI | `zzgate/` | 现有 Python/FastAPI 数据网关及开放 API 基础；业务开放与模型调用应逐步明确边界 |
| AI智管 | `web/src/views/AIGroup/`、`ai-center/`、`zezong/` 现有 AI 模块 | 复用企业业务能力，统一调度 |
| ZZ Direct | `zzgate/src/zzgate/api/v1/direct.py` | 商家直连及商业生态 |
| 手机客户端 | `mobile/ios-zezong/`、`mobile/ios-seal/`、`mobile/harmony-seal/` | 智管、合同签章与扫描；保持现有工程结构 |
| 运维与测试 | `scripts/`、`tests/`、各子项目测试 | 构建、部署、同步、备份与回归 |

不为了减少语言数量而重写稳定系统。保留 Python 业务核心、Vue 前端、Node 实时通信及原生手机工程；新增技术须有明确必要性。

现有 SQLite ERP 数据库继续作为经营权威数据源；PostgreSQL、Redis 等按实际需要承担平台扩展、任务、缓存及审计职责，不得未经设计形成第二套经营正本。

## 4. 建设状态与优先级

以实际源代码、构建测试、部署版本和脱敏业务对账为准。以下为 **2026-12-17 代码审查基准 `d05ecc7` 的历史快照**，并非实时状态；集成时须核对最新提交及 [部署报告](DEPLOYMENT_STATUS.md)。

| 项目 | 审查时状态 |
|---|---|
| 原 ERP 核心 | 已有业务代码及运行基础，不得破坏 |
| AI智管菜单与底部入口 | 十二大模块骨架已建立；底部入口已整改，仍须回归 |
| AI总管、任务中心、新版客户宝 | 多处仍为占位或待接入 |
| ZZAPI 核心业务接口 | 已有十项接口实现；内存存储与真实 ERP 接入仍须核验 |
| ZZGate | 部署报告记录数据库不可达、服务降级；不视为生产验收通过 |
| ZZ Direct | 开发中，功能与收费方案需独立验收 |

- **P0**：真实 ERP 数据接入、接口路由、权限隔离、安全及现有业务稳定性。
- **P1**：统一首页及任务调度、AI总管真实对话、AI客户宝销售闭环。
- **P2**：逐步完善知识、记忆、技能、电脑操作与外部生态。

## 5. API 与数据原则

- ERP 内部业务逻辑为权威；外部应用经授权通过 ZZAPI 调用，不直连生产数据库。
- ZZAPI 是业务开放能力，ZZMCP 是 AI 工具调用规范，Gate 模型能力是模型调用方向。名称不意味着必须拆建独立服务；兼容现有 ZZGate 实现。
- 现有 ERP API、ZZCoder API 和 ZZGate API 应维护统一路由登记及认证映射，避免请求落到错误服务。
- 每个应用独立身份、最小权限、企业隔离、审计及撤销能力；高风险操作必须审批。
- 测试数据与生产数据严格隔离，禁止生产回退到 MemoryUdmStore 或用零值掩盖未接入。
- 55天未成交依据最后有效成交日期计算；账龄不等于沉睡时间，余额不等于利润。
- AI贡献利润及成本须有真实任务、成交和核算证据；未取得渠道回执不得宣称消息已发送。
- 保留现有接口兼容性；新增接口优先遵循 OpenAPI 规范并复用已有业务函数。
- 企业微信等客户沟通渠道须采用官方授权能力，实际发送须遵循权限、审批及渠道规则。

## 6. ZZ Direct 商家直连

定位：面向授权商家的商品目录、库存、价格、订单及 AI 经营能力。当前开发中，商户数据必须与零号客户经营数据隔离。

规划包括 AI 建店、接单、商品描述、营销、财务分析及多门店经营。原收费设想保留为产品规划，非已生效价格：

| 版本 | 规划价格 | 规划能力 |
|---|---:|---|
| 基础开店版 | 免费 | 商家建店、商品目录、基础订单管理 |
| 专业经营版 | 399 元/年 | AI接单、商品描述、订单分析 |
| AI经营版 | 999 元/年 | AI营销、财务分析、客户画像推荐 |
| 连锁企业版 | 2999 元/年起 | 多门店管理及数据看板 |

详见 [实施策略](docs/DIRECT_CONN_STRATEGY.md)、[实施总结](docs/DIRECT_CONN_SUMMARY.md)、[OpenAPI 规范](publish/openapi-direct-v1.json)、[中文说明](publish/README-direct-zh.md)。实际路由以运行服务的 OpenAPI 为准，数据库迁移须先备份并在测试环境验证。

## 7. 本机开发与运行

在本仓库克隆目录内执行（首次配置使用隔离的测试数据；不要覆盖已有配置）：

```bash
cp -n config.example.json config.json
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m zezong.seal_mobile_server
```

- ERP 本机默认入口：`http://127.0.0.1:8765/`；同一可信局域网手机可通过本机 IP 访问（需按现有配置允许局域网连接）。
- 新版网页：进入 `web/`，按 `package.json` 及锁文件安装依赖，并执行 `npm run dev`、`npm run build`、`npm test`。
- ZZCoder 默认 8770；ZZGate 部署报告使用 8000。实际端口、代理和启动方式以当前配置及运维文档为准，不直接暴露内部端口。
- Replace：`python scripts/ai_center.py replace`，网页 `/ai` 默认 Replace；集团：`python scripts/ai_center.py group`。
- LaunchAgent 保活（可选）：`com.zezong.seal-mobile`，按现有运维规范使用。
- 生产配置的 `data_hub` / `database_path` 必须指向经过确认的资料库；不要使用空库替代真实数据。
- iOS 使用现有 Xcode 工程构建，禁止擅改 Bundle ID、签名或证书。

## 8. 数据安全、备份与灾难恢复

**GitHub 只能恢复代码，不能单独恢复完整经营系统。**

| 资产 | 保存原则 |
|---|---|
| 程序源码、菜单、手机工程 | GitHub 版本控制 |
| `zezong_erp.db` | 进销存主库，独立加密备份 |
| `zezong.db`、`zezong_oa.db` | 人效及待办审批库，独立备份 |
| 工作汇报、部门台账、资料库 | 完整目录备份 |
| 真章、已盖章合同 | 严格授权、独立加密保管 |
| `config.json`、`*.local.json`、会话及密钥 | 安全凭据管理，禁止进 GitHub |

完整恢复需要源码版本、数据库一致性备份、资料库、配置、凭据及部署说明，并进行实际恢复演练。管家婆云端流水与泽众本地库分别备份。

详见 [不在 GitHub 的资产与恢复步骤](docs/DATA_NOT_ON_GITHUB.md)、[代码权威约定](docs/GITHUB_SSOT.md)、[双轨运行策略](docs/DUAL_APP_GUANJIAPO.md)。具体本机路径以受控运维配置为准，不在公开简介中重复列出。

禁止提交生产数据库、真实客户资料、密钥、真章、合同、构建产物及无关备份。检查 `.gitignore` 和历史提交；发现泄露应评估撤销或轮换凭据。代码发布与生产数据库同步必须区分，不得因普通代码更新覆盖生产数据。

## 9. 多 AI 开发、测试与发布

所有 AI 及人工产出严格遵循 [数字大脑规则](DIGITAL_BRAIN_RULES.md)、[AGENTS.md](AGENTS.md)、[DESIGN.md](DESIGN.md)、[项目规则001](docs/PROJECT_RULE_001.md) 和唯一总技术手册，并按数字大脑规则规定的顺序阅读相关母本。

UI 以本仓 DESIGN.md 的密度、组件和 tokens 为准；Apple HIG 可选参考，管家婆仅作外部对标。

开发前先同步最新代码、检查实际实现与依赖；复用成熟组件与现有业务逻辑。涉及多个 AI 时采用独立分支、明确责任、代码审查及测试后合并。

**七层验收：菜单 → 路由 → 组件 → API → 权限 → 真实数据 → 执行结果。** 区分代码完成、测试通过、已部署、真实业务验证。每次交付记录提交编号、测试证据、部署状态、已知问题及回滚方式。

历史对标素材（`erp-clone/`）、自动生成分析文件（`graphify-out/`）与备份（`.codex-backups/`）应先盘点引用和敏感信息，再制定归档方案；不得直接删除仍被使用的资源或未经授权重写历史。

运维使用现有脚本及 AGENTS.md 规定；普通代码部署优先选择不推库模式。禁止未经授权改生产数据、DNS、隧道、签名或执行生产部署。

## 10. 文档导航（唯一总手册）

**[泽众ERP技术手册 · 系统逆向重构](docs/泽众ERP技术手册系统逆向重构.md)** 是公司应用技术指南的唯一权威总手册，每日维护；专题分册挂在其 §9，不另起第二份总手册。总手册更新后须同步本机资料库 `_系统/` 中的对应副本。

| 文档 | 用途 |
|---|---|
| [DESIGN.md](DESIGN.md) | 自家产品 UI 规范 |
| [PRODUCT_PLAN.md](PRODUCT_PLAN.md) | 产品规划 |
| [PROGRESS.md](PROGRESS.md) | 项目进度 |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | 已知问题与故障经验 |
| [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) | 部署报告（非实时监控） |
| [HANDOVER.md](HANDOVER.md) | 开发交接 |
| [ERP岗位权限](docs/ERP_RBAC_FROM_GRASP.md) | 权限映射 |
| [管家婆同步规范](docs/guanjiapo-api.md) | 授权数据迁移与同步 |

---

**一个经营数据底座，一套业务 API 与权限标准，一个 AI 指挥体系，可衡量的企业经营成果。**

---

## 1. 产品战略

- 泽众是第一位客户（Customer Zero），而不是唯一客户；70% 精力服务零号客户，30% 用于产品化与平台建设。
- 保留集团经营操作系统方向；每项能力应可复用、可验证，并服务真实岗位和业务结果。
- 原 Q3（2026）不依赖管家婆是既定战略目标，不代表已经完成停租验收。现阶段双轨运行按实际业务与验收闸门决定。
- 衡量成果以真实客户、订单、利润、人工成本及执行证据为准，而非页面数量或代码行数。

权威依据：[愿景](docs/VISION.md) · [项目规则001](docs/PROJECT_RULE_001.md) · [零号客户](customer-zero/) · [集团业务](group-business/) · [产品规划](PRODUCT_PLAN.md)。

## 2. AI智管目标组织架构

```text
老板 / 经营目标
        ↓
AI总管（统一对话、决策、指挥）
        ↓
AI客户宝（销售增长） ↔ 数据分析中心（经营诊断）
        ↓
任务中心（统一任务、审批、执行、验收）
        ↓
Agents 智能体 / Freefall 电脑操作 / Skills 技能
        ↕
RAGFlow 知识 / Memory 记忆 / Gate 模型能力
        ↓
ZZMCP 工具调用 → ZZAPI 业务开放平台
        ↓
ZZERP Core：现有 ERP 业务服务与权威数据
客户 / 商品 / 订单 / 库存 / 采购 / 财务 / 员工

Coder 编程中心：开发、测试与迭代
系统运行监控：权限、安全、审计与稳定性
```

| 体系 | 十二大核心模块 |
|---|---|
| 核心指挥 | AI总管、AI客户宝 |
| 任务执行 | 任务中心、Agents 智能体中心、Freefall 电脑操作中心 |
| 知识成长 | RAGFlow 知识中心、Memory 记忆中心、Skills 技能中心 |
| 经营决策 | 数据分析中心 |
| 技术基础 | Coder 编程中心、Gate 模型网关、系统运行监控 |

以上为目标组织关系。各模块必须共享任务协议、权限与业务能力，不建设互不兼容的独立系统。底部 AI智管、左侧三级菜单与网页端应复用统一路由及页面。

标准执行闭环：经营目标 → 任务拆解 → 调用知识、记忆、模型与工具 → 权限校验及必要审批 → 实际执行 → 结果验证 → 汇报 → 经验沉淀。

## 3. 系统边界与技术栈

| 资产 | 代码位置 | 职责 |
|---|---|---|
| ZZERP Core | `zezong/erp_store.py`、`zezong/erp_api.py` | 经营数据访问、开单、过账、库存及报表 |
| 菜单与权限 | `zezong/erp_menu.py`、`zezong/erp_rbac.py`、`web/src/config/menu.js` | 菜单权威映射、岗位授权及前端适配 |
| 新版网页 | `web/` | Vue、JavaScript、CSS，主前端演进方向 |
| 传统网页壳 | `zezong/static/` | 兼容现有功能，逐项迁移验证后再淘汰 |
| ZZCoder | `web/src/server/` | Node.js、WebSocket、节点及远程编程 |
| ZZGate / ZZAPI | `zzgate/` | 现有 Python/FastAPI 数据网关及开放 API 基础；业务开放与模型调用应逐步明确边界 |
| AI智管 | `web/src/views/AIGroup/`、`ai-center/`、`zezong/` 现有 AI 模块 | 复用企业业务能力，统一调度 |
| ZZ Direct | `zzgate/src/zzgate/api/v1/direct.py` | 商家直连及商业生态 |
| 手机客户端 | `mobile/ios-zezong/`、`mobile/ios-seal/`、`mobile/harmony-seal/` | 智管、合同签章与扫描；保持现有工程结构 |
| 运维与测试 | `scripts/`、`tests/`、各子项目测试 | 构建、部署、同步、备份与回归 |

不为了减少语言数量而重写稳定系统。保留 Python 业务核心、Vue 前端、Node 实时通信及原生手机工程；新增技术须有明确必要性。

现有 SQLite ERP 数据库继续作为经营权威数据源；PostgreSQL、Redis 等按实际需要承担平台扩展、任务、缓存及审计职责，不得未经设计形成第二套经营正本。

## 4. 建设状态与优先级

以实际源代码、构建测试、部署版本和脱敏业务对账为准。以下为 **2026-12-17 代码审查基准 `d05ecc7` 的历史快照**，并非实时状态；集成时须核对最新提交及 [部署报告](DEPLOYMENT_STATUS.md)。

| 项目 | 审查时状态 |
|---|---|
| 原 ERP 核心 | 已有业务代码及运行基础，不得破坏 |
| AI智管菜单与底部入口 | 十二大模块骨架已建立；底部入口已整改，仍须回归 |
| AI总管、任务中心、新版客户宝 | 多处仍为占位或待接入 |
| ZZAPI 核心业务接口 | 已有十项接口实现；内存存储与真实 ERP 接入仍须核验 |
| ZZGate | 部署报告记录数据库不可达、服务降级；不视为生产验收通过 |
| ZZ Direct | 开发中，功能与收费方案需独立验收 |

- **P0**：真实 ERP 数据接入、接口路由、权限隔离、安全及现有业务稳定性。
- **P1**：统一首页及任务调度、AI总管真实对话、AI客户宝销售闭环。
- **P2**：逐步完善知识、记忆、技能、电脑操作与外部生态。

## 5. API 与数据原则

- ERP 内部业务逻辑为权威；外部应用经授权通过 ZZAPI 调用，不直连生产数据库。
- ZZAPI 是业务开放能力，ZZMCP 是 AI 工具调用规范，Gate 模型能力是模型调用方向。名称不意味着必须拆建独立服务；兼容现有 ZZGate 实现。
- 现有 ERP API、ZZCoder API 和 ZZGate API 应维护统一路由登记及认证映射，避免请求落到错误服务。
- 每个应用独立身份、最小权限、企业隔离、审计及撤销能力；高风险操作必须审批。
- 测试数据与生产数据严格隔离，禁止生产回退到 MemoryUdmStore 或用零值掩盖未接入。
- 55天未成交依据最后有效成交日期计算；账龄不等于沉睡时间，余额不等于利润。
- AI贡献利润及成本须有真实任务、成交和核算证据；未取得渠道回执不得宣称消息已发送。
- 保留现有接口兼容性；新增接口优先遵循 OpenAPI 规范并复用已有业务函数。
- 企业微信等客户沟通渠道须采用官方授权能力，实际发送须遵循权限、审批及渠道规则。

## 6. ZZ Direct 商家直连

定位：面向授权商家的商品目录、库存、价格、订单及 AI 经营能力。当前开发中，商户数据必须与零号客户经营数据隔离。

规划包括 AI 建店、接单、商品描述、营销、财务分析及多门店经营。原收费设想保留为产品规划，非已生效价格：

| 版本 | 规划价格 | 规划能力 |
|---|---:|---|
| 基础开店版 | 免费 | 商家建店、商品目录、基础订单管理 |
| 专业经营版 | 399 元/年 | AI接单、商品描述、订单分析 |
| AI经营版 | 999 元/年 | AI营销、财务分析、客户画像推荐 |
| 连锁企业版 | 2999 元/年起 | 多门店管理及数据看板 |

详见 [实施策略](docs/DIRECT_CONN_STRATEGY.md)、[实施总结](docs/DIRECT_CONN_SUMMARY.md)、[OpenAPI 规范](publish/openapi-direct-v1.json)、[中文说明](publish/README-direct-zh.md)。实际路由以运行服务的 OpenAPI 为准，数据库迁移须先备份并在测试环境验证。

## 7. 本机开发与运行

在本仓库克隆目录内执行（首次配置使用隔离的测试数据；不要覆盖已有配置）：

```bash
cp -n config.example.json config.json
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m zezong.seal_mobile_server
```

- ERP 本机默认入口：`http://127.0.0.1:8765/`；同一可信局域网手机可通过本机 IP 访问（需按现有配置允许局域网连接）。
- 新版网页：进入 `web/`，按 `package.json` 及锁文件安装依赖，并执行 `npm run dev`、`npm run build`、`npm test`。
- ZZCoder 默认 8770；ZZGate 部署报告使用 8000。实际端口、代理和启动方式以当前配置及运维文档为准，不直接暴露内部端口。
- Replace：`python scripts/ai_center.py replace`，网页 `/ai` 默认 Replace；集团：`python scripts/ai_center.py group`。
- LaunchAgent 保活（可选）：`com.zezong.seal-mobile`，按现有运维规范使用。
- 生产配置的 `data_hub` / `database_path` 必须指向经过确认的资料库；不要使用空库替代真实数据。
- iOS 使用现有 Xcode 工程构建，禁止擅改 Bundle ID、签名或证书。

## 8. 数据安全、备份与灾难恢复

**GitHub 只能恢复代码，不能单独恢复完整经营系统。**

| 资产 | 保存原则 |
|---|---|
| 程序源码、菜单、手机工程 | GitHub 版本控制 |
| `zezong_erp.db` | 进销存主库，独立加密备份 |
| `zezong.db`、`zezong_oa.db` | 人效及待办审批库，独立备份 |
| 工作汇报、部门台账、资料库 | 完整目录备份 |
| 真章、已盖章合同 | 严格授权、独立加密保管 |
| `config.json`、`*.local.json`、会话及密钥 | 安全凭据管理，禁止进 GitHub |

完整恢复需要源码版本、数据库一致性备份、资料库、配置、凭据及部署说明，并进行实际恢复演练。管家婆云端流水与泽众本地库分别备份。

详见 [不在 GitHub 的资产与恢复步骤](docs/DATA_NOT_ON_GITHUB.md)、[代码权威约定](docs/GITHUB_SSOT.md)、[双轨运行策略](docs/DUAL_APP_GUANJIAPO.md)。具体本机路径以受控运维配置为准，不在公开简介中重复列出。

禁止提交生产数据库、真实客户资料、密钥、真章、合同、构建产物及无关备份。检查 `.gitignore` 和历史提交；发现泄露应评估撤销或轮换凭据。代码发布与生产数据库同步必须区分，不得因普通代码更新覆盖生产数据。

## 9. 多 AI 开发、测试与发布

所有 AI 及人工产出严格遵循 [数字大脑规则](DIGITAL_BRAIN_RULES.md)、[AGENTS.md](AGENTS.md)、[DESIGN.md](DESIGN.md)、[项目规则001](docs/PROJECT_RULE_001.md) 和唯一总技术手册，并按数字大脑规则规定的顺序阅读相关母本。

UI 以本仓 DESIGN.md 的密度、组件和 tokens 为准；Apple HIG 可选参考，管家婆仅作外部对标。

开发前先同步最新代码、检查实际实现与依赖；复用成熟组件与现有业务逻辑。涉及多个 AI 时采用独立分支、明确责任、代码审查及测试后合并。

**七层验收：菜单 → 路由 → 组件 → API → 权限 → 真实数据 → 执行结果。** 区分代码完成、测试通过、已部署、真实业务验证。每次交付记录提交编号、测试证据、部署状态、已知问题及回滚方式。

历史对标素材（`erp-clone/`）、自动生成分析文件（`graphify-out/`）与备份（`.codex-backups/`）应先盘点引用和敏感信息，再制定归档方案；不得直接删除仍被使用的资源或未经授权重写历史。

运维使用现有脚本及 AGENTS.md 规定；普通代码部署优先选择不推库模式。禁止未经授权改生产数据、DNS、隧道、签名或执行生产部署。

## 10. 文档导航（唯一总手册）

**[泽众ERP技术手册 · 系统逆向重构](docs/泽众ERP技术手册系统逆向重构.md)** 是公司应用技术指南的唯一权威总手册，每日维护；专题分册挂在其 §9，不另起第二份总手册。总手册更新后须同步本机资料库 `_系统/` 中的对应副本。

| 文档 | 用途 |
|---|---|
| [DESIGN.md](DESIGN.md) | 自家产品 UI 规范 |
| [PRODUCT_PLAN.md](PRODUCT_PLAN.md) | 产品规划 |
| [PROGRESS.md](PROGRESS.md) | 项目进度 |
| [KNOWN_ISSUES.md](KNOWN_ISSUES.md) | 已知问题与故障经验 |
| [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) | 部署报告（非实时监控） |
| [HANDOVER.md](HANDOVER.md) | 开发交接 |
| [ERP岗位权限](docs/ERP_RBAC_FROM_GRASP.md) | 权限映射 |
| [管家婆同步规范](docs/guanjiapo-api.md) | 授权数据迁移与同步 |

---

**一个经营数据底座，一套业务 API 与权限标准，一个 AI 指挥体系，可衡量的企业经营成果。**
