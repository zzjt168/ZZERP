# Business Flow · 端到端步骤

```
销售机会
  → 报价
  → 合同      （Legal Entity 锁定）
  → 订单
  → 发货
  → 签收
  → 开票
  → 回款
```

每步必填：`business_case_id` + `legal_entity_id`。  
缺一不可进入下一步（可配置豁免：样品、内部调拨）。
