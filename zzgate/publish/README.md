# ZZGate 对外集成包（OpenAPI）

给小程序 / 报表 / AI 客服对接用的**精简**说明。完整规范见仓库 `zzgate/README.md` 与 Project `docs/zzgate-tech-v1.md`。

## 文件

| 文件 | 说明 |
|------|------|
| `openapi.json` | FastAPI 导出的 OpenAPI 3 文档（`/openapi.json` 同源） |
| 本 README | 鉴权、金额、错误码、Webhook 验签入口 |

重新导出：

```bash
cd zzgate
python scripts/export_openapi.py --out publish/openapi.json
# 或
python -m zzgate export-openapi --out publish/openapi.json
```

本地浏览：`uvicorn zzgate.api.app:create_app --factory --port 8000` → `http://127.0.0.1:8000/docs`。

## 基线约定

- 前缀：`/api/v1`
- 金额：整数**分**；时间：UTC ISO8601（`…Z`）
- 统一信封：`{ "code", "message", "request_id", "data" }`；成功 `code=0`
- **旁路只读**：不写客户原 ERP

## HMAC 鉴权（业务接口）

请求头：`Api-Key` / `Timestamp` / `Nonce` / `Signature`

签名串（UTF-8，换行拼接）：

```text
{timestamp}
{nonce}
{METHOD}
{path_with_query}
{body_sha256_hex}
```

`Signature = hex(HMAC-SHA256(api_secret, canonical))`。

免鉴权：`GET /api/v1/health`、`GET /api/v1/data-health`、`GET /api/v1/meta/error-codes`、`/openapi.json`、`/docs`。

演示占位（**禁止当生产密钥**）：见 `config/.env.example` 的 `ZZ_DEMO_*`。

Python 封装：`zzgate.clients.hmac_sign` / `zzgate.clients.orders`。

## 错误码

机器可读目录：`examples/error_codes.json`

```bash
curl -sS http://127.0.0.1:8000/api/v1/meta/error-codes | python3 -m json.tool
curl -sS http://127.0.0.1:8000/api/v1/meta/error-codes/1006
```

## Webhook 客户验签

网关推送头：`X-ZZ-Timestamp` / `X-ZZ-Nonce` / `X-ZZ-Event` / `X-ZZ-Signature`  
材料：`timestamp\nnonce\nevent\nbody` → HMAC-SHA256 hex。

```bash
python scripts/webhook_verify_receiver.py demo
python scripts/webhook_verify_receiver.py serve --port 8766
python scripts/webhook_verify_receiver.py send --url http://127.0.0.1:8766/hook
```

## 单据软删

源端删除后 UDM 写 `deleted_at`；`GET /api/v1/orders` **默认过滤**已删，`include_deleted=true` 可看墓碑。
