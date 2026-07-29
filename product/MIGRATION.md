# Migration Engine · 迁移引擎

## 销售定位

客户从管家婆（及其他进销存）→ ZZERP：**一键迁移**是最强销售武器。

## 范围

| 阶段 | 内容 | 现状 |
|------|------|------|
| M1 | 商品/往来/库存期初 | 泽众吸收链路已有基础 |
| M2 | 历史单据 + 明细 | `gjp_bill_sync` / absorb |
| M3 | 权限与操作员映射 | 部分 |
| M4 | 一键向导（新 Tenant） | **规格中** |
| M5 | 校验报告（差异/风险） | 规划 |

## 产品要求

1. 迁移是 **Product Feature**（进 Feature Registry：`migration.gjp`）  
2. 输出机器可读报告（JSON）+ 人读摘要  
3. 不得在迁移中静默改口径绕过 KPI SSOT  
4. 新 Tenant 迁移不得写死泽众路径  

## 入口（规划）

```
/migrate 或 向导 → 选源（管家婆会话）→ 预览 → 执行 → 报告
```

现有泽众「吸收管家婆」= Migration Engine 的 **Tenant#1 实现**；抽象后再供 Tenant#N。
