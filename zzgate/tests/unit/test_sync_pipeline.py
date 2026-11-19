"""upsert 幂等 + sync_state + 死信跳过。"""

from __future__ import annotations

from pathlib import Path

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.repo.udm_store import MemoryDeadLetterStore, MemorySyncStateStore, MemoryUdmStore
from zzgate.services.sync_pipeline import SyncPipeline

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "gjp_mock_rows.json"
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"

TENANT = "00000000-0000-4000-8000-000000000001"


def _pipeline() -> tuple[SyncPipeline, MemoryUdmStore, MemorySyncStateStore, MemoryDeadLetterStore]:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    state = MemorySyncStateStore()
    dlq = MemoryDeadLetterStore()
    pipe = SyncPipeline(adapter=adapter, store=store, sync_state=state, dead_letters=dlq)
    return pipe, store, state, dlq


def test_upsert_idempotent_doc_count_stable() -> None:
    pipe, store, state, dlq = _pipeline()
    r1 = pipe.run_entity(TENANT, "doc_header")
    count1 = store.count("doc_header", TENANT)
    assert count1 == 4  # 5 raw, 1 dead-letter
    assert r1.rows_dead_letter == 1
    assert r1.rows_inserted == 4
    assert state.get(TENANT, "doc_header") is not None
    assert state.get(TENANT, "doc_header").watermark is not None

    r2 = pipe.run_entity(TENANT, "doc_header")
    count2 = store.count("doc_header", TENANT)
    # 验收：重复同步单据数不变（水位增量只碰重叠行，不新增）
    assert count2 == count1
    assert r2.rows_inserted == 0
    assert dlq.count_open(TENANT, "doc_header") >= 1


def test_dead_letter_does_not_block_batch() -> None:
    pipe, store, _, dlq = _pipeline()
    result = pipe.run_entity(TENANT, "doc_header")
    assert result.status == "partial"
    assert store.count("doc_header", TENANT) == 4
    assert result.rows_dead_letter == 1
    assert dlq.items[0].error_code == "REQUIRED_MISSING"
    assert dlq.items[0].status == "open"


def test_product_sync_dedupe_and_checkpoint() -> None:
    pipe, store, state, _ = _pipeline()
    r = pipe.run_entity(TENANT, "md_product")
    # fixture 3 rows, 2 unique sku (SKU-1001 duplicated)
    assert store.count("md_product", TENANT) == 2
    assert r.rows_dead_letter == 0
    cp = state.get(TENANT, "md_product")
    assert cp is not None
    assert cp.checkpoint.get("rows_ok") == 2

    r2 = pipe.run_entity(TENANT, "md_product")
    assert store.count("md_product", TENANT) == 2
    assert r2.rows_inserted == 0
