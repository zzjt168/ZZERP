# Entity Routing Engine · 主体自动匹配

## 痛点（Customer Zero）

以前：客户备注「泽连发」→ 靠人记、易开错票。  
以后：Customer → Preferred Entity → Invoice / Bank / Contract **自动决定**。

## 路由输入

| 输入 | 例 |
|------|-----|
| customer_id / 名称 | 重庆乾美 |
| 业务类型 | 销售出货 / 外销 |
| 历史主体分布 | 100% 泽连 |
| 合同已签主体 | 泽连 |
| 人工覆盖 | 仅老板/授权可强改（记审计） |

## 路由输出

```json
{
  "business_case_id": "CASE-2026-000132",
  "legal_entity_id": "le_zelian",
  "invoice_entity_id": "le_zelian",
  "contract_entity_id": "le_zelian",
  "bank_entity_id": "le_zelian",
  "ship_entity_id": "le_zelian",
  "confidence": 0.97,
  "reasons": ["历史开票100%泽连", "合同主体一致"],
  "risks": []
}
```

## AI 主动拦截（不是事后纠错）

```
重庆乾美 · 历史 100% 泽连
本次选择：泽众
风险：★★★★★
建议：切换泽连
原因：合同主体一致 / 历史偏好
```

样例：`routing/examples/chongqing_qianmei.json`

## 规则优先级

1. 已存在合同上的 Legal Entity（最高）  
2. 客户 Preferred Entity  
3. 历史开票/回款主体众数  
4. 默认集团贸易主体  
5. 人工覆盖（必须写 reason）

## 状态

**契约 + 样例**；写入订单字段 `legal_entity_id` 的实现跟 Customer Zero 排期，禁止再用备注当真相。
