---
id: TASK-CHATGPT-0001
title: 建立 ZZERP AI Organization Layer（AI 组织层）
status: review
kind: org
owner: cursor
created_by: chatgpt
created_at: 2026-07-27
priority: P0
depends_on: []
knowledge: [architecture/SYSTEM_MAP.md, AGENTS.md, knowledge/INDEX.md]
---

# TASK-CHATGPT-0001 · AI Organization Layer

## Goal

建立 `ai-center/` 工程中枢 + CLI `board/review/memory/risk` + 网页 `/ai`；ChatGPT 登录默认落地组织中枢。

## 交付（Cursor）

- [x] `ai-center/` 目录与文档
- [x] `scripts/ai_center.py board|review|memory|risk`
- [x] `GET /api/erp/ai-center/*` 只读 API
- [x] 面板 `aiCenter` + 菜单「AI组织中枢」
- [x] AI·ChatGPT 默认进入组织中枢（非 ERP 首页）
- [x] `/ai` 路由同壳

## 验收

- 不影响 ERP 业务功能
- 文档进 Git、与业务解耦
- 多 AI 共享 knowledge
- 新人/新 AI ≤30 分钟读懂结构（SYSTEM_MAP + AGENTS）

## 日志

- 2026-07-27 23:40 → claimed · agent=cursor · 执行 TASK-CHATGPT-0001
- 2026-07-27 23:55 → review · agent=cursor · 施工完成送审 ChatGPT
