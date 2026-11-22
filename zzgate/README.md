# ZZGate（泽众智管 AI 数据网关）

中间层服务地基。**本目录独立于泽众 ERP 运行主路径**，不改动 `:8765` 现网。

当前范围：**Sprint 1–2.7** + **12 核心只读 API**（HMAC，#7）+ **Sprint 3.1**（#8）+ **必做包 B 运维闭环**（#10）+ **必做包 C**（#9）+ **每日 17:30 管家婆→泽众单据同步** + **必做包 D 对外可卖查询**（#12）+ **必做包 E 预警与日报**（#13）+ **必做包 F 交付运维**（凭证吊销 / 映射向导 / 备份演练 / M0 自检）+ **必做包 G 接入与对账**（租户一键开通 / 同步对账 / dry-run）+ **必做包 H 稳态运行**（熔断 / 保留期清理 / Prometheus 指标）+ **必做包 I 集成友好**（OpenAPI 发布包 / 错误码目录 / 软删墓碑 / Webhook 验签脚本）+ **必做包 J 对账与日切**（昨日单据核对 / 应收日切 / 水位健康分）+ **必做包 K 权限与配额**（只读 scopes / 配额看板 / 密钥双轨轮换）+ **必做包 L 可观测与交付**（请求日志导出 / 死信摘要工单 / schema diff / 演示剧本）+ **必做包 M 客户现场可用性**（降级只读缓存 / 同步窗口日历 / 连通性诊断）+ **必做包 N 数据质量加深**（金额分位一致性 / 重复单号与幽灵行 / 主数据字段级审计）+ **必做包 O 产品化收口**（多环境档案 / 弃用头 / 发布门禁 / 老板白话日报）+ **必做包 P 同步可靠性**（窗口幂等锁 / 实体续跑 / 源端采样对拍）+ **必做包 Q 查询与体验**（应收逾期分级 / 库存周转 / 单据附件元数据）+ **必做包 R 运维体验**（登录探针 / 配置漂移 / 静默窗口 / 回滚手册）+ **必做包 S 销售与库存决策**（畅销滞销榜 / 安全库存缺口 / 可售预估）+ **必做包 T 财务可见性**（收款核对 / 信用占用 / 月度毛利粗算）+ **必做包 U 交付与合规**（按人审计导出 / 脱敏 CSV zip / SLA 看板 / 保留策略报告）+ **必做包 V 采购与供应**（未到货清单 / 供应商应付 / 验收差异）+ **必做包 W 客户与履约**（档案联系人地址 / 销退汇总 / 当日待发货待开单）+ **必做包 X 日同步与经营简报底座**（实体水位看板 / 日报数据包 / Webhook 失败回放 / 演示种子刷新）+ **必做包 Y 资金与多仓**（资金账户余额 / 多仓库存分布 / 调拨在途）+ **必做包 Z 价目与盘点**（客户价目/最近成交价 / 盘点差异 / 批次效期临期预警）+ **必做包 AA 人效与接入体验**（业务员排行 / 接入健康 / 用量日报 / 移动首页卡）+ **必做包 AB 复制同步与降本可见**（席位降本估算 / 复制覆盖率 / 抽样对拍）+ **必做包 AC 监管账号与 AI 隔离**（监管角色账号 / AI 护栏自检与审计 / NL 查数 Demo）+ **必做包 AD 经营可见与工厂前端**（工序卡 / 齐套缺口 / 老板经营日报 / 监管权限模板）+ **必做包 AE 找数据三件套**（复制水位可见 / 泽众自有考勤薪资 / 双源汇合统一口径）+ **必做包 AF 找方向三件套**（问题紧急度排序 / 最严重提醒 / 自动·优先选择）+ **必做包 AG 消灭问题护栏**（泽众侧改造计划 / 禁写原 ERP 自检）+ **必做包 AH 同步日报与证据闭环**（同步健康日报补跑 / 问题证据链）+ **必做包 AI 执行闭环与人审闸门**（改造进度状态机 / 自动处理人审闸门；包名 AI＝执行闭环，非产品 AI）+ **必做包 AJ L1+L2 开工交付**（七项确认落库 · 鉴权/限流/旁路只读演示面 · 口径冻结 `2026.11.22.1` · `writes_source_erp=false`）。

规范：Project 入库 `docs/zzgate-tech-v1.md` / 会话 V1.0（§6–§9：API、安全、部署）。

## 目录

```
zzgate/
  config/                 # 示例配置与 mapping（脱敏）
    profiles/             # 包 O：dev/demo/prod 环境档案（无密钥明文）
  db/alembic/             # Alembic
  db/sql/                 # 可审 SQL（SSOT）
  examples/               # 样例 CSV / mock / 只读 API fixture / 错误码目录 / 演示包
  publish/                # 对外 OpenAPI 发布包（openapi.json + 精简 README）
  scripts/                # seed_demo / export_openapi / release_check / boss_health_daily / …
  src/zzgate/             # 包
    api/                  # FastAPI create_app + /api/v1 + HMAC + 弃用头 / 错误码目录
    clients/              # 小程序/外部 HMAC 客户端（orders 列表+详情）
    services/             # health / soft_delete / openapi_export / release_checklist /
                          # boss_health_daily / tenant_provision / sync_reconcile / …
    tasks/                # APScheduler 同步调度
    core/                 # 配置 / 环境档案 / 密钥 / 演示凭证 / 吊销 / scopes / 双轨轮换
  tests/{unit,security}/
  deploy/                 # docker-compose + start_local.sh
```

## 本机一键起服（必做包 C）

```bash
cd zzgate
bash deploy/start_local.sh
# 探测依赖 → 可选起 Postgres → uvicorn → curl /api/v1/health
```

细则见 `deploy/README.md`。无 Docker 也可起 API（database=degraded）。

## 本地起 Postgres

```bash
cd zzgate/deploy && docker compose up -d
export ZZ_DB_URL='postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate'
```

## 安装与迁移

```bash
cd zzgate
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e ".[dev]"
cd db && alembic upgrade head
```

| SQL | 内容 |
|-----|------|
| `db/sql/001_schema_and_tables.sql` | schema `zz` + 核心表 |
| `db/sql/002_rls_policies.sql` | RLS + `FORCE` |
| `db/sql/003_zz_readonly_role.sql` | `zz_readonly` |
| `db/sql/004_sync_state.sql` | 增量检查点 `sync_state` |
| `db/sql/005_ai_views.sql` | `v_ai_sales_daily` / `v_ai_ar_top` + `mask_phone` |
| `db/sql/006_audit_api_call.sql` | `audit_log` 增加 `api.call` |
| `db/sql/007_ops_closed_loop.sql` | 死信 `resolved` + `webhook_endpoint` / `webhook_delivery` |
| `db/sql/008_alerts_biz_daily.sql` | `stock_snapshot` / `rpt_daily` + `v_ai_stock_low` / `v_ai_biz_daily` |
| `db/sql/009_doc_soft_delete.sql` | `doc_header.deleted_at` 墓碑 + AI 视图过滤已删 |
| `db/sql/010_ar_daycut.sql` | 应收日切：`ar_ap_balance.frozen_at` / `ar_daycut_run` |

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

### 调度（Sprint 2.5）+ 每日 17:30 同步

租户串行、全局并发 ≤3。默认 **Asia/Shanghai `30 17 * * *`**（每天 17:30），配置见 `config/settings.example.yaml`（`sync.enabled` / `timezone` / `schedule_cron` / `doc_types`）。

```bash
# 手动补跑（mock 管家婆，旁路只读）
python -m zzgate sync-once --config config/settings.example.yaml --force
python -m zzgate.tasks.scheduler --once --daily --force --config config/settings.example.yaml

# 看今天是否同步成功（进程内 sync_log；launchd 另查 /tmp/zzgate_daily_sync.out）
python -m zzgate sync-status --config config/settings.example.yaml
```

**Mac 单机推荐 launchd（落地优先）**：

```bash
bash deploy/install_daily_sync_launchd.sh install    # 装 17:30
bash deploy/install_daily_sync_launchd.sh run-once   # 立刻补跑
bash deploy/install_daily_sync_launchd.sh uninstall
```

日志：`/tmp/zzgate_daily_sync.out` / `.err`。真实管家婆只读 DSN 仅环境变量 `ZZ_GJP_DSN`（禁止写入 YAML/plist）。失败写 `sync_log` + 死信，并打日志；已注册 Webhook 时投递 `sync.failed`（复用 #10 `WebhookDispatcher`）。

也可常驻 APScheduler：`python -m zzgate.tasks.scheduler --daily --config config/settings.example.yaml`。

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

迁移含 `005_ai_views.sql`。AI / `zz_readonly` 只查 `v_ai_*`。

### 密钥（Sprint 1.3）

- 主密钥**仅**环境变量 `ZZ_MASTER_KEY`（禁止写入 YAML）
- 后端：`ZZ_CRYPTO_BACKEND=fernet|aesgcm`（默认 fernet）
- 明文不得落盘；仅密文进 `zz.tenant_secret`

## 起 API

```bash
cd zzgate
# 可选：export ZZ_MASTER_KEY=... ZZ_DB_URL=... ZZ_VERSION=$(git rev-parse --short HEAD)
uvicorn zzgate.api.app:create_app --factory --host 127.0.0.1 --port 8000
```

### 健康检查（免鉴权）

```bash
curl -sS http://127.0.0.1:8000/api/v1/health | python3 -m json.tool
curl -sS -H 'X-Request-ID: demo-1' http://127.0.0.1:8000/api/v1/health
```

### HMAC 鉴权（12 核心只读 API）

头：`Api-Key` / `Timestamp`（unix 秒）/ `Nonce` / `Signature`。

签名串（换行拼接）：

```
{timestamp}
{nonce}
{METHOD}
{path}?{query}
{sha256_hex(body)}
```

`Signature = hex(HMAC-SHA256(api_secret, 签名串))`。

占位演示密钥（**非生产**，可用环境变量覆盖）：

| 变量 | 默认占位 |
|------|----------|
| `ZZ_DEMO_API_KEY` | `demo_api_key_not_real` |
| `ZZ_DEMO_API_SECRET` | `demo_hmac_secret_not_real` |
| `ZZ_DEMO_TENANT_ID` | `00000000-0000-4000-8000-000000000001` |
| `ZZ_DEMO_API_KEY_B` | `demo_api_key_b_not_real`（跨租户越权用例） |
| `ZZ_DEMO_API_SECRET_B` | `demo_hmac_secret_b_not_real` |
| `ZZ_DEMO_API_KEY_RO` | `demo_api_key_readonly_not_real`（包 K · catalog scopes） |
| `ZZ_DEMO_API_SECRET_RO` | `demo_hmac_secret_readonly_not_real` |

数据源：内存 fixture `examples/api_readonly_fixture.json`（脱敏样例）。租户 B 为隔离独立视图。

```bash
# 示例：拉商品（Python 签名，无真实密钥）
python - <<'PY'
import hashlib, hmac, time, uuid, urllib.request

key, secret = "demo_api_key_not_real", "demo_hmac_secret_not_real"
path = "/api/v1/products"
ts, nonce = str(int(time.time())), uuid.uuid4().hex
body = b""
canon = "\n".join([ts, nonce, "GET", path, hashlib.sha256(body).hexdigest()])
sig = hmac.new(secret.encode(), canon.encode(), hashlib.sha256).hexdigest()
req = urllib.request.Request(
    "http://127.0.0.1:8000" + path,
    headers={
        "Api-Key": key,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sig,
        "X-Request-ID": "demo-products-1",
    },
)
print(urllib.request.urlopen(req).read().decode())
PY
```

