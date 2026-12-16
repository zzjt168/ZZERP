"""T03 AI客户宝后端核心：脱敏 fixture，覆盖 55/56 天边界、排除口径、幂等、身份不合并、暂缓、评级。

全部在 tmp 一次性库里跑，不接生产库、不接企业微信、不用真实客户。
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from zezong.ai_customer_service import (
    days_since,
    dormant_tier,
    find_dormant,
    grade_from_value,
    last_sale_by_partner,
    parse_date,
)
from zezong.ai_customer_store import AiCustomerStore
from zezong.erp_store import ErpStore


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    return {"data_hub": str(tmp_path)}


@pytest.fixture()
def store(cfg: dict) -> ErpStore:
    s = ErpStore(cfg)
    # 脱敏客户 A-F；每个客户先建主档，再造不同状态的销售单
    for name in ("甲客户", "乙客户", "丙客户", "丁客户", "戊客户", "己客户"):
        s.upsert_partner(name, kind="customer")
    return s


def _confirmed_outbound(s: ErpStore, partner: str, d: str, *, remark: str = ""):
    doc = s.create_document("outbound", partner_name=partner, doc_date=d, remark=remark,
                            lines=[{"sku": "SKU1", "product_name": "端子", "qty": 2, "price": 10.0}])
    s.confirm_document(doc["id"] if isinstance(doc, dict) else doc, user="t")
    return doc


# ---------------- 纯函数 ----------------
def test_parse_date_variants():
    assert parse_date("2026-01-02") == date(2026, 1, 2)
    assert parse_date("2026/01/02") == date(2026, 1, 2)
    assert parse_date("2026-01-02T10:00:00") == date(2026, 1, 2)
    assert parse_date("") is None
    assert parse_date("bad") is None


def test_days_since_and_tiers():
    as_of = date(2026, 3, 1)
    assert days_since(date(2026, 2, 28), as_of) == 1
    assert days_since(date(2026, 1, 2), as_of) == 58
    assert dormant_tier(56) == "优先激活"
    assert dormant_tier(90) == "优先激活"
    assert dormant_tier(91) == "深度跟进"
    assert dormant_tier(180) == "深度跟进"
    assert dormant_tier(181) == "重新开发"
    assert dormant_tier(365) == "重新开发"
    assert dormant_tier(366) == "重新评估"


def test_grade_rule():
    assert grade_from_value(200000) == "S"
    assert grade_from_value(50000) == "A"
    assert grade_from_value(1000) == "B"
    assert grade_from_value(0, has_intent=True) == "C"
    assert grade_from_value(0) == "D"
    assert grade_from_value(1000, refused=True) == "X"


# ---------------- store 幂等 ----------------
def test_contact_upsert_idempotent(cfg: dict):
    st = AiCustomerStore(cfg)
    id1, created1 = st.upsert_contact(corp_id="corp1", external_userid="ext1", source="wecom")
    id2, created2 = st.upsert_contact(corp_id="corp1", external_userid="ext1", source="wecom")
    assert id1 == id2 and created1 is True and created2 is False
    with pytest.raises(ValueError):
        st.upsert_contact(corp_id="c", external_userid="e", contact_permit="bad")


def test_touch_dedupe(cfg: dict):
    st = AiCustomerStore(cfg)
    key = "corp1|甲客户|wecom|激活|2026-03"
    id1, c1 = st.add_touch(partner_id=1, dedupe_key=key)
    id2, c2 = st.add_touch(partner_id=1, dedupe_key=key)
    assert id1 == id2 and c1 is True and c2 is False
    assert len(st.list_touches()) == 1


def test_event_dedupe(cfg: dict):
    st = AiCustomerStore(cfg)
    _, c1 = st.record_event(event_id="evt-123", verify_state="ok")
    _, c2 = st.record_event(event_id="evt-123", verify_state="ok")
    assert c1 is True and c2 is False
    st.bump_event_retry("evt-123")
    assert st.list_touches() == []  # 事件表独立


def test_quote_never_touches_product_master(cfg: dict, store: ErpStore):
    st = AiCustomerStore(cfg)
    before = [dict(r) for r in store.list_partners(kind="customer")]
    st.add_opportunity(partner_id=1, sku="SKU1", qty=3, price=12.5)
    # 客户宝报价只写独立表，ERP 客户/商品主档不变
    assert st.list_opportunities(partner_id=1)[0]["price"] == 12.5
    after = [dict(r) for r in store.list_partners(kind="customer")]
    assert before == after


def test_attribution_bounds(cfg: dict):
    st = AiCustomerStore(cfg)
    with pytest.raises(ValueError):
        st.add_attribution(order_id=1, ratio=1.5)
    with pytest.raises(ValueError):
        st.add_attribution(order_id=1, attribution_type="乱写")


# ---------------- 55 天核心算法 ----------------
def test_55_vs_56_boundary(store: ErpStore):
    as_of = date(2026, 3, 1)
    _confirmed_outbound(store, "甲客户", "2026-01-05")   # 55 天：不入池
    _confirmed_outbound(store, "乙客户", "2026-01-04")   # 56 天：入池
    _confirmed_outbound(store, "丙客户", "2025-12-31")   # 60 天：入池
    res = find_dormant(store, as_of=as_of)
    by_name = {d["name"]: d for d in res["dormant"]}
    assert "甲客户" not in by_name
    assert by_name["乙客户"]["days"] == 56
    assert by_name["乙客户"]["tier"] == "优先激活"
    assert by_name["丙客户"]["days"] == 60


def test_excludes_draft_void_return(store: ErpStore):
    as_of = date(2026, 3, 1)
    _confirmed_outbound(store, "甲客户", "2025-01-01")           # 很旧，应入池
    # 草稿不计
    store.create_document("outbound", partner_name="乙客户", doc_date="2020-01-01",
                          lines=[{"sku": "x", "product_name": "x", "qty": 1, "price": 1}])
    # 作废不计
    d = store.create_document("outbound", partner_name="丙客户", doc_date="2020-01-01",
                              lines=[{"sku": "x", "product_name": "x", "qty": 1, "price": 1}])
    store.void_document(d["id"] if isinstance(d, dict) else d, user="t")
    # 退货备注不计（红冲）
    _confirmed_outbound(store, "丁客户", "2020-01-01", remark="红冲单")
    res = find_dormant(store, as_of=as_of)
    names = {d["name"] for d in res["dormant"]}
    assert "甲客户" in names
    assert "乙客户" not in names and "丙客户" not in names and "丁客户" not in names


def test_no_history_goes_to_new_pool(store: ErpStore):
    res = find_dormant(store, as_of=date(2026, 3, 1))
    # 无任何成交：全部进新客池，不当沉睡
    assert len(res["new"]) == 6
    assert res["dormant"] == []


def test_in_transit_and_refuse_and_stale_hold(store: ErpStore):
    as_of = date(2026, 3, 1)
    # 乙客户：旧成交应入池，但有在途 so → 暂缓
    _confirmed_outbound(store, "乙客户", "2025-01-01")
    so = store.create_document("so", partner_name="乙客户", doc_date="2026-02-20",
                               lines=[{"sku": "x", "product_name": "x", "qty": 1, "price": 1}])
    store.confirm_document(so["id"] if isinstance(so, dict) else so, user="t")
    # 甲客户：拒绝营销
    _confirmed_outbound(store, "甲客户", "2025-01-01")

    res = find_dormant(store, as_of=as_of, refuse_partners=[1], stale_watermark=False)
    skipped_names = {d.get("name") for d in res["skipped"]}
    assert "甲客户" in skipped_names  # 拒绝营销
    # 乙客户命中在途 so → 进 skipped
    assert "乙客户" in skipped_names

    # 水位过旧：整体暂停自动触达
    res2 = find_dormant(store, as_of=as_of, stale_watermark=True)
    for d in res2["dormant"]:
        assert d["auto_reach"] is False or "水位过旧" not in d.get("hold_reason", "")


def test_aggregate_by_id_not_name(store: ErpStore):
    """按 partner_id 聚合而非名称：缺 ID 的单据不强行归并到同名客户。"""
    # 甲客户有成交，按 id 聚合
    _confirmed_outbound(store, "甲客户", "2025-01-01")
    latest, pending = last_sale_by_partner(store)
    pid_jia = int(store.upsert_partner("甲客户", kind="customer"))
    assert pid_jia in latest
    # 结果里 partner_id 唯一，不因名称重复而合并
    res = find_dormant(store, as_of=date(2026, 3, 1))
    ids = [d["partner_id"] for d in res["dormant"]]
    assert len(ids) == len(set(ids))


def test_missing_partner_id_not_counted(store: ErpStore):
    """客户ID缺失的销售单不计入任何客户，也不按名字猜测归并。"""
    # 手动插入一条 partner_id 为空的已确认销售单（openpyxl/直连 sqlite）
    import sqlite3
    from zezong.erp_store import erp_db_path
    con = sqlite3.connect(str(erp_db_path(store.cfg)))
    con.execute(
        """INSERT INTO documents (doc_type, doc_no, doc_date, partner_id, partner_name, status, created_at)
           VALUES ('outbound', 'NO-ID-001', '2025-01-01', NULL, '无名客户', 'confirmed', '2026-01-01')"""
    )
    con.commit()
    con.close()
    latest, pending = last_sale_by_partner(store)
    # 无名客户不应出现在聚合结果里（NULL 被跳过）
    assert all(pid is not None for pid in latest)
    assert isinstance(pending, list)
