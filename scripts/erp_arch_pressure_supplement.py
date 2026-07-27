#!/usr/bin/env python3
"""架构级压力测试补充：并发超卖 / 业财红冲 / 多单位中间件 / 性能口径。"""
from __future__ import annotations

import json
import resource
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

DB = Path("/Users/admin/ai-hq/泽众人效管理系统/_系统/zezong_erp.db")
TAG = "SIM-ARCH"
OUT = Path(__file__).resolve().parents[1] / "docs" / "_pressure_arch_supplement.json"


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)


def _worker_confirm(args: tuple[int, str]) -> dict:
    doc_id, db = args
    from zezong.erp_store import ErpStore

    s = ErpStore()
    s.path = Path(db)
    t0 = time.perf_counter()
    try:
        s.confirm_document(int(doc_id), user="arch-race")
        return {"ok": True, "doc_id": doc_id, "ms": (time.perf_counter() - t0) * 1000, "err": None}
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "doc_id": doc_id,
            "ms": (time.perf_counter() - t0) * 1000,
            "err": str(e)[:240],
        }


def purge_tag(store) -> None:
    with store._conn() as con:
        rows = con.execute(
            "SELECT id, status FROM documents WHERE remark LIKE ? OR partner_name LIKE ?",
            (f"%{TAG}%", f"%{TAG}%"),
        ).fetchall()
    for r in rows:
        did = int(r["id"])
        try:
            if r["status"] == "draft":
                with store._conn() as con:
                    con.execute("DELETE FROM document_lines WHERE document_id=?", (did,))
                    con.execute("DELETE FROM documents WHERE id=?", (did,))
            elif r["status"] == "confirmed":
                try:
                    store.red_storno_document(did, user="arch-clean", auto_red_cash=True)
                except Exception:  # noqa: BLE001
                    with store._conn() as con:
                        con.execute(
                            "UPDATE documents SET status='void', gjp_state='作废' WHERE id=?",
                            (did,),
                        )
        except Exception:  # noqa: BLE001
            pass
    with store._conn() as con:
        pids = [
            int(x["id"])
            for x in con.execute("SELECT id FROM products WHERE sku LIKE ?", (f"{TAG}%",)).fetchall()
        ]
        for pid in pids:
            con.execute("DELETE FROM stock_moves WHERE product_id=?", (pid,))
            con.execute("DELETE FROM inventory WHERE product_id=?", (pid,))
            con.execute("DELETE FROM product_units WHERE product_id=?", (pid,))
            con.execute("DELETE FROM products WHERE id=?", (pid,))


