# ZZGate deploy helpers

## 本机一键起服（必做包 C）

```bash
cd zzgate
bash deploy/start_local.sh
```

脚本会：

1. 探测 Python / Docker
2. 有 Docker 时 `docker compose up -d` 起 Postgres 16，并尝试 `alembic upgrade head`
3. 创建 `.venv`、安装依赖、后台启动 `uvicorn`（默认 `127.0.0.1:8000`）
4. `curl` / 探测 `GET /api/v1/health`，并顺带打一发 `/api/v1/data-health`

无 Docker 时仍可起 API：健康检查会报 `database=degraded`，进程不崩。

停止：

```bash
kill "$(cat .zzgate_api.pid)"
```

环境变量（示例，无真实密钥）：

| 变量 | 默认 |
|------|------|
| `ZZ_API_HOST` | `127.0.0.1` |
| `ZZ_API_PORT` | `8000` |
| `ZZ_MASTER_KEY` | 脚本内本地演示值 |
| `ZZ_DB_URL` | compose 密码 `zzgate_dev_only` |

## 备份恢复演练（必做包 F）

```bash
cd zzgate
python scripts/backup_restore_drill.py --dry-run --format text
# 或
python -m zzgate backup-drill --dir var/backup_drill --format json
```

默认 dry-run：只写计划标记（`DRY_RUN_*.json`），不执行真实 dump/restore，不打印密码。

## Compose

本地开发用 `docker compose up -d` 起 Postgres 16。

生产/客户侧部署脚本属于后续 Sprint；此处仅地基依赖 + 本机起服。

管理角色建议具备 `BYPASSRLS`（迁移建租户用）；应用角色与 `zz_readonly` 不得 bypass。

## 每日 17:30 管家婆同步（Mac launchd）

郑总要求：北京时间每天 **17:30** 只读拉取当日/增量核心单据（销售出库、进货等）写入泽众 UDM。

| 动作 | 命令 |
|------|------|
| 安装定时 | `bash deploy/install_daily_sync_launchd.sh install` |
| 手动补跑 | `bash deploy/install_daily_sync_launchd.sh run-once` |
| 卸载 | `bash deploy/install_daily_sync_launchd.sh uninstall` |
| 看今天是否成功 | `python -m zzgate sync-status --config config/settings.example.yaml`（同进程）；launchd 后看 `/tmp/zzgate_daily_sync.out` |

- plist 模板：`deploy/com.zzgate.daily-sync.plist`（`StartCalendarInterval` 17:30 + `TZ=Asia/Shanghai`）
- 配置：`sync.enabled` / `sync.timezone` / `sync.schedule_cron`（默认 `30 17 * * *`）
- 无真实密码入库；`ZZ_GJP_DSN` 仅环境变量
- 备选：常驻 `python -m zzgate.tasks.scheduler --daily`（APScheduler 带时区 cron）
