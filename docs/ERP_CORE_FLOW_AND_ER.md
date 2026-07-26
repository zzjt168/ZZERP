# 核心业务流转图 + 底层 ER（学习·吸收·应用）

> **战略：** 先 100% 还原业务逻辑，再优化超越。UI 形似 ≠ ERP 神似。  
> **本文件 SSOT：** 以泽众已实现代码 + 管家婆对齐口径为准（`erp_store.py` / `ERP_CALC_口径.md` / `ERP_RBAC_FROM_GRASP.md`）。  
> **口令：** 学习（抓精髓）→ 吸收（写进本库）→ 应用（后端规则先于页面）。

---

## 0. 视角纠正

| 错误做法 | 正确做法 |
|----------|----------|
| 菜单长得像就交差 | 单据状态机 + 库存/应收应付公式跑通 |
| 前端写死按钮 | 按钮只是 API；无权限/库存不足必须后端拒绝 |
| 孤立页面 | 主数据 → 订单 → 出入库 → 收付款 → 报表一条链 |

---

## 1. 核心业务闭环（主线）

### 1.1 销售链（客户要货 → 回款）

```mermaid
flowchart LR
  subgraph 主数据
    C[客户 partners]
    P[商品 products]
    I[库存 inventory]
  end
  subgraph 交易
    SO[销售订单 so]
    XSD[销售单出库 outbound]
    SK[收款单 receipt]
  end
  C --> SO
  P --> SO
  SO -->|过账: 占可用 不动实际| I
  SO -->|转单 convert| XSD
  XSD -->|过账: 减实际 释占用| I
  XSD --> SK
  SK -->|过账: 减应收| C
```

### 1.2 采购链（订货 → 付款）

```mermaid
flowchart LR
  S[供应商] --> PO[进货订单 po]
  PO -->|过账: 不占实际| W[仓库]
  PO -->|转单| JHD[进货单 inbound]
  JHD -->|过账: 加实际| INV[inventory]
  JHD --> FK[付款单 payment]
  FK -->|过账: 减应付| S
```

### 1.3 岗位铁律（谁动哪张单）

| 环节 | 谁 | 权限码 |
|------|-----|--------|
| 开销售订单 | 销售 | `erp.sales.write` |
| 开销售出库 / 过账出库 | **仓库** | `erp.sales.ship` |
| 开进货订单 | 采购 | `erp.purchase.write` |
| 开进货入库 / 过账入库 | **仓库** | `erp.purchase.receive` |
| 收付款 | 财务 | `erp.finance.write` |
| 移仓/盘点/调整 | **仓库** | `erp.stock_*` |

**抄袭精髓：** 销售开单不出库；采购开单不收货；库存变动只能仓库开。

---

## 2. 底层实体关系（ER）

当前物理库：`_系统/zezong_erp.db`（SQLite）。

```mermaid
erDiagram
  partners ||--o{ documents : "partner_id"
  products ||--o{ inventory : "product_id+warehouse"
  products ||--o{ document_lines : "product_id"
  documents ||--|{ document_lines : "document_id"
  documents ||--o{ stock_moves : "document_id"
  products ||--o{ stock_moves : "product_id"

  partners {
    int id PK
    string kind "customer|supplier|both"
    string name UK
  }
  products {
    int id PK
    string sku UK
    string name
    real cost
    real price
  }
  inventory {
    int product_id PK_FK
    string warehouse PK
    real qty "实际库存 on_hand"
  }
  documents {
    int id PK
    string doc_type
    string doc_no UK
    string status "draft|confirmed|void"
    string gjp_state "执行态 可选"
    string ref_doc_no "关联订单号"
    real total_amt
  }
  document_lines {
    int id PK
    int document_id FK
    int product_id FK
    real qty
    real price
    real amount
    real cost_total
  }
  stock_moves {
    int id PK
    int document_id
    int product_id
    real qty_delta
    string warehouse
  }
```

### 主数据 vs 交易

| 类型 | 表 | 说明 |
|------|-----|------|
| 主数据 | `partners` `products` | 客户/供应商/商品；档案改不影响已过账单据快照 |
| 余额仓 | `inventory` | **仅**出入库类过账写入；订单不过账进此表 |
| 交易头 | `documents` | 一单一条头：类型、状态、往来、金额 |
| 交易行 | `document_lines` | 明细；过账时按行动库 |
| 流水 | `stock_moves` | 每次库存增减的审计痕迹 |

关联键：