def main() -> None:
    from zezong.erp_store import ErpStore

    store = ErpStore()
    R: dict = {"tag": TAG, "tests": {}, "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
    purge_tag(store)

    # A: concurrent oversell
    sku = f"{TAG}-RACE"
    pid = store.upsert_product(sku, f"{TAG} 并发超卖", "个", cost=5, price=10)
    store.set_stock_qty(pid, 1.0, warehouse="默认仓")
    drafts = []
    for i in range(8):
        d = store.create_document(
            "outbound",
            partner_name=f"{TAG}-C{i}",
            warehouse="默认仓",
            remark=f"{TAG} concurrent {i}",
            created_by="arch",
            lines=[
                {
                    "sku": sku,
                    "product_name": f"{TAG} 并发超卖",
                    "qty": 1,
                    "price": 10,
                    "warehouse": "默认仓",
                }
            ],
        )
        drafts.append(int(d["id"]))

    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_worker_confirm, (did, str(DB))) for did in drafts]
        results = [f.result() for f in as_completed(futs)]
    elapsed = (time.perf_counter() - t0) * 1000
    ok_n = sum(1 for r in results if r["ok"])
    fail_n = sum(1 for r in results if not r["ok"])
    with store._conn() as con:
        row = con.execute(
            "SELECT qty FROM inventory WHERE product_id=? AND warehouse=?",
            (pid, "默认仓"),
        ).fetchone()
    qty_after = float(row["qty"]) if row else None
    R["tests"]["concurrent_oversell"] = {
        "setup": "stock=1, 8 processes confirm qty=1",
        "ok_confirms": ok_n,
        "failed_confirms": fail_n,
        "qty_after": qty_after,
        "elapsed_ms": round(elapsed, 1),
        "per_call_ms": sorted([round(r["ms"], 1) for r in results]),
        "calls_over_2s": sum(1 for r in results if r["ms"] > 2000),
        "rss_mb": round(rss_mb(), 2),
        "oversell": bool((qty_after is not None and qty_after < -1e-9) or ok_n > 1),
        "verdict": (
            "PASS防超卖"
            if ok_n == 1 and fail_n == 7 and abs((qty_after or 0)) < 1e-9
            else ("FAIL超卖" if ok_n > 1 or (qty_after or 0) < -1e-9 else "CHECK")
        ),
        "sample_errors": [r["err"] for r in results if r["err"]][:3],
    }
    purge_tag(store)

    # B: finance linkage
    sku2 = f"{TAG}-AR"
    pid2 = store.upsert_product(sku2, f"{TAG} 业财", "个", cost=40, price=100)
    store.set_stock_qty(pid2, 20, "默认仓")
    out = store.create_document(
        "outbound",
        partner_name=f"{TAG}-客户",
        warehouse="默认仓",
        remark=f"{TAG} ar",
        created_by="arch",
        lines=[
            {
                "sku": sku2,
                "product_name": f"{TAG} 业财",
                "qty": 2,
                "price": 100,
                "warehouse": "默认仓",
            }
        ],
    )
    t_c0 = time.perf_counter()
    store.confirm_document(int(out["id"]), user="arch")
    confirm_ms = (time.perf_counter() - t_c0) * 1000
    rcpt = store.create_document(
        "receipt",
        partner_name=f"{TAG}-客户",
        remark=f"{TAG} paid",
        created_by="arch",
        total_amt_override=200,
        ref_doc_no=out["doc_no"],
    )
    store.confirm_document(int(rcpt["id"]), user="arch")

    t_r0 = time.perf_counter()
    block_err = None
    try:
        store.red_storno_document(int(out["id"]), user="arch")
    except Exception as e:  # noqa: BLE001
        block_err = str(e)
    block_ms = (time.perf_counter() - t_r0) * 1000
    rcpt_st = store.get_document(int(rcpt["id"])).get("status")

    t_a0 = time.perf_counter()
    auto_err = None
    auto_red = None
    try:
        auto_red = store.red_storno_document(int(out["id"]), user="arch", auto_red_cash=True)
    except Exception as e:  # noqa: BLE001
        auto_err = str(e)
    auto_ms = (time.perf_counter() - t_a0) * 1000
    rcpt_after = store.get_document(int(rcpt["id"]))
    out_after = store.get_document(int(out["id"]))

    R["tests"]["finance_linkage"] = {
        "scenario": "outbound+receipt(ref) → red_storno",
        "outbound": out["doc_no"],
        "receipt": rcpt["doc_no"],
        "default_block": bool(block_err),
        "default_error": (block_err or "")[:200],
        "default_latency_ms": round(block_ms, 1),
        "receipt_still_confirmed_when_blocked": rcpt_st == "confirmed",
        "auto_red_cash_ok": auto_err is None and auto_red is not None,
        "auto_error": auto_err,
        "auto_latency_ms": round(auto_ms, 1),
        "outbound_gjp_after_auto": out_after.get("gjp_state"),
        "receipt_gjp_after_auto": rcpt_after.get("gjp_state"),
        "confirm_outbound_ms": round(confirm_ms, 1),
        "verdict": (
            "PASS业财闸门+联动"
            if block_err and auto_err is None and str(out_after.get("gjp_state") or "") == "已红冲"
            else "CHECK"
        ),
    }
    purge_tag(store)

    # C: multi-unit middleware
    sku3 = f"{TAG}-U"
    pid3 = store.upsert_product(sku3, f"{TAG} 单位", "个", cost=0.5, price=1)
    with store._conn() as con:
        con.execute("DELETE FROM product_units WHERE product_id=?", (pid3,))
        con.execute(
            "INSERT INTO product_units(product_id,unit_name,rate,is_base) VALUES(?,?,?,?)",
            (pid3, "个", 1.0, 1),
        )
        con.execute(
            "INSERT INTO product_units(product_id,unit_name,rate,is_base) VALUES(?,?,?,?)",
            (pid3, "盘", 6000.0, 0),
        )
        con.execute("UPDATE products SET use_multi_unit=1, unit=? WHERE id=?", ("个", pid3))
    store.set_stock_qty(pid3, 6000, "默认仓")
    t_u0 = time.perf_counter()
    d_u = store.create_document(
        "outbound",
        partner_name=f"{TAG}-U",
        warehouse="默认仓",
        remark=f"{TAG} unit mw",
        created_by="arch",
        lines=[
            {
                "sku": sku3,
                "product_name": f"{TAG} 单位",
                "qty": 1,
                "price": 6000,
                "unit": "盘",
                "warehouse": "默认仓",
            }
        ],
    )
    full = store.get_document(int(d_u["id"]))
    line = (full.get("lines") or [{}])[0]
    store.confirm_document(int(d_u["id"]), user="arch")
    unit_ms = (time.perf_counter() - t_u0) * 1000
    with store._conn() as con:
        row = con.execute(
            "SELECT qty FROM inventory WHERE product_id=? AND warehouse=?",
            (pid3, "默认仓"),
        ).fetchone()
    qty_u = float(row["qty"]) if row else None
    line_qty = float(line.get("qty") or 0)
    R["tests"]["multi_unit_middleware"] = {
        "approach": "create_document 入口 _normalize_qty_to_base，不改 _move_stock",
        "input": {"qty": 1, "unit": "盘", "rate": 6000},
        "stored_line_qty": line_qty,
        "stored_line_unit": line.get("unit"),
        "note": line.get("note"),
        "stock_after": qty_u,
        "expected_stock": 0,
        "latency_ms": round(unit_ms, 1),
        "verdict": (
            "PASS中间件换算"
            if qty_u is not None
            and abs(qty_u) < 1e-9
            and abs(line_qty - 6000) < 1e-6
            else "FAIL"
        ),
    }
    purge_tag(store)

    OUT.write_text(json.dumps(R, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
