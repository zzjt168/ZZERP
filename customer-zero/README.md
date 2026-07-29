# Customer Zero · 泽众

> **阶段**：PHASE 4 · Customer Zero  
> **任务**：TASK-CHATGPT-0006  
> **定位**：泽众不是「内部试用用户」，而是 **第一家正式客户（Customer Zero）**。  
> **产品口号升级**：Measurable AI Native ERP（可量化价值的 AI 原生 ERP）  
> **角色**：ChatGPT = **CPO + CAO**（每个任务先问：能否帮助成交、续费、降低交付成本？）

---

## 优先级（Project Rule-001 · 从今天起）

**精力：70% Customer Zero / 30% 产品+平台。不下 TASK-0008。**

1. **Customer Zero（泳道 A）** — Replace 管家婆 · 今天能干活  
2. **管家婆替代率 + Business Coverage** — 老板主 KPI  
3. **Productization（泳道 B）** — 仅「100 家都会要」才进  
4. **Platform（泳道 C）** — A/B 无阻塞才做  

制度：`docs/PROJECT_RULE_001.md` · Checklist：`customer-zero/replace/` · CLI：`replace`

## 反模式（明确停止）

- 为了未来而设计未来  
- 平台开发平台  
- 再加一层「看起来很完整」但零成交贡献的 Registry  

骨架已够：Organization / Runtime / Brain / Constitution / Product。  
**现在缺的是：客户每天离不开 + 数据证明省了多少钱。**

## 目录

| 路径 | 用途 |
|------|------|
| `daily/` | 每日运营一页纸 |
| `weekly/` | 周复盘 |
| `pain_points/` | 痛点台账 |
| `feature_requests/` | 需求（带来 ROI 才进排期） |
| `roi/` | 模块 ROI 卡片 |
| `adoption/` | 功能采用率 |
| `ai_usage/` | AI 干了什么 |

机器汇总：`customer-zero/metrics.json` · CLI：`python scripts/ai_center.py customer-zero`

## 开发铁律（CPO）

每个模块合入必须同时交：

1. **代码**  
2. **ROI 卡片**（`customer-zero/roi/<feature_id>.json`）  

没有 ROI → Review **不通过**。