- 往来：`documents.partner_id` → `partners.id`（也存 `partner_name` 快照）
- 商品：`document_lines.product_id` → `products.id`
- 转单：`documents.ref_doc_no` / 行上 `ref_doc_no` 挂源订单号
- 库存：`(product_id, warehouse)` 复合主键

---

## 3. 单据状态机（神似核心）

### 3.1 统一三态（所有单据）

```mermaid
stateDiagram-v2
  [*] --> draft: 新建/AI录单草稿
  draft --> confirmed: 过账 confirm
  draft --> void: 作废
  confirmed --> void: 作废并反冲
  confirmed --> draft: 反审核 unconfirm（有限）
  void --> [*]
```

| 状态 | 库存实际 | 可用占用 | KPI/应收应付 |
|------|----------|----------|--------------|
| `draft` | 不参与 | 不参与 | 不参与 |
| `confirmed` | 出入库类动实际；订单类不动实际 | 已确认销订占可用 | 参与 |
| `void` | 已确认则反冲 | 释放 | 剔除 |

### 3.2 订单执行态（`gjp_state`，对齐管家婆）

销售/进货**订单**过账后：

- `status=confirmed`（系统过账）
- `gjp_state`：草稿 → **已过账** → 转出库后可到 **部分调用 / 全部调用 / 已完成**

**关键规则（已实现）：**

- `so`/`po` 过账：**只改状态，不动 `inventory`**
- `outbound`/`inbound`/退货/移仓/盘点/调整过账：**事务内 CAS + 写 `inventory` + 写 `stock_moves`**
- 负库存：出库过账若导致 qty&lt;0 会拒绝（除作废反冲）
- 无 `product_id` 的明细：出入库类禁止过账

### 3.3 销售订单 → 出库 → 收款：表级变更清单

以「客户 A 要 100 个端子 → 发货 → 回款」为例：

| 步骤 | API/动作 | `documents` | `document_lines` | `inventory` | `stock_moves` | 往来余额口径 |
|------|----------|-------------|------------------|-------------|-----------------|--------------|
| ① 建销订 | `POST /docs` type=so | 插入 status=`draft` | 插入行 qty/price | — | — | — |
| ② 过账销订 | `POST /docs/confirm` | →`confirmed`，gjp_state≈已过账 | 不变 | **不变** | — | 可用↓（占用） |
| ③ 转销售单 | `POST /docs/convert` | 新建 outbound draft，ref=销订号 | 从订复制行 | — | — | — |
| ④ 过账出库 | confirm outbound | outbound→`confirmed` | 可写成本 | **qty−** | 插入负 delta | 应收↑；占用↓ |
| ⑤ 收款 | 新建 receipt + confirm | receipt→`confirmed` | 金额行 | — | — | 应收↓；现金↑ |
| ⑥ 作废出库 | void outbound | →`void` | — | **反冲 +qty** | 反冲流水 | 应收回滚 |

应收公式（吸收自管家婆习惯）：

```
客户应收 ≈ Σ已过账销售出库 − 销退 − 收款
```

可用库存：

```
available = on_hand − max(0, 已确认销订数量 − 已按订号转出的已确认出库数量)
```

---

## 4. 与管家婆「还差什么」（诚实边界）

| 已吸收 | 尚未齐（勿当已抄完） |
|--------|----------------------|
| 草稿/过账/作废三态 | 完整审核流（多级审批） |
| 订不入实际、出入库才入 | 进货在途进虚拟库存 |
| 岗位 RBAC 铁律 | 字段级价格/成本掩码全面强制 |
| 转单 + 占用释放 | 总账科目/增值税/结转 |
| 收付动现金流台账 | FIFO/移动加权自动成本 |

下一阶段「超越」：可配置审批、事件驱动异步过账、实时看板——**必须建立在上表闭环已绿之上**。

---

## 5. 立即应用清单（给后续 Cursor 会话）

1. **改功能前先改本文件或 `ERP_CALC_口径.md`**，再改 `erp_store.py`。  
2. **禁止**只改 `gjp_web.html` 假装有库存逻辑。  
3. 新单据类型：补 `DOC_TYPES` + confirm 分支 + 状态机表 + 岗位权限。  
4. 验收：销订→出库→收款→作废反冲，库存与应收对得上；销售岗不能过账出库。

---

## 6. 代码锚点

| 主题 | 路径 |
|------|------|
| 表结构 / 过账 / 转单 | `zezong/erp_store.py` |
| 计算口径 | `docs/ERP_CALC_口径.md` |
| 岗位铁律 | `docs/ERP_RBAC_FROM_GRASP.md` · `zezong/erp_rbac.py` |
| 停租尺子 | `docs/REPLACE_READY_GATE.md` |
