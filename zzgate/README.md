# ZZGate（泽众智管 AI 数据网关）

中间层服务地基。**本目录独立于泽众 ERP 运行主路径**，不改动 `:8765` 现网。

当前范围：**Sprint 1–2.7**（接入同步、APScheduler、账龄/应收、`v_ai_*` 视图）+ **健康检查样板**（`GET /api/v1/health`）。**未做** Sprint 3 全套 API 网关。

规范：Project 入库 `docs/zzgate-tech-v1.md` / 会话 V1.0（§6：`/api/v1`、统一响应、`request_id`）。

## 目录

```
zzgate/
  config/                 # 示例配置与 mapping（脱敏）
  db/alembic/             # Alembic
  db/sql/                 # 可审 SQL（SSOT）
  examples/               # 样例 CSV / mock 管家婆 schema
  src/zzgate/             # 包
    api/                  # FastAPI create_app + /api/v1
    services/             # health / cleanse / sync / ar_aging
    tasks/                # APScheduler 同步调度
    core/                 # 配置 / 密钥 / 租户上下文
  tests/{unit,security}/
  deploy/                 # docker-compose 等
```

## 本地起 Postgres

```bash
cd zzgate/deploy && docker compose up -d
export ZZ_DB_URL='postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate'
```

## 安装与迁移

```bash
cd zzgate
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
cd db && alembic upgrade head
```

| SQL | 内容 |
|-----|------|
| `db/sql/001_schema_and_tables.sql` | schema `zz` + 核心表 |
| `db/sql/002_rls_policies.sql` | RLS + `FORCE` |
| `db/sql/003_zz_readonly_role.sql` | `zz_readonly` |
| `db/sql/004_sync_state.sql` | 增量检查点 `sync_state` |
| `db/sql/005_ai_views.sql` | `v_ai_sales_daily` / `v_ai_ar_top` + `mask_phone` |

### 管家婆同步（Sprint 2.1–2.4）

```bash
# mock 行数据 → UDM（不连真实 SQL Server）
python -c "
from zzgate.adapters import GjpSqlServerAdapter
from zzgate.services import SyncPipeline
a = GjpSqlServerAdapter('config/mapping.gjp.example.yaml', mock_fixture='examples/gjp_mock_rows.json')
print(SyncPipeline(adapter=a).run_entity('00000000-0000-4000-8000-000000000001', 'doc_header'))
"
```

- 单批 ≤ 5000；连接/取数超时 30s；仅 SELECT
- 清洗：金额分、空值、四种日期、UTF-8、去重、NUMERIC、质量计数
- 重复同步单据数不变；脏数据进 `sync_dead_letter`，不挡同批

### 调度（Sprint 2.5）

租户串行、全局并发 ≤3；窗口与 cron 见 `config/settings.example.yaml`（默认全天 + `*/15`）。

```bash
# 跑一轮（不挂后台）
python -m zzgate.tasks.scheduler --once --tenants 00000000-0000-4000-8000-000000000001 \
  --config config/settings.example.yaml

# 挂 APScheduler 后台（Ctrl+C 退出）
python -m zzgate.tasks.scheduler --tenants 00000000-0000-4000-8000-000000000001
```

代码入口：`zzgate.tasks.SyncScheduler` / `TenantSyncGate`；真实同步请注入 `SyncPipeline` 回调。

### 账龄与应收（Sprint 2.6）

```bash
python -c "
from zzgate.services import compute_ar_balances, load_ar_fixture, compare_to_expected
as_of, docs, pays, exp = load_ar_fixture('examples/ar_aging_fixture.json')
bal = compute_ar_balances(as_of=as_of, docs=docs, payments=pays)
assert compare_to_expected(bal, exp) == []
print(bal[0].as_dict())
"
```

### AI 视图（Sprint 2.7）

迁移含 `005_ai_views.sql`：

```bash
cd db && alembic upgrade head
# 会话须 SET app.tenant_id = '<uuid>';
psql "$ZZ_DB_URL" -c "SELECT * FROM zz.v_ai_sales_daily LIMIT 5;"
psql "$ZZ_DB_URL" -c "SELECT partner_code, phone_masked, closing_fen FROM zz.v_ai_ar_top LIMIT 5;"
```

`phone_masked` 经 `zz.mask_phone` 脱敏（前3后4）。AI / `zz_readonly` 只查 `v_ai_*`。

### 密钥（Sprint 1.3）

- 主密钥**仅**环境变量 `ZZ_MASTER_KEY`（禁止写入 YAML）
- 后端：`ZZ_CRYPTO_BACKEND=fernet|aesgcm`（默认 fernet）
- API：`zzgate.core.crypto.SecretBox` / `encrypt_secret` / `decrypt_secret`
- 明文不得落盘；仅密文进 `zz.tenant_secret`

### Adapter / 映射（Sprint 1.4–1.6）

```bash
# CSV → UDM（人工确认后再入库）
python -c "from zzgate.adapters import CsvAdapter; ..."

# 管家婆表结构探测（mock，不连真实库）
python -m zzgate.adapters.gjp_probe --mock examples/gjp_mock_schema.json
```

映射示例：`config/mapping.example.yaml`。缺字段时校验报**具体项**。

## 起 API（健康检查样板）

```bash
cd zzgate
# 可选：export ZZ_MASTER_KEY=... ZZ_DB_URL=... ZZ_VERSION=$(git rev-parse --short HEAD)
uvicorn zzgate.api.app:create_app --factory --host 127.0.0.1 --port 8000
```

```bash
curl -sS http://127.0.0.1:8000/api/v1/health | python3 -m json.tool
# 也可传入客户端 request_id：
curl -sS -H 'X-Request-ID: demo-1' http://127.0.0.1:8000/api/v1/health
```

统一响应示例（字段约定，非真实密钥）：

```json
{
  "code": 0,
  "message": "ok",
  "request_id": "demo-1",
  "data": {
    "status": "ok",
    "version": "0.1.0",
    "checks": {
      "database": {"status": "ok", "detail": "reachable"},
      "config": {
        "status": "ok",
        "detail": "master_key configured",
        "master_key_configured": true
      }
    }
  }
}
```

- 免鉴权（运维 / 内网探针）
- 无库或连不上 → `status=degraded`，进程不崩
- `config` 只回布尔 `master_key_configured`，**从不**回传密钥值
- `version`：默认包版本；可用 `ZZ_VERSION` 覆盖为 git 短 sha

## 测试

```bash
cd zzgate && pytest -q
```

- 无 Postgres：单元测仍通过；`@pytest.mark.postgres` 会 skip
- 有 Postgres：`pytest -q -m postgres`
- 健康检查：`pytest -q tests/unit/test_health.py`

## 下次加接口改哪些文件（维护地图）

1. `src/zzgate/api/v1/<name>.py` — 新路由（请求/响应用 `ok_response`）
2. `src/zzgate/api/v1/__init__.py` — `include_router`
3. `src/zzgate/services/<name>.py` — 业务逻辑（可注入依赖便于单测）
4. `tests/unit/test_<name>.py` — 至少成功 / 降级或失败各一条 + 断言 `code=0`、`request_id`
5. `README.md` — curl / 起服说明补一行

## 安全注意

- 禁止提交真实密钥、客户连接串、客户数据
- 适配器旁路只读（`assert_readonly_sql` 拒绝 INSERT/UPDATE/DELETE/EXEC）
