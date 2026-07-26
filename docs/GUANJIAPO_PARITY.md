# 管家婆对齐清单（双 App · 备份镜像）

> 策略 SSOT：[`DUAL_APP_GUANJIAPO.md`](./DUAL_APP_GUANJIAPO.md)  
> **管家婆 = 正本（继续租）**；**泽众智管 = 全量备份壳 + 智能层**。手机可装两个 App。

## 产品铁律
1. 左侧主菜单 = 管家婆同款（常用 → 短信），降低切换成本  
2. 智管模块（销售作战 / 盖章 / 汇报 / …）挂在「短信」之后  
3. 公司抬头默认：海南润邦电子有限公司  
4. 日常进销存以管家婆为准；智管通过「吸收导出 / 日后官方 API」做镜像备份  

## 已接通（live）
- 概况工作台（KPI + 常用开单）
- 进货订单 / 进货单 / 付款单
- 销售订单 / 销售单 / 收款单
- 库存查询
- API：`GET/POST /api/erp/*`
- 单号：`XSDD2607230012` 规则（`erp_docno.py`）
- 管家婆导出吸收：`graspishop_bridge` → `部门台账/管家婆导出/`

## 骨架已挂、内容 soon
- 商品 / 客户档案 / 退货 / 移仓盘点 / 财务报表 / 网店 / 组装 / 短信 / 会员 / 菜单设置 等  
- （菜单位置先对齐，数据以从管家婆镜像充实为主）

## 代码 SSOT
- `zezong/erp_menu.py` — 菜单树  
- `zezong/erp_ui.py` — Mac 管家婆壳  
- `zezong/erp_api.py` — 手机与外部调用  
- `zezong/erp_docno.py` — 单号  
- `zezong/erp_store.py` — 本地备份库  
- `zezong/graspishop_bridge.py` — 正本→备份吸收  
