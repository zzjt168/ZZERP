# SYSTEM_MAP · ZZERP 架构图

> 新人 / 新 AI：**先 `context`，再读本文件**（目标 ≤30 分钟理解全貌）。  
> 主责维护：AI·ChatGPT（Architecture Brain）· 施工细节由 Cursor 回写。

## 总览

```
┌─────────────────────────────────────────────────────────────┐
│  UI（zezong/static/gjp_web.html + gjp_web.css）             │
│  登录壳 · 侧栏飞出 · 单据/报表/概况 · AI 组织中枢 /ai       │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTP JSON
┌───────────────────────────▼─────────────────────────────────┐
│  API（zezong/seal_mobile_server.py · erp_api.py）            │
│  /api/login · /api/erp/* · /api/erp/ai-center/*              │
│  Header: X-Zezong-Token                                      │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│  ERP Store（zezong/erp_store.py · gjp_kpi.py · rbac…）       │
│  单据状态机 · 库存过账 · 概况 KPI · 权限                     │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│  Database（资料库 _系统/zezong_erp.db · 不进 Git）           │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌───────────────┐  ┌────────────────┐  ┌────────────────┐
│ GJP Sync      │  │ Browser Sync   │  │ AI Org Runtime │
│ gjp_one_click │  │ CDP / session  │  │ ai-center/     │
│ absorb/live   │  │ graspishop     │  │ runtime/*.json │
└───────────────┘  └────────────────┘  └────────────────┘
```

## 关键路径

| 层 | 路径 |
|----|------|
| UI | `zezong/static/gjp_web.html` · `/ai` |
| 服务 | `zezong/seal_mobile_server.py` · LaunchAgent `com.zezong.seal-mobile` · `:8765` |
| 手册 SSOT | `docs/泽众ERP技术手册系统逆向重构.md` |
| 停租尺子 | `docs/REPLACE_READY_GATE.md` |
| 组织中枢 | `ai-center/` · `zezong/ai_org_runtime.py` |

## AI 启动（强制）

```bash
PYTHONPATH=. python scripts/ai_center.py context --agent <me>
```

先 Context（五件套摘要），不先 README。

## 数据流（开单）

```
用户开单 → POST /api/erp/docs → erp_store.create_document
     → 草稿可改 → confirm 过账 → stock_moves / 余额
```

## 数据流（吸收管家婆）

```
微信登录 graspishop → session.local.json (JWTModelToken)
  → one_click_absorb / live_sync → documents + lines
```

## AI 流

```
context → claim task → Cursor 施工 → Review Object → ChatGPT 审
  → guard → testing → Codex 测 → done → lessons/memory
```
