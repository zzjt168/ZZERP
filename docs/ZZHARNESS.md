# ZZHarness — ZZERP 永久 AI 运行管理基础设施

> 定位：与 **ZZCore（交易）/ ZZWorld（经营）/ ZZMarketing（赚钱）** 并列的常驻基础设施层。  
> **ZZHarness 管所有 AI 持续稳定地干活。**  
> 版本：1.0.0 ｜ 包：`zzharness/` ｜ 仅依赖 Python 标准库 + 操作系统原生能力

---

## 一、永久约束（不随模型/工具变化）

| 约束 | 落地方式 |
|------|----------|
| **不依赖任何特定大模型** | 推理服务通过 `data/zzharness/providers.json` 注册（任意 OpenAI 兼容端点 / TCP / HTTP），健康检查与守护按注册表工作 |
| **不依赖任何特定 AI 工具** | 只使用 Python 3.9+ 标准库与 macOS launchd；Claude Code / OpenCode / Cursor / Codex / 本地 Qwen 都通过同一套 CLI 与磁盘状态接入 |
| **优先使用成熟系统能力** | 后台服务由 launchd 托管（KeepAlive / StartInterval），互斥使用原子文件锁，状态用本地文件持久化，不依赖聊天记录 |
| **统一入口** | `python3 -m zzharness <command>`，所有 AI 共用同一套任务状态机、锁、会话登记、检查点 |
| **可独立运行** | 不需要任何 AI 会话在线，不需要任何模型在线，守护/面板/任务状态照常工作 |

---

## 二、模块结构

```
zzharness/
├── config.py      路径与环境（ZZ_HARNESS_DATA 可覆盖数据目录）
├── providers.py   模型/服务提供方注册表（openai-compatible / tcp / http）
├── health.py      真实健康检查（提供方、launchd、内存、模型进程、上下文）
├── watchdog.py    独立守护（每 60s 由 launchd 调用，不可达时 kickstart）
├── guard.py       模型驻留守卫（大型模型 ≤1，主推理受保护）
├── tasks.py       统一任务登记 + RULE-005 状态机（带门禁）
├── locks.py       跨进程互斥锁（inference-slot / deploy，TTL + 可选 watch_pid）
├── workers.py     AI 会话登记与心跳（超时清理，不绑定具体工具）
├── panel.py       只读运行状态面板（:18081，HTML + JSON）
├── service.py     launchd 服务安装/卸载/状态（自动生成 plist）
├── cli.py         统一命令行入口
└── tests/         标准库单元测试（9 项）
```

兼容入口保留在 `scripts/zzharness/`（薄封装，全部委托到 `python3 -m zzharness`）。

---

## 三、健康检查与提供方

默认 `providers.json`（运行 `python3 -m zzharness init` 生成，路径 `data/zzharness/providers.json`）：

```json
{
  "providers": [
    {
      "id": "omlx", "kind": "openai-compatible",
      "base_url": "http://127.0.0.1:18080",
      "role": "local-inference",
      "service_label": "local.qwen3.coder.omlx",
      "required": true, "enabled": true
    },
    {
      "id": "erp", "kind": "tcp",
      "host": "127.0.0.1", "port": 8765,
      "role": "erp", "required": true, "enabled": true
    }
  ]
}
```

- 接入其它推理引擎（llama.cpp / vLLM / 云端 OpenAI 兼容 API / Ollama）：只改 `providers.json`，无需改代码。
- 如需守护某个服务：给它加 `"service_label": "<launchd label>"`，watchdog 会在其不可达时 `launchctl kickstart`。
- 健康状态判定：`ok` / `degraded`（有告警）/ `down`（必需提供方不可达），结果写入 `data/zzharness/status.json`。

---

## 四、统一 CLI（所有 AI 共用）