```bash
# 口径字典（含 metric_schema_version / 口径版本）
# 同上签名后 GET /api/v1/meta/schema
```

### 12 核心只读接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/products` | 商品 |
| GET | `/api/v1/stock` | 库存 |
| GET | `/api/v1/orders` | 单据 |
| GET | `/api/v1/partners` | 往来 |
| GET | `/api/v1/balance` | 应收应付余额 |
| GET | `/api/v1/finance` | 财务快照 |
| GET | `/api/v1/finance/payment-reconcile` | 收款到账核对（包 T） |
| GET | `/api/v1/finance/credit-occupation` | 客户信用占用（包 T） |
| GET | `/api/v1/finance/monthly-gross-profit` | 月度毛利粗算（包 T） |
| GET | `/api/v1/finance/accounts` | 资金账户余额（包 Y） |
| GET | `/api/v1/stock/distribution` | 多仓库存分布 SKU×仓（包 Y） |
| GET | `/api/v1/stock/transfers/in-transit` | 调拨在途清单（包 Y） |
| GET | `/api/v1/purchase/undelivered` | 采购未到货清单（包 V） |
| GET | `/api/v1/purchase/receipt-variance` | 到货验收差异（包 V） |
| GET | `/api/v1/ap/balance-summary` | 供应商应付余额摘要（包 V） |
| GET | `/api/v1/partners/price-list` | 客户价目/最近成交价（包 Z） |
| GET | `/api/v1/stock/stocktake-variance` | 盘点差异清单（包 Z） |
| GET | `/api/v1/stock/lot-expiry-alerts` | 批次/效期临期预警（包 Z） |
| GET | `/api/v1/summary` | KPI 摘要 |
| GET | `/api/v1/top-selling` | 畅销 |
| GET | `/api/v1/sales/staff-rank` | 业务员销售排行（包 AA） |
| GET | `/api/v1/ops/onboarding-health` | 租户接入健康检查（包 AA） |
| GET | `/api/v1/ops/usage-daily` | API 用量日报（包 AA） |
| GET | `/api/v1/ops/seat-savings` | ERP 席位降本估算（包 AB） |
| GET | `/api/v1/sync/copy-coverage` | 全量复制同步覆盖率（包 AB；`include_watermark` 包 AE） |
| GET | `/api/v1/sync/watermark` | 实体复制水位 + 失败可补跑（包 AE） |
| GET | `/api/v1/sync/sample-reconcile` | 复制库抽样对拍金额/单号（包 AB） |
| GET/POST | `/api/v1/native/attendance` | 泽众自有考勤录入（包 AE；不写原 ERP） |
| GET/POST | `/api/v1/native/payroll` | 泽众自有薪资录入（包 AE；不写原 ERP） |
| GET | `/api/v1/ops/unified-view` | 双源汇合统一口径（包 AE） |
| GET | `/api/v1/ai/issues` | 问题点挖掘清单（紧急度降序 · 包 AF） |
| GET | `/api/v1/ai/top-issue` | 最严重项老板提醒（包 AF） |
| POST | `/api/v1/ai/issue-choice` | 自动处理 / 优先第几项（包 AF） |
| POST | `/api/v1/ai/remediation-plan` | 泽众侧改造计划生成（包 AG；可落任务） |
| GET | `/api/v1/ai/remediation-guard` | 改造只写泽众、禁写原 ERP 自检（包 AG） |
| GET | `/api/v1/sync/health-daily` | 同步健康日报（白话 + 补跑入口 · 包 AH） |
| POST | `/api/v1/sync/resume` | 一键补跑续跑（包 AH；旁路只读） |
| GET | `/api/v1/ai/issues/{id}/evidence` | 问题证据链可对拍（包 AH） |
| GET/PATCH | `/api/v1/ai/remediation/{id}` | 执行进度与闭环回写（包 AI · #11） |
| PATCH | `/api/v1/ai/remediation/{id}/tasks/{task_id}` | 泽众侧任务完成回写（包 AI） |
| GET | `/api/v1/ai/auto-gate` | 自动处理人审闸门规则+判定（包 AI · #12） |
| GET | `/api/v1/mobile/home-card` | 移动端经营首页卡（包 AA） |
| GET | `/api/v1/factory/work-orders` | 工厂工序卡只读清单（包 AD） |
| GET | `/api/v1/factory/kitting-gaps` | 齐套缺口只读视图（包 AD） |
| GET | `/api/v1/reports/boss-daily` | 老板一页经营日报（包 AD） |
| GET | `/api/v1/auth/supervise-templates` | 监管端权限模板（包 AD） |
| GET | `/api/v1/movements` | 出入库流水 |
| GET | `/api/v1/sale-preview` | 可销预览（`sku_code`+`qty`） |
| GET | `/api/v1/meta` | 服务元信息 |
| GET | `/api/v1/meta/schema` | 字段/指标口径字典（含版本） |

统一响应：`{ code, message, request_id, data }`。金额单位：分。

## 必做包 D · 对外可卖查询

### 小程序订单查询对接包

封装：`zzgate.clients.OrdersClient`（HMAC 签名 + `list_orders` / `get_order`）。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/orders` | 列表（`doc_type` / `partner_code` / `status` / `limit`） |
| GET | `/api/v1/orders/{doc_ref}` | 详情（`doc_no` 或 `doc_id`） |

```bash
# 签名调用示例（占位 demo_*_not_real，无真实密钥）
python - <<'PY'
from zzgate.clients import OrdersClient, HmacSigner, build_path_with_query

# 仅演示签名头如何拼（不起服也可看）
signer = HmacSigner("demo_api_key_not_real", "demo_hmac_secret_not_real")
path = build_path_with_query("/api/v1/orders", {"partner_code": "C-001", "limit": 10})
print(path)
print(signer.headers("GET", path))

# 起服后：列表 + 详情
# with OrdersClient("http://127.0.0.1:8000") as c:
#     items = c.list_items(partner_code="C-001", limit=10)
#     print(c.get_order_data(items[0]["doc_no"]))
PY
```

也可：`python examples/miniprogram_orders_example.py`（默认连 `127.0.0.1:8000`）。

### 应收催收清单 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/ar/collection` | 按逾期 / 账龄桶筛选催收清单 |

查询参数：`overdue_only`、`aging_bucket`（`b0_30`/`b31_60`/`b61_90`/`b90_plus`）、`min_overdue_fen`、`min_closing_fen`、`partner_code`、`as_of`、`overdue_after_days`、`limit`。

口径复用 Sprint 2.6 账龄（出库日起算；演示数据 `examples/ar_aging_fixture.json`）。

```bash
# 需 HMAC；示例：仅逾期 + 31–60 天桶
# GET /api/v1/ar/collection?overdue_only=true
# GET /api/v1/ar/collection?aging_bucket=b31_60
```

### 多仓库存汇总查询

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/stock/summary` | 按 SKU 跨仓合计 on-hand / available / reserved |

可选：`sku_code`、重复 `warehouse_code` 限定仓库。fixture 含 `WH-MAIN` + `WH-EAST`。

```bash
# GET /api/v1/stock/summary
# GET /api/v1/stock/summary?sku_code=SKU-1001&warehouse_code=WH-EAST
```


## 必做包 B · 运维闭环

进程内可测实现（无真实密钥）；Postgres 表见 `007_ops_closed_loop.sql`。运维路由与核心 API 一样走 HMAC（`/health` 除外）。与网关共用审计 sink，可查到 `api.call`。

| 能力 | 入口 |
|------|------|
| Webhook 推送 | `zzgate.services.webhook.WebhookDispatcher`；事件 `stock.low` / `ar.overdue` / `doc.created` / `sync.failed`（+`ai.alert`） |
| 出站签名头 | `X-ZZ-Timestamp` / `X-ZZ-Nonce` / `X-ZZ-Signature` / `X-ZZ-Event` / `X-ZZ-Delivery-Id` / `X-ZZ-Api-Key` |
| 退避 / 暂停 | 指数退避；连续失败 ≥ `WEBHOOK_PAUSE_AFTER_FAILURES` 暂停 endpoint |
| 死信处理台 | `GET/POST /api/v1/ops/dead-letters`（list / `{id}/replay` / `{id}/resolve`） |
| 审计查询导出 | `GET /api/v1/ops/audit`；`POST /api/v1/ops/audit/export`（导出写 `admin.change`） |
| 运维日报 | `GET /api/v1/ops/daily-report`；阈值 `GET /api/v1/ops/thresholds` |

```bash
# 日报骨架（空聚合，可 --out 写文件；无需起服）
python -m zzgate.services.ops_report --fmt text
python -m zzgate.services.ops_report --date 2026-11-19 --fmt json --out /tmp/zzgate-daily.json
```

告警阈值常量（`zzgate.services.ops_report`）：同步失败 ≥3、延迟 ≥3600s、死信 open ≥10、Webhook dead ≥5。

## 必做包 E · 预警与日报

进程内可测；无真实密钥。配置见 `config/settings.example.yaml`（`biz_daily.*` / `stock_low.*`）。

| 能力 | 入口 |
|------|------|
| 库存低于安全线 | `zzgate.services.stock_low`；`POST /api/v1/ops/stock-low/scan` → Webhook `stock.low` |
| 口径 / SQL | `zz.v_ai_stock_low`（`qty_on_hand < safety_qty`）；`GET /api/v1/ops/stock-low/sql` |
| 经营日报骨架 | `zzgate.services.biz_daily`；确定性汇总 + 推送钩子 `ai.alert`（`alert_kind=biz.daily`） |
| 日报 cron | 默认 Asia/Shanghai `0 8 * * *`（可配）；`GET /api/v1/ops/biz-daily/schedule` |
| 同步状态看板 | `GET /api/v1/ops/sync-status?tenant_id=` → 上次成功 / `lag_seconds` / 死信 open 数 |

```bash
# 经营日报骨架（空聚合；可 --cron 改写 schedule 字段）
python -m zzgate.services.biz_daily --fmt text
python -m zzgate.services.biz_daily --date 2026-11-18 --fmt json --cron "30 7 * * *"

# 库存扫描（HMAC；先登记 webhook endpoint）
# POST /api/v1/ops/stock-low/scan  body: {tenant_id, rows:[{sku_code,qty_on_hand,safety_qty}], push:true}

# 同步看板
# GET /api/v1/ops/sync-status?tenant_id=00000000-0000-4000-8000-000000000001
```

## 必做包 F · 交付运维

| 能力 | 入口 |
|------|------|
| API 凭证一键吊销 | `POST /api/v1/ops/credentials/revoke`；`GET …/revoked`；进程内立即拒签（`code=1007`）；传播 SLA ≤60s |
| 管家婆字段映射向导 | CLI `mapping-wizard`；`POST /api/v1/ops/mapping/validate`（探测报告 → 表/字段校验） |
| 备份恢复一键演练 | `python scripts/backup_restore_drill.py` / `python -m zzgate backup-drill`（默认 dry-run） |
| 客户接入 M0 自检 | `python -m zzgate m0-checklist`；`POST /api/v1/ops/m0-checklist/report`（固定 10 项勾选） |

```bash
# 映射向导：对齐样例应 PASS；缺列的 mapping.gjp.example.yaml 会报 unknown_column
python -m zzgate mapping-wizard \
  --probe examples/gjp_mock_schema.json \
  --mapping config/mapping.gjp.aligned.example.yaml --format text

