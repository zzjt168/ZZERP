# API 速查

> 主责维护：AI·ChatGPT · 分册 `docs/OPEN_API.md`

## 本机服务

- 基址：`http://127.0.0.1:8765`  
- 鉴权头：`X-Zezong-Token`（登录后）  
- 健康：`GET /api/health`

## 常用

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/login` | 登录 |
| GET | `/api/erp/docs` | 单据列表 |
| GET | `/api/erp/docs/{id}` | 详情 |
| POST | `/api/erp/docs/confirm` | 过账 |
| POST | `/api/erp/agent_worklog` | AI 施工日志 |

## 规划中（未上线）

`POST /api/ai/task` · `POST /api/ai/task/finish` — 组织层 API，见手册；当前用 `ai-center/` 文件协议代替。
