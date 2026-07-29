# AGENTS · AI Factory 工位（Q3）

> **模式**：AI 算力工厂（四层）· Customer Zero 唯一业务目标  
> **总册**：[`AI_FACTORY.md`](AI_FACTORY.md) · [`WARTIME_Q3.md`](WARTIME_Q3.md) · [`../erp-clone/README.md`](../erp-clone/README.md)  
> **裁决**：`DEC-0010` · `DEC-0011`  
> **禁止**：多 AI 做同一件事；oMLX + Comfy Wan 同载；截图猜布局当主路径。

## 四层

| 层 | 谁 | 占本机 GPU？ |
|----|-----|--------------|
| L1 云端思考 | ChatGPT · Claude · Gemini | 否 |
| L2 本地生产 | oMLX · Qwen · DeepSeek · nomic-embed | 是（分车道） |
| L3 视觉 | ComfyUI/OCR/PDF（冷车道） | 是（须先卸 oMLX） |
| L4 自动化 | Marvis · OpenClaw · AIOps · RAG · Benchmark | 轻量 |

## 工位表

| AI | 角色 | KPI |
|----|------|-----|
| ChatGPT | CPO+CAO · HTML 拆组件 | 产品决策完成率 |
| Cursor | 总实现 · 生成 Vue | 管家婆替代率→90%+ |
| Codex | 验证 · HTML vs Vue Diff | 缺陷拦截率 · Clone Accuracy |
| Claude | 业务分析 · UX 建议 | 建议采纳率 |
| Gemini | 竞品研究 | 研究转化率 |
| Qwen | 中文业务（本地） | 知识库完整度 |
| DeepSeek | 路由推理（本地） | 路由准确率 |
| OpenClaw | 编排 | 调度成功率 |
| Ollama | 24h 值班 embed | 可用率 |
| Marvis | ERP Clone Engineer + Automation | Clone 日打包量 + Hardware Daily |
| RAG | RAG Engineer | 知识新鲜度 |
| Benchmark | Benchmark Engineer | 动态分配命中率 |
| AIOps | 永久运维 | 可用率·利用率·延迟·CZ支撑率 |
| oMLX | 主推理底座 | 服务可用 |

```bash
PYTHONPATH=. python scripts/ai_center.py factory
python3 scripts/erp_clone_pipeline.py index
python3 scripts/erp_clone_pipeline.py accuracy
```

**复刻铁律**：源码 HTML → `page_assets` → Vue，禁止截图猜布局（`DEC-0011`）。

老板：`/ai` → **工厂健康**；Clone 进度：`erp-clone/CLONE_ACCURACY.md`
