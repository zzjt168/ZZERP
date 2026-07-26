# 商品信息 SSOT（对齐管家婆 iShop）

抓取日：2026-07-25 · 公司：海南润邦电子有限公司

## 列表页 `BaseInfo.GoodsListPC`

- URL：`POST /apc/report540/summary?ReportName=BaseInfo.GoodsListPC&OrderType=1&OrderField=goodscode&pageindex=&pagesize=`
- 关键字段：编号、图片、名称（蓝链进编辑）、**库存 storeqty**、状态、操作
- 左树：`GET /apc/baseinfo/goodsclass/list`（CID/ParID/CName/CLevel）
- 工具栏：新增 / 快速新增 / 导入 / 改价 / 仅启用 / 高级查询 / 批量·打印·标签·导出

## 编辑页 `GoodsDetail`

- `GET /apc/BaseInfo/Goods/GoodsDetail?goodsid=`
- 区块：基本信息 → 行业特性（规格管理 / **多单位**）→ 多单位设置 → **价格矩阵** → 库存信息（分仓）→ **库存预警**
- 多单位：`NewUnit.BaseID` + `Items[].Rate`（相对基本单位）
- 价格：`BoundPriceSimpleList[].GoodsPriceSimpleList`  
  - PriceID 1=进价 · 2=零售价 · 3=批发价 · 1118/1119/1120=21+/22+/23+批发价  
  - 辅助单位价 = 基本单位价 × Rate（例：0.061×6000=366）
- 预警：`GoodsBoundSimpleList`（StoreID=0 表示所有仓库）

## 压缩同步

- `GET /apc/other/sync/goods?GoodsTag=0&RemoveTag=0`（~1473 条）
- 字段：`a=GoodsID b=Code c=Name d=UseSKU2 e=MemCode f=IsStop g=Img j=Barcode u=Unit k=Class r=Remarks w=Spec x=Model`

## 泽众落库

- `zezong/goods_store.py`：categories / units / prices / bounds / stock_wh + products 扩展列
- API：`/api/erp/products` · `/api/erp/products/{id}` · `/api/erp/product-categories` · `POST /api/erp/gjp/goods_*`
