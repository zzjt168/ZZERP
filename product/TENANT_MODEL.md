# Tenant & Group Models · 双模型（勿混）

> **Customer Zero 真相**：一个老板，多法人，多资金主体；客户/供应商/仓库常共享。  
> 需要的是 **Multi Legal Entity**，不是把兄弟公司拆成互不往来的 Multi Tenant。

---

## 模型 A · SaaS Multi Tenant（未来对外卖）

```
Tenant A | Tenant B | Tenant C     ← 数据完全隔离
```

付费客户之间隔离。见原产品化规划。

## 模型 B · Group Multi Legal Entity（泽众现在就要）

```
Group（老板）
 └── Legal Entity（泽众 / 泽连 / 港源 / 香港 / 包装…）
      └── Department → Warehouse → User
```

| 共享 | 按法人隔离 |
|------|------------|
| 客户、供应商、业务员、SKU、物理仓 | 合同、发票、银行账户、印章、税号 |

权威：`group-business/LEGAL_ENTITIES.json` · `group-business/README.md`

## 层级（集团内）

`Group → Legal Entity → Department → Warehouse → User`

订单 / 合同 / 发票必须知道 **Legal Entity**，不是「哪个 Customer Tenant」。

## 与 Tenant 字段并存

对外：`tenant_id` = 付费客户（泽众集团 = ten_zezong）  
对内：`legal_entity_id` = 开票/合同主体  

禁止用 `tenant_id` 冒充法人主体。
