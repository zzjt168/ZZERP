# ZZGate（泽众智管 AI 数据网关）

中间层服务地基。**本目录独立于泽众 ERP 运行主路径**，不改动 `:8765` 现网。

当前范围：**Sprint 1.1–1.6**（建库建表、RLS、配置密钥、CsvAdapter、GjpProbe、映射校验）。Sprint 2（同步流水线）未实现。

规范：Project 入库 `docs/zzgate-tech-v1.md` / 会话 V1.0。

## 目录

```
zzgate/
  config/                 # 示例配置与 mapping（脱敏）
  db/alembic/             # Alembic
  db/sql/                 # 可审 SQL（SSOT）
  examples/               # 样例 CSV / mock 管家婆 schema
  src/zzgate/             # 包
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

## 测试

```bash
cd zzgate && pytest -q
```

- 无 Postgres：单元测仍通过；`@pytest.mark.postgres` 会 skip
- 有 Postgres：`pytest -q -m postgres`

## 安全注意

- 禁止提交真实密钥、客户连接串、客户数据
- 适配器旁路只读（`assert_readonly_sql` 拒绝 INSERT/UPDATE/DELETE/EXEC）
