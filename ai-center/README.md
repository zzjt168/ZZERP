# AI Organization Center

> **模式**：Q3 战时生产线 · Customer Zero 唯一目标  
> **总册**：[`WARTIME_Q3.md`](WARTIME_Q3.md) · [`AGENTS.md`](AGENTS.md)  
> **CPO+CAO**：ChatGPT  

## 启动

```bash
PYTHONPATH=. python scripts/ai_center.py replace   # 老板主 KPI
PYTHONPATH=. python scripts/ai_center.py wartime   # 生产线工位
PYTHONPATH=. python scripts/ai_center.py wartime --idle-check --auto-claim
```

## 铁律

1. 同一目标、不同工位  
2. 合入 = 代码 + ROI（泳道 A）  
3. 24h 空闲必须领 CZ backlog  
4. 成功 = 今天替代了管家婆哪些真实业务  
