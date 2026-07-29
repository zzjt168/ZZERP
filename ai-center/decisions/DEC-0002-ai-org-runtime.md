# DEC-0002 · AI Organization Runtime（2026-07-27）

```yaml
id: DEC-0002
at: 2026-07-27
by: AI·ChatGPT
status: accepted
```

**裁决**：在 ai-center 之上建立 **Organization Runtime**（JSON 给 AI / Markdown 给人）。  
ChatGPT 为唯一 Architecture Brain；所有 AI 启动先调 Context Engine，不先读 README。

**必须遵守**：

- 改组织状态后跑 `ai_center.py sync` 或 `board`
- 不得把业务 Python 放进 `ai-center/`
- Review 必须写 Object（`reviews/objects/*.json`）
- 不得违反 `decisions/DECISION_LOG.json` 的 must_not_violate

**长期目标**：ZZERP = AI 可持续自治开发的工程，不只是 ERP。
