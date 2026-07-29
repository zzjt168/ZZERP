# ZZERP Vision · AI Native Group Operating System

> **地位**：战略愿景分册（非技术手册、非第二总手册）。  
> **技术 SSOT** 仍是：`docs/泽众ERP技术手册系统逆向重构.md`  
> **GOS 全文**：`docs/GROUP_OPERATING_SYSTEM.md`（TASK-ZZERP-0010）  
> **组织 SSOT**：`ai-center/brain/brain.json`  
> **定稿**：2026-07-28 · 灵魂升级为 **Group Operating System**  
> **口号**：今天，蒸馏管家婆、服务泽众集团；终局卖的是「AI Native 集团经营操作系统」。

---

## 一句话定位

**ZZERP 的目标不是成为一个单公司 ERP，也不是「多公司拼盘」，而是成为 AI Native Group Operating System（集团经营操作系统）。**

工程交付口号：Measurable AI Native ERP → 升级为 **Measurable Group OS**（价值可量化）。

企业买的不是「先进」，而是：一套团队管多主体、共享仓、分清所有权、少出错、能合规。

## 阶段锁（与手册 §1.0 一致）

| 阶段 | 内容 |
|------|------|
| **P1 当前** | **管家婆 100% 蒸馏**进 ZZERP（先完全理解消化，再谈停租） |
| **P2** | 双层库存 · 内部交易 · 五流 · 集团驾驶舱 |
| **P3** | AI 集团经营协调器 |

**P1 未完成，不用 GOS 叙事挡蒸馏。**

## PHASE 4 · Customer Zero（当前主航道）

泽众 = **第一家正式客户**（不是内部用户）。  
停止堆架构层；骨架已够。

**Project Rule-001（2026-07-28）**：精力 **70% Customer Zero / 30% 产品+平台**。不下 TASK-0008。  
主 KPI：**管家婆替代率** + **Business Coverage**。  
原则：我们不是在开发一款 ERP，而是在逐步**替换一家公司的经营方式**。  
Q3：泽众集团不依赖管家婆稳定运行 ZZERP → 再复制兄弟公司 → 再对外卖。

详见 `docs/PROJECT_RULE_001.md` · `customer-zero/replace/` · `DEC-0008`。

## 集团经营 = Group Operating System（不是多租户）

Customer Zero 真实形态是 **一个经营团队、多法人**。  
正式名：**Group Operating System**（`docs/GROUP_OPERATING_SYSTEM.md`）。  
实现入口：`group-business/`（Multi Legal Entity）。  
**不要**把泽众/泽连/港源拆成互不可见的 Tenant。  
业务中心是 **Business Case**；库存要分 **物理库存** 与 **主体所有权库存**；财务凭证是结果。见 `DEC-0007` / TASK-ZZERP-0010。

---

## 三条永久原则（任何架构 / 代码 / Review / 决策都要过）

### 1. Forever Serve 泽众 First

永远先服务泽众自己。

采购 · 销售 · 仓库 · 绣花 · 包装 · 财务 —— 全部跑 ZZERP。  
老板再也不用管家婆（停租尺子见 `REPLACE_READY_GATE.md`，未到 100 不宣称）。

没有「自己用到爽」，就没有资格对外卖。

### 2. Every Capability Must Be Packable

所有能力必须可封装。

不是写死在泽众一家公司里的脚本，而是可变成：

- 多租户 Company 隔离包  
- 行业 Plugin（帽子 / 连接器 / 食品…）  
- 可订阅的 AI 能力 SKU  

改代码前问：这件事以后能不能打包卖？

### 3. Every AI Must Replace a Real Role

所有 AI 必须可替代一个真实岗位。

不是「帮人点一下」，而是能上岗的：

- AI 采购 · AI 销售 · AI 客服 · AI 运营 · AI 财务 · AI 仓库 · AI 老板秘书  

客户购买的不是软件授权，而是**招聘 AI 员工**；这些员工**住在** ZZERP 里。

答不出「替代哪个岗位」的 AI 功能 → 不做，或降级为工具。

---

## 五年路线

### 阶段 1 · Serve Ourselves（现在）

| 项 | 内容 |
|----|------|
| 目标 | 泽众全链路只走 ZZERP |
| 范围 | 采购 / 销售 / 仓库 / 绣花 / 包装 / 财务 |
| 成功标准 | 老板日常不再打开管家婆；`replace_ready` 按闸门诚实推进 |
| 不做 | 对外售卖、多公司、行业插件喧宾夺主 |

