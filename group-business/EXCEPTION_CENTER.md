# Exception Center · 四流异常中心

老板点「异常四流」进来看这里。

## 异常类型

| code | 含义 | 严重 |
|------|------|------|
| `E-ENTITY-MISMATCH` | 合同/发票/回款主体不一致 | high |
| `E-ROUTE-OVERRIDE` | 与客户历史偏好冲突仍强开 | high |
| `E-NO-CASE` | 单据未挂 Business Case | high |
| `E-FLOW-GAP` | 某流缺失（待开票/待回款/待签收） | medium |
| `E-NOTE-AS-ROUTE` | 仍用备注当主体路由 | high |

## 条目结构

```json
{
  "exception_id": "EX-2026-0001",
  "business_case_id": "CASE-2026-000001",
  "code": "E-FLOW-GAP",
  "severity": "medium",
  "title": "待开票",
  "detail": "交付已完成，发票流未关闭",
  "ai_suggestion": "按泽连主体开票",
  "status": "open"
}
```

样例：`exceptions/EX-2026-0001.json`

## 首页计数

`exception_open_count` → 老板首页「异常四流」数字。  
实现前可用样例 + 手工台账；禁止再堆无业务结果的 Registry 层。
