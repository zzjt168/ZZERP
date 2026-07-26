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
    string gjp_state "订单四态:草稿|已过账|部分调用|已完成"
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
    string ref_doc_no "行级 OBillNO 亦可挂源订单"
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

### 3.1 统一三态（`documents.status`，所有单据）

```mermaid
stateDiagram-v2
  [*] --> draft: 新建/快速开单/AI录单
  draft --> confirmed: 过账 confirm
  draft --> void: 作废
  confirmed --> void: 作废并反冲
  confirmed --> draft: 撤回 recall（仅订单且未转出）
  void --> [*]
```

| 状态 | 库存实际 | 可用占用 | KPI/应收应付 |
|------|----------|----------|--------------|
| `draft` | 不参与 | 不参与 | 不参与 |
| `confirmed` | 出入库类动实际；订单类不动实际 | 已确认销订占可用 | 参与 |
| `void` | 已确认则反冲 | 释放 | 剔除 |

### 3.2 订单四态展示（`gjp_state`，对齐管家婆高级查询）

销售订单 / 进货订单在列表上给人看的是**四态**（**没有「已作废」**）：

```mermaid
stateDiagram-v2
  [*] --> 草稿: 新建订单
  草稿 --> 已过账: 过账/审核
  已过账 --> 草稿: 弃审（无转出正式单时）
  已过账 --> 部分调用: 转单数量 < 订量
  部分调用 --> 已完成: 剩余全部转完
  已过账 --> 已完成: 一次转光全部剩余
  部分调用 --> 已完成: 强制完成
```

| 展示态 | 条件 | 能否再转正式单 |
|--------|------|----------------|
| **草稿** | `status=draft` | 否（须先过账订单） |
| **已过账** | `status=confirmed` 且尚未转出任何数量 | 是 |
| **部分调用** | 已转出一部分，订量仍有剩余 | 是（只转剩余） |
| **已完成** | 剩余可转数量 = 0（或强制完成） | 否 |

**地基 / 房子（管家婆铁律）：**

- 订单 = **地基**；销售单/进货单/退货单 = **房子**
- **弃审**、**强制删除订单**：仅当没有任何转出正式单；否则须先强制删除房子
- 已过账订单**不要**用「作废」档（本地 `status=void` 对订单禁用）；用弃审回草稿或强制删除
- **退货**：客户真退货 → 开**销售退货单/进货退货单**并过账（销退入库 / 进退出库）。入口：订单或销售单/进货单上的「退货」
- **红冲**：单据开错 → 生成**同类型红字单据**与原单对冲（原单标「已红冲」，红字单标「红冲单」）。**不是退货，也不是删除**

**例子：** 销订 100 → 分批发完 → **已完成**；客户退货 → 「退货」→ 退货单过账入库。开错销售单 → 「红冲」→ 正负成对留痕后再重开正确单。

**关键规则（已实现 · `erp_store.py`）：**

- `so`/`po` 过账：**只改状态 + `gjp_state=已过账`，不动 `inventory`**
- 转单 `POST /docs/convert`：可带 `convert_qtys`（本次数量）；缺省=全部剩余；正式单备注写「关联××订单：单号」；表头/行 `ref_doc_no` 挂订单号；正式单**当场过账动库存**
- 转后自动 `refresh_order_exec_state`：按「订量 vs 已转已过账正式单量」重算 `部分调用|已完成`
- 关联统计认两处：正式单**表头** `ref_doc_no` **或** 明细行 `ref_doc_no`（管家婆 OBillNO 常在行上）；**红冲单不计入已转量**
- 退货 `POST /docs/return-from-order`：来源 so/po/outbound/inbound → 销退/进退；状态机草稿→过账（默认一键过账）
- 红冲 `POST /docs/red-storno`：已过账正式单 → 负数量同类型红字单过账；原单 `gjp_state=已红冲`；订单禁止红冲

### 3.3 退货 vs 红冲（管家婆铁律，严禁混用）

| | **退货** | **红冲** |
|--|----------|----------|
| 目的 | 客户/供应商**真的退货** | **单据开错**，账要冲掉重开 |
| 生成什么 | 独立**退货单**（XSTH/JHTD） | 与原单**同类型**的红字单（数量/金额取反） |
| 库存 | 销退**加库存**；进退**减库存** | 红字过账后，与原单合计对库存净影响为 0 |
| 财务 | 冲应收/应付或产生退款义务 | 原单+红字成对，报表可追溯；**不走退货退款流程** |
| 原单 | 保留，业务关联 `ref` | 保留并标 **已红冲**（不删除、不作废消失） |
| 何时用 | 货回来了 / 要退给供应商 | 录错品、数量、价格；跨月发现错单 |

