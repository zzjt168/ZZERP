"""Machine-readable metric / field口径字典 (tech doc §4 + §6 meta/schema).

口径调整必须 bump ``METRIC_SCHEMA_VERSION``；AI / 外部调用方应读取版本字段。
"""

from __future__ import annotations

from typing import Any

# Semver-ish calendar stamp: bump when口径定义变更
# 2026-11-22：附录七项确认后冻结（见 docs/zzgate-seven-decisions.md）
METRIC_SCHEMA_VERSION = "2026.11.22.1"
METRIC_SCHEMA_FROZEN_AT = "2026-11-22"
SCHEMA_FORMAT = "zzgate.metric_schema.v1"

# 第四章口径冻结文案（机器可读）
METRICS: list[dict[str, Any]] = [
    {
        "metric_id": "sales_amount",
        "name": "销售额",
        "unit": "fen",
        "definition": "已出库含税销售额（sale_out 过账单据行 amount_fen 合计；不含草稿/作废）",
        "includes_tax": True,
        "doc_types": ["sale_out"],
        "excludes": ["draft", "void", "gift_only_zero_amount"],
    },
    {
        "metric_id": "gross_profit",
        "name": "毛利",
        "unit": "fen",
        "definition": "含税销售额 − 出库数量 × 移动加权成本（行 cost_fen）",
        "formula": "sales_amount_fen - cogs_fen",
        "cost_method": "moving_avg",
    },
    {
        "metric_id": "ar_balance",
        "name": "欠款",
        "unit": "fen",
        "definition": "出库含税 − 已核销 − 折让",
        "formula": "sale_out_tax_inclusive - settled - allowance",
        "balance_side": "AR",
    },
    {
        "metric_id": "aging_start",
        "name": "账龄起算",
        "unit": "day",
        "definition": "账龄自出库日（sale_out.biz_date）起算",
        "anchor_field": "biz_date",
        "anchor_doc_type": "sale_out",
    },
    {
        "metric_id": "gift_line",
        "name": "赠品行",
        "unit": "flag",
        "definition": "赠品行 line_type=gift；金额可为 0，不计入销售额时可按配置排除",
        "line_type": "gift",
    },
    {
        "metric_id": "sale_return",
        "name": "销退",
        "unit": "fen",
        "definition": "退货使用独立 doc_type=sale_return，冲减销售额与成本",
        "doc_type": "sale_return",
    },
]

FIELDS: list[dict[str, Any]] = [
    {
        "field": "amount_fen",
        "type": "integer",
        "unit": "fen",
        "description": "金额最小单位：分（禁止浮点元）",
    },
    {
        "field": "biz_date",
        "type": "date",
        "description": "业务日 YYYY-MM-DD（源系统本地日；账龄锚点）",
    },
    {
        "field": "created_at",
        "type": "datetime",
        "description": "UTC ISO8601（…Z）；展示层转 Asia/Shanghai",
    },
    {
        "field": "phone_masked",
        "type": "string",
        "description": "手机号脱敏（前3后4）",
        "pii": "masked",
    },
    {
        "field": "tenant_id",
        "type": "uuid",
        "description": "租户主键；由鉴权写入，禁止客户端传参覆盖",
    },
]

ENDPOINTS: list[dict[str, Any]] = [
    {"path": "/api/v1/products", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/stock", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/orders", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/partners", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/balance", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/finance", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/summary", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/top-selling", "method": "GET", "auth": "hmac", "priority": "P1"},
    {"path": "/api/v1/movements", "method": "GET", "auth": "hmac", "priority": "P1"},
    {"path": "/api/v1/sale-preview", "method": "GET", "auth": "hmac", "priority": "P1"},
    {"path": "/api/v1/meta", "method": "GET", "auth": "hmac", "priority": "P0"},
    {"path": "/api/v1/meta/schema", "method": "GET", "auth": "hmac", "priority": "P0"},
]


def build_metric_schema() -> dict[str, Any]:
    """Return machine-readable口径字典 + version fields."""
    return {
        "schema_format": SCHEMA_FORMAT,
        "metric_schema_version": METRIC_SCHEMA_VERSION,
        "口径版本": METRIC_SCHEMA_VERSION,  # 中文别名，便于国内对接方检索
        "frozen": True,
        "frozen_confirmed_at": METRIC_SCHEMA_FROZEN_AT,
        "currency_subunit": "fen",
        "timezone_storage": "UTC",
        "timezone_display": "Asia/Shanghai",
        "metrics": list(METRICS),
        "fields": list(FIELDS),
        "endpoints": list(ENDPOINTS),
    }


def build_meta_info(*, version: str) -> dict[str, Any]:
    return {
        "product": "ZZGate",
        "api_version": "v1",
        "service_version": version,
        "metric_schema_version": METRIC_SCHEMA_VERSION,
        "metric_schema_frozen_at": METRIC_SCHEMA_FROZEN_AT,
        "read_only": True,
        "writes_source_erp": False,
        "auth": {
            "type": "HMAC-SHA256",
            "headers": ["Api-Key", "Timestamp", "Nonce", "Signature"],
            "health_exempt": True,
        },
        "core_endpoints": [e["path"] for e in ENDPOINTS],
    }
