# ZZHarness — AI 运行稳定性与资源管理

> 创建时间：2026-12-19  
> 对应事故：2026-12-19 01:24 oMLX 崩溃后 5 小时无人重启  
> 任务编号：ZZHARNESS-001

---

## 一、事故根因（真实诊断结论）

| 检查项 | 事故前状态 | 结论 |
|--------|-----------|------|
| 内存总量 | 96 GB | 正常 |
| oMLX 端口 18080 | 无监听（服务已退出） | 🔴 根因 |
| oMLX 崩溃时间 | 2026-12-19 01:24:38（最后一条日志） | 5 小时空窗 |
| launchd `local.qwen3.coder.omlx` | **未加载** | 🔴 崩溃后不会自动恢复 |
| `memory_guard_tier` | `aggressive`（违反 AGENTS.md 默认 `balanced`） | 🔴 诱因 |
| 运行日志 | oMLX 占用 65–71GB，反复 prefill 限流、`insufficient_headroom recurring=True` | 内存压力证据 |
| 并发设置 | `max_concurrent_requests: 8` | 过高 |
| 第二个模型 | llama-server :8001（Qwen4-35B Q8，13.5h 孤儿进程） | 竞争内存 |

**故障链**：`aggressive` 内存保护 + 8 并发 + 100K 级上下文 → 内存压力 → prefill 反复限流 → 进程退出 → launchd 未加载 → 无人重启 → AI 会话 ECONNREFUSED / 压缩失败。

---

## 二、已实施修复

| # | 修复 | 文件/对象 | 验证 |
|---|------|-----------|------|
| 1 | `memory_guard_tier: aggressive → balanced` | `~/.omlx/settings.json`（已备份 `.bak.harness-*`） | 已生效 |
| 2 | `max_concurrent_requests: 8 → 1` | `~/.omlx/settings.json` | 已生效 |
| 3 | serve 脚本 `--memory-guard balanced --max-concurrent-requests 1` | `/Users/kk/AI_Workspace/models/serve-qwen3-coder-omlx-18080.sh`（已备份） | 语法检查通过 |
| 4 | launchd bootstrap 恢复守护 | `local.qwen3.coder.omlx` | state=running |
| 5 | oMLX 真实推理验证 | `:18080` chat/completions | 回复“正常”，47 tok/s |
| 6 | 清理孤儿 llama-server :8001 | pid 68665 | 端口已释放 |
| 7 | 健康检查 | `scripts/zzharness/health_check.py` | 输出 status.json |
| 8 | 独立 watchdog（60s，launchd） | `scripts/zzharness/watchdog.sh` + `com.zz.harness.watchdog` | runs=1+ |
| 9 | 任务检查点 | `scripts/zzharness/checkpoint.py` | 已保存 ZZHARNESS-001 |
| 10 | 模型守卫（单大模型） | `scripts/zzharness/model_guard.py` | exit=0，1 个大型模型 |
| 11 | 运行状态面板（launchd） | `scripts/zzharness/status_server.py` + `com.zz.harness.panel` | `:18081` HTTP 200 |

---

## 三、架构

```
                    ┌──────────────────────────────┐
                    │   com.zz.harness.watchdog    │  每 60s（独立进程）
                    │   → watchdog.sh              │
                    │   • health_check.py 真实探测  │
                    │   • oMLX 不可达 → kickstart   │
                    │   • 记录重启次数 / 故障起点   │
                    └──────────────┬───────────────┘
                                   │
                    ┌──────────────▼───────────────┐
                    │   local.qwen3.coder.omlx     │  KeepAlive
                    │   omlx-server :18080         │  balanced / 并发1
                    └──────────────┬───────────────┘
                                   │
                    ┌──────────────▼───────────────┐
                    │   com.zz.harness.panel       │  只读面板
                    │   status_server.py :18081    │  / + /harness/status
                    └──────────────────────────────┘

数据落盘：data/zzharness/status.json、watchdog_state.json、checkpoints/<task>.json
```

**核心原则**：
- AI 会话不得重启为自己提供推理的服务；恢复由独立 watchdog / launchd 执行。
- 初期只允许 1 个大型本地模型驻留（模型守卫 + 健康检查告警）。
- 上下文接近上限前，用 checkpoint 持久化任务状态；新会话可据此续作。

---

## 四、使用方式

```bash
# 健康检查（真实 HTTP 探测）
python3 scripts/zzharness/health_check.py

# 状态面板（浏览器打开）
open http://127.0.0.1:18081/

# 任务检查点
python3 scripts/zzharness/checkpoint.py save TASK-001 \
  --goal "目标" --done "已完成" --next "下一步" --state "开发中"
python3 scripts/zzharness/checkpoint.py list
python3 scripts/zzharness/checkpoint.py show TASK-001
python3 scripts/zzharness/checkpoint.py status TASK-001 待验证

# 模型守卫
python3 scripts/zzharness/model_guard.py          # 只报告
python3 scripts/zzharness/model_guard.py --stop   # 清理多余/残留进程
```

---

## 五、launchd 服务

| Label | 作用 | 文件 |
|-------|------|------|
| `local.qwen3.coder.omlx` | oMLX 推理服务（KeepAlive） | `~/Library/LaunchAgents/local.qwen3.coder.omlx.plist` |
| `com.zz.harness.watchdog` | 每 60s 健康检查 + 自动恢复 | `scripts/zzharness/com.zz.harness.watchdog.plist` |
| `com.zz.harness.panel` | 状态面板 :18081 | `scripts/zzharness/com.zz.harness.panel.plist` |

安装方式：
```bash
cp scripts/zzharness/com.zz.harness.watchdog.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.zz.harness.watchdog.plist
cp scripts/zzharness/com.zz.harness.panel.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.zz.harness.panel.plist
```

---

## 六、验收状态（ZZHARNESS-001）

| 验收项 | 状态 | 证据 |
|--------|------|------|
| 环境真实检查 | ✅ | 本文档第一节 |
| 内存保护 balanced | ✅ | settings.json + serve 脚本 |
| 单大模型驻留 | ✅ | model_guard.py：1 个大型模型 |
| 独立守护恢复 | ✅ | launchd KeepAlive + watchdog |
| 上下文检查点 | ✅ | checkpoint.py + ZZHARNESS-001.json |
| 状态面板 | ✅ | :18081 HTTP 200 |
| 24h 连续稳定性 | ⏳ 进行中 | 服务刚恢复，需连续观察 |
| 六任务多 AI 调度 | ⏳ 未实施 | 需按任务检查点协作 |
| 断点续作 | ⏳ 未实施 | 检查点机制已就绪，待接入会话 |

> 诚实说明：24 小时连续稳定性测试尚未完成（服务刚恢复），需在后续时间持续观察并复测。

---

## 七、遗留风险

1. **2.5GB swap 仍被占用**：需重启后释放，或观察是否自动回落。
2. **上下文长会话**：Qwen3-Coder 单次 100K+ token 会话仍偏重；建议新会话使用 32K–64K 工作窗口。
3. **多 AI 并发**：当前 `max_concurrent_requests=1`，六个 AI 同时推理会排队；需按任务优先级调度。
4. **模型下载进程**（pid 2849，Qwen4-35B-oQ4e-mtp）仍在后台运行，未影响 oMLX；若下载完成需评估是否加载。
