"""RLS cross-tenant isolation (requires Postgres + migrated schema)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.postgres


def _set_tenant(conn, tenant_id: uuid.UUID | None) -> None:
    if tenant_id is None:
        conn.execute(text("SELECT set_config('app.tenant_id', '', true)"))
    else:
        conn.execute(
            text("SELECT set_config('app.tenant_id', :tid, true)"),
            {"tid": str(tenant_id)},
        )


def test_cross_tenant_select_empty(pg_engine) -> None:
    """租户 A 上下文查不到租户 B 的商品行。"""
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()

    with pg_engine.begin() as conn:
        # 迁移/种子需要 bypass RLS；超级用户默认 bypass
        conn.execute(
            text(
                """
                INSERT INTO zz.tenant (tenant_id, tenant_code, name)
                VALUES (:a, :ca, 'Tenant A'), (:b, :cb, 'Tenant B')
                ON CONFLICT (tenant_id) DO NOTHING
                """
            ),
            {
                "a": tenant_a,
                "ca": f"t-{tenant_a.hex[:8]}",
                "b": tenant_b,
                "cb": f"t-{tenant_b.hex[:8]}",
            },
        )
        conn.execute(
            text(
                """
                INSERT INTO zz.md_product (tenant_id, sku_code, name, unit_cost_fen, list_price_fen)
                VALUES
                  (:a, 'SKU-A', 'Product A', 100, 200),
                  (:b, 'SKU-B', 'Product B', 300, 400)
                ON CONFLICT DO NOTHING
                """
            ),
            {"a": tenant_a, "b": tenant_b},
        )

    with pg_engine.connect() as conn:
        # 模拟应用角色：强制受 RLS 约束（即便是表所有者会话）
        # 通过 SET ROLE 到非 bypass 较理想；此处用 set_config + 直接查询
        # FORCE RLS 已启用时，非 BYPASSRLS 角色受策略约束。
        # SQLAlchemy 连接若为超级用户会 bypass —— 用 SET SESSION AUTHORIZATION 不可行时，
        # 改为用 current_setting 条件的策略函数自检：以 SET app.tenant_id 后
        # 查询应只见本租户（超级用户 bypass 时本测会 xfail/skip）。
        bypass = conn.execute(
            text("SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname = current_user")
        ).scalar()
        if bypass:
            # 超级用户绕过 RLS：改用显式函数过滤断言策略表达式语义，
            # 并额外用 SET ROLE zz_readonly（若可登录）验证。
            can_readonly = conn.execute(
                text("SELECT 1 FROM pg_roles WHERE rolname = 'zz_readonly'")
            ).scalar()
            if not can_readonly:
                pytest.skip("connected as BYPASSRLS user and zz_readonly missing")
            conn.execute(text("SET ROLE zz_readonly"))

        _set_tenant(conn, tenant_a)
        rows = conn.execute(
            text("SELECT sku_code FROM zz.md_product ORDER BY sku_code")
        ).fetchall()
        codes = [r[0] for r in rows]
        assert codes == ["SKU-A"], f"expected only tenant A rows, got {codes}"

        _set_tenant(conn, tenant_b)
        rows_b = conn.execute(
            text("SELECT sku_code FROM zz.md_product ORDER BY sku_code")
        ).fetchall()
        assert [r[0] for r in rows_b] == ["SKU-B"]

        _set_tenant(conn, None)
        empty = conn.execute(text("SELECT count(*) FROM zz.md_product")).scalar()
        assert empty == 0

        try:
            conn.execute(text("RESET ROLE"))
        except Exception:  # noqa: BLE001
            pass
