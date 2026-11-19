"""演示租户一键刷新种子（必做包 X）：只写演示库，隔离生产。

- 默认刷新进程内只读演示仓 + 写出虚构 JSON 包
- 可选写入 Postgres，但 **强制** 环境/库名护栏：禁止 prod / 非 demo 库
- 无真实密钥；数据全部虚构
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from zzgate.core.demo_credentials import DEMO_TENANT_CODE, DEMO_TENANT_ID
from zzgate.core.env_profile import resolve_profile_name
from zzgate.services.demo_tenant import (
    DemoPack,
    build_demo_pack,
    seed_demo_to_postgres,
    write_demo_pack,
)
from zzgate.services.readonly_data import ReadonlyStore, reload_fixture, set_store

__all__ = [
    "DEMO_DB_NAME_HINTS",
    "DemoSeedRefreshResult",
    "DemoSeedGuardError",
    "assert_demo_write_allowed",
    "pack_to_readonly_fixture",
    "refresh_demo_seed",
]

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_OUT = _ROOT / "examples" / "demo_tenant_pack.json"

# 库名必须命中其一才允许写库
DEMO_DB_NAME_HINTS = ("zzgate_demo", "demo", "zz_demo")
_PROD_ENVS = frozenset({"prod", "production", "prd"})


class DemoSeedGuardError(RuntimeError):
    """生产隔离护栏触发。"""


@dataclass
class DemoSeedRefreshResult:
    tenant_id: str
    tenant_code: str
    env: str
    wrote_pack_path: str | None
    refreshed_readonly_store: bool
    wrote_postgres: bool
    postgres_counts: dict[str, int] = field(default_factory=dict)
    fictional: bool = True
    generated_at: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": "demo_seed_refresh",
            "tenant_id": self.tenant_id,
            "tenant_code": self.tenant_code,
            "env": self.env,
            "wrote_pack_path": self.wrote_pack_path,
            "refreshed_readonly_store": self.refreshed_readonly_store,
            "wrote_postgres": self.wrote_postgres,
            "postgres_counts": dict(self.postgres_counts),
            "fictional": self.fictional,
            "generated_at": self.generated_at,
            "notes": list(self.notes),
        }


def _env_name(environ: dict[str, str] | None = None) -> str:
    env = environ if environ is not None else dict(os.environ)
    try:
        return resolve_profile_name(environ=env)
    except Exception:  # noqa: BLE001
        return (env.get("ZZ_ENV") or "dev").strip().lower() or "dev"


def _db_url(environ: dict[str, str] | None = None) -> str:
    env = environ if environ is not None else dict(os.environ)
    return (env.get("ZZ_DB_URL") or env.get("DATABASE_URL") or "").strip()


def _db_name_from_url(url: str) -> str:
    if not url:
        return ""
    # postgresql+psycopg://user:pass@host:5432/zzgate_demo
    m = re.search(r"/([^/?]+)(?:\?|$)", url.rsplit("@", 1)[-1])
    return (m.group(1) if m else "").strip().lower()


def assert_demo_write_allowed(
    *,
    environ: dict[str, str] | None = None,
    require_db_url: bool = False,
) -> str:
    """返回当前 env；prod 或非演示库名则抛 ``DemoSeedGuardError``。"""
    env = _env_name(environ)
    if env in _PROD_ENVS:
        raise DemoSeedGuardError(
            f"refusing demo seed refresh in production env={env!r}"
        )
    url = _db_url(environ)
    if require_db_url and not url:
        raise DemoSeedGuardError("ZZ_DB_URL required for postgres seed write")
    if url:
        db_name = _db_name_from_url(url)
        if not any(h in db_name for h in DEMO_DB_NAME_HINTS):
            raise DemoSeedGuardError(
                f"refusing write: db name {db_name!r} is not a demo database "
                f"(expected one of {DEMO_DB_NAME_HINTS})"
            )
        # 额外：URL 中不得暗示 prod
        if re.search(r"(?i)(/|_)prod(/|$|_)", url) and "demo" not in db_name:
            raise DemoSeedGuardError("refusing write: URL looks like production")
    return env


def pack_to_readonly_fixture(pack: DemoPack) -> dict[str, Any]:
    """把 DemoPack 映射为 ReadonlyStore fixture 形状（虚构）。"""
    products = []
    for i, p in enumerate(pack.products):
        products.append(
            {
                "product_id": f"dddddddd-dddd-4ddd-8ddd-{i:012d}",
                "sku_code": p.get("sku_code"),
                "name": p.get("name"),
                "barcode": p.get("barcode"),
                "uom": p.get("uom") or "pcs",
                "category": "demo",
                "unit_cost_fen": int(p.get("unit_cost_fen") or 0),
                "list_price_fen": int(p.get("list_price_fen") or 0),
                "is_active": True,
            }
        )
    partners = []
    for i, partner in enumerate(pack.partners):
        partners.append(
            {
                "partner_id": f"eeeeeeee-eeee-4eee-8eee-{i:012d}",
                "partner_code": partner.get("partner_code"),
                "name": partner.get("name"),
                "partner_role": partner.get("partner_role"),
                "phone_masked": partner.get("phone_masked"),
            }
        )
    orders = []
    for doc in pack.docs:
        if doc.get("doc_type") not in {"sale_out", "sale_return"}:
            continue
        orders.append(
            {
                "doc_no": doc.get("doc_no"),
                "doc_type": doc.get("doc_type"),
                "biz_date": doc.get("biz_date"),
                "partner_code": doc.get("partner_code"),
                "total_amount_fen": int(doc.get("total_amount_fen") or 0),
                "status": doc.get("status") or "posted",
            }
        )
    stock = []
    for s in pack.stock:
        stock.append(
            {
                "sku_code": s.get("sku_code"),
                "warehouse_code": s.get("warehouse_code") or "MAIN",
                "qty_on_hand": float(s.get("qty_on_hand") or 0),
                "qty_available": float(
                    s.get("qty_available")
                    if s.get("qty_available") is not None
                    else s.get("qty_on_hand") or 0
                ),
                "safety_qty": float(s.get("safety_qty") or 0),
                "unit_cost_fen": int(s.get("unit_cost_fen") or 0),
            }
        )
    return {
        "_meta": {
            "note": "refreshed demo seed — fictional only",
            "tenant_id": pack.tenant_id,
            "tenant_code": pack.tenant_code,
            "fictional": True,
            "refreshed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "products": products,
        "partners": partners,
        "stock": stock,
        "orders": orders,
        "balances": [],
        "finance": {},
        "movements": [],
    }


def refresh_demo_seed(
    *,
    out_path: Path | str | None = _DEFAULT_OUT,
    include_quality_issues: bool = True,
    refresh_readonly: bool = True,
    write_postgres: bool = False,
    engine: Any = None,
    environ: dict[str, str] | None = None,
    tenant_id: str | UUID | None = None,
) -> DemoSeedRefreshResult:
    """一键刷新演示种子。

    ``write_postgres=True`` 时必须通过护栏且提供 engine；只写演示库。
    """
    tid = str(tenant_id or DEMO_TENANT_ID)
    if tid != str(DEMO_TENANT_ID):
        raise DemoSeedGuardError(
            f"refusing seed refresh for non-demo tenant_id={tid!r}"
        )

    env = assert_demo_write_allowed(
        environ=environ, require_db_url=bool(write_postgres)
    )
    pack = build_demo_pack(include_quality_issues=include_quality_issues)
    notes: list[str] = ["demo-only write path", "fictional data"]

    wrote_path: str | None = None
    if out_path is not None:
        path = write_demo_pack(Path(out_path), pack)
        wrote_path = str(path)
        notes.append(f"pack written: {wrote_path}")

    refreshed_store = False
    if refresh_readonly:
        fixture = pack_to_readonly_fixture(pack)
        set_store(ReadonlyStore(fixture))
        reload_fixture()  # 清 lru；进程内 override 优先
        refreshed_store = True
        notes.append("readonly demo store refreshed")

    pg_counts: dict[str, int] = {}
    wrote_pg = False
    if write_postgres:
        if engine is None:
            raise DemoSeedGuardError("engine required when write_postgres=True")
        # 再次护栏（防止调用方绕过）
        assert_demo_write_allowed(environ=environ, require_db_url=True)
        pg_counts = seed_demo_to_postgres(engine, pack)
        wrote_pg = True
        notes.append("postgres demo rows upserted")

    return DemoSeedRefreshResult(
        tenant_id=str(DEMO_TENANT_ID),
        tenant_code=DEMO_TENANT_CODE,
        env=env,
        wrote_pack_path=wrote_path,
        refreshed_readonly_store=refreshed_store,
        wrote_postgres=wrote_pg,
        postgres_counts=pg_counts,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        notes=notes,
    )
