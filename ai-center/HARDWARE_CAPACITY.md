# 本机硬件产能 · M3 Ultra 96GB（Wartime）

> **机器**：Apple M3 Ultra · 60 GPU cores · 96GB unified  
> **原则**：吃满实力，但**分车道**，禁止叠到黑屏（oMLX + Comfy Wan）。  
> **运维脚本**：`scripts/local_ai_wartime_boot.sh` · `scripts/ai_factory_recover.sh`  
> **工厂总册**：`ai-center/AI_FACTORY.md` · **安装工位**：Marvis = Automation Engineer

---

## 内存车道（强制）

| 车道 | 常驻 | 约占用 | 用途 |
|------|------|--------|------|
| **L0 系统+IDE** | macOS · Cursor | ~12–20GB | 施工 |
| **L1 主推理** | oMLX CLI `:8000`（~35B） | ~38GB | DeepSeek/重推理 / 编排大脑 |
| **L2 24h 值班** | Ollama serve + **embed only** | ~0.5–2GB | OCR 队列旁路 · Embedding · 本地 RAG |
| **L3 中文/路由待命** | `qwen2.5:14b` / `deepseek-r1:14b` **磁盘已拉、默认不常驻** | 加载时 ~10–16GB | Qwen / DeepSeek 工位；**仅当 L1 空闲或已卸** |
| **L4 重活备胎** | `qwen2.5:32b` | ~20GB+ | 仅 oMLX 停用窗口 |
| **禁区** | Comfy Wan 5B/14B | — | **禁止**与 L1 任一 oMLX 同载 |

合计策略：日常 = L0+L1+L2（约 55–60GB，留 30GB+ 余量）。要跑 L3/L4 先卸 L1。

---

## 工位 → 本机后端映射

| 战时工位 | 本机后端 | 缺口处理 |
|----------|----------|----------|
| DeepSeek 推理 | oMLX 优先；待命 `ollama run deepseek-r1:14b` | Marvis 拉模型 |
| Qwen 中文 | `ollama` `qwen2.5:14b`（或 32b 窗口） | Marvis 拉模型 |
| Ollama 值班 | `brew services start ollama` + `nomic-embed-text` | **已开机** |
| OpenClaw 编排 | `openclaw` 本机 | 已装 |
| Marvis | `/Applications/Marvis.app` + daemon | **安装/保活工位** |
| Gemini / ChatGPT / Claude | 云端账号（不占本机 GPU） | 无需本地装模型 |
| Cursor / Codex | IDE | 已装 |

---

## Marvis 职责（Automation Engineer）

1. 确保 Ollama / Marvis daemon 绿；拉缺口模型  
2. 模型注册中心 / 日志汇总 / 性能探针 / 缓存清理 / 一键恢复  
3. 每日 **Hardware Daily Report**（进 `/ai` Factory）  
4. 泽众/管家婆页面取证  
5. **绝不**在 oMLX warm 时拉起 Comfy Wan  

---

## 一键开机

```bash
bash /Users/admin/AI_Workspace/zezong-zhiguan/scripts/local_ai_wartime_boot.sh
# 或
PYTHONPATH=. python scripts/ai_center.py wartime --hardware
```

健康检查：`curl -s localhost:11434/api/tags` · oMLX `:8000` · Marvis daemon running。
