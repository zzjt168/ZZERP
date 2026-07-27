"""岗位分权：销售不能出库；仓库才能动库存。"""
from __future__ import annotations

from zezong.erp_rbac import (
    can_write_doc,
    has_perm,
    permissions_of,
    posts_of,
    require_doc_write,
)
import zezong.erp_rbac as erp_rbac


def test_sales_lead_cannot_ship():
    # 王霜琴 = 销售部主管
    assert "sales_lead" in posts_of("王霜琴")
    assert can_write_doc("王霜琴", "so")
    assert not can_write_doc("王霜琴", "outbound")
    assert not can_write_doc("王霜琴", "inbound")
    denied = require_doc_write("王霜琴", "outbound")
    assert denied and denied["ok"] is False
    assert "仓库" in denied["error"]


def test_warehouse_can_ship_and_receive():
    # 林凤娟 = 仓储部
    assert "warehouse" in posts_of("林凤娟")
    assert can_write_doc("林凤娟", "outbound")
    assert can_write_doc("林凤娟", "inbound")
    assert can_write_doc("林凤娟", "stock_check")
    assert not can_write_doc("林凤娟", "so")  # 纯仓不写销售订单
    assert not can_write_doc("林凤娟", "po")


def test_purchase_cannot_receive():
    # 周加余 = 当前任职表中的采购部经理（饶小川现为财务部）
    assert can_write_doc("周加余", "po")
    assert not can_write_doc("周加余", "inbound")


def test_peixiangjing_sales_plus_warehouse():
    # 裴向静 = 仓储 + 绣花销售
    posts = posts_of("裴向静")
    assert "warehouse" in posts and "sales_lead" in posts
    assert can_write_doc("裴向静", "so")
    assert can_write_doc("裴向静", "outbound")
    assert can_write_doc("裴向静", "inbound")


def test_only_zhang_zhengbo_operators():
    # 张正博 = 实际老板 + 委外审计
    assert "owner" in posts_of("张正博")
    assert "audit" in posts_of("张正博")
    assert has_perm("张正博", "erp.operators")
    assert can_write_doc("张正博", "outbound")
    # 陈犇 = 聘请 CEO，不是老板
    assert "ceo" in posts_of("陈犇")
    assert "owner" not in posts_of("陈犇")
    assert not has_perm("陈犇", "erp.operators")
    assert can_write_doc("陈犇", "outbound")  # CEO 仍可经营开单


def test_admin_ops_no_operators():
    # 唐冲 = 行政主管：不管操作员分权
    assert "admin_ops" in posts_of("唐冲")
    assert not has_perm("唐冲", "erp.operators")
    assert not can_write_doc("唐冲", "outbound")
    # 贺茂华 = 行政总监（兼销售）
    assert not has_perm("贺茂华", "erp.operators")

def test_finance_receipt():
    assert can_write_doc("裴衣非", "receipt")
    assert not can_write_doc("裴衣非", "outbound")


def test_operator_role_fills_unlisted_person(monkeypatch):
    monkeypatch.setattr(erp_rbac, "_operator_primary_post", lambda name: "owner" if name == "AI·测试" else "")
    assert posts_of("AI·测试") == ["owner"]
    assert can_write_doc("AI·测试", "outbound")
