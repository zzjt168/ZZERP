# ZZGate（泽众智管 AI 数据网关）

中间层服务地基。**本目录独立于泽众 ERP 运行主路径**，不改动 `:8765` 现网。

当前范围：**Sprint 1.1 建库建表 + Sprint 1.2 RLS**。密钥加密与 Adapter（ZZ-5）未实现。

规范：`docs/zzgate-tech-v1.md`（Project 入库）/ 会话 V1.0 全文。

## 目录

```
zzgate/
  config/                 # 示例配置（脱敏）
  db/alembic/             # Alembic
  db/sql/                 # 可审 SQL（SSOT）
  src/zzgate/             # 包骨架
  tests/{unit,security}/
  deploy/                 # docker-compose 等
```

## 本地起 Postgres

需要 Docker：

```bash
cd zzgate/deploy
docker compose up -d
```

默认连接（仅开发）：

```text
postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate
```

复制配置：

```bash
cp config/.env.example config/.env   # 自行改密码；勿提交
export ZZ_DB_URL='postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate'
```

## 安装与迁移

```bash
cd zzgate
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

cd db
alembic upgrade head
```

迁移会按顺序执行可审 SQL：

| 文件 | 内容 |
|------|------|
| `db/sql/001_schema_and_tables.sql` | schema `zz` + 核心表 |
| `db/sql/002_rls_policies.sql` | RLS + `FORCE` |
| `db/sql/003_zz_readonly_role.sql` | 只读角色 `zz_readonly` |

SQL 使用 `IF NOT EXISTS` / `DROP POLICY IF EXISTS`，**可重复执行**。Alembic revision 仍只记一次；若需「裸 SQL 重放」可对同一库再 `\i` 上述文件。

降级（仅开发）：`alembic downgrade -1` → `DROP SCHEMA zz CASCADE`。

### 金额与租户

- 金额列：`NUMERIC(18,0)`，业务约定单位为「分」。
- 业务表均含 `tenant_id`；会话须 `SET app.tenant_id = '<uuid>'`。
- 管理/迁移角色建议 `BYPASSRLS`；应用与 `zz_readonly` 不得 bypass。

### `zz_readonly`

- 仅 `USAGE` + `SELECT`；写权限已 `REVOKE`。
- 登录后未设 `app.tenant_id` 时，RLS 下查询为空。
- **不要把角色密码写入仓库**。

## 测试

```bash
cd zzgate
pytest -q
```

- **无 Postgres**：单元测仍通过；标记 `@pytest.mark.postgres` 的集成/安全测会 **skip**。
- **有 Postgres**（已 `export ZZ_DB_URL=...` 且已迁移）：

```bash
pytest -q -m postgres
```

跨租户安全测：租户 A 上下文查询租户 B 数据应为空。

## 核心表（Sprint 1.1）

`tenant` · `tenant_secret` · `md_product` · `md_partner` · `doc_header`（月分区骨架）· `doc_line` · `ar_ap_balance` · `sync_log` · `sync_dead_letter` · `audit_log` · `usage_daily`

## 安全注意

- 禁止提交真实密钥、客户连接串、客户数据。
- 适配器旁路只读，不写源 ERP（后续 Sprint）。
