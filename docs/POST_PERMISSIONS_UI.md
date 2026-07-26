# 岗位权限（对齐管家婆）

入口：员工 → 操作员 → 岗位卡片 **岗位权限设置**

## 用法

1. 打开某岗位（如销售主管）
2. **红框** = 已放权；**黑边黑字** = 未放权
3. 点功能芯片切换；点左侧模块开关可整行亮/灭
4. 点 **保存** → 该岗位所有人立即按新权生效

## 分类

进货 / 销售 / 网店 / 库存 / 组装 / 资金 / 报表 / 基础档案 / 系统管理 / 会员 / 概况 / 看板 / AI / 其他…

实现：`zezong/post_perm_catalog.py` · `zezong/erp_rbac.py`（覆盖键 `post_permissions_held`）

## API

- `GET /api/erp/posts/{code}/permissions`
- `POST /api/erp/posts/{code}/permissions` `{ held: ["erp.sales.view", ...] }`（需操作员分权）
