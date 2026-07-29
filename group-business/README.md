# Group Business Engine · 集团经营操作系统（落地契约）

> **战略灵魂**：`docs/GROUP_OPERATING_SYSTEM.md`（TASK-ZZERP-0010 · Group Operating System）  
> **TASK-CHATGPT-0007**（契约起步）  
> **分水岭**：管家婆解决「账有没有记对」；ZZERP 解决「业务有没有走对」+「货属于谁」。  
> **不是** Multi Tenant（客户间数据隔离）。  
> **是** Multi Legal Entity / **Group OS**（同一经营团队、多法人、业务共享、财务主体不同）。  
> **阶段**：P1 仍优先管家婆 100% 蒸馏；本目录能力按 P2 节奏加厚，字段可先预留。

---

## 两种模型对照（禁止混用）

| | SaaS Multi Tenant | 泽众集团 Multi Legal Entity |
|--|-------------------|------------------------------|
| 顶层 | Tenant A / B / C | **Group（老板）** |
| 隔离 | 数据完全隔离 | **业务可共享**（客户/供应商/仓库/业务员） |
| 不同点 | 付费主体不同 | **开票/合同/银行主体**不同 |
| 典型错 | 当成多租户拆库 | 用「备注：泽连发」代替主体路由 |

```
Group（老板）
 └── Legal Entity（泽众 / 泽连 / 港源 / 香港 / 包装…）
      └── Department
           └── Warehouse
                └── User / AI Seat
```

对外 SaaS 时：一个付费 **Tenant** 内部仍可有上述 Group 结构。  
Customer Zero 当前重点：**先把集团法人模型做对**。

---

## 第一阶段必须完成（本任务 · 契约层）

| 能力 | 说明 | 机器入口 |
|------|------|----------|
| Legal Entity | 法人主体主数据 | `LEGAL_ENTITIES.json` |
| Entity Routing | 客户→偏好主体→开票/银行/合同 | `ENTITY_ROUTING.md` + `routing/` |
| Business Case | 业务主线 CASE-YYYY-###### | `BUSINESS_CASE.md` |
| Four Flows | 合同 / 资金 / 交付 / 发票 | `FOUR_FLOWS.md` |
| Exception Center | 四流不一致报警 | `EXCEPTION_CENTER.md` |

**实现写库**：按 Customer Zero 节奏渐进；本任务先定死模型与样例，不拆现网。

---

## 经营思维 vs 财务思维

```
财务思维（管家婆习惯）：单据 / 凭证 为中心
经营思维（ZZERP）：
  Business Case
    → 合同流 Contract
    → 交付流 Delivery
    → 资金流 Money
    → 发票流 Invoice
  Legal Entity 只是每一步的「用哪个章/哪个户」
```

宪法：**任何业务都必须先归属 Business Case，再归属 Legal Entity，最后才生成财务凭证。**

---

## 老板首页（目标形态）

不是只看销售额/库存/利润，而是：

| 块 | 含义 |
|----|------|
| 今日业务 / 正在执行 | 活跃 Business Case 数 |
| 待开票 / 待回款 | 四流缺口 |
| 异常四流 | 合同≠发货≠开票≠回款 |
| AI 建议 | 主体路由风险（如「历来泽连，这次选泽众」） |

样例稿：`BOSS_HOME_GROUP.md`

---

## 相关

- `product/TENANT_MODEL.md`（已改为双模型说明）  
- `product/CONSTITUTION.md` 第 13 条  
- `DEC-0007`  
- CLI：`python scripts/ai_center.py group`