```bash
# 健康检查（真实 HTTP/TCP 探测）
python3 -m zzharness health [--json]

# 独立守护（手动执行一次，与 launchd 相同逻辑）
python3 -m zzharness watchdog --once

# 模型守卫：大型模型进程 ≤1；--stop 清理多余/孤儿进程
python3 -m zzharness guard [--stop] [--json]

# 状态面板（前台运行；正常由 launchd 托管）
python3 -m zzharness panel --port 18081

# launchd 服务安装/卸载/状态
python3 -m zzharness service install|uninstall|status

# 任务登记与状态机（RULE-005）
python3 -m zzharness task list
python3 -m zzharness task show TASK-001
python3 -m zzharness task save TASK-001 \
  --goal "目标" --done "已完成项" --file path --commit abc123 \
  --test "测试结果" --next "下一步" --state "待测试"
python3 -m zzharness task state TASK-001 验收通过 --evidence "线上截图+接口200"

# 跨进程锁
python3 -m zzharness lock list
python3 -m zzharness lock acquire inference-slot --owner my-ai --ttl 300
python3 -m zzharness lock release inference-slot --owner my-ai

# AI 会话登记
python3 -m zzharness worker register --agent opencode --task TASK-001
python3 -m zzharness worker list
python3 -m zzharness worker prune

# 写入默认 providers.json
python3 -m zzharness init
```

### 任务状态机门禁

状态：`待开发 → 开发中 → 待测试 → 测试通过 → 待合并 → 已合并 → 待部署 → 已部署 → 线上验收中 → 验收通过 → 已完成`  
异常分支：`阻塞 / 验收失败 / 等待审批 / 已回滚`

- 只允许合法方向流转，跳步会被拒绝（确需覆盖用 `--force --reason`）
- 进入 `验收通过` / `已完成` 必须提供 `--evidence`
- `已完成` 必须从 `验收通过` 进入
- 每次流转写入 `history`（时间/操作者/来源/去向/证据/原因）

### 所有 AI 接入约定

新会话开始时：
1. `python3 -m zzharness worker register --agent <你的工具名> --task <任务号>`
2. 涉及任务先 `python3 -m zzharness task show <任务号>` 读取历史
3. 改代码/跑测试/提交后更新 `task save`（文档、文件、commit、测试结果、下一步）
4. 涉及部署或唯一推理槽位时先 `lock acquire deploy` / `inference-slot`
5. 结束或阶段完成时 `worker heartbeat` 保持会话存活，过期会话可 `worker prune`

---

## 五、launchd 服务（由 service.py 生成并托管）

| Label | 作用 | 模式 |
|-------|------|------|
| `local.qwen3.coder.omlx` | oMLX 推理服务（由既有 plist 托管） | KeepAlive |
| `com.zz.harness.watchdog` | 每 60s 健康检查 + 不可达时 kickstart | StartInterval=60 |
| `com.zz.harness.panel` | 只读状态面板 `http://127.0.0.1:18081/` | KeepAlive |

安装：`python3 -m zzharness service install`（会先备份已有同名 plist 再加载）。

---

## 六、事故与修复记录（ZZHARNESS-001）

**事故**：2026-12-19 01:24 oMLX 崩溃后 5 小时无人重启。

| 根因 | 修复 |
|------|------|
| `memory_guard_tier=aggressive`（违反 AGENTS.md 默认 balanced） | 改为 `balanced`（`~/.omlx/settings.json`，已备份） |
| `max_concurrent_requests=8` | 改为 `1`（+ serve 脚本 `--max-concurrent-requests 1`） |
| launchd `local.qwen3.coder.omlx` 未加载 | `launchctl bootstrap` 恢复 KeepAlive |
| 第二个大模型 llama-server :8001 孤儿进程 | 清理，释放端口 |
| 无独立守护、无检查点、无面板 | 建立 ZZHarness 包 + launchd 服务 |

**验证证据**：
- `health`：🟢 ok（oMLX 在线 / launchd running / ERP 在线 / 1 个大型模型）
- 真实推理：Qwen3-Coder-Next-4bit 回复「正常」47 tok/s
- 自动恢复实测：`kill -9 omlx-server` 后 4 秒由 launchd 拉起（新 PID），推理恢复
- 面板 `http://127.0.0.1:18081/` HTTP 200，`/harness/status` JSON 正常
- 单元测试：`python3 -m unittest discover -s zzharness/tests` 9/9 通过
- 服务状态：`com.zz.harness.watchdog` / `com.zz.harness.panel` 已加载

**尚未完成（诚实说明）**：
- 24 小时连续稳定性观察进行中
- 多 AI 并发推理排队（当前 `max_concurrent_requests=1`，依赖任务锁与排队约定）
- AI 智管前端看板尚未接入 `/harness/status`
- 2.5GB swap 占用待系统回收