```mermaid
stateDiagram-v2
  state 退货 {
    [*] --> 退货草稿: 从订单/销售单开退货
    退货草稿 --> 已过账入库: 过账 confirm
  }
  state 红冲 {
    [*] --> 原单已过账
    原单已过账 --> 原单已红冲: 生成红字单并过账
    原单已过账 --> 红冲单已过账: 同类型负数量
  }
```

**禁止：** 把红冲做成删除；把退货做成简单「库存+1」；货还在客户手里却点红冲。

- 吸收后可 `POST /docs/refresh-order-states` 批量回填关联并重算全库订单态
- `outbound`/`inbound`/退货/移仓/盘点/调整过账：**事务内 CAS + 写 `inventory` + 写 `stock_moves`**
- 负库存：出库过账若导致 qty&lt;0 会拒绝（除作废反冲）
- 无 `product_id` 的明细：出入库类禁止过账
- **快速开单 / AI 录单：只出订单草稿**，禁止在工作台直接过账出库

### 3.4 销售订单 → 出库 → 收款：表级变更清单

以「客户 A 要 100 个端子 → 分批发货 → 回款」为例：

| 步骤 | API/动作 | `documents` | `document_lines` | `inventory` | `stock_moves` | 往来余额口径 |
|------|----------|-------------|------------------|-------------|-----------------|--------------|
| ① 建销订 | `POST /docs` type=so | 插入 status=`draft`，gjp≈草稿 | 插入行 qty=100 | — | — | — |
| ② 过账销订 | `POST /docs/confirm` | →`confirmed`，gjp=**已过账** | 不变 | **不变** | — | 可用↓（占用 100） |
| ③a 部分转出 | `POST /docs/convert` + `convert_qtys={sku:50}` | 新建 outbound 并过账；销订 gjp→**部分调用** | 出库行 qty=50，ref=订号 | **qty−50** | 负 delta | 应收↑；占用↓50 |
| ③b 转完剩余 | convert 剩余 50 | 再出一张出库；销订 gjp→**已完成** | qty=50 | **qty−50** | 负 delta | 占用→0 |
| ④ 收款 | 新建 receipt + confirm | receipt→`confirmed` | 金额行 | — | — | 应收↓；现金↑ |
| ⑤ 作废出库 | void outbound（草稿）/ 红冲出库 | 草稿→`void`；或原单已红冲+红字单 | — | **反冲** | 反冲流水 | 应收回滚；订单态需重算 |
| ⑤b 客户退货 | return-from-order | 新建 sales_return 并过账 | 退货行 | **qty+** | 正 delta | 应收↓ |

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
| 草稿/过账/作废三态 + 订单四态 | 完整审核流（多级审批） |
| 订不入实际、出入库才入 | 进货在途进虚拟库存 |
| 分批转单 → 部分调用 → 已完成 | 转单 UI 可视化「本次数量」表（现为 prompt） |
| 岗位 RBAC 铁律 | 字段级价格/成本掩码全面强制 |
| 转单 + 占用释放 + OBillNO 回填 | 总账科目/增值税/结转 |
| 收付动现金流台账 | FIFO/移动加权自动成本 |

下一阶段「超越」：可配置审批、事件驱动异步过账、实时看板——**必须建立在上表闭环已绿之上**。

---

## 5. 立即应用清单（给后续 Cursor 会话）

1. **改功能前先改本文件或 `ERP_CALC_口径.md`**，再改 `erp_store.py`。  
2. **禁止**只改 `gjp_web.html` 假装有库存逻辑。  
3. 新单据类型：补 `DOC_TYPES` + confirm 分支 + 状态机表 + 岗位权限。  
4. 验收：销订→**分批**出库→收款→作废反冲，库存与应收对得上；订单态草稿/已过账/部分调用/已完成正确；销售岗不能过账出库。  
5. 吸收管家婆后跑一遍订单态重算（顶栏吸收已自动触发，或 `POST /api/erp/docs/refresh-order-states`）。

---

## 6. 代码锚点

| 主题 | 路径 |
|------|------|
| 表结构 / 过账 / 转单 / 订单四态重算 | `zezong/erp_store.py`（`convert_order_to_bill` · `refresh_order_exec_state`） |
| 计算口径 | `docs/ERP_CALC_口径.md` |
| 岗位铁律 | `docs/ERP_RBAC_FROM_GRASP.md` · `zezong/erp_rbac.py` |
| 吸收不抹掉执行态 | `zezong/gjp_bill_sync.py`（`normalize_gjp_state`） |
| 停租尺子 | `docs/REPLACE_READY_GATE.md` |
