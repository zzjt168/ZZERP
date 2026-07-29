# 进货订单列表 · ERP Clone Prompt

```yaml
page_id: purchase_order_list
menu: 进货
title: 进货订单列表
route: #/purchase/order/list
tech: Vue3 + Element Plus
rule: 100% 保持布局；禁止自创交互（1:1 阶段）
```

## 布局

- 顶部：搜索 / 筛选区  
- 左或顶：工具栏按钮  
- 中部：主 Table（或表单）  
- 底部：分页 / 合计  

## 按钮（来自抓取，可增补）

- 新增
- 保存
- 打印
- 重置
- 过账
- 分享
- 列表自定义
- 刷新
- 导出
- 批量操作
- 更多
- 生成进货单
- 筛选
- 编辑
- 还原默认
- 高级查询

## 字段（见 fields.json）

以 `page_assets/purchase_order_list/fields.json` 为准，勿凭空发明必填项。

## 要求

1. 100% 保持布局层级与主按钮位置  
2. 表格列名与 `components.json` / 抓取表头一致  
3. 技术栈：Vue3 + Element Plus  
4. 输出：单文件或按 ZZERP `gjp_web` 现有面板模式挂载  
5. 不改业务口径；口径以手册 / FORMULA_SSOT 为准  

## 消费方

Cursor（生成）· ChatGPT（拆组件）· Codex（Diff）· Claude（UX 建议）
