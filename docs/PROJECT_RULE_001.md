# Project Rule-001 · 三泳道工作制度

> **效力**：高于「再加一层看起来完整的架构」的冲动。  
> **宣布日**：2026-07-28 · CPO（ChatGPT）  
> **裁决**：`DEC-0008`  
> **不下 TASK-0008**：本阶段目标是制度与 Customer Zero，不是新平台任务。

---

## 一句话

我们不是在开发一款 ERP，而是在逐步**替换一家公司的经营方式**。  
经营方式验证成功 → 复制到兄弟公司 → 再对外销售。

---

## 精力配比（强制）

| 配比 | 内容 |
|------|------|
| **70%** | Customer Zero（泳道 A） |
| **30%** | 产品化 + 平台（泳道 B + C 合计） |

禁止反过来：AI 团队天天升级框架、业务价值增长变慢。

---

## 三泳道

### 泳道 A · Customer Zero（最高优先级）

直接影响泽众**今天**工作的事 → **立即做**。

例：管家婆替换 · 发票开错 · 四流异常 · AI 自动报价 · 仓库效率 · 销售效率。

任务 ID 前缀：`TASK-CUSTOMER-*`

### 泳道 B · Productization

仅当满足：**未来 100 家客户都会需要** 才允许进入。

例：多法人写库 · Feature Registry · License · Billing。

任务 ID 前缀：`TASK-PRODUCT-*`（或既有 `TASK-CHATGPT-*` 中明确标 lane=B）

### 泳道 C · Platform

例：Brain · Runtime · Graph · SDK。

**仅当 A、B 没有阻塞时才推进。**

任务 ID 前缀：`TASK-PLATFORM-*`

---

## 主 KPI（取代 Smoke / Coverage / Review 叙事中心）

老板每天看：

1. **管家婆替代率**（%）及今日增量  
2. **Business Coverage**（业务覆盖率，不是代码覆盖率）  
3. 距离卸载管家婆还差什么（Replace Checklist）

技术冒烟仍做，但**不再是对外主叙事**。

---

## Q3 唯一目标（2026）

> 让泽众集团能够在**不依赖管家婆**的情况下，稳定运行 ZZERP。

达成后：多法人 / 四流 / Customer Zero 反馈才有真实基础；商业化建在运营经验上，不是假设上。

复制路径：泽众 → 泽连 → 港源 → 香港 → … → 对外。

---

## Review 改口

不问「有没有写代码」，问：

> 今天覆盖了多少**真实业务**？替代率动了多少？

权威数据：`customer-zero/replace/` · CLI `python scripts/ai_center.py replace`

---

## Rule-002 · 空闲领活（Wartime）

任一 AI 连续 24 小时无明确任务 → 自动领取 Customer Zero backlog 最高优工作。  
生产线总册：`ai-center/WARTIME_Q3.md` · `DEC-0009`
