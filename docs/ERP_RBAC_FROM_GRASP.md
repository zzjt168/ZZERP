# 泽众智管 · ERP 岗位分权（对齐管家婆）

> 与 zzjt `docs/ERP-RBAC-FROM-GRASP.md` / `src/lib/admin-rbac.ts` 同源铁律。  
> 代码：`zezong/erp_rbac.py`；菜单裁剪：`erp_menu.menu_for_api(user=…)`；API 闸门：`erp_api` 开单/过账/转换/吸收。

## 铁律（老板口径）

1. **库存变动只能仓库开** —— 销售单出库、进货单入库、退货动库、移仓/盘点/调整  
2. **销售开单不出库** —— 销售订单可开；转销售单 / 出库过账归仓库  
3. **采购开单不收货** —— 进货订单可开；转进货单 / 入库归仓库  
4. **「吸收管家婆」仅老板岗** —— 全量覆盖单据与状态；切换节奏由老板把握（其它岗按钮隐藏，API 也拦） 
4. **操作员分权** —— **仅实际老板张正博**（兼委外审计）。聘请的总部总经理/CEO **陈犇**不管分权。

## 任职头衔 → ERP 岗位

| 泽众任职 | ERP 岗位码 | 要点 |
|----------|------------|------|
| 老板（张正博） | owner | 全开；**操作员分权唯一人** |
| 总部总经理（陈犇，聘请CEO） | ceo | 日常经营近全开；**无**操作员分权 |
| 总部副总经理 | ceo | 同上 |
| 销售部主管 / 各线销售经理·总监 / 运营部经理 | sales_lead | 销售订单+客户；库存只读 |
| 仓储部 | warehouse | 出库 / 入库 / 移仓 / 盘点 |
| 采购部经理 | purchase_mgr | 进货订单；不收货 |
| 财务部 / 法人 | finance | 收付款+报表 |
| 行政主管·总监 | admin_ops | 监督只读；**无**操作员分权 |
| 委外审计管理员（张正博兼） | audit | 只读监督（分权靠「老板」岗） |
| 端子/绣花/包装生产主管 | packaging | 商品建档；库存只读 |

多岗并集（例：裴向静=仓储+绣花销售 → 可开销售订单 **且** 可出库入库）。

## 单据权限对照

| 单据 | 权限 | 默认谁可以 |
|------|------|------------|
| 销售订单 so | erp.sales.write | 销售 / 老板 |
| 销售单 outbound | erp.sales.ship | **仅仓库** |
| 进货订单 po | erp.purchase.write | 采购 / 老板 |
| 进货单 inbound | erp.purchase.receive | **仅仓库** |
| 收/付款 | erp.finance.write | 财务 |
| 移仓/盘点/调整 | stock_* | **仅仓库** |

## API

- `GET /api/erp/menu` → 带 `rbac` + 菜单项 `can_new` / 隐藏无权限项  
- `GET /api/erp/rbac` / `GET /api/me` → `erp_posts` / `erp_permissions`  
- `POST /api/erp/docs` · `confirm` · `void` · `convert` → 无权限返回明确中文错误  

网页壳 `gjp_web.html` 同步隐藏「开单 / 过账 / 转单」按钮。
