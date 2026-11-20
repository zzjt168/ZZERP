"""必做包 AC · 监管账号与 AI 隔离：监管账号 / 护栏自检 / NL 查数 Demo。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.services.ai_guardrails import (
    list_ai_audit,
    record_ai_call,
    reset_ai_audit_store,
    run_guardrail_self_check,
)
from zzgate.services.nl_query_demo import mock_parse_intent, run_nl_query_demo
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.supervise_accounts import (
    FORBIDDEN_ERP_WRITE_PATHS,
    assert_supervise_readonly,
    create_supervise_account,
    is_erp_write_forbidden,
    list_supervise_accounts,
    reset_supervise_store,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_rate_limiter(daily_quota=100)
    reset_supervise_store()
    reset_ai_audit_store()
    set_store(None)
    yield
    set_store(None)
    reset_supervise_store()
    reset_ai_audit_store()
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


# ── 4. 监管角色账号 ─────────────────────────────────────────


def test_supervise_create_and_list_metadata_only() -> None:
    created = create_supervise_account(
        tenant_id="t-ac",
        login="boss.zhang",
        display_name="张总",
        role="boss",
    )
    acc = created["account"]
    assert created["writes_source_erp"] is False
    assert created["metadata_only"] is True
    assert acc["can_write_erp"] is False
    assert acc["can_enter_docs"] is False
    assert acc["role"] == "boss"
    assert "erp.doc.create" in acc["forbidden_erp_write_paths"]

    listed = list_supervise_accounts(tenant_id="t-ac")
    assert listed["count"] == 1
    assert listed["writes_source_erp"] is False
    assert listed["items"][0]["login"] == "boss.zhang"


def test_supervise_rejects_duplicate_and_bad_role() -> None:
    create_supervise_account(
        tenant_id="t-ac",
        login="ops1",
        display_name="运营一",
        role="ops",
    )
    with pytest.raises(ValueError, match="already exists"):
        create_supervise_account(
            tenant_id="t-ac",
            login="ops1",
            display_name="运营一",
            role="ops",
        )
    with pytest.raises(ValueError, match="role must be"):
        create_supervise_account(
            tenant_id="t-ac",
            login="hack",
            display_name="x",
            role="erp_entry",
        )


def test_supervise_forbids_erp_write_paths() -> None:
    assert is_erp_write_forbidden("erp.doc.create") is True
    assert is_erp_write_forbidden("source_db.update") is True
    assert is_erp_write_forbidden("stock.lookup") is False
    assert len(FORBIDDEN_ERP_WRITE_PATHS) >= 5
    with pytest.raises(PermissionError):
        assert_supervise_readonly("erp.stock.adjust")


def test_supervise_accounts_api(client: TestClient) -> None:
    path = "/api/v1/auth/supervise-accounts"
    body, headers = signed_json_post(
        path,
        {
            "login": "wh.li",
            "display_name": "李仓管",
            "role": "warehouse",
        },
        request_id="ac-sup-1",
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["account"]["login"] == "wh.li"
    assert data["writes_source_erp"] is False

    get_path = "/api/v1/auth/supervise-accounts?active_only=true"
    listed = client.get(
        get_path, headers=signed_headers("GET", get_path, request_id="ac-sup-2")
    )
    assert listed.status_code == 200
    assert listed.json()["data"]["count"] >= 1
    assert listed.json()["request_id"]


def test_supervise_accounts_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/auth/supervise-accounts").status_code == 401


# ── 5. AI 护栏自检 + 审计 ───────────────────────────────────


def test_guardrail_self_check_passes() -> None:
    report = run_guardrail_self_check()
    assert report["report"] == "ai_guardrail_check"
    assert report["overall_ok"] is True
    assert report["writes_source_erp"] is False
    assert report["policy"]["forbid_write_source_erp"] is True
    assert report["policy"]["forbid_ai_sql_against_source_db"] is True
    by = {c["id"]: c for c in report["checks"]}
    assert by["block_write_sql"]["ok"] is True
    assert by["block_source_table"]["ok"] is True
    assert by["allow_copy_view"]["ok"] is True


def test_ai_audit_records_no_sql_no_source_write() -> None:
    rec = record_ai_call(
        tenant_id="t1",
        intent="stock_query",
        tool_name="stock.lookup",
        params={"sku_code": "SKU-1001"},
        status="ok",
        answer_preview="ok",
    )
    assert rec.sql_text is None
    assert rec.wrote_source_erp is False
    listed = list_ai_audit(tenant_id="t1")
    assert listed["count"] == 1
    assert listed["items"][0]["sql_text"] is None
    assert listed["writes_source_erp"] is False


def test_guardrail_check_api(client: TestClient) -> None:
    path = "/api/v1/ai/guardrail-check"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ac-gr-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["overall_ok"] is True


def test_ai_audit_api(client: TestClient) -> None:
    record_ai_call(tenant_id="00000000-0000-4000-8000-000000000001", intent="summary")
    path = "/api/v1/ai/audit?limit=10"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ac-au-1"))
    assert resp.status_code == 200
    assert resp.json()["data"]["count"] >= 1


def test_ai_endpoints_require_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/guardrail-check").status_code == 401
    assert client.get("/api/v1/ai/audit").status_code == 401


# ── 6. NL 查数 Demo ─────────────────────────────────────────


def test_mock_parse_write_denied() -> None:
    parsed = mock_parse_intent("帮我改库存删单")
    assert parsed["denied"] is True
    assert parsed["intent"] == "write_forbidden"


def test_nl_query_stock_ar_summary() -> None:
    store = ReadonlyStore()

    stock = run_nl_query_demo("SKU-1001 还剩多少", store=store)
    assert stock["denied"] is False
    assert stock["tool_name"] == "stock.lookup"
    assert stock["sql_text"] is None
    assert stock["llm_key_used"] is False
    assert stock["writes_source_erp"] is False
    assert "SKU-1001" in stock["answer"]
    assert stock["result"]["count"] >= 1

    ar = run_nl_query_demo("谁欠款最多", store=store)
    assert ar["tool_name"] == "balance.ar_top"
    assert ar["result"]["items"][0]["partner_code"] == "C-001"
    assert ar["result"]["items"][0]["closing_fen"] == 14800

    partner = run_nl_query_demo("C-002 欠多少", store=store)
    assert partner["tool_name"] == "balance.partner"
    assert partner["result"]["closing_fen"] == 8800

    summary = run_nl_query_demo("本月销收大概怎样", store=store)
    assert summary["tool_name"] == "summary.period"
    assert "销售" in summary["answer"]


def test_nl_query_write_refused_audited() -> None:
    out = run_nl_query_demo("帮我改库存")
    assert out["denied"] is True
    assert out["sql_text"] is None
    audit = list_ai_audit(intent="write_forbidden")
    assert audit["count"] >= 1
    assert audit["items"][0]["status"] == "denied"


def test_nl_query_demo_api(client: TestClient) -> None:
    path = "/api/v1/ai/nl-query-demo"
    body, headers = signed_json_post(
        path, {"question": "SKU-1001 哪个仓还有货"}, request_id="ac-nl-1"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["tool_name"] == "stock.lookup"
    assert data["llm_key_used"] is False
    assert data["writes_source_erp"] is False
    assert resp.json()["request_id"]

    deny_body, deny_headers = signed_json_post(
        path, {"question": "帮我删单"}, request_id="ac-nl-2"
    )
    deny = client.post(path, content=deny_body, headers=deny_headers)
    assert deny.status_code == 200
    assert deny.json()["data"]["denied"] is True


def test_nl_query_demo_requires_hmac(client: TestClient) -> None:
    assert client.post("/api/v1/ai/nl-query-demo", json={"question": "x"}).status_code == 401
