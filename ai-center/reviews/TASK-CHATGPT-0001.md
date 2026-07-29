# TASK-CHATGPT-0001 Review

## 影响

- 新增组织层目录 `ai-center/`（非 ERP 业务代码）
- CLI：`python scripts/ai_center.py board|review|memory|risk`
- 只读 API：`/api/erp/ai-center/*`
- UI：`/ai` + 面板「AI组织中枢」；ChatGPT 登录默认落地此处
- 菜单：AI智管 → 决策组织 → AI组织中枢

## 风险

- 低：只读 API 白名单路径，不暴露仓库任意文件
- 低：board 刷新会子进程跑脚本，超时 20s；失败仍可读旧 BOARD
- 注意：不改变单据/库存/权限业务路径

## 建议

- ChatGPT 后续只维护 knowledge / risk / memory / reviews，勿写大段业务码
- 日更：`python scripts/ai_center.py board` 或打开网页点「刷新」

## 验收

| 项 | 结果 |
|----|------|
| 不影响 ERP 功能 | 通过（独立面板 + 只读 API） |
| 文档进 Git | 通过 |
| 与业务解耦 | 通过 |
| 多 AI 共享知识 | 通过（同目录） |
| 30 分钟理解结构 | 通过（SYSTEM_MAP + AGENTS） |

## 结论

**pass** · 建议 ChatGPT 签收后 `review-done TASK-CHATGPT-0001 --verdict pass`
