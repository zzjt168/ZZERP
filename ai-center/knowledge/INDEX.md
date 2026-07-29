# Knowledge INDEX

> **主责：AI·ChatGPT（CAO）**  
> **机器 SSOT**：[`entities.json`](entities.json)（UUID）  
> Markdown 给人读；**AI 互相引用必须用 entity UUID**。

| 文件 | 主题 |
|------|------|
| [entities.json](entities.json) | **Knowledge Graph（机器）** |
| [graph.json](graph.json) | 关系边（overview→kpi→api→ui） |
| [inventory.md](inventory.md) | 库存（人读） |
| [purchase.md](purchase.md) | 进货 |
| [sales.md](sales.md) | 销售 |
| [permission.md](permission.md) | 权限与 AI 账号 |
| [api.md](api.md) | API |
| [UI_PARITY.md](UI_PARITY.md) | 管家婆无感切换 |
| [cutover.md](cutover.md) | 停租 |

```bash
PYTHONPATH=. python scripts/ai_center.py entity --id overview
PYTHONPATH=. python scripts/ai_center.py brain
```