python -m zzgate mapping-wizard \
  --probe examples/gjp_mock_schema.json \
  --mapping config/mapping.gjp.example.yaml --format json

# 备份演练（只写计划标记，不碰真实库）
python scripts/backup_restore_drill.py --dry-run --format text
python -m zzgate backup-drill --dir /tmp/zzgate-drill --format json

# M0 勘查 10 项勾选报告
python -m zzgate m0-checklist --checked m0-01,m0-02 --format markdown
python scripts/m0_checklist_report.py --format json
```

对齐映射样例：`config/mapping.gjp.aligned.example.yaml`（对照 `examples/gjp_mock_schema.json`）。

## 必做包 G · 接入与对账

| 能力 | 入口 |
|------|------|
| 租户一键开通 | CLI `provision-tenant` / `POST /api/v1/ops/tenants/provision`：建租户、加密 `api_key`/`hmac`/`db_dsn` 槽、发 Key、挂 M0 自检 |
| 同步对账报告 | CLI `sync-reconcile` / `POST /api/v1/ops/sync/reconcile`：按日对比源端单据数 vs UDM，输出差异清单 |
| 同步预演 dry-run | CLI `sync-dry-run` / `POST /api/v1/ops/sync/dry-run`：不落库，出将插入/更新/跳过/拒绝计数与样例 |

```bash
# 一键开通（主密钥用环境变量；演示可用占位）
export ZZ_MASTER_KEY=zzgate-dev-master-key-not-real
python -m zzgate provision-tenant --code acme-demo --name "演示商户" --m0-checked m0-02
python scripts/provision_tenant.py --code acme-demo --name "演示商户"

# 对账（默认 mock 灌库后对比，旁路只读）
python -m zzgate sync-reconcile --format markdown
python scripts/sync_reconcile_report.py --format json

