# ZZERP Product Spec · Productization Layer

> **阶段**：Product Native（第三阶段）  
> **任务**：TASK-CHATGPT-0005  
> **定位**：把「泽众内部系统」变成「可出售产品」的规格面。  
> **愿景**：`docs/VISION.md` · **宪法**：`product/CONSTITUTION.md`  
> **一句话**：泽众是第一位客户，而不是唯一客户。

---

## 产品定义

| 项 | 口径 |
|----|------|
| 对内名 | ZZERP / 泽众智管 |
| 对外名 | **AI Native Business OS**（可简称 ZZERP OS） |
| 卖什么 | 不是 ERP 授权；是 **Edition + AI Seats + Plugins + Marketplace AI** |
| 第一客户 | 泽众（验证价值） |
| 未来客户 | 任意 Tenant（多公司隔离） |

## 产品层与工程层的关系

```
product/          ← 可出售规格（本目录）
ai-center/        ← AI 组织与 Brain
zezong/           ← 运行时实现
plugins/          ← 行业/能力插件（不进内核）
```

任何功能上线前自问：

> **如果明天卖给 100 家企业，这个设计还能成立吗？**

否定 → 不要做成泽众专用死结。

## 交付物索引

| 文件 | 用途 |
|------|------|
| `CONSTITUTION.md` | 产品宪法（Guard 强制） |
| `EDITIONS.md` | 版本：Basic / Professional / Enterprise |
| `PRICING.md` | 定价与 AI SKU |
| `ROADMAP.md` | 产品化路线 |
| `CUSTOMIZATION.md` | 定制边界（卖项目 vs 卖软件） |
| `TENANT_MODEL.md` | Tenant → Company → Department → User |
| `FEATURE_REGISTRY.json` | 功能 → 版本 / AI / 插件 |
| `AI_CAPABILITY_REGISTRY.json` | AI 可替换能力表 |
| `LICENSE_MODEL.json` | Tenant / Subscription / Edition / AI Seats |
| `BILLING_MODEL.json` | 计费引擎模型 |
| `MARKETPLACE.md` | AI Marketplace |
| `PLUGIN_SDK.md` | 插件 SDK |
| `MIGRATION.md` | 一键迁移（管家婆→ZZERP） |

## 成功标准（Productization）

1. 销售不问工程师也能对照 Registry 报价  
2. 新功能默认带 `edition` / `ai` / `plugin` 元数据  
3. 违反宪法的 PR → Guard Fail  
4. 泽众继续是第一租户，但不锁死唯一租户假设  
