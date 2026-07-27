# 外部参考裁决：userkdg/ssm-ishop

> 日期：2026-07-27  
> 源：https://github.com/userkdg/ssm-ishop（★≈30，2018 教学项目，最后更新约 2024-04）  
> 本机完整源码（学习用，不进 Git）：`/Users/admin/AI_Workspace/refs/ssm-ishop`（完整 clone，含 sso/restful）  
> 仓库内另有精简摘录：`docs/refs/ssm-ishop/` · 临时翻阅副本：`tmp/refs/ssm-ishop/`（可能不完整，以 `AI_Workspace/refs` 为准）

---

## 一句话结论

**对公司「管家婆 iShop / 泽众智管」应用：几乎无直接用处。名字撞车，不是同一家产品。**

已下载学习；**不并入业务代码、不替换现有 Python 栈、不当成管家婆协议真相。**

---

## 它到底是什么

| 项 | 事实 |
|----|------|
| 真身 | 国内常见 **SSM（Spring + SpringMVC + MyBatis）** 电商实训 / 毕业设计 |
| 业务 | B2C 商城：前台逛店下单 + EasyUI 后台管商品/订单/类目 |
| 技术 | Maven 多模块、Redis Session/SSO、MyBatis Generator、Tomcat7 时代栈 |
| 表前缀 | `tb_item` / `tb_order` / `tb_user`…（淘宝系教学课「淘淘商城」同款模型） |
| 与管家婆 | **无关**。管家婆是 `graspishop.com` SaaS；本仓是自建 MySQL `ishop` 库 demo |

模块（仓库声明）：`ishop-manager` · `ishop-portal` · `ishop-sso` · `ishop-restful` · `ishop-common`

---

## 和泽众的对照

| 维度 | ssm-ishop | 泽众智管（ZZERP） |
|------|-----------|------------------|
| 目标 | 练手商城 | 替代管家婆进销存 |
| 库存/仓/红冲/多单位 | 无（只有商品库存数字段） | 有，且已压力测试 |
| 往来/收款核销 | 无 ERP 业财 | 有 |
| 协议真相 | 自建 CRUD | 逆向 graspishop + 自建 Store API |
| 是否值得迁栈 | 否（Java SSM 过时且不对题） | 继续 Python + 本地 SQLite/服务 |

---

## 仍可「吸收」的泛化点（仅作对照笔记，不抄代码）

1. **订单时间轴字段**（`TbOrder`）：`paymentTime` / `consignTime` / `endTime` / `closeTime` —— B2C 状态机拆时间戳的写法；泽众用 `confirmed_at` + `gjp_state`，不必改成这套。  
2. **订单头 + 明细 + 收货** 三分表（`tb_order` / `tb_order_item` / `tb_order_shipping`）—— 与泽众 `documents` + `document_lines` 同构思想，泽众已覆盖。  
3. **SSO：token → Redis TTL** —— 多端登录思路；泽众当前是内网自用会话，无需引进 Shiro+Redis 教学实现。  
4. **MyBatis Generator 表清单** —— 可见其域模型边界（内容 CMS + 商品 + 订单 + 用户），**没有**进销存单据字头、仓维度、红冲。

---

## 下载与存放

| 位置 | 内容 | 进 Git？ |
|------|------|---------|
| `tmp/refs/ssm-ishop/` | 临时翻阅（可能不完整） | 否 |
| `/Users/admin/AI_Workspace/refs/ssm-ishop` | **完整 clone（含 sso/restful）** | 否（工作区 refs） |
| `docs/refs/ssm-ishop/` | POJO + `generatorConfig.xml` + SSO 摘录 | 是（小） |
| 本文 | 裁决 SSOT | 是 |

---

## 行动建议（已执行）

- [x] 下载并精读结构 / POJO / Generator 表清单  
- [x] 写入公司技术手册：名称易混淆警告  
- [ ] **不** fork 改造、**不**当依赖引入、**不**部署 Tomcat 版 iShop  

若以后再遇到带 `ishop` 字样的 GitHub 项目：先看域名/表名是否 `graspishop` / 管家婆字段；`tb_*` + SSM = 教学商城，直接按本裁决处理。