# 预演（空库 → would_insert；加 --seed-first 再跑可见 skip）
python -m zzgate sync-dry-run --entity doc_header
python -m zzgate sync-dry-run --entity doc_header --seed-first
python scripts/sync_dry_run.py --entity md_product
```

HMAC 示例：`POST /api/v1/ops/tenants/provision`、`POST /api/v1/ops/sync/reconcile`、`POST /api/v1/ops/sync/dry-run`（与其它 `/ops/*` 相同签名头）。开通返回的 `api_secret` 仅展示一次；密文进凭证槽，禁止落盘明文。

## 必做包 H · 稳态运行

进程内可测；旁路只读；无真实密钥。配置见 `config/settings.example.yaml`（`circuit_breaker.*` / `retention.*`）。

| 能力 | 入口 |
|------|------|
| 管家婆适配器熔断 | `zzgate.adapters.circuit_breaker`；连续失败开闸 → 半开探测；开闸钩子投递 Webhook `sync.failed` |
| 审计/死信保留期清理 | `zzgate.services.retention_cleanup`；`python -m zzgate retention-cleanup`（**默认 dry-run**） |
| Prometheus 指标 | `GET /api/v1/metrics`（免鉴权 text/plain）；JSON 快照 `GET /api/v1/metrics/json` |

指标系列：`zzgate_requests_total` / `zzgate_auth_fail_total` / `zzgate_sync_lag_seconds` / `zzgate_dead_letter_open` / `zzgate_circuit_breaker_state`（0=closed 1=half_open 2=open）。

```bash
# 保留期清理预演（不删）
python -m zzgate retention-cleanup --format text
python -m zzgate retention-cleanup --audit-days 180 --dead-letter-days 90 --format json
# 真正删除需显式 --apply
python scripts/retention_cleanup.py --apply --format json

# 刮取指标
curl -sS http://127.0.0.1:8000/api/v1/metrics
curl -sS http://127.0.0.1:8000/api/v1/metrics/json | python3 -m json.tool
```

## 必做包 I · 集成友好

| 能力 | 入口 |
|------|------|
| OpenAPI 对外发布包 | `publish/openapi.json` + `publish/README.md`；`python -m zzgate export-openapi` |
| 错误码中文目录 | `examples/error_codes.json`；`GET /api/v1/meta/error-codes`（免鉴权） |
| 单据软删墓碑 | 全量同步对账 → `deleted_at`；`GET /api/v1/orders` 默认过滤；`include_deleted=true` 可看 |
| Webhook 客户验签联调 | `python scripts/webhook_verify_receiver.py demo\|serve\|send` |

```bash
# 导出 OpenAPI
python scripts/export_openapi.py --out publish/openapi.json
python -m zzgate export-openapi --out publish/openapi.json

# 错误码目录
curl -sS http://127.0.0.1:8000/api/v1/meta/error-codes | python3 -m json.tool
curl -sS http://127.0.0.1:8000/api/v1/meta/error-codes/1006

# Webhook HMAC 验签 + 本地 mock receiver（占位密钥 demo-webhook-secret）
python scripts/webhook_verify_receiver.py demo
python scripts/webhook_verify_receiver.py serve --port 8766
python scripts/webhook_verify_receiver.py send --url http://127.0.0.1:8766/hook
```

精简对接说明见 `publish/README.md`。

## 必做包 J · 对账与日切（Customer Zero）

对接日常 **17:30** 同步后验；旁路只读；无真实密钥。

| 能力 | 入口 |
|------|------|
| 昨日单据一键核对 | CLI `yesterday-check` / `POST /api/v1/ops/sync/yesterday-check`：源端 vs UDM，输出缺号清单 |
| 应收日切快照 | CLI `ar-daycut freeze\|recall\|dates` / `POST /api/v1/ops/ar-daycut/freeze` + `GET …/recall`：按日冻结余额可回溯 |
| 同步水位健康分 | CLI `sync-health` / `GET\|POST /api/v1/ops/sync/watermark-health`：延迟/缺口/死信 → 0–100 + 红黄绿 |

```bash
# 昨日核对（演示可指定 --biz-date；默认 Asia/Shanghai 昨天）
python -m zzgate yesterday-check --biz-date 2026-11-01 --format markdown
python scripts/yesterday_doc_check.py --biz-date 2026-11-02 --format json

# 应收日切：冻结 → 回溯
python -m zzgate ar-daycut freeze --as-of 2026-11-19
python -m zzgate ar-daycut recall --as-of 2026-11-19 --format markdown
python scripts/ar_daycut.py freeze --as-of 2026-11-19

# 水位健康分（绿≥80 黄≥60 红<60）
python -m zzgate sync-health --lag-seconds 120 --gap-count 0 --dead-letters 0
python scripts/sync_watermark_health.py --lag-seconds 4000 --gap-count 2 --format markdown
```

HMAC：`POST /api/v1/ops/sync/yesterday-check`、`GET|POST /api/v1/ops/sync/watermark-health`、`POST /api/v1/ops/ar-daycut/freeze`、`GET /api/v1/ops/ar-daycut/recall?as_of=`。

## 必做包 K · 权限与配额

进程内可测；旁路只读；无真实密钥。配置见 `config/settings.example.yaml`（`api.daily_quota` / `api.key_rotation_grace_hours`）。

| 能力 | 入口 |
|------|------|
| 只读角色 API 作用域 | `zzgate.core.scopes`；密钥绑 scopes；缺 scope → `code=1008` HTTP 403；`GET /api/v1/ops/scopes` |
| 租户配额与限流看板 | `GET /api/v1/ops/quota` → QPS / 分钟剩余 / 日调用 / 超限计数；日配额超限 `code=42901` |
| 密钥轮换双轨 | `POST /api/v1/ops/credentials/rotate`（新旧并存）；`GET …/rotations`（到期 tip）；`POST …/rotate/complete`（旧 Key 退役 `code=1009`） |

角色预设：`full`（`*`）/ `readonly`（全部 `*:read`）/ `catalog`（商品·库存·往来）/ `finance` / `ops`。演示只读钥默认 `catalog`。

```bash
# 作用域目录 + 当前密钥
# GET /api/v1/ops/scopes   （HMAC）

# 配额看板（默认当前租户；?tenant_id=all 看进程内全部）
# GET /api/v1/ops/quota

# 启动双轨轮换（grace_hours 默认 48；新 secret 仅返回一次）
# POST /api/v1/ops/credentials/rotate  body: {"grace_hours":48}
# GET  /api/v1/ops/credentials/rotations
# POST /api/v1/ops/credentials/rotate/complete  body: {"rotation_id":"rot_…"}
```

环境变量：`ZZ_RATE_LIMIT_PER_MINUTE`（默认 600）、`ZZ_DAILY_QUOTA`（默认 100000）。

## 必做包 L · 可观测与交付

进程内可测；旁路只读；无真实密钥。与包 B 审计并列：请求日志存 HTTP 结构化字段，按 `request_id` 检索导出。

| 能力 | 入口 |
|------|------|
| 结构化请求日志导出 | `zzgate.services.request_log`；`GET/POST /api/v1/ops/request-logs`（`/export`）；CLI `export-request-logs` |
| 同步失败摘要工单 | 死信聚合 → Markdown；`GET/POST /api/v1/ops/sync-failure-ticket`；CLI `sync-failure-ticket` |
| 字段口径变更 diff | `zzgate.services.schema_diff`；`GET/POST /api/v1/meta/schema/diff`；CLI `schema-diff`（对照 `examples/metric_schema_prev.json`） |
| 一键客户演示剧本 | 固定 5 步：seed → health → schema → dry-run → M0；CLI `demo-playbook` |

```bash
# 请求日志（离线可 --seed-demo；在线由中间件写入）
python -m zzgate export-request-logs --seed-demo --request-id demo-req-1 --format ndjson
python scripts/export_request_logs.py --request-id demo-req-1 --format csv

# 死信 → 运维工单 Markdown
python -m zzgate sync-failure-ticket --seed-demo --format markdown
python scripts/sync_failure_ticket.py --format json

# 口径 diff（旧快照 vs 当前）
python -m zzgate schema-diff --left examples/metric_schema_prev.json --format markdown
python scripts/schema_diff.py --format json

# 客户演示 5 步剧本
python -m zzgate demo-playbook --format text
python scripts/demo_playbook.py --out-pack examples/demo_tenant_pack.json --format json
```

HMAC：`GET /api/v1/ops/request-logs?request_id=`、`POST …/export`、`GET /api/v1/ops/sync-failure-ticket`、`POST /api/v1/meta/schema/diff`（body=旧 schema JSON）。

## 必做包 M · 客户现场可用性

现场断网/源端超时仍可只读；17:30 同步可查计划与跳过原因；到客户机一键体检。旁路只读；无真实密钥。

| 能力 | 入口 |
|------|------|
| 断网/超时降级只读缓存 | `zzgate.services.readonly_cache`；最近成功快照 + `stale`/`expired`；`POST /api/v1/ops/readonly-cache/fetch`；CLI `readonly-cache` |
| 同步窗口日历（17:30） | `zzgate.services.sync_window_calendar`；计划/实际/跳过原因；`GET /api/v1/ops/sync/calendar`；CLI `sync-calendar` |
| 客户侧连通性诊断 | DSN（不回显）/ HMAC / 映射 / 水位；`GET /api/v1/ops/connectivity-diag`；CLI `field-diagnose` |

```bash
# 降级缓存：灌快照 → 模拟源端超时仍返回（带 stale/expired）
python -m zzgate readonly-cache put --resource products
python -m zzgate readonly-cache fetch --simulate timeout
python scripts/readonly_cache_demo.py fetch --simulate offline

# 同步窗口日历（默认 cron 30 17 * * * · Asia/Shanghai）
python -m zzgate sync-calendar --from 2026-11-17 --to 2026-11-19 --format markdown
python -m zzgate sync-calendar --from 2026-11-18 --seed-skip sync.disabled
python scripts/sync_window_calendar.py --from 2026-11-19 --format json

# 现场一键体检（永不打印 DSN/密钥明文）
python -m zzgate field-diagnose --format text
python -m zzgate field-diagnose --lag-seconds 30 --gap-count 0 --format markdown
python scripts/field_diagnose.py --format json
```

HMAC：`GET|POST /api/v1/ops/readonly-cache/*`、`GET /api/v1/ops/sync/calendar`、`POST …/skip`、`GET|POST /api/v1/ops/connectivity-diag`。

## 必做包 N · 数据质量加深

UDM 内旁路只读扫描；无真实密钥；不写源 ERP。与包 C 健康评分、包 G 源端对账并列：本包专注 **分位口径 / 自洽完整性 / 主数据 diff 审计**。

| 能力 | 入口 |
|------|------|
| 金额分位一致性 | CLI `amount-consistency` / `POST /api/v1/ops/quality/amount-consistency`：fen ↔ 展示元、头行合计、float 残留 → 异常单号清单 |
| 重复单号 / 幽灵行 | CLI `udm-integrity` / `POST /api/v1/ops/quality/udm-integrity`：同键重复、跨日同号、无头幽灵行、无行孤儿头 |
| 主数据字段级审计 | CLI `master-data-audit` / `POST /api/v1/ops/quality/master-data-audit`：商品/往来字段 diff → 审计事件 `md.change` |

```bash
# 金额分位（演示快照含故意异常；exit 1 = 有异常单号）
python -m zzgate amount-consistency --format markdown
python scripts/amount_consistency.py --format json

# UDM 自洽：重复单号 + 幽灵行
python -m zzgate udm-integrity --format json
python scripts/udm_integrity.py --format markdown

# 主数据变更审计（写入进程内 audit sink）
python -m zzgate master-data-audit --entity md_product --format markdown
python scripts/master_data_audit.py --entity md_partner --format json
```

HMAC：`POST /api/v1/ops/quality/amount-consistency`、`…/udm-integrity`、`…/master-data-audit`（body 可 `{"use_demo":true}` 或自带 headers/lines / before/after）。

## 必做包 O · 产品化收口

进程内可测；旁路只读；无真实密钥。`config/profiles/{dev,demo,prod}.yaml` 仅非密钥参数。

| 能力 | 入口 |
|------|------|
| 多环境配置档案 | `zzgate.core.env_profile`；`config/profiles/`；CLI `env-profile list\|show`；`GET /api/v1/ops/env-profiles` |
| API 弃用头与兼容窗口 | `Deprecation` / `Sunset` / `Link`；默认 90 天；`/api/v1/legacy/*` 别名；`GET /api/v1/meta/deprecations` |
| 发布检查清单自动化 | pytest + 迁移链 + OpenAPI 漂移；CLI `release-check`；`GET\|POST /api/v1/ops/release-check` |
| 老板白话健康日报 | 水位/缺号/死信 → 一段中文；CLI `boss-health-daily`；`GET\|POST /api/v1/ops/boss-health-daily` |

```bash
# 环境档案（无密钥；ZZ_MASTER_KEY / ZZ_DB_URL / ZZ_GJP_DSN 仅环境变量）
python -m zzgate env-profile list
python -m zzgate env-profile show --env demo
ZZ_ENV=prod python -m zzgate env-profile show --env prod

# 弃用别名（响应带 Deprecation / Sunset；请改用正式路径）
curl -sSI http://127.0.0.1:8000/api/v1/legacy/health | grep -iE 'deprecation|sunset|link'
curl -sS http://127.0.0.1:8000/api/v1/meta/deprecations | python3 -m json.tool

# 发布门禁（合并前跑；漂移时先 export-openapi）
python -m zzgate release-check --format markdown
python -m zzgate release-check --skip-pytest   # 只跑迁移 + OpenAPI
python scripts/release_check.py --format json

# 老板白话日报（给郑总看的一段话）
python -m zzgate boss-health-daily --lag-seconds 120 --gap-count 0 --dead-letters 0
python -m zzgate boss-health-daily --lag-seconds 4000 --missing SO-001,SO-002 --dead-letters 12
python scripts/boss_health_daily.py --format json
```

HMAC：`GET /api/v1/ops/env-profiles`、`GET …/env-profiles/{dev|demo|prod}`、`GET|POST /api/v1/ops/release-check`、`GET|POST /api/v1/ops/boss-health-daily`。

## 必做包 Q · 查询与体验

旁路只读；无真实密钥；演示数据 `ar_aging_fixture.json` / `api_readonly_fixture.json`。

| 能力 | 入口 |
|------|------|
| 应收逾期分级列表 | `GET /api/v1/ar/overdue-grades`：`due_soon`（即将到期）/ `overdue`（已逾期）桶；复用账龄出库日口径 |
| 库存周转简易指标 | `GET /api/v1/stock/turnover`：`sold_qty` / `days_of_inventory` / `turnover_rate` |
| 单据附件元数据 | `GET /api/v1/orders/attachments`、`GET /api/v1/orders/{doc_ref}/attachments`：运单号 / 文件名；**无二进制** |

```bash
# 即将到期（示例：账期 10 天、前 5 天算临期）
# GET /api/v1/ar/overdue-grades?overdue_after_days=10&due_soon_days=5&grade=due_soon
# GET /api/v1/ar/overdue-grades?grade=overdue

# 库存周转（默认 30 天窗口；as_of 默认 fixture finance.as_of_date）
# GET /api/v1/stock/turnover?window_days=30&as_of=2026-11-19
# GET /api/v1/stock/turnover?sku_code=SKU-1001

# 附件元数据（仅 filename / waybill_no / size_bytes 等）
# GET /api/v1/orders/attachments?has_waybill=true
# GET /api/v1/orders/XS-20261110-001/attachments
```

## 必做包 S · 销售与库存决策

旁路只读；无真实密钥；演示数据 `api_readonly_fixture.json`（含 `safety_qty`）。

| 能力 | 入口 |
|------|------|
| 近 N 日畅销/滞销榜 | `GET /api/v1/sales/rank`：`hot`（净销量降序）/ `slow`（净销量升序，含零销有库存） |
| 安全库存缺口清单 | `GET /api/v1/stock/safety-gaps`：`qty_on_hand < safety_qty`；`qty_short`；不推 webhook |
| 可售库存预估 | `GET /api/v1/stock/available-estimate`：`qty_sellable = qty_on_hand − qty_reserved` |

```bash
# 近 30 日畅销 / 滞销（as_of 默认 fixture finance.as_of_date）
# GET /api/v1/sales/rank?window_days=30&as_of=2026-11-19&limit=10
# GET /api/v1/sales/rank?sku_code=SKU-1001

# 安全库存缺口（按仓明细 / 按 SKU 汇总）
# GET /api/v1/stock/safety-gaps?aggregate=warehouse
# GET /api/v1/stock/safety-gaps?aggregate=sku&default_safety_qty=50

# 可售预估（在库 − 占用；对拍源端 qty_available → drift）
# GET /api/v1/stock/available-estimate?aggregate=warehouse
# GET /api/v1/stock/available-estimate?aggregate=sku&sku_code=SKU-1001
```

HMAC：`GET /api/v1/sales/rank`、`GET /api/v1/stock/safety-gaps`、`GET /api/v1/stock/available-estimate`。

## 必做包 P · 同步可靠性

同租户同窗口防双跑；部分失败按实体 checkpoint 续传；源端随机 N 单字段级对拍。旁路只读；无真实密钥。

| 能力 | 入口 |
|------|------|
| 同步任务幂等锁 | `zzgate.services.sync_idempotent_lock`；每日同步默认持锁；CLI `sync-lock`；`POST /api/v1/ops/sync/idempotent-lock` |
| 部分失败续跑 | `zzgate.services.sync_resume`；按实体跳过已完成；CLI `sync-resume`；`GET|POST /api/v1/ops/sync/resume` |
| 源端采样对拍 | `zzgate.services.sync_sample_compare`；随机 N 单字段对比；CLI `sync-sample-compare`；`POST /api/v1/ops/sync/sample-compare` |

```bash
# 同窗口幂等锁（acquire → done；再 acquire 会拒绝）
python -m zzgate sync-lock reset
python -m zzgate sync-lock acquire
python -m zzgate sync-lock done
python scripts/sync_idempotent_lock.py status

# 多实体续跑（演示：先在 md_partner 失败，再续跑）
python -m zzgate sync-resume --fresh --fail-on md_partner
python -m zzgate sync-resume
python scripts/sync_resume.py --fresh

# 源端采样对拍（mock 灌库后字段级对比）
python -m zzgate sync-sample-compare --sample-size 3 --seed 42 --format markdown
python scripts/sync_sample_compare.py --sample-size 5 --format json
```

HMAC：`POST /api/v1/ops/sync/idempotent-lock`、`GET|POST /api/v1/ops/sync/resume`、`POST /api/v1/ops/sync/sample-compare`。

## 必做包 R · 运维体验

进程内可测；旁路只读；无真实密钥。维护期可静默 webhook，回滚前先开静默。

| 能力 | 入口 |
|------|------|
| 租户只读模拟登录探针 | 凭证→HMAC→health→受保护只读；CLI `login-probe`；`GET\|POST /api/v1/ops/login-probe` |
| 配置漂移检测 | 档案 YAML vs 运行时非密钥字段；CLI `config-drift`；`GET\|POST /api/v1/ops/config-drift` |
| 告警静默窗口 | 维护期抑制 webhook（`DeliveryStatus.silenced`）；CLI `silence-window`；`/api/v1/ops/alert-silence/*` |
| 变更回滚手册 | 最近 Alembic + 配置漂移 → Markdown；CLI `rollback-handbook`；`GET\|POST /api/v1/ops/rollback-handbook` |

```bash
# 鉴权链路冒烟（演示占位钥）
python -m zzgate login-probe --format text
python scripts/login_probe.py --format markdown

# 配置漂移（默认对照 config/settings.example.yaml）
python -m zzgate config-drift --format markdown
python scripts/config_drift.py --format json

# 静默窗口（维护期）
python -m zzgate silence-window set --starts 2026-11-19T10:00:00Z --ends 2026-11-19T12:00:00Z
python -m zzgate silence-window check
python -m zzgate silence-window clear --clear-all
python scripts/silence_window.py list

# 回滚手册（不自动执行 downgrade）
python -m zzgate rollback-handbook --format markdown
python scripts/rollback_handbook.py --limit 5 --out /tmp/zzgate-rollback.md
```

HMAC：`GET|POST /api/v1/ops/login-probe`、`…/config-drift`、`…/alert-silence`、`…/rollback-handbook`。

## 必做包 T · 财务可见性

旁路只读；无真实密钥；演示数据 `ar_aging_fixture.json` / `api_readonly_fixture.json`。金额单位分。

| 能力 | 入口 |
|------|------|
| 收款到账核对摘要 | `GET /api/v1/finance/payment-reconcile`：应收 vs 已收差异；`matched` / `shortfall` / `overpay` |
| 客户信用占用视图 | `GET /api/v1/finance/credit-occupation`：余额 + 账龄桶 + 额度占用率（万分比） |
| 月度毛利粗算 | `GET /api/v1/finance/monthly-gross-profit`：销售额 − 成本；缺成本不捏造，`gross_profit_fen` 可为 null |

```bash
# 收款核对（仅差额）
# GET /api/v1/finance/payment-reconcile?unmatched_only=true
# GET /api/v1/finance/payment-reconcile?status=shortfall&partner_code=C-001

# 信用占用（额度接近告警默认 80%）
# GET /api/v1/finance/credit-occupation
# GET /api/v1/finance/credit-occupation?over_limit_only=true&near_limit_bps=8000

# 月度毛利（可按年月过滤；粗算含缺成本行）
# GET /api/v1/finance/monthly-gross-profit?year=2026&month=11
```

Scope：`finance:read`（路径前缀 `/api/v1/finance`）。

## 必做包 U · 交付与合规

进程内可测；旁路只读；无真实密钥；保留清理默认 dry-run。

| 能力 | 入口 |
|------|------|
| 操作审计按人过滤导出 | `actor` 过滤；`GET/POST /api/v1/ops/audit`（`/export?actor=`）；CLI `export-audit-by-actor` |
| 租户数据导出包（脱敏 CSV zip） | `GET\|POST /api/v1/ops/tenant-export`；CLI `tenant-export` → zip（手机号脱敏） |
| SLA 达标看板 | 同步延迟 + API 可用性；`GET /api/v1/ops/sla-board`；CLI `sla-board` |
| 合规保留策略执行报告 | 清理预览结果；`GET /api/v1/ops/retention-report`；CLI `retention-report` |

```bash
# 按操作人导出审计（CSV / JSON）
python -m zzgate export-audit-by-actor --actor ops --seed-demo --format csv
python scripts/export_audit_by_actor.py --actor ops --format json

# 脱敏租户导出包
python -m zzgate tenant-export --out /tmp/tenant-export.zip
python scripts/tenant_export.py --out examples/tenant_export_desensitized.zip

# SLA 看板（延迟目标默认 3600s；可用性目标默认 99.5%）
python -m zzgate sla-board --sync-lag-seconds 120 --seed-demo --format markdown
python scripts/sla_board.py --format json

# 保留策略执行报告（默认预览不删）
python -m zzgate retention-report --format markdown
python scripts/retention_report.py --audit-days 180 --dead-letter-days 90
```

HMAC：`GET|POST /api/v1/ops/audit?actor=`、`…/tenant-export`、`…/sla-board`、`…/retention-report`。

## 必做包 V · 采购与供应

旁路只读；无真实密钥；演示数据 `purchase_fixture.json` / `ap_aging_fixture.json`。金额单位分。

| 能力 | 入口 |
|------|------|
| 采购未到货清单 | `GET /api/v1/purchase/undelivered`：订量 − 到货量 > 0 的 PO/行 |
| 供应商应付余额摘要 | `GET /api/v1/ap/balance-summary`：应付余额 + 账龄桶（镜像应收口径） |
| 到货验收差异只读 | `GET /api/v1/purchase/receipt-variance`：订量 vs 到货量 vs 验收量 |

```bash
# 未到货（可按供应商 / PO / SKU 过滤）
# GET /api/v1/purchase/undelivered?partner_code=S-001
# GET /api/v1/purchase/undelivered?po_no=PO-20261101-001

# 应付摘要（仅逾期 / 账龄桶）
# GET /api/v1/ap/balance-summary?overdue_only=true
# GET /api/v1/ap/balance-summary?aging_bucket=b31_60

# 验收差异（短到 / 超到 / 验收扣减）
# GET /api/v1/purchase/receipt-variance?status=short
# GET /api/v1/purchase/receipt-variance?include_matched=true
```

Scope：`orders:read`（`/api/v1/purchase`）、`balance:read`（`/api/v1/ap`）。

## 必做包 W · 客户与履约

旁路只读；无真实密钥；演示数据 `api_readonly_fixture.json`（含 contacts / ship_addresses / 当日 draft·confirmed 单）。金额单位分；手机号脱敏。

| 能力 | 入口 |
|------|------|
| 客户档案联系人/收货地址 | `GET /api/v1/partners/profiles`；`GET /api/v1/partners/{ref}/profile` |
| 销售退货列表与金额汇总 | `GET /api/v1/sales/returns`：`summary.total_amount_fen` + `by_partner` |
| 当日待发货/待开单队列 | `GET /api/v1/fulfillment/today-queue`：`pending_bill` / `pending_ship` |

```bash
# 客户档案（默认仅 customer；手机号脱敏）
# GET /api/v1/partners/profiles
# GET /api/v1/partners/profiles?partner_code=C-001&q=演示
# GET /api/v1/partners/C-001/profile

# 销退列表（可按客户/日期；summary 按过滤全量汇总）
# GET /api/v1/sales/returns
# GET /api/v1/sales/returns?partner_code=C-002&date_from=2026-11-01&date_to=2026-11-30

# 当日履约工作台（as_of 默认 finance.as_of_date）
# GET /api/v1/fulfillment/today-queue?as_of=2026-11-19
# GET /api/v1/fulfillment/today-queue?queue=pending_bill
# GET /api/v1/fulfillment/today-queue?queue=pending_ship&partner_code=C-002
```

Scope：`partners:read`（档案）、`summary:read`（销退，路径 `/api/v1/sales`）、`orders:read`（履约队列）。

## 必做包 X · 日同步与经营简报底座

进程内可测；旁路只读；演示种子只写演示库（prod / 非 demo 库名一律拒绝）；无真实密钥。

| 能力 | 入口 |
|------|------|
| 17:30 日同步水位看板（各实体 last_ok / lag / 失败原因） | `GET /api/v1/ops/sync/daily-board`；CLI `sync-daily-board` |
| 经营日报数据包（销售额/收款/库存告警） | `GET /api/v1/ops/biz-daily-pack`；CLI `biz-daily-pack` |
| Webhook 失败回放队列 | `GET /api/v1/ops/webhooks/failures`；`POST …/deliveries/{id}/replay` |
| 演示租户一键刷新种子 | `POST /api/v1/ops/demo/refresh-seed`；CLI `refresh-demo-seed` |

```bash
# 实体水位看板（默认期望槽 Asia/Shanghai 17:30）
python -m zzgate sync-daily-board --tenant t1
python scripts/sync_daily_board.py --tenant t1

# 经营日报数据包（供推送 / L3）
python -m zzgate biz-daily-pack --tenant t1 --seed-demo --date 2026-11-18
python scripts/biz_daily_pack.py --tenant t1 --seed-demo

# 演示种子刷新（只写演示仓 + JSON；ZZ_ENV=prod 拒绝）
python -m zzgate refresh-demo-seed --out examples/demo_tenant_pack.json --env demo
python scripts/refresh_demo_seed.py --env demo
```

HMAC：`GET /api/v1/ops/sync/daily-board`、`GET /api/v1/ops/biz-daily-pack`、`GET /api/v1/ops/webhooks/failures`、`POST /api/v1/ops/webhooks/deliveries/{id}/replay`、`POST /api/v1/ops/demo/refresh-seed`。

## 必做包 Y · 资金与多仓

旁路只读；无真实密钥；演示数据 `cash_accounts_fixture.json` / `api_readonly_fixture.json` / `transfer_fixture.json`。金额单位分。

| 能力 | 入口 |
|------|------|
| 资金账户余额（现金/银行分账户） | `GET /api/v1/finance/accounts`：`cash` / `bank`；`summary.total_fen` |
| 多仓库存分布（SKU×仓结存） | `GET /api/v1/stock/distribution`：扁平行；异于 `/stock/summary` 跨仓合计 |
| 调拨在途清单（发出未收） | `GET /api/v1/stock/transfers/in-transit`：`open_qty = shipped − received` |

```bash
# 资金账户（默认可启用；可按类型过滤）
# GET /api/v1/finance/accounts
# GET /api/v1/finance/accounts?account_type=cash
# GET /api/v1/finance/accounts?account_type=bank&account_code=BANK-01

# 多仓库存分布（SKU×仓）
# GET /api/v1/stock/distribution
# GET /api/v1/stock/distribution?sku_code=SKU-1001&warehouse_code=WH-EAST

# 调拨在途（发出未收）
# GET /api/v1/stock/transfers/in-transit
# GET /api/v1/stock/transfers/in-transit?warehouse_from=WH-MAIN&sku_code=SKU-1001
```

Scope：`finance:read`（账户）、`stock:read`（分布 / 在途）。

## 必做包 Z · 价目与盘点

旁路只读；无真实密钥；演示数据 `api_readonly_fixture.json`（价目）/ `stocktake_fixture.json` / `lot_expiry_fixture.json`。金额单位分。

| 能力 | 入口 |
|------|------|
| 客户价目/最近成交价 | `GET /api/v1/partners/price-list`；`GET /api/v1/partners/{ref}/price-list` |
| 盘点差异清单（账面 vs 实盘） | `GET /api/v1/stock/stocktake-variance`：`qty_variance` / shortage·surplus |
| 批次/效期临期预警 | `GET /api/v1/stock/lot-expiry-alerts`：**无批次时空列表不报错** |

```bash
# 客户价目 + 最近成交（已过账 sale_out；可按客户/SKU）
# GET /api/v1/partners/price-list
# GET /api/v1/partners/price-list?partner_code=C-001&only_with_deal=true
# GET /api/v1/partners/C-001/price-list?sku_code=SKU-1001

# 盘点差异（默认不含账实相符；可按仓/状态）
# GET /api/v1/stock/stocktake-variance
# GET /api/v1/stock/stocktake-variance?status=shortage
# GET /api/v1/stock/stocktake-variance?include_matched=true

# 临期预警（默认读 store.lots；无批次 → items=[]；演示样例加 use_demo_lots=true）
# GET /api/v1/stock/lot-expiry-alerts
# GET /api/v1/stock/lot-expiry-alerts?use_demo_lots=true&as_of=2026-11-19
# GET /api/v1/stock/lot-expiry-alerts?use_demo_lots=true&within_days=30&critical_days=7
```

Scope：`partners:read`（价目）、`stock:read`（盘点差异 / 临期预警）。

## 必做包 AA · 人效与接入体验

进程内可测；旁路只读；无真实密钥。业务员字段见 `api_readonly_fixture.json` 的 `staff_code` / `staff_name`。

| 能力 | 入口 |
|------|------|
| 业务员销售排行（日/月，金额与单量） | `GET /api/v1/sales/staff-rank`；CLI `staff-sales-rank` |
| 租户接入健康检查（密钥/同步/webhook） | `GET /api/v1/ops/onboarding-health`；CLI `onboarding-health` |
| API 用量日报（调用量 + 配额预警） | `GET /api/v1/ops/usage-daily`；CLI `usage-daily` |
| 移动端经营首页包（销/收/欠/库存告警） | `GET /api/v1/mobile/home-card`；CLI `mobile-home-card` |

```bash
# 业务员排行（日/月）
python -m zzgate staff-sales-rank --period month --as-of 2026-11-19
python scripts/staff_sales_rank.py --period day --as-of 2026-11-10

# 接入健康三件套
python -m zzgate onboarding-health --tenant t1
python scripts/onboarding_health.py --tenant t1

# 用量日报（warn≥70% / critical≥90%）
python -m zzgate usage-daily --tenant all
python scripts/usage_daily.py --tenant all

# 移动端一张卡
python -m zzgate mobile-home-card --as-of 2026-11-10
python scripts/mobile_home_card.py --as-of 2026-11-10
```

HMAC：`GET /api/v1/sales/staff-rank`、`GET /api/v1/ops/onboarding-health`、`GET /api/v1/ops/usage-daily`、`GET /api/v1/mobile/home-card`。

## 必做包 AB · 复制同步与降本可见

进程内可测；旁路只读；无真实密钥；金额按分。席位报告为**估算**（可配置单价/席位数），不假装已对接 ERP 计费 API。

| 能力 | 入口 |
|------|------|
| ERP 席位降本估算（原 N 席 vs 一线 1–3 录入 + 泽众监管） | `GET /api/v1/ops/seat-savings`；CLI `seat-savings` |
| 全量复制同步覆盖率（单据类型 × 日期缺口） | `GET /api/v1/sync/copy-coverage`；CLI `copy-coverage` |
| 复制库与源端抽样对拍一键报告（金额/单号） | `GET /api/v1/sync/sample-reconcile`；CLI `sample-reconcile` |

```bash
# 席位降本估算（演示默认 50 席 → 2 录入席 + 泽众年费）
python -m zzgate seat-savings --original-seats 50 --frontline-seats 2
python scripts/seat_savings.py --original-seats 50 --frontline-seats 2

# 复制覆盖率（单据类型 × 业务日）
python -m zzgate copy-coverage --from 2026-11-01 --to 2026-11-07
python scripts/copy_coverage.py --from 2026-11-01 --to 2026-11-07

# 抽样对拍（单号 + 金额分）
python -m zzgate sample-reconcile --sample-size 4 --seed 1
python scripts/sample_reconcile.py --sample-size 4 --format markdown
```

HMAC：`GET /api/v1/ops/seat-savings`、`GET /api/v1/sync/copy-coverage`、`GET /api/v1/sync/sample-reconcile`。Scope：`ops:read`。

## 必做包 AC · 监管账号与 AI 隔离

泽众侧无限监管账号（只监管、不录入）+ AI 禁止写原库护栏 + Stage-1 自然语言查数 Demo（只打复制库）。无真实 LLM 密钥；旁路只读源 ERP。

| 能力 | 入口 |
|------|------|
| 监管角色账号模型 | `GET\|POST /api/v1/auth/supervise-accounts`（POST 仅泽众侧元数据） |
| AI 调用审计 + 禁止写原库自检 | `GET /api/v1/ai/guardrail-check`；`GET /api/v1/ai/audit` |
| 自然语言查数 Demo（Stage-1） | `POST /api/v1/ai/nl-query-demo`（mock 路由 → 白名单只读 API） |

```bash
# 开一个监管账号（不增加 ERP 录入席）
# POST /api/v1/auth/supervise-accounts
# {"login":"boss.zhang","display_name":"张总","role":"boss"}

# 护栏自检（写语句/原库表必须被拒；白名单视图可通过）
# GET /api/v1/ai/guardrail-check
# GET /api/v1/ai/audit?limit=20

# NL 查数（库存 / 欠款 / 经营摘要；改库存/删单会被拒）
# POST /api/v1/ai/nl-query-demo  {"question":"SKU-1001 还剩多少"}
# POST /api/v1/ai/nl-query-demo  {"question":"谁欠款最多"}
# POST /api/v1/ai/nl-query-demo  {"question":"本月销收大概怎样"}
```

HMAC：`GET|POST /api/v1/auth/supervise-accounts`、`GET /api/v1/ai/guardrail-check`、`GET /api/v1/ai/audit`、`POST /api/v1/ai/nl-query-demo`。  
Scope：`ops:read`/`ops:admin`（监管账号）、`summary:read`（AI 入口）。

## 必做包 AD · 经营可见与工厂前端

进程内可测；旁路只读；工厂数据来自 `api_readonly_fixture.json` 的 `work_orders` / `kitting_requirements`；席位降本为可配置估算字段（非 ERP 计费 API）。

| 能力 | 入口 |
|------|------|
| 工厂工序卡只读清单（现场工序状态） | `GET /api/v1/factory/work-orders`；CLI `factory-work-orders` |
| 齐套缺口只读视图（物料齐套） | `GET /api/v1/factory/kitting-gaps`；CLI `factory-kitting-gaps` |
| 老板一页经营日报（销/收/欠/库存告警 + 席位降本摘要） | `GET /api/v1/reports/boss-daily`；CLI `boss-daily` |
| 监管端权限模板（老板/运营/仓管只读套装） | `GET /api/v1/auth/supervise-templates`；CLI `supervise-templates` |

```bash
# 工序卡（可按 status / workshop / sku 过滤）
python -m zzgate factory-work-orders --status in_progress
python scripts/factory_work_orders.py --workshop 一车间

# 齐套缺口（short_only=仅缺料）
python -m zzgate factory-kitting-gaps --short-only
python scripts/factory_kitting_gaps.py --wo WO-20261119-001

# 老板一页日报（席位参数可调）
python -m zzgate boss-daily --as-of 2026-11-10 --erp-seats-before 50 --erp-entry-seats 3
python scripts/boss_daily.py --as-of 2026-11-10

# 监管只读套装模板
python -m zzgate supervise-templates
python scripts/supervise_templates.py --template boss
```

HMAC：`GET /api/v1/factory/work-orders`、`GET /api/v1/factory/kitting-gaps`、`GET /api/v1/reports/boss-daily`、`GET /api/v1/auth/supervise-templates`。

## 必做包 AE · 找数据三件套（精髓 #1–3）

进程内可测；ERP 侧旁路只读；考勤/薪资只写泽众侧；双源汇合每行带 `source`/`caliber` 不串口径。对齐产品精髓「找数据」。

| 能力 | 入口 |
|------|------|
| ERP 复制覆盖与水位可见（缺口 + 水位 + 失败可补跑） | `GET /api/v1/sync/watermark`；`GET /api/v1/sync/copy-coverage?include_watermark=true`；CLI `sync-watermark` / `copy-coverage --include-watermark` |
| 泽众自有录入（考勤·薪资） | `POST/GET /api/v1/native/attendance`、`/api/v1/native/payroll`；CLI `native-attendance` / `native-payroll` |
| 双源汇合统一口径 | `GET /api/v1/ops/unified-view`；CLI `unified-view` |

```bash
# 水位 + 可补跑
python -m zzgate sync-watermark --tenant t1
python scripts/sync_watermark.py --tenant t1
python -m zzgate copy-coverage --from 2026-11-01 --to 2026-11-07 --include-watermark

# 泽众自有考勤 / 薪资（不写原 ERP）
python -m zzgate native-attendance --staff-code E001 --staff-name 张三 --biz-date 2026-11-20
python -m zzgate native-payroll --staff-code E001 --staff-name 张三 --period 2026-11 --amount-fen 850000
python scripts/native_attendance.py --list
python scripts/native_payroll.py --list --period 2026-11

# 双源一张表
python -m zzgate unified-view --biz-date 2026-11-10
python scripts/unified_ops_view.py --source zezong_native
```

HMAC：`GET /api/v1/sync/watermark`、`GET|POST /api/v1/native/attendance`、`GET|POST /api/v1/native/payroll`、`GET /api/v1/ops/unified-view`。  
Scope：`/api/v1/sync` → `ops:read`；`/api/v1/native` → `ops:read`（POST → `ops:admin`）；`/api/v1/ops` → `ops:read`。

## 必做包 AF · 找方向三件套（精髓 #5–7）

进程内可测；只读复制库 + 泽众自有录入；按紧急度降序；选择只记泽众侧。**禁止写原 ERP**。对齐产品精髓「找方向」。

| 能力 | 入口 |
|------|------|
| 问题点挖掘与紧急度排序 | `GET /api/v1/ai/issues`；CLI `issues` |
| 最严重项老板提醒 | `GET /api/v1/ai/top-issue`；CLI `top-issue` |
| 「自动处理 / 优先第几项」选择 | `POST /api/v1/ai/issue-choice`（`auto` \| `priority_n`）；CLI `issue-choice` |

```bash
# 问题清单（urgency desc）
python -m zzgate issues --tenant t1
python scripts/issue_miner.py --tenant t1

# 今天最严重一项
python -m zzgate top-issue --tenant t1
python scripts/top_issue.py

# 老板选择（只记泽众；不写原 ERP）
python -m zzgate issue-choice --mode auto
python -m zzgate issue-choice --mode priority_n --priority 2
python scripts/issue_choice.py --mode priority_n --priority 1
```

HMAC：`GET /api/v1/ai/issues`、`GET /api/v1/ai/top-issue`、`POST /api/v1/ai/issue-choice`。  
Scope：`/api/v1/ai` → `summary:read`。

## 必做包 AG · 消灭问题护栏（精髓 #9–10）

进程内可测；按选定问题点生成改造步骤（有负责人、有完成定义）；执行只落泽众任务/通知/清单/审计。**禁止写原 ERP**。对齐产品精髓「消灭问题」。

| 能力 | 入口 |
|------|------|
| 泽众侧改造计划生成 | `POST /api/v1/ai/remediation-plan`；CLI `remediation-plan` |
| 改造只写泽众、禁写原 ERP | 计划执行落泽众任务/审计；`GET /api/v1/ai/remediation-guard` 自检 |

```bash
# 按紧急度第 1 项生成并落泽众任务（不写原 ERP）
python -m zzgate remediation-plan --priority 1
python -m zzgate remediation-plan --choice-id ch_xxx --no-execute
python scripts/remediation_plan.py --priority 1

# 红线自检：审计无原库写入
python -m zzgate remediation-guard --tenant t1
python scripts/remediation_guard.py
```

HMAC：`POST /api/v1/ai/remediation-plan`、`GET /api/v1/ai/remediation-guard`。  
Scope：`/api/v1/ai` → `summary:read`。

## 必做包 AH · 同步日报与证据闭环（精髓 #4 + #8）

进程内可测；同步健康日报白话推送失败当天可见；一键补跑；问题点挂单据/指标证据可对拍。旁路只读；**禁止写原 ERP**。

| 能力 | 入口 |
|------|------|
| 同步健康日报与补跑入口 | `GET /api/v1/sync/health-daily`；`POST /api/v1/sync/resume`；CLI `sync-health-daily` / `sync-resume` |
| 问题证据链可对拍 | `GET /api/v1/ai/issues/{id}/evidence`；CLI `issue-evidence` |

```bash
# 同步健康日报（白话 + 一键补跑 CTA）
python -m zzgate sync-health-daily --tenant t1
python scripts/sync_health_daily.py --tenant t1

# 一键补跑（旁路只读复制）
python -m zzgate sync-resume --format json
# 或 HMAC：POST /api/v1/sync/resume

# 问题证据链
python -m zzgate issue-evidence --issue-id iss_demo_ar_worst
python scripts/issue_evidence.py --issue-id iss_demo_ar_worst
```

HMAC：`GET /api/v1/sync/health-daily`、`POST /api/v1/sync/resume`、`GET /api/v1/ai/issues/{id}/evidence`。  
Scope：`/api/v1/sync` → `ops:read`（POST → `ops:admin`）；`/api/v1/ai` → `summary:read`。

## 必做包 AI · 执行闭环与人审闸门（精髓 #11 + #12）

> 包代码名 **AI** = **执行闭环**（不是产品「泽众AI」）。进程内可测；只写泽众侧。

| 能力 | 入口 |
|------|------|
| 执行进度与闭环回写 | `GET/PATCH /api/v1/ai/remediation/{id}`；任务 `PATCH .../tasks/{task_id}`；CLI `remediation-status` |
| 自动处理人审闸门 | `services/auto_gate.py`；`GET /api/v1/ai/auto-gate`；CLI `auto-gate` |

状态机：`draft → executing → landed → in_progress → pending_confirm → resolved`（可 `cancelled` 撤回）。  
闸门：紧急度≥80 或应收/财务类 → `needs_confirm`；低/中风险 → `auto_ok` 且可撤回。**禁止写原 ERP**。

```bash
# 查进度 / 回写状态（只写泽众）
python -m zzgate remediation-status --plan-id rp_xxx
python -m zzgate remediation-status --plan-id rp_xxx --set-status pending_confirm --note 人审
python scripts/remediation_status.py --plan-id rp_xxx --set-status resolved

# 人审闸门规则 + 判定
python -m zzgate auto-gate --priority 1
python -m zzgate auto-gate --urgency 90 --category ar_overdue
python scripts/auto_gate.py --urgency 40 --category attendance_anomaly
```

HMAC：`GET/PATCH /api/v1/ai/remediation/{id}`、`PATCH .../tasks/{task_id}`、`GET /api/v1/ai/auto-gate`。  
Scope：`/api/v1/ai` → `summary:read`。

### 数据健康报告 / 演示样例包（必做包 C）

```bash
# CLI（脱敏 JSON / Markdown）
python -m zzgate data-health --format json
python -m zzgate data-health --format markdown
python scripts/data_health_report.py --format json

# 生成演示租户样例包（无真实客户信息）
python -m zzgate seed-demo --out examples/demo_tenant_pack.json
python scripts/seed_demo_tenant.py

# HTTP（免鉴权演示）
curl -sS http://127.0.0.1:8000/api/v1/data-health | python3 -m json.tool
curl -sS 'http://127.0.0.1:8000/api/v1/data-health?format=markdown'
# 需 HMAC：GET /api/v1/data-health/auth
```

评分维度：空值率、解析失败（死信/清洗拒绝）、负库存、单据勾稽。报告不含手机号明文 / 密钥 / 连接串。

### 限流 / 幂等 / 审计（Sprint 3.1 增量）

- 限流：鉴权通过后按租户滑动窗口计数，默认 **600 次/分钟**（`ZZ_RATE_LIMIT_PER_MINUTE`）；超限 `code=42900` HTTP 429
- 日配额：默认 **100000 次/天**（`ZZ_DAILY_QUOTA`）；超限 `code=42901`
- scopes：路径按资源要求 `*:read` / `ops:admin`；缺权 `code=1008`
- 幂等：写方法可带 `Idempotency-Key`（进程内缓存骨架；持久化 TODO）
- 审计：受保护 `/api/v1/*` 调用写入内存 sink 事件 **`api.call`**（库表见 `db/sql/006_audit_api_call.sql`）


## 测试

```bash
cd zzgate && pytest -q
```

- 无 Postgres：单元测仍通过；`@pytest.mark.postgres` 会 skip
- 有 Postgres：`pytest -q -m postgres`
- 核心 API / HMAC：`pytest -q tests/unit/test_core_apis.py tests/unit/test_auth_hmac.py`
- 限流 / 幂等 / 审计：`pytest -q tests/unit/test_gateway_extras.py`
- 运维闭环：`pytest -q tests/unit/test_webhook.py tests/unit/test_dead_letters_api.py tests/unit/test_audit.py tests/unit/test_ops_report.py`
- 必做包 D：`pytest -q tests/unit/test_package_d_queries.py`
- 预警与日报（包 E）：`pytest -q tests/unit/test_stock_low.py tests/unit/test_biz_daily.py tests/unit/test_sync_status_board.py`
- 交付运维（包 F）：`pytest -q tests/unit/test_credential_revoke.py tests/unit/test_mapping_wizard.py tests/unit/test_backup_drill.py tests/unit/test_m0_checklist.py`
- 接入与对账（包 G）：`pytest -q tests/unit/test_package_g.py`
- 稳态运行（包 H）：`pytest -q tests/unit/test_circuit_breaker.py tests/unit/test_retention_cleanup.py tests/unit/test_metrics.py`
- 集成友好（包 I）：`pytest -q tests/unit/test_package_i_integrate.py`
- 对账与日切（包 J）：`pytest -q tests/unit/test_package_j_daycut.py`
- 权限与配额（包 K）：`pytest -q tests/unit/test_package_k_auth.py`
- 可观测与交付（包 L）：`pytest -q tests/unit/test_package_l_observe.py`
- 客户现场可用性（包 M）：`pytest -q tests/unit/test_package_m_field.py`
- 数据质量加深（包 N）：`pytest -q tests/unit/test_package_n_quality.py`
- 产品化收口（包 O）：`pytest -q tests/unit/test_package_o_product.py`
- 同步可靠性（包 P）：`pytest -q tests/unit/test_package_p_sync.py`
- 查询与体验（包 Q）：`pytest -q tests/unit/test_package_q_query.py`
- 运维体验（包 R）：`pytest -q tests/unit/test_package_r_ops.py`
- 销售与库存决策（包 S）：`pytest -q tests/unit/test_package_s_sales.py`
- 财务可见性（包 T）：`pytest -q tests/unit/test_package_t_finance.py`
- 交付与合规（包 U）：`pytest -q tests/unit/test_package_u_compliance.py`
- 采购与供应（包 V）：`pytest -q tests/unit/test_package_v_purchase.py`
- 客户与履约（包 W）：`pytest -q tests/unit/test_package_w_fulfill.py`
- 日同步与经营简报底座（包 X）：`pytest -q tests/unit/test_package_x_daily.py`
- 资金与多仓（包 Y）：`pytest -q tests/unit/test_package_y_cash_wh.py`
- 价目与盘点（包 Z）：`pytest -q tests/unit/test_package_z_price_stock.py`
- 人效与接入体验（包 AA）：`pytest -q tests/unit/test_package_aa_ops_ux.py`
- 复制同步与降本可见（包 AB）：`pytest -q tests/unit/test_package_ab_sync_cost.py`
- 监管账号与 AI 隔离（包 AC）：`pytest -q tests/unit/test_package_ac_supervise_ai.py`
- 经营可见与工厂前端（包 AD）：`pytest -q tests/unit/test_package_ad_factory_ops.py`
- 找数据三件套（包 AE）：`pytest -q tests/unit/test_package_ae_find_data.py`
- 找方向三件套（包 AF）：`pytest -q tests/unit/test_package_af_find_direction.py`
- 消灭问题护栏（包 AG）：`pytest -q tests/unit/test_package_ag_kill_issues.py`
- 同步日报与证据闭环（包 AH）：`pytest -q tests/unit/test_package_ah_sync_evidence.py`
- 执行闭环与人审闸门（包 AI）：`pytest -q tests/unit/test_package_ai_close_gate.py`
- 安全：`pytest -q tests/security/`（跨租户越权 + SQL 护栏）

## 下次加接口改哪些文件（维护地图）

1. `src/zzgate/api/v1/<name>.py` — 新路由（请求/响应用 `ok_response`；业务接口加 `HmacAuth`）
2. `src/zzgate/api/v1/__init__.py` — `include_router`
3. `src/zzgate/api/deps.py` — 运维闭环进程内依赖（死信/审计/请求日志/Webhook/日报）
4. `src/zzgate/services/<name>.py` 或 `readonly_data.py` — 业务逻辑 / fixture 视图
5. `src/zzgate/clients/` — 小程序/外部 HMAC 客户端封装（可选）
6. `src/zzgate/services/metric_schema.py` — 口径变更时 **bump `METRIC_SCHEMA_VERSION`** 并更新 `ENDPOINTS`；用 `schema_diff` / `examples/metric_schema_prev.json` 对拍
7. `src/zzgate/core/credential_revoke.py` — 凭证吊销；鉴权在 `api/auth.py` 查撤销集
8. `src/zzgate/services/tenant_provision.py` — 一键开通；`api/v1/tenants.py`；鉴权兼查开通钥
9. `src/zzgate/services/sync_reconcile.py` / `sync_dry_run.py` — 对账与预演；`api/v1/sync_ops.py`
10. `src/zzgate/adapters/circuit_breaker.py` — 管家婆熔断；开闸钩子 `sync.failed`
11. `src/zzgate/services/retention_cleanup.py` / `services/metrics.py` — 保留期清理 / Prometheus 指标
12. `src/zzgate/core/scopes.py` — 资源 scopes / 角色预设；路径门闸在 `api/auth.py`（包 K）
13. `src/zzgate/core/key_rotation.py` — 双轨轮换；`api/v1/credentials.py` rotate 端点（包 K）
14. `src/zzgate/api/rate_limit.py` + `services/quota_board.py` — 分钟限流 / 日配额 / 看板（包 K）
15. `services/yesterday_doc_check.py` / `ar_daycut.py` / `sync_watermark_health.py` — 包 J；`api/v1/sync_ops.py` + `ar_daycut.py`
16. `db/sql/010_ar_daycut.sql` — 日切冻结列与 `ar_daycut_run`
17. `src/zzgate/services/request_log.py` / `api/v1/request_logs.py` — 结构化请求日志；中间件写入（包 L）
18. `src/zzgate/services/sync_failure_ticket.py` — 死信聚合工单 Markdown（包 L）
19. `src/zzgate/services/demo_playbook.py` — 客户演示固定 5 步 CLI（包 L）
20. `src/zzgate/services/readonly_cache.py` / `api/v1/readonly_cache.py` — 断网/超时降级只读缓存（包 M）
21. `src/zzgate/services/sync_window_calendar.py` / `api/v1/sync_calendar.py` — 17:30 同步窗口日历（包 M）
22. `src/zzgate/services/connectivity_diag.py` / `api/v1/connectivity_diag.py` — 现场 DSN/HMAC/映射/水位体检（包 M）
23. `src/zzgate/services/amount_consistency.py` / `udm_integrity.py` / `master_data_audit.py` — 包 N；`api/v1/data_quality.py`
24. `services/audit.py` — 主数据变更事件类型 `md.change`（包 N）
25. `src/zzgate/core/env_profile.py` + `config/profiles/*.yaml` — 多环境档案；无密钥明文（包 O）
26. `src/zzgate/api/deprecation.py` + `api/v1/legacy.py` — 弃用头 / 兼容窗口别名（包 O）
27. `src/zzgate/services/release_checklist.py` — 发布门禁；改接口后先 `export-openapi` 再 `release-check`（包 O）
28. `src/zzgate/services/boss_health_daily.py` — 老板白话日报模板（包 O）
29. `src/zzgate/services/sync_idempotent_lock.py` — 同租户同窗口幂等锁；`daily_sync` 默认接入（包 P）
30. `src/zzgate/services/sync_resume.py` — 多实体 checkpoint 续跑（包 P）
31. `src/zzgate/services/sync_sample_compare.py` — 源端随机 N 单字段对拍（包 P）
32. `api/v1/sync_ops.py` — `/idempotent-lock` `/resume` `/sample-compare`（包 P）
33. `src/zzgate/services/ar_overdue_grades.py` / `api/v1/ar_overdue_grades.py` — 包 Q 逾期分级
34. `src/zzgate/services/stock_turnover.py` — 包 Q 周转；挂在 `api/v1/stock.py` `/turnover`
35. `src/zzgate/services/doc_attachments.py` — 包 Q 附件元数据；挂在 `api/v1/orders.py`
36. `src/zzgate/services/login_probe.py` / `api/v1/login_probe.py` — 鉴权链路冒烟（包 R）
37. `src/zzgate/services/config_drift.py` / `api/v1/config_drift.py` — 配置漂移（包 R）
38. `src/zzgate/services/alert_silence.py` + `webhook.py` SILENCED — 维护期静默（包 R）
39. `src/zzgate/services/rollback_handbook.py` / `api/v1/rollback_handbook.py` — 回滚手册（包 R）
40. `src/zzgate/api/deps.py` — `OpsRuntime.silence` 与 webhook 共用静默库（包 R）
41. `src/zzgate/services/sales_rank.py` / `api/v1/sales_rank.py` — 近 N 日畅销/滞销榜（包 S）
42. `src/zzgate/services/safety_stock_gaps.py` — 安全库存缺口清单；挂在 `api/v1/stock.py` `/safety-gaps`（包 S）
43. `src/zzgate/services/available_stock.py` — 可售预估（在库−占用）；挂在 `api/v1/stock.py` `/available-estimate`（包 S）
44. `src/zzgate/services/payment_reconcile.py` / `api/v1/payment_reconcile.py` — 收款核对摘要（包 T）
45. `src/zzgate/services/credit_occupation.py` / `api/v1/credit_occupation.py` — 信用占用视图（包 T）
46. `src/zzgate/services/monthly_gross_profit.py` / `api/v1/monthly_gross_profit.py` — 月度毛利粗算（包 T）
47. `src/zzgate/services/audit.py` + `api/v1/audit.py` — 按人（actor）过滤导出（包 U）
48. `src/zzgate/services/tenant_export.py` / `api/v1/tenant_export.py` — 脱敏 CSV zip（包 U）
49. `src/zzgate/services/sla_board.py` / `api/v1/sla_board.py` — SLA 达标看板（包 U）
50. `src/zzgate/services/retention_report.py` / `api/v1/retention_report.py` — 保留策略执行报告（包 U）
51. `src/zzgate/services/purchase_undelivered.py` / `api/v1/purchase_undelivered.py` — 采购未到货清单（包 V）
52. `src/zzgate/services/ap_balance_summary.py` / `api/v1/ap_balance_summary.py` — 供应商应付余额摘要（包 V）
53. `src/zzgate/services/receipt_variance.py` / `api/v1/receipt_variance.py` — 到货验收差异（包 V）
54. `examples/purchase_fixture.json` / `examples/ap_aging_fixture.json` — 采购 / 应付演示样例（包 V）
55. `src/zzgate/services/partner_profile.py` / `api/v1/partner_profile.py` — 客户档案联系人/收货地址（包 W）
56. `src/zzgate/services/sales_returns.py` / `api/v1/sales_returns.py` — 销退列表与金额汇总（包 W）
57. `src/zzgate/services/fulfillment_queue.py` / `api/v1/fulfillment_queue.py` — 当日待发货/待开单队列（包 W）
58. `src/zzgate/services/sync_daily_board.py` — 17:30 实体水位看板；`api/v1/sync_ops.py` `/daily-board`（包 X）
59. `src/zzgate/services/biz_daily_pack.py` / `api/v1/biz_daily_pack.py` — 经营日报数据包（包 X）
60. `services/webhook.py` `list_failures`/`replay` + `api/v1/webhooks.py` `/failures` `/deliveries/{id}/replay`（包 X）
61. `src/zzgate/services/demo_seed_refresh.py` / `api/v1/demo_seed.py` — 演示种子一键刷新；生产隔离（包 X）
62. `src/zzgate/services/cash_accounts.py` / `api/v1/cash_accounts.py` — 资金账户余额（包 Y）
63. `src/zzgate/services/stock_distribution.py` — 多仓库存分布；挂在 `api/v1/stock.py` `/distribution`（包 Y）
64. `src/zzgate/services/transfer_in_transit.py` / `api/v1/transfer_in_transit.py` — 调拨在途清单（包 Y）
65. `examples/cash_accounts_fixture.json` / `examples/transfer_fixture.json` — 资金账户 / 调拨演示样例（包 Y）
66. `src/zzgate/services/customer_prices.py` / `api/v1/customer_prices.py` — 客户价目/最近成交价（包 Z）
67. `src/zzgate/services/stocktake_variance.py` / `api/v1/stocktake_variance.py` — 盘点差异清单（包 Z）
68. `src/zzgate/services/lot_expiry_alerts.py` / `api/v1/lot_expiry_alerts.py` — 批次/效期临期预警（包 Z）
69. `examples/stocktake_fixture.json` / `examples/lot_expiry_fixture.json` — 盘点 / 批次演示样例（包 Z）
70. `src/zzgate/services/staff_sales_rank.py` / `api/v1/staff_sales_rank.py` — 业务员销售排行日/月（包 AA）
71. `src/zzgate/services/onboarding_health.py` / `api/v1/onboarding_health.py` — 接入健康三件套（包 AA）
72. `src/zzgate/services/usage_daily.py` / `api/v1/usage_daily.py` — API 用量日报与配额预警（包 AA）
73. `src/zzgate/services/mobile_home_card.py` / `api/v1/mobile_home_card.py` — 移动端经营首页卡（包 AA）
74. `src/zzgate/services/seat_savings.py` / `api/v1/seat_savings.py` — ERP 席位降本估算（包 AB）
75. `src/zzgate/services/copy_coverage.py` / `api/v1/copy_coverage.py` — 全量复制覆盖率单据类型×日期（包 AB）
76. `src/zzgate/services/copy_sample_reconcile.py` / `api/v1/copy_sample_reconcile.py` — 复制库抽样对拍金额/单号（包 AB）
77. `src/zzgate/services/supervise_accounts.py` / `api/v1/supervise_accounts.py` — 监管角色账号（泽众侧元数据；包 AC）
78. `src/zzgate/services/ai_guardrails.py` / `api/v1/ai_guardrails.py` — AI 护栏自检 + 调用审计（包 AC）
79. `src/zzgate/services/nl_query_demo.py` / `api/v1/nl_query_demo.py` — NL 查数 Demo Stage-1（包 AC）
80. `src/zzgate/services/work_orders.py` / `api/v1/work_orders.py` — 工厂工序卡只读清单（包 AD）
81. `src/zzgate/services/kitting_gaps.py` / `api/v1/kitting_gaps.py` — 齐套缺口只读视图（包 AD）
82. `src/zzgate/services/boss_daily.py` / `api/v1/boss_daily.py` — 老板一页经营日报 + 席位降本摘要（包 AD）
83. `src/zzgate/services/supervise_templates.py` / `api/v1/supervise_templates.py` — 监管端权限模板（包 AD）
84. `src/zzgate/services/sync_watermark.py` / `api/v1/sync_watermark.py` — 实体水位 + 失败可补跑（包 AE）；`copy_coverage` 可挂载
85. `src/zzgate/services/native_entries.py` / `api/v1/native_entries.py` — 泽众自有考勤/薪资（包 AE；不写原 ERP）
86. `src/zzgate/services/unified_ops_view.py` / `api/v1/unified_ops_view.py` — 双源汇合统一口径（包 AE）
87. `src/zzgate/services/issue_miner.py` / `api/v1/issue_miner.py` — 问题挖掘 / top-issue / issue-choice（包 AF；不写原 ERP）
88. `src/zzgate/services/remediation_plan.py` / `api/v1/remediation_plan.py` — 改造计划 + remediation-guard（包 AG；只写泽众）
89. `src/zzgate/services/sync_health_daily.py` / `api/v1/sync_health_daily.py` — 同步健康日报（包 AH · #4）
90. `src/zzgate/api/v1/sync_resume_api.py` — `POST /api/v1/sync/resume` 一键补跑（包 AH · #4；引擎复用 sync_resume）
91. `src/zzgate/services/issue_miner.py` `build_issue_evidence` / `GET .../issues/{id}/evidence` — 问题证据链（包 AH · #8）
92. `src/zzgate/services/remediation_plan.py` 状态机 `get/patch_remediation_status` / `api/v1/remediation_status.py` — 执行闭环（包 AI · #11）
93. `src/zzgate/services/auto_gate.py` / `api/v1/auto_gate.py` — 自动处理人审闸门（包 AI · #12）
94. `src/zzgate/core/scopes.py` — `/api/v1/sync` → ops:read（包 AB/AE/AH；POST→ops:admin）；`/api/v1/native` → ops（包 AE）；`/api/v1/auth` → ops；`/api/v1/ai` → summary:read（包 AC/AF/AG/AH/AI）；`/factory`→orders:read、`/reports`→summary:read（包 AD）
95. `examples/api_readonly_fixture.json` — 脱敏样例数据（含 waybill / attachments / safety_qty / contacts / 履约单 / price_lists / staff / work_orders / kitting_requirements）
96. `examples/error_codes.json` + `api/error_catalog.py` — 新增业务错误码时同步中文目录（含 1008/1009/42901）
97. `publish/openapi.json` — 接口变更后重跑 `export-openapi`；精简说明改 `publish/README.md`
98. `services/soft_delete.py` / `repo/udm_store.py` — 单据墓碑与列表过滤
99. `tests/unit/test_<name>.py` — 至少成功 / 鉴权失败各一条 + 断言 `code`、`request_id`
100. `tests/security/` — 跨租户 / 注入 / 护栏用例
101. `README.md` — curl / 签名示例补一行

## 安全注意

- 禁止提交真实密钥、客户连接串、客户数据
- 演示 `ZZ_DEMO_*` / `demo_*_not_real` / `demo_api_key_readonly_not_real` / `demo-webhook-secret` 仅为本地与 CI 占位
- 适配器旁路只读（`assert_readonly_sql` 拒绝 INSERT/UPDATE/DELETE/EXEC）
- AI SQL 护栏：仅 SELECT、白名单 `v_ai_*`、强制 tenant_id、LIMIT（`sql_guardrail`）；包 AC 自检 `GET /api/v1/ai/guardrail-check`
- AI / 监管禁止写原 ERP、禁止 AI 直写 SQL 进原库；NL Demo 无真实 LLM 密钥（`mock-router-v1`）
- `/api/v1/health`、`/api/v1/metrics`、`/api/v1/data-health`、`/api/v1/meta/error-codes`、`/api/v1/meta/deprecations`、`/api/v1/legacy/*` 免鉴权；其余核心 API、`/data-health/auth` 与 `/api/v1/ops/*` 需 HMAC
- 环境档案 `config/profiles/*.yaml` 禁止 `master_key` / `password` / `dsn` 明文；只用 `ZZ_*` 环境变量
