# 借鉴 Odoo · 打造「通用 / 有 API / 易用」的泽众 ERP

> 老板口径 2026-07-25：VPS 上已有带 API 的 Odoo；**等管家婆抄明白之后**，再借鉴 Odoo 优点，把我司 ERP 做成通用性强、有 API、易用。  
> 顺序：`管家婆对得上` → `泽众 API 接得住` → `Odoo 做得开`。见 `docs/REPLACE_GJP_STRATEGY.md`。

## 我们已有的 Odoo（别忘）

| 项 | 落点 |
|----|------|
| 运行 | VPS **Odoo 17**，端口 **8069**（Tailscale：`vps-zzjt…:8069/web`） |
| 密钥 | 工作区 `secrets/odoo/`（`ODOO_URL` / `ODOO_DB` / `ODOO_API_KEY`…） |
| 用途现状 | 网站侧 CRM/商品等只读同步；**不是**日常进销存开单权威 |
| 文档 | `docs/L1-ERP-REST-SYNC.md` · `docs/ARCHITECTURE.md` §10 · `docs/DATABASE-ARCHITECTURE.md` |

**原则：Odoo 当教员，不当临时替班开单。** 日常对账/开单过渡期仍是管家婆 + 泽众。

## 该偷 Odoo 的什么（不做「整仓换皮」）

| 优点 | 落到泽众时怎么做 |
|------|------------------|
| **正式 API** | JSON-RPC / 外部 API 契约清晰 → 继续扩 `docs/OPEN_API.md`，版本化、鉴权统一 |
| **业务对象标准** | 伙伴 / 产品 / 库存 / 销售 / 采购 / 会计分域清楚 → 泽众表与菜单按域收敛，少「万能表」 |
| **权限与多公司** | 用户·组·公司隔离 → 泽众后续补角色（开单/仓管/老板只读） |
| **可扩展模块** | 模块边界 → 智能模块（盖章/人效）挂 ERP，不和进销存搅成一团 |
| **状态机** | draft → confirm → done / cancel → 泽众单据状态对齐并可审计 |

**不偷：** Odoo 整套 UI、整库替换、员工一夜搬家到 Odoo 网页。

## 开工门槛（满足再开「借鉴冲刺」）

1. 管家婆日常开单在泽众侧稳定用满约一周（见 `CAPABILITY_TRUTH.md` 停租条件）  
2. `OPEN_API` 读写覆盖进销存主路径，外人能按文档调通  
3. 再开任务：对照 Odoo `res.partner` / `product.template` / `stock.quant` / `sale.order` / `account.move` 列一张「泽众字段映射表」

## 一句话

**先把管家婆学透，再把 Odoo 的「通用 + API + 好用」揉进泽众——做成我们自己的，不是再租一套。**
