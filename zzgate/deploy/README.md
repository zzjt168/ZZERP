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

## Compose

本地开发用 `docker compose up -d` 起 Postgres 16。

生产/客户侧部署脚本属于后续 Sprint；此处仅地基依赖 + 本机起服。

管理角色建议具备 `BYPASSRLS`（迁移建租户用）；应用角色与 `zz_readonly` 不得 bypass。
