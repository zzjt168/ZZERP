# AI ROI Dashboard · 规格

> 老板打开看的不是 CPU / 日志，而是：**今天 AI 给你省了多少。**

## 首屏指标（必须）

| 指标 | 来源 |
|------|------|
| 节约小时 | `roi/*.json` 汇总 + `ai_usage` |
| 减少重复操作 | ROI `manual_steps_removed` × 采用 |
| 自动完成任务 | timeline / ai_usage |
| 预计节约 $ | `estimated_usd_per_day` × 活跃天 |

## 入口

- 人读：`customer-zero/roi/DASHBOARD.md`（每日刷新）  
- 机器：`customer-zero/metrics.json`  
- CLI：`python scripts/ai_center.py roi`  
- 网页：`/ai` → **ROI**（只读展示 metrics）  
- API：`GET /api/erp/ai-center/roi`

## 不做（本阶段）

- 复杂 BI 图表平台  
- 再加一层「Analytics Brain」架构  
