# 统一日志中心（契约）

> Marvis / AIOps 落盘目标。路径相对仓库与本机。

| 源 | 本机日志 | 汇总软链目标 |
|----|----------|--------------|
| Ollama | `/tmp/ollama-wartime.log` · brew logs | `ai-center/factory/logs/ollama/` |
| oMLX | `/tmp/omlx-serve.stdout.log` · `/tmp/omlx-serve.stderr.log` | `ai-center/factory/logs/omlx/` |
| Marvis | `~/Library/Logs/com.tencent.mac.marvis/` | `ai-center/factory/logs/marvis/` |
| OpenClaw | `~/.openclaw/` / gateway logs | `ai-center/factory/logs/openclaw/` |
| Factory | `ai-center/factory/logs/factory/` | 本中心生成 |

刷新：

```bash
bash scripts/ai_factory_logs_collect.sh
PYTHONPATH=. python scripts/ai_center.py factory --collect-logs
```

禁止把密钥写入汇总日志。
