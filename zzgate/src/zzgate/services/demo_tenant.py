"""演示租户与脱敏样例包（必做包 C / ZZ-18）。

全部虚构数据，禁止混入真实客户信息。可自助查看同步死信与健康评分。
与包 A 演示凭证共用主租户 UUID；另提供质量问题样例供健康报告。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from zzgate.core.demo_credentials import (
    DEMO_TENANT_B_CODE,
    DEMO_TENANT_B_ID,
    DEMO_TENANT_CODE,
    DEMO_TENANT_ID,
)
from zzgate.services.ar_aging import mask_phone

DEMO_TENANT_NAME = "演示商户（虚构）"


@dataclass
class DemoPack:
    tenant_id: str
    tenant_code: str
    tenant_name: str
    products: list[dict[str, Any]] = field(default_factory=list)
    partners: list[dict[str, Any]] = field(default_factory=list)
    docs: list[dict[str, Any]] = field(default_factory=list)
    lines: list[dict[str, Any]] = field(default_factory=list)
    stock: list[dict[str, Any]] = field(default_factory=list)
    dead_letters: list[dict[str, Any]] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "tenant_code": self.tenant_code,
            "tenant_name": self.tenant_name,
            "products": list(self.products),
            "partners": list(self.partners),
            "docs": list(self.docs),
            "lines": list(self.lines),
            "stock": list(self.stock),
            "dead_letters": list(self.dead_letters),
            "quality": dict(self.quality),
            "meta": dict(self.meta),
        }


def build_demo_pack(*, include_quality_issues: bool = True) -> DemoPack:
    """生成虚构演示数据；可选植入少量质量问题供健康报告演示。"""
    tid = str(DEMO_TENANT_ID)
    products = [
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-001",
            "name": "演示螺丝 M6",
            "barcode": "690000099001",
            "uom": "pcs",
            "unit_cost_fen": 80,
            "list_price_fen": 150,
        },
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-002",
            "name": "演示垫片",
            "barcode": "690000099002",
            "uom": "pcs",
            "unit_cost_fen": 20,
            "list_price_fen": 50,
        },
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-003",
            "name": "演示扳手",
            "barcode": "690000099003",
            "uom": "pcs",
            "unit_cost_fen": 1200,
            "list_price_fen": 2800,
        },
    ]
    partners = [
        {
            "tenant_id": tid,
            "partner_code": "C-DEMO-01",
            "name": "演示客户甲",
            "partner_role": "customer",
            "phone_masked": mask_phone("13800138000"),
        },
        {
            "tenant_id": tid,
            "partner_code": "S-DEMO-01",
            "name": "演示供应商乙",
            "partner_role": "supplier",
            "phone_masked": mask_phone("13900139000"),
        },
    ]
    docs = [
        {
            "tenant_id": tid,
            "doc_no": "SO-DEMO-20261101",
            "doc_type": "sale_out",
            "biz_date": "2026-11-01",
            "partner_code": "C-DEMO-01",
            "total_amount_fen": 15000,
            "status": "posted",
        },
        {
            "tenant_id": tid,
            "doc_no": "PO-DEMO-20261102",
            "doc_type": "purchase_in",
            "biz_date": "2026-11-02",
            "partner_code": "S-DEMO-01",
            "total_amount_fen": 8000,
            "status": "posted",
        },
    ]
    lines = [
        {
            "tenant_id": tid,
            "doc_no": "SO-DEMO-20261101",
            "line_no": 1,
            "sku_code": "DEMO-SKU-001",
            "qty": 100,
            "amount_fen": 15000,
        },
        {
            "tenant_id": tid,
            "doc_no": "PO-DEMO-20261102",
            "line_no": 1,
            "sku_code": "DEMO-SKU-002",
            "qty": 200,
            "amount_fen": 8000,
        },
    ]
    stock = [
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-001",
            "warehouse_code": "WH-DEMO",
            "qty": 42,
            "qty_on_hand": 42,
        },
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-002",
            "warehouse_code": "WH-DEMO",
            "qty": 200,
            "qty_on_hand": 200,
        },
        {
            "tenant_id": tid,
            "sku_code": "DEMO-SKU-003",
            "warehouse_code": "WH-DEMO",
            "qty": 15,
            "qty_on_hand": 15,
        },
    ]
    dead_letters: list[dict[str, Any]] = []
    quality: dict[str, Any] = {
        "rows_in": 10,
        "rows_ok": 9,
        "rows_cleaned": 1,
        "rows_rejected": 0,
        "rows_duplicate": 0,
    }

    if include_quality_issues:
        products.append(
            {
                "tenant_id": tid,
                "sku_code": "DEMO-SKU-BAD",
                "name": "",
                "uom": "pcs",
                "unit_cost_fen": 0,
                "list_price_fen": 0,
            }
        )
        stock.append(
            {
                "tenant_id": tid,
                "sku_code": "DEMO-SKU-NEG",
                "warehouse_code": "WH-DEMO",
                "qty": -3,
                "qty_on_hand": -3,
            }
        )
        docs.append(
            {
                "tenant_id": tid,
                "doc_no": "SO-DEMO-ORPHAN",
                "doc_type": "sale_out",
                "biz_date": "2026-11-03",
                "partner_code": "C-DEMO-01",
                "total_amount_fen": 100,
                "status": "posted",
            }
        )
        dead_letters.append(
            {
                "tenant_id": tid,
                "entity": "doc_header",
                "source_ref": "RAW-DEMO-BAD-DATE",
                "error_code": "bad_date",
                "error_message": "unparseable biz_date",
                "status": "open",
            }
        )
        quality = {
            "rows_in": 12,
            "rows_ok": 9,
            "rows_cleaned": 1,
            "rows_rejected": 1,
            "rows_duplicate": 1,
        }

    return DemoPack(
        tenant_id=tid,
        tenant_code=DEMO_TENANT_CODE,
        tenant_name=DEMO_TENANT_NAME,
        products=products,
        partners=partners,
        docs=docs,
        lines=lines,
        stock=stock,
        dead_letters=dead_letters,
        quality=quality,
        meta={
            "fictional": True,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "warning": "demo data only — no real customer PII",
        },
    )


def build_tenant_b_pack() -> DemoPack:
    tid = str(DEMO_TENANT_B_ID)
    return DemoPack(
        tenant_id=tid,
        tenant_code=DEMO_TENANT_B_CODE,
        tenant_name="演示商户乙（虚构）",
        products=[
            {
                "tenant_id": tid,
                "sku_code": "OTHER-SKU-999",
                "name": "乙租户机密商品",
                "uom": "pcs",
                "unit_cost_fen": 999,
                "list_price_fen": 1999,
            }
        ],
        meta={"fictional": True},
    )


def write_demo_pack(path: Path | str, pack: DemoPack | None = None) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    data = (pack or build_demo_pack()).as_dict()
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def load_demo_pack(path: Path | str) -> DemoPack:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return DemoPack(
        tenant_id=str(raw["tenant_id"]),
        tenant_code=str(raw["tenant_code"]),
        tenant_name=str(raw.get("tenant_name") or DEMO_TENANT_NAME),
        products=list(raw.get("products") or []),
        partners=list(raw.get("partners") or []),
        docs=list(raw.get("docs") or []),
        lines=list(raw.get("lines") or []),
        stock=list(raw.get("stock") or []),
        dead_letters=list(raw.get("dead_letters") or []),
        quality=dict(raw.get("quality") or {}),
        meta=dict(raw.get("meta") or {}),
    )


def seed_demo_to_postgres(engine: Any, pack: DemoPack | None = None) -> dict[str, int]:
    """可选：把演示租户写入 Postgres（需已迁移）。无真实客户数据。"""
    from sqlalchemy import text

    pack = pack or build_demo_pack(include_quality_issues=True)
    counts = {"tenant": 0, "md_product": 0, "md_partner": 0, "doc_header": 0}
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO zz.tenant (tenant_id, tenant_code, name, adapter_type, meta)
                VALUES (:tid, :code, :name, 'csv', CAST(:meta AS jsonb))
                ON CONFLICT (tenant_id) DO UPDATE
                  SET name = EXCLUDED.name, meta = EXCLUDED.meta, updated_at = now()
                """
            ),
            {
                "tid": pack.tenant_id,
                "code": pack.tenant_code,
                "name": pack.tenant_name,
                "meta": json.dumps({"fictional": True}),
            },
        )
        counts["tenant"] = 1
        for p in pack.products:
            if not (p.get("name") or "").strip():
                continue
            conn.execute(
                text(
                    """
                    INSERT INTO zz.md_product
                      (tenant_id, sku_code, name, barcode, uom, unit_cost_fen, list_price_fen)
                    VALUES
                      (:tid, :sku, :name, :barcode, :uom, :cost, :price)
                    ON CONFLICT (tenant_id, sku_code) DO UPDATE
                      SET name = EXCLUDED.name, updated_at = now()
                    """
                ),
                {
                    "tid": pack.tenant_id,
                    "sku": p["sku_code"],
                    "name": p["name"],
                    "barcode": p.get("barcode"),
                    "uom": p.get("uom") or "pcs",
                    "cost": int(p.get("unit_cost_fen") or 0),
                    "price": int(p.get("list_price_fen") or 0),
                },
            )
            counts["md_product"] += 1
        for partner in pack.partners:
            conn.execute(
                text(
                    """
                    INSERT INTO zz.md_partner
                      (tenant_id, partner_code, name, partner_role, phone_masked)
                    VALUES
                      (:tid, :code, :name, :role, :phone)
                    ON CONFLICT (tenant_id, partner_code) DO UPDATE
                      SET name = EXCLUDED.name, phone_masked = EXCLUDED.phone_masked
                    """
                ),
                {
                    "tid": pack.tenant_id,
                    "code": partner["partner_code"],
                    "name": partner["name"],
                    "role": partner["partner_role"],
                    "phone": partner.get("phone_masked"),
                },
            )
            counts["md_partner"] += 1
        for doc in pack.docs:
            if doc.get("doc_no") == "SO-DEMO-ORPHAN":
                continue
            conn.execute(
                text(
                    """
                    INSERT INTO zz.doc_header
                      (tenant_id, doc_no, doc_type, biz_date, status, total_amount_fen)
                    VALUES
                      (:tid, :doc_no, :doc_type, CAST(:biz AS date), :status, :amt)
                    ON CONFLICT (tenant_id, doc_no, biz_date) DO NOTHING
                    """
                ),
                {
                    "tid": pack.tenant_id,
                    "doc_no": doc["doc_no"],
                    "doc_type": doc["doc_type"],
                    "biz": doc["biz_date"],
                    "status": doc.get("status") or "posted",
                    "amt": int(doc.get("total_amount_fen") or 0),
                },
            )
            counts["doc_header"] += 1
    return counts
