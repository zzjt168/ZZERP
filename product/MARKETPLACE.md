# AI Marketplace

> 未来最大收入来源之一：客户进入 ZZERP **安装 AI**，不是下载传统插件包那么简单。

## 体验

```
进入 OS → Marketplace → 选择 AI 岗位 → 订阅 → 分配 AI Seat → 上岗登录
```

## 目录（首批 SKU）

| ID | 名称 | 月价建议 | Edition 门槛 |
|----|------|----------|--------------|
| `ai.purchasing` | AI Purchasing | $39 | Professional+ |
| `ai.sales` | AI Sales | $39 | Professional+ |
| `ai.qc` | AI QC | $29 | Professional+ |
| `ai.finance` | AI Finance | $49 | Professional+ |
| `ai.ceo_assistant` | AI CEO Assistant | $99 | Enterprise |
| `ai.customer_service` | AI Customer Service | $39 | Professional+ |
| `ai.warehouse` | AI Warehouse | $29 | Professional+ |
| `ai.review` | AI Review | $29 | Professional+ |
| `ai.factory` | AI Factory | $49 | Enterprise |

机器目录：`MARKETPLACE_CATALOG.json`

## 规则

1. Marketplace AI 必须在 `AI_CAPABILITY_REGISTRY` 有能力声明  
2. 可替换模型（宪法第 3 条）  
3. 未订阅不可调用对应能力（License Center 校验 · 规划）  
4. 泽众内部可开全量，但仍应留下「若按市价计费」的影子账单（防产品失真）  
