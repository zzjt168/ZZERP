# Four Flows · 四流合一（可执行）

不是口号。每一笔 **Business Case** 必须挂四个对象：

| 流 | 英文 | 管什么 | 主体字段 |
|----|------|--------|----------|
| 合同流 | Contract | 合同/协议主体与条款 | `contract.legal_entity_id` |
| 资金流 | Money | 回款/付款/银行账户 | `money.legal_entity_id` |
| 交付流 | Delivery | 发货/签收/物流 | `delivery.legal_entity_id` |
| 发票流 | Invoice | 开票主体与税号 | `invoice.legal_entity_id` |

```
Business Case
  ├── Contract
  ├── Money
  ├── Delivery
  └── Invoice
```

## 一致性规则（报警条件）

1. 合同主体 ≠ 开票主体  
2. 已发货但无合同（可配置豁免样品）  
3. 已开票但交付未签收  
4. 已回款但发票主体与入账主体不一致  
5. Case 无 `legal_entity_id`

任一触发 → 进入 **Exception Center**，不是只写日志。

## 机器 schema

见 `flows/four_flows.schema.json`
