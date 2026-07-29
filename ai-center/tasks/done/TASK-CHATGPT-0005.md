---
id: TASK-CHATGPT-0005
title: Productization Layer（产品化层）
status: done
kind: org
owner: codex
created_by: chatgpt
created_at: 2026-07-28
priority: P0
depends_on: [TASK-CHATGPT-0004]
knowledge: [product/CONSTITUTION.md, product/FEATURE_REGISTRY.json, docs/VISION.md]
---

# TASK-CHATGPT-0005 · Productization

## Goal

从「泽众内部系统」→「可出售产品」骨架：规格、Registry、Tenant 模型、Plugin、Marketplace、License/Billing 模型、Migration 规格、产品宪法 + Guard。

## 交付

- [x] `product/*` 规格与 JSON
- [x] `plugins/{cap,connector,warehouse}` 骨架
- [x] `zezong/productization.py` + CLI `product` / `feature`
- [x] Constitution → Guard
- [x] Brain / 手册对齐 Product Native

## 明确未做（诚实）

- 真实多租户写库改造
- 真实收款 Billing
- 插件运行时加载器
- Marketplace 安装 UI

这些按 ROADMAP 后续阶段，本任务只定契约与宪法。

- 2026-07-28 00:34 → testing · agent=codex · review pass by chatgpt

- 2026-07-28 00:34 → done · agent=codex · 测试完成归档
