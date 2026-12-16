"""T03-续 AI客户宝 API 契约测试（文档 §8 / 发布门槛）。

全部在 tmp 一次性库 + 脱敏 fixture 上跑，不碰生产库、不碰管家婆、不写原 ERP。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong import erp_api
from zezong.ai_customer_store import AiCustomerStore
from zezong.erp_store import ErpStore

OWNER = "张正博"
NOBODY = "测试无权人"
APPROVE = "张正博"


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    return {"data_hub": str(tmp_path)}


@pytest.fixture()
def store(cfg: dict) -> AiCustomerStore:
    return AiCustomerStore(cfg)


def _get(cfg, path, user=OWNER, **q):
    return erp_api.handle_erp_get(path, {k: [str(v)] for k, v in q.items()}, cfg, user)


def _post(cfg, path, body, user=OWNER):
    return erp_api.handle_erp_post(path, body, cfg, user)


# ------------------------------------------------------------------ 挂载
def test_api_dispatched_via_erp_api(cfg):
    out = _get(cfg, "/api/erp/ai-customer/overview")
    assert out["ok"] is True
    assert out["user"] == OWNER
    assert "overview" in out


def test_unknown_path_returns_error(cfg):
    out = _get(cfg, "/api/erp/ai-customer/nope")
    assert out["ok"] is False


# ------------------------------------------------------------------ 权限闸门
def test_read_denied_without_perm(cfg):
    out = _get(cfg, "/api/erp/ai-customer/overview", user=NOBODY)
    assert out["ok"] is False
    assert out["need"] == "erp.customers.view"


def test_write_denied_without_perm(cfg):
    out = _post(cfg, "/api/erp/ai-customer/sync", {"event_id": "e1", "approve_by": APPROVE}, user=NOBODY)
    assert out["ok"] is False
    assert out["need"] == "erp.customers.write"


def test_write_requires_explicit_approver(cfg):
    out = _post(cfg, "/api/erp/ai-customer/sync", {"event_id": "e1"})
    assert out["ok"] is False
    assert out["need"] == "approve_by"


# ------------------------------------------------------------------ sync 幂等
def test_sync_idempotent(cfg):
    body = {"event_id": "evt-001", "approve_by": APPROVE, "verify_state": "通过"}
    a = _post(cfg, "/api/erp/ai-customer/sync", body)
    b = _post(cfg, "/api/erp/ai-customer/sync", body)
    assert a["ok"] and b["ok"]
    assert a["idempotent"] is True


# ------------------------------------------------------------------ bind / grade / plan / approve
def test_bind_grade_plan_approve_flow(cfg):
    bind = _post(cfg, "/api/erp/ai-customer/bind", {
        "corp_id": "corpA", "external_userid": "ext001", "partner_id": 101,
        "approve_by": APPROVE, "source": "企微邀请",
    })
    assert bind["ok"] is True and bind["created"] is True
    # 同名同外部联系人重复绑定 → 幂等返回既有
    bind2 = _post(cfg, "/api/erp/ai-customer/bind", {
        "corp_id": "corpA", "external_userid": "ext001", "approve_by": APPROVE,
    })
    assert bind2["ok"] is True
    assert bind2["contact_id"] == bind["contact_id"]
    assert bind2["created"] is False, "重复绑定不应新建"

    grade = _post(cfg, "/api/erp/ai-customer/grade", {
        "partner_id": 101, "grade": "A", "industry": "汽车端子", "approve_by": APPROVE,
    })
    assert grade["ok"] is True
    assert grade["profile"]["grade"] == "A"

    plan = _post(cfg, "/api/erp/ai-customer/plan", {
        "partner_id": 101, "dedupe_key": "corpA:101:激活:202612",
        "content_summary": "脱敏摘要：确认55天未成交原因", "approve_by": APPROVE,
    })
    assert plan["ok"] is True
    tid = plan["touch_id"]

    appr = _post(cfg, "/api/erp/ai-customer/approve", {
        "touch_id": tid, "state": "待发送", "approve_by": APPROVE,
    })
    assert appr["ok"] is True and appr["state"] == "待发送"


def test_plan_dedupe_key_idempotent(cfg):
    body = {"partner_id": 202, "dedupe_key": "dup:202:x", "approve_by": APPROVE}
    a = _post(cfg, "/api/erp/ai-customer/plan", body)
    b = _post(cfg, "/api/erp/ai-customer/plan", body)
    assert a["touch_id"] == b["touch_id"]
    assert b["created"] is False, "dedupe_key 重复不应新建任务"


# ------------------------------------------------------------------ feedback 商机不污染主档
def test_feedback_creates_opportunity_not_touching_master(cfg):
    master = ErpStore(cfg)
    before = master.list_partners("customer")
    fb = _post(cfg, "/api/erp/ai-customer/feedback", {
        "partner_id": 303, "sku": "SKU-X", "qty": 5, "price": 12.5,
        "state": "待确认", "approve_by": APPROVE,
    })
    assert fb["ok"] is True and fb["opportunity_id"] > 0
    after = master.list_partners("customer")
    assert before == after, "客户主档不得被客户宝写操作改动"


# ------------------------------------------------------------------ GET 各接口
def test_customers_list_and_grade_filter(cfg):
    _post(cfg, "/api/erp/ai-customer/grade", {"partner_id": 1, "grade": "S", "approve_by": APPROVE})
    _post(cfg, "/api/erp/ai-customer/grade", {"partner_id": 2, "grade": "C", "approve_by": APPROVE})
    all_rows = _get(cfg, "/api/erp/ai-customer/customers")
    assert all_rows["count"] == 2
    s_rows = _get(cfg, "/api/erp/ai-customer/customers", grade="S")
    assert s_rows["count"] == 1 and s_rows["rows"][0]["grade"] == "S"


def test_tasks_and_opportunities_and_profit(cfg):
    _post(cfg, "/api/erp/ai-customer/plan", {"partner_id": 1, "dedupe_key": "t:1", "approve_by": APPROVE})
    _post(cfg, "/api/erp/ai-customer/feedback", {"partner_id": 1, "sku": "A", "approve_by": APPROVE})
    tasks = _get(cfg, "/api/erp/ai-customer/tasks")
    opps = _get(cfg, "/api/erp/ai-customer/opportunities")
    profit = _get(cfg, "/api/erp/ai-customer/profit")
    assert tasks["count"] >= 1
    assert opps["count"] >= 1
    assert profit["ok"] is True and "total_ratio" in profit


def test_dormant_contract_and_new_customer_pool(cfg):
    """接口契约：能调通 55 天筛选、返回完整结构，无成交客户进新客池。

    55 天算法本身的日期边界/退货/红冲等已在 T03 test_ai_customer_core.py 充分覆盖；
    此处只验证 API 层正确转发参数、聚合画像评级、返回结构完整。
    """
    from datetime import date

    erp = ErpStore(cfg)
    erp.upsert_partner("新客甲", kind="customer")
    erp.upsert_partner("新客乙", kind="customer")
    out = _get(cfg, "/api/erp/ai-customer/dormant", as_of=date.today().isoformat())
    assert out["ok"] is True
    assert set(["dormant", "new", "skipped", "pending_verify", "meta"]).issubset(out)
    assert out["meta"]["threshold_days"] == 55
    assert len(out["new"]) == 2, "无成交记录的两个客户都应进新客池"
    # 画像评级可回填到候选（此处无沉睡候选，验证接口不报错）
    _post(cfg, "/api/erp/ai-customer/grade", {"partner_id": 1, "grade": "B", "approve_by": APPROVE})
    out2 = _get(cfg, "/api/erp/ai-customer/dormant")
    assert out2["ok"] is True
