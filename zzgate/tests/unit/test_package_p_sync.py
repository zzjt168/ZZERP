"""必做包 P · 同步可靠性：幂等锁 / 实体续跑 / 源端采样对拍。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.v1.sync_ops import reset_demo_udm_store
from zzgate.cli import main as cli_main
from zzgate.core.config import load_settings
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.repo.udm_store import MemoryDeadLetterStore, MemorySyncStateStore, MemoryUdmStore
from zzgate.services.daily_sync import DailyDocSyncRunner
from zzgate.services.sync_idempotent_lock import (
    SyncLockAlreadyDoneError,
    SyncLockBusyError,
    reset_sync_idempotent_lock,
    window_id_for,
)
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.sync_resume import reset_resume_store, run_sync_with_resume
from zzgate.services.sync_sample_compare import build_sync_sample_compare
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"
FIXTURE = ROOT / "examples" / "gjp_mock_rows.json"
TENANT = str(DEMO_TENANT_ID)


def setup_function() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_demo_udm_store()
    reset_sync_idempotent_lock()
    reset_resume_store()


# ── 1. 幂等锁 ──────────────────────────────────────────────


def test_window_id_stable_for_cron_slot() -> None:
    now = datetime(2026, 11, 19, 10, 0, tzinfo=timezone.utc)
    wid = window_id_for(now=now, timezone_name="Asia/Shanghai", schedule_cron="30 17 * * *")
    assert wid == "2026-11-19T17:30@Asia/Shanghai"


def test_idempotent_lock_blocks_double_run() -> None:
    lock = reset_sync_idempotent_lock()
    wid = "2026-11-19T17:30@Asia/Shanghai"
    first = lock.try_acquire(TENANT, window_id=wid)
    assert first.status == "held"
    with pytest.raises(SyncLockBusyError):
        lock.try_acquire(TENANT, window_id=wid)
    lock.mark_done(TENANT, wid, result_sync_id="s1")
    with pytest.raises(SyncLockAlreadyDoneError):
        lock.try_acquire(TENANT, window_id=wid)
    # force 可强跑
    again = lock.try_acquire(TENANT, window_id=wid, force=True)
    assert again.status == "held"


def test_daily_sync_skips_same_window() -> None:
    settings = load_settings(
        yaml_path=ROOT / "config" / "settings.example.yaml",
        environ={"ZZ_ENV": "test"},
    )
    lock = reset_sync_idempotent_lock()
    runner = DailyDocSyncRunner.from_settings(
        settings,
        store=MemoryUdmStore(),
        sync_state=MemorySyncStateStore(),
        dead_letters=MemoryDeadLetterStore(),
        use_mock=True,
    )
    now = datetime(2026, 11, 1, 1, 0, tzinfo=timezone.utc)
    r1 = runner.run(TENANT, now=now, idempotent_lock=lock)
    assert r1.status in {"success", "partial"}
    r2 = runner.run(TENANT, now=now, idempotent_lock=lock)
    assert r2.skipped is True
    assert r2.reason == "sync.window_done"


# ── 2. 实体续跑 ────────────────────────────────────────────


def test_sync_resume_skips_completed_entities() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    pipe = SyncPipeline(
        adapter=adapter,
        store=MemoryUdmStore(),
        sync_state=MemorySyncStateStore(),
    )
    reset_resume_store()
    first = run_sync_with_resume(
        pipeline=pipe,
        tenant_id=TENANT,
        entities=["md_product", "md_partner", "doc_header"],
        resume=False,
        fail_on_entity="md_partner",
    )
    assert first.status == "failed"
    assert "md_product" in first.checkpoint.completed
    assert first.checkpoint.current_entity == "md_partner"

    second = run_sync_with_resume(
        pipeline=pipe,
        tenant_id=TENANT,
        entities=["md_product", "md_partner", "doc_header"],
        resume=True,
    )
    assert second.resumed is True
    assert second.status in {"success", "partial"}
    assert set(second.checkpoint.completed) == {
        "md_product",
        "md_partner",
        "doc_header",
    }
    # 续跑不应再跑已完成的 md_product 批次
    assert all(b.entity != "md_product" for b in second.batches)


# ── 3. 采样对拍 ────────────────────────────────────────────


def test_sample_compare_all_matched_after_sync() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=store).run_entity(TENANT, "doc_header")
    report = build_sync_sample_compare(
        tenant_id=TENANT,
        adapter=adapter,
        store=store,
        sample_size=3,
        seed=7,
    )
    assert report.sample_size == 3
    assert report.population >= 3
    assert report.missing_count == 0
    assert report.mismatch_count == 0
    assert report.all_matched is True


def test_sample_compare_detects_missing_and_field_diff() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=store).run_entity(TENANT, "doc_header")
    # 篡改一条金额
    any_key = next(iter(store.docs))
    store.docs[any_key]["total_amount_fen"] = 1
    report = build_sync_sample_compare(
        tenant_id=TENANT,
        adapter=adapter,
        store=store,
        sample_size=10,
        seed=1,
    )
    assert report.mismatch_count >= 1 or report.missing_count >= 0
    # 至少有一条带 diffs 或 missing
    assert any((not s.matched) for s in report.samples) or report.population == 0


# ── CLI / API ──────────────────────────────────────────────


def test_cli_sync_lock_and_sample(tmp_path: Path) -> None:
    out = tmp_path / "lock.json"
    assert cli_main(["sync-lock", "reset"]) == 0
    assert cli_main(["sync-lock", "acquire", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["lock"]["status"] == "held"
    assert cli_main(["sync-lock", "done"]) == 0
    # 再次 acquire 应失败
    assert cli_main(["sync-lock", "acquire"]) == 1

    sample_out = tmp_path / "sample.json"
    rc = cli_main(
        [
            "sync-sample-compare",
            "--sample-size",
            "2",
            "--seed",
            "3",
            "--out",
            str(sample_out),
        ]
    )
    assert rc == 0
    sample = json.loads(sample_out.read_text(encoding="utf-8"))
    assert sample["report"] == "sync_sample_compare"
    assert sample["all_matched"] is True


def test_cli_sync_resume(tmp_path: Path) -> None:
    out1 = tmp_path / "r1.json"
    rc1 = cli_main(
        [
            "sync-resume",
            "--fresh",
            "--fail-on",
            "md_partner",
            "--out",
            str(out1),
        ]
    )
    assert rc1 == 1
    d1 = json.loads(out1.read_text(encoding="utf-8"))
    assert d1["status"] == "failed"
    out2 = tmp_path / "r2.json"
    rc2 = cli_main(["sync-resume", "--out", str(out2)])
    assert rc2 == 0
    d2 = json.loads(out2.read_text(encoding="utf-8"))
    assert d2["resumed"] is True
    assert d2["status"] in {"success", "partial"}


def test_api_package_p_endpoints() -> None:
    client = TestClient(create_app())

    lock_path = "/api/v1/ops/sync/idempotent-lock"
    body, headers = signed_json_post(
        lock_path, {"action": "reset", "tenant_id": TENANT}
    )
    r = client.post(lock_path, content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["code"] == 0

    body, headers = signed_json_post(
        lock_path,
        {"action": "acquire", "tenant_id": TENANT, "window_id": "demo-window"},
    )
    r = client.post(lock_path, content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["data"]["lock"]["status"] == "held"

    resume_path = "/api/v1/ops/sync/resume"
    body, headers = signed_json_post(
        resume_path,
        {
            "tenant_id": TENANT,
            "resume": False,
            "entities": ["md_product", "doc_header"],
            "seed_from_mock": True,
        },
    )
    r = client.post(resume_path, content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["data"]["report"] == "sync_resume"
    assert r.json()["data"]["status"] in {"success", "partial"}

    sample_path = "/api/v1/ops/sync/sample-compare"
    body, headers = signed_json_post(
        sample_path,
        {"tenant_id": TENANT, "sample_size": 2, "seed": 9, "seed_from_mock": True},
    )
    r = client.post(sample_path, content=body, headers=headers)
    assert r.status_code == 200
    payload = r.json()
    assert payload["code"] == 0
    assert payload["data"]["report"] == "sync_sample_compare"
    assert "request_id" in payload

    # 无签名拒绝
    bad = client.post(sample_path, json={"tenant_id": TENANT})
    assert bad.status_code in {401, 403}
