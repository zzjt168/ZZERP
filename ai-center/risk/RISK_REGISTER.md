# RISK_REGISTER · 风险登记册

> 主责：AI·ChatGPT（CAO）  
> 老板看本表可知**哪些不能上线 / 不能宣布停租**。

| ID | 主题 | Status | Owner | Mitigation |
|----|------|--------|-------|------------|
| R-001 | overview_kpi 口径混用（概况≠列表） | open | ChatGPT+Cursor | knowledge + OVERVIEW_KPI_SSOT；改 KPI 必 Review |
| R-002 | replace_ready&lt;100 误停租 | open | ChatGPT+老板 | Cutover.md；禁止对外宣称 100 |
| R-003 | ChatGPT 不能常驻监听 | accepted | Cursor | 文件协议 ai-center；可选 git hook |
| R-004 | 知识与手册打架 | open | ChatGPT | 手册 SSOT；冲突回写 |
| R-005 | AI 混用账号导致贡献失真 | open | 全员 | Permission.md 铁律 |
| R-006 | GJP 会话缺 JWTModelToken | open | Cursor | absorb 前检查 session |
| R-007 | Comfy Wan + oMLX 同载黑屏 | open | 底座 | 勿叠载；见 OMLX_DUAL_FIX |
| R-008 | 详情同步把已过账降成草稿 | mitigated | Codex/Cursor | 禁止缺 StateText 时降级 |

## 用法

新风险用 `templates/RISK_TEMPLATE.md` 追加一行或独立 `R-xxx.md`。
