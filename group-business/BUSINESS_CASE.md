# Business Case · 业务主线

## 中心不是订单，也不是发票

中心是：

```
Business Case  CASE-2026-000132
  ├── 销售机会 / 报价
  ├── 合同（Legal Entity）
  ├── 订单 / 发货 / 签收
  ├── 开票
  └── 回款
```

所有下游单据 **必须挂** `business_case_id`。  
先 Case，再 Legal Entity，最后才是财务凭证（宪法第 13 条）。

## ID 规则

`CASE-YYYY-######`（年内递增）  
机器样例：`cases/CASE-2026-000001.json`

## 业务流（Business Flow）

```
销售机会 → 报价 → 合同 → 订单 → 发货 → 签收 → 开票 → 回款
```

每一步记录：

- `step`
- `legal_entity_id`
- `status`
- `ref_doc_id`（现有单据号可挂靠）
- `at` / `by`

## 与现有 ERP 单据关系

现有 `documents` 不立刻废除。  
渐进：`documents.business_case_id` + `documents.legal_entity_id` 可空→后强制。  
迁移期：一单一 Case 也可（1:1），再合并多单 Case。