### 阶段 2 · AI Company（不是 Not-ERP 口号，是编制）

| 项 | 内容 |
|----|------|
| 目标 | AI 直接工作，不只是助手 |
| 编制 | AI 采购 / 销售 / 客服 / 运营 / 财务 / 老板秘书 —— 全部登录 ZZERP |
| 成功标准 | 岗位有账号、有权限、有施工日志、有可审计产出 |
| 架构含义 | Layer 6 **AI Employees** 开始有实体 |

### 阶段 3 · Multi Company

| 项 | 内容 |
|----|------|
| 目标 | Company A / B / C 数据完全隔离 |
| AI | 能力与标准可共享；数据与密钥不可串 |
| 成功标准 | 租户边界可证明；误跨库 = P0 事故 |

### 阶段 4 · Plugin Platform

| 项 | 内容 |
|----|------|
| 目标 | ERP 变成平台 |
| 例 | Cap Industry · Connector Industry · Food Industry |
| 成功标准 | 行业差异以插件安装，不改核心内核 |

### 阶段 5 · Monetize AI（真正赚钱）

| 项 | 内容 |
|----|------|
| 卖什么 | **AI**，不是 ERP |
| 例 | AI Sales $39/月 · AI 仓库 $29/月 · AI Review $19/月 · AI Factory $49/月 |
| ERP | 可免费 / 低价当容器 |
| AI | 收费；利润在订阅的「AI 员工」 |

---

## AI First（架构铁律）

**不是 ERP First，而是 AI First。**

```
以前：  订单 → 数据库

以后：  订单 → Context → Knowledge → AI → 数据库
```

所有 AI 都知道订单（以及库存、客户、风险、决策）。  
工程实现入口：`ai-center/brain/brain.json` · `knowledge/entities.json`（UUID）。

任何功能 Merge 前仍须回答四问（见 DEC-0003）：

1. 属于哪个 Architecture？  
2. 属于哪个 Knowledge（entity UUID）？  
3. 影响哪些 Module？  
4. 有没有 Decision？  

并追加战略三问：

5. 是否先服务泽众？  
6. 能否封装？  
7. 替代哪个真实岗位？  

---

## 六层架构（最高层不是 Brain，是 AI Employees）

| Layer | 名称 | 含义 |
|------:|------|------|
| 1 | Business | 进销存业务（ERP 内核） |
| 2 | Platform | API / 同步 / 权限 |
| 3 | Presentation | UI / 无感切换 |
| 4 | Organization | AI Center 组织层 |
| 5 | Project Brain | 机器可理解的工程知识（Intelligence） |
| **6** | **AI Employees** | **可上岗的 AI 岗位编制（Business Intelligence / 对外产品形态）** |

客户最终看到的不是「又一个 ERP」，而是：

> **一家 24 小时工作的 AI 公司。**

Layer 5 让 AI **懂工程**；  
Layer 6 让 AI **顶岗位**。

标准：ChatGPT（CAO）定义 · Cursor 实现 · Codex 验证。

---

## 与「现在」的关系（防飘）

| 现在必须做 | 现在禁止假装已完成 |
|------------|-------------------|
| 泽众停租闸门诚实推进 | 对外宣布已是 SaaS / Marketplace |
| AI Native 工程（Brain / Entity / Guard） | 宣称已有可售 AI 员工 SKU |
| 无感切换 + 真人试用周 | 跳过多公司隔离直接卖多租户 |

愿景拉五年；**交付按阶段 1 的尺子验收**。

---

## 团队口号（贴在所有 Review 抬头）

> 今天，我们是在给泽众做 ERP；  
> 五年后，我们是在卖「AI 员工」和「AI 原生企业操作系统」。

若路线坚持下去：ZZERP 的价值不取决于有多少功能，而取决于有多少企业愿意把自己的日常经营交给这套 AI 原生系统。

---

## 相关指针

| 文档 | 用途 |
|------|------|
| `docs/泽众ERP技术手册系统逆向重构.md` | 技术 SSOT |
| `docs/REPLACE_READY_GATE.md` | 停租尺子 |
| `ai-center/BRAIN.md` | Project Brain 启动 |
| `ai-center/architecture/LAYERS.md` | 六层索引 |
| `ai-center/decisions/DECISION_LOG.json` | 决策机器 SSOT |
| `DEC-0004` | 本愿景裁决 |
