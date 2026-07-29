# Product Constitution · 产品宪法

> **效力**：高于习惯、高于「先这样方便」。  
> **执行**：`python scripts/ai_center.py guard` · AG-CONST-*  
> **裁决**：DEC-0005 · TASK-CHATGPT-0005  
> **口号**：泽众是第一位客户，而不是唯一客户。

任何 PR / 功能 / 架构决策违反下列条款 → **Review Fail / Guard Fail**。

---

## 第 1 条 · 泽众优先，再商品化

所有功能必须先服务泽众，再考虑商品化。  
未在泽众验证价值的能力，不得对外宣称可售。

## 第 2 条 · 多客户可复制 + 集团法人可扩展

对外产品须可多租户（Tenant 隔离）。  
**对内集团（Customer Zero）须支持 Multi Legal Entity**：  
`Group → Legal Entity → Department → Warehouse → User`。  
禁止把兄弟公司做成数据互不可见的假多租户；也禁止公司名/主体写死在备注里。

详见 `group-business/README.md` · `product/TENANT_MODEL.md`。

## 第 3 条 · AI 可替换

所有 AI 必须可以替换（ChatGPT / Claude / Codex / 自建模型…）。  
禁止把单一模型厂商写死进业务内核。  
能力挂在 `AI_CAPABILITY_REGISTRY`，不挂在聊天账号上。

## 第 4 条 · 知识机器可读

所有知识必须机器可读（entities / brain / registries）。  
禁止「只写在聊天里 / 只写在无法解析的长文」作为唯一真相。

## 第 5 条 · 收费能力可配置

所有收费能力必须可配置：Edition / AI SKU / Plugin / Seat。  
禁止硬编码「全员永远免费开全部 AI」。

## 第 6 条 · 卖软件，不卖一次性项目锁死

定制允许，但必须走 Plugin / Config / Tenant 扩展点。  
禁止为了单次交付把内核改成不可复用的泽众分支。

## 第 7 条 · AI First 数据流

业务对象进入系统的路径优先：  
`对象 → Context → Knowledge → AI → 存储`。  
禁止新模块只做「表单→库」而让 AI 永久无知。

## 第 8 条 · Feature 必须登记

新功能必须写入 `FEATURE_REGISTRY.json`（edition / ai / plugin）。  
未登记不得合入主线宣称「已产品化」。

## 第 9 条 · 插件优于写死行业

行业差异（帽子 / 连接器 / 食品…）走 `plugins/`，不进 `zezong/` 内核。

## 第 10 条 · 迁移是产品能力

从管家婆（及其他进销存）迁入是一等公民能力（Migration Engine），不是售后手工活。

## 第 11 条 · 诚实闸门

停租 / 可售 / replace_ready 等对外叙事必须对照技术闸门与宪法；禁止伪完成。

## 第 12 条 · 百企拷问

设计前必问：

> 如果明天卖给 100 家企业，这个设计还能成立吗？

答案为否 → 重做抽象，或显式标为 `zezong_only`（且不得默认开启给其他 Tenant）。

## 第 13 条 · Business Case 优先于凭证

任何业务都必须先归属 **Business Case**，再归属 **Legal Entity**，最后才生成财务凭证。

企业真正管理的是业务，不是凭证。  
财务凭证是业务的结果，不是业务的起点。  
禁止以「先开单/先做凭证、再补主体和业务主线」为默认流程。

权威：`group-business/BUSINESS_CASE.md` · `DEC-0007`。

## 第 14 条 · 70/30 泳道与替换优先（Project Rule-001）

精力配比：**70% Customer Zero（泳道 A）**，**30% 产品化+平台（泳道 B+C）**。  
主 KPI 是 **管家婆替代率** 与 **Business Coverage**，不是 Smoke / 代码覆盖率叙事。  
我们不是在开发一款 ERP，而是在逐步**替换一家公司的经营方式**；先泽众验证，再复制兄弟公司，再对外销售。  
Q3 唯一目标：泽众集团不依赖管家婆稳定运行 ZZERP。  
禁止在 A/B 仍有阻塞时优先堆 Brain / Runtime / SDK。

权威：`docs/PROJECT_RULE_001.md` · `DEC-0008` · `customer-zero/replace/`。

## 第 15 条 · AI 生产线与空闲领活（Wartime Q3）

整个 AI 组织以 **Customer Zero（替代管家婆）** 为唯一目标。  
同一目标、不同工位，禁止多 AI 做同一件事。  
任一 AI 连续 **24 小时**无明确任务，必须自动领取 Customer Zero backlog 中优先级最高且匹配本工位的工作。  
全员 KPI 以推动 Customer Zero 为准，不以代码行数或框架层数为准。

权威：`ai-center/WARTIME_Q3.md` · `DEC-0009`。

## 第 16 条 · AI Factory 四层与健康可见（算力工厂）

算力组织分为：云端思考 · 本地生产 · 视觉独立车道 · 自动化/AIOps。  
任何硬件与 AI 不得无目标空闲，但必须分车道；禁止视觉 Wan 与 oMLX 同载。  
老板须能在 ZZERP 看到 **Hardware Daily** 与 AIOps 四指标（可用率·利用率·延迟·CZ 支撑率），无需登录终端。  
Marvis 为 Automation Engineer；模型分配应接受 Benchmark 动态推荐，禁止教条固定。

权威：`ai-center/AI_FACTORY.md` · `DEC-0010`。

## 第 17 条 · ERP Clone：源码优先于截图

一比一复刻必须以 **Render 后 HTML / 结构化 page_assets** 为输入，禁止以「截图 + AI 猜布局」作为默认主路径。  
长期资产是 `fields.json` / `components.json` / `prompt.md`，不是裸 HTML 收藏。  
Clone Accuracy 与管家婆替代率并行纳入工程管理。

权威：`erp-clone/README.md` · `DEC-0011`。

---

## 修订

修宪须 CPO/CAO + 老板书面同意，并更新 `DEC-*` 与本文件版本号。  
当前版本：**v6 · 2026-07-28**（+ERP Clone 源码优先）
