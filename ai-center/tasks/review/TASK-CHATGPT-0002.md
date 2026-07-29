---
id: TASK-CHATGPT-0002
title: AI Organization Runtime（组织运行时）
status: review
kind: org
owner: cursor
created_by: chatgpt
created_at: 2026-07-27
priority: P0
depends_on: [TASK-CHATGPT-0001]
knowledge: [architecture/SYSTEM_MAP.md, knowledge/graph.json, decisions/DECISION_LOG.json]
---

# TASK-CHATGPT-0002 · Organization Runtime

## Goal

把静态 AI Center 升级为**活的** Organization Runtime：JSON 给 AI，Markdown 给人；Context Engine + Dependency Graph + Review Object + Lessons + Decision Log + Architecture Guard。

## 交付

- [x] `ai-center/runtime/*.json`
- [x] BOARD 禁止手改，仅 `ai_center.py board` 重生
- [x] `knowledge/graph.json` + `architecture/dependency_graph.json`
- [x] Review Object：`reviews/objects/*.json`
- [x] Lessons Learned：`memory/lessons.json`
- [x] Decision Log：`decisions/DECISION_LOG.json`
- [x] Context Engine：`ai_center.py context` + `/api/erp/ai-center/context`
- [x] Architecture Guard：`ai_center.py guard`
- [x] /ai 默认 Context；ChatGPT 登录进 Context

## 日志

- 2026-07-27 23:50 → claimed · agent=cursor
- 2026-07-27 23:58 → review · agent=cursor · Runtime 落地送审
