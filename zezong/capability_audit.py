"""能力体检：数据镜像 vs 真开单 vs 菜单覆盖。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_menu import FULL_MENU
from .erp_store import ErpStore
from .gjp_one_click import coverage_rows


def menu_stats() -> dict[str, Any]:
    live = soon = 0
    skipped = 0
    can_new_live: list[str] = []
    for nav in FULL_MENU:
        items = []
        for col in nav.get("columns") or []:
            items.extend(col.get("items") or [])
        if not items:
            if nav.get("score") is False:
                skipped += 1
                continue
            st = nav.get("status") or "soon"
            if st == "live":
                live += 1
            else:
                soon += 1
            continue
        for it in items:
            if it.get("score") is False:
                skipped += 1
                continue
            st = it.get("status") or "soon"
            if st == "live":
                live += 1
                if it.get("can_new"):
                    can_new_live.append(str(it.get("title")))
            else:
                soon += 1
    total = live + soon
    return {
        "live": live,
        "soon": soon,
        "skipped": skipped,
        "live_pct": round(100.0 * live / total, 1) if total else 0,
        "can_new_titles": can_new_live,
    }


def _stock_sum(store: ErpStore, product_id: int, warehouse: str | None = None) -> float:
    with store._conn() as con:  # noqa: SLF001
        if warehouse:
            row = con.execute(
                "SELECT COALESCE(SUM(qty),0) s FROM inventory WHERE product_id=? AND warehouse=?",
                (product_id, warehouse),
            ).fetchone()
        else:
            row = con.execute(
                "SELECT COALESCE(SUM(qty),0) s FROM inventory WHERE product_id=?",
                (product_id,),
            ).fetchone()
        return float(row["s"] or 0)


def e2e_create_convert_confirm(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    out: dict[str, Any] = {"ok": False}
    with store._conn() as con:  # noqa: SLF001
        p = con.execute(
            'SELECT id,sku,name FROM products WHERE IFNULL(sku,"")!="" LIMIT 1'
        ).fetchone()
        c = con.execute(
            "SELECT name FROM partners WHERE kind IN ('customer','both') LIMIT 1"
        ).fetchone()
        srow = con.execute(
            "SELECT name FROM partners WHERE kind IN ('supplier','both') LIMIT 1"
        ).fetchone()
        if not p or not c:
            return {"ok": False, "error": "缺商品或客户"}
        p, c = dict(p), dict(c)
        sname = srow["name"] if srow else "测试供应商"
        q0 = _stock_sum(store, int(p["id"]))

    try:
        # 先保证默认仓有货，再销订转销售（禁止负库存后必须先入库）
        seed = store.create_document(
            "stock_adjust",
            partner_name="体检仓",
            warehouse="默认仓",
            lines=[{"sku": p["sku"], "product_name": p["name"], "qty": 1, "price": 0}],
            created_by="capability_audit",
            remark="体检备货",
        )
        store.confirm_document(int(seed["id"]), user="capability_audit")
        q0 = _stock_sum(store, int(p["id"]))
        so = store.create_document(
            "so",
            partner_name=c["name"],
            lines=[{"sku": p["sku"], "product_name": p["name"], "qty": 1, "price": 9.9}],
            created_by="capability_audit",
            remark="体检开单",
        )
        store.confirm_document(int(so["id"]), user="capability_audit")
        bill = store.convert_order_to_bill(int(so["id"]), user="capability_audit")
        q1 = _stock_sum(store, int(p["id"]))
        inbound = store.create_document(
            "inbound",
            partner_name=sname,
            lines=[{"sku": p["sku"], "product_name": p["name"], "qty": 1, "price": 3}],
            created_by="capability_audit",
        )
        inbound = store.confirm_document(int(inbound["id"]), user="capability_audit")
        try:
            store.void_document(int(bill["id"]), user="capability_audit")
            store.void_document(int(inbound["id"]), user="capability_audit")
            store.force_delete_document(int(so["id"]), user="capability_audit")
            store.void_document(int(seed["id"]), user="capability_audit")
        except Exception as e:  # noqa: BLE001
            out["void_warn"] = str(e)[:160]
        out["stock_after_cleanup"] = _stock_sum(store, int(p["id"]))
        out.update(
            {
                "ok": True,
                "so": so.get("doc_no"),
                "outbound": bill.get("doc_no"),
                "outbound_status": bill.get("status"),
                "stock_before": q0,
                "stock_after_out": q1,
                "inbound": inbound.get("doc_no"),
            }
        )
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:200]
    return out


def e2e_stock_ops(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """移仓 / 盘点 / 调整 过账必须真实动库存。"""
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    out: dict[str, Any] = {"ok": False}
    with store._conn() as con:  # noqa: SLF001
        p = con.execute(
            'SELECT id,sku,name FROM products WHERE IFNULL(sku,"")!="" LIMIT 1'
        ).fetchone()
        if not p:
            return {"ok": False, "error": "缺商品"}
        p = dict(p)
    pid = int(p["id"])
    wh_a, wh_b = "体检仓A", "体检仓B"
    try:
        # 先调整到 A 仓 +10
        adj = store.create_document(
            "stock_adjust",
            partner_name="体检仓",
            warehouse=wh_a,
            lines=[{"sku": p["sku"], "product_name": p["name"], "qty": 10, "price": 0}],
            created_by="capability_audit",
            remark="体检调整",
        )
        store.confirm_document(int(adj["id"]), user="capability_audit")
        qa = _stock_sum(store, pid, wh_a)
        if qa < 10:
            return {"ok": False, "error": f"调整后仓A应为≥10 实际{qa}", "adj": adj.get("doc_no")}

        tr = store.create_document(
            "stock_transfer",
            partner_name="体检仓",
            warehouse=wh_a,
            warehouse_to=wh_b,
            lines=[{"sku": p["sku"], "product_name": p["name"], "qty": 3, "price": 0}],
            created_by="capability_audit",
            remark="体检移仓",
        )
        store.confirm_document(int(tr["id"]), user="capability_audit")
        qa2 = _stock_sum(store, pid, wh_a)
        qb2 = _stock_sum(store, pid, wh_b)
        if abs(qa2 - (qa - 3)) > 0.01 or abs(qb2 - 3) > 0.01:
            return {
                "ok": False,
                "error": f"移仓后 A={qa2} B={qb2} 期望 A={qa-3} B=3",
                "transfer": tr.get("doc_no"),
            }

        # 盘点：账面 qb2，实盘 qb2+1 → +1
        book = qb2
        ck = store.create_document(
            "stock_check",
            partner_name="体检仓",
            warehouse=wh_b,
            lines=[
                {
                    "sku": p["sku"],
                    "product_name": p["name"],
                    "qty": book + 1,
                    "book_qty": book,
                    "price": 0,
                }
            ],
            created_by="capability_audit",
            remark="体检盘点",
        )
        store.confirm_document(int(ck["id"]), user="capability_audit")
        qb3 = _stock_sum(store, pid, wh_b)
        if abs(qb3 - (book + 1)) > 0.01:
            return {"ok": False, "error": f"盘点后 B={qb3} 期望 {book+1}", "check": ck.get("doc_no")}

        # 清理：作废盘点、移仓、调整
        store.void_document(int(ck["id"]), user="capability_audit")
        store.void_document(int(tr["id"]), user="capability_audit")
        store.void_document(int(adj["id"]), user="capability_audit")
        out.update(
            {
                "ok": True,
                "adjust": adj.get("doc_no"),
                "transfer": tr.get("doc_no"),
                "check": ck.get("doc_no"),
                "wh_a_after_adj": qa,
                "wh_b_after_transfer": qb2,
                "wh_b_after_check": qb3,
            }
        )
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:240]
    return out


def run_audit(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    menu = menu_stats()
    cov = coverage_rows(cfg)
    e2e = e2e_create_convert_confirm(cfg)
    stock = e2e_stock_ops(cfg)
    data_score = 90 if all(float(r.get("cover_pct") or 0) >= 99 for r in cov) else 70
    menu_score = float(menu["live_pct"])
    # 进销闭环 40 + 仓存闭环 35 + 底分
    ops_score = 0
    if e2e.get("ok"):
        ops_score += 40
    if stock.get("ok"):
        ops_score += 35
    if ops_score:
        ops_score += 5  # 对账/执行表已接
    # replace_ready：自动化 1–5 绿 → 50；停租要人工一周 → 100
    auto_ok = bool(e2e.get("ok") and stock.get("ok") and data_score >= 90 and menu_score >= 30)
    replace_ready = 50 if auto_ok else 0
    verdict = (
        "自动化门槛已达 50：可安排员工试用一周；未达 100 前别停租"
        if replace_ready >= 50
        else "库齐≠能力齐；不能停租管家婆"
    )
    report = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict,
        "scores": {
            "data_mirror": data_score,
            "menu_live_pct": menu_score,
            "self_billing_ops": ops_score,
            "replace_ready": replace_ready,
        },
        "menu": menu,
        "coverage": cov,
        "e2e": e2e,
        "e2e_stock": stock,
        "boss_line": (
            f"开单闭环={'OK' if e2e.get('ok') else 'FAIL'}；"
            f"仓存移仓盘点={'OK' if stock.get('ok') else 'FAIL'}；"
            f"停租进度 {replace_ready}%（50=可试用一周，100=才能停租）。"
            f"菜单 live 约 {menu['live_pct']}%。"
        ),
        "gate": "docs/REPLACE_READY_GATE.md",
    }
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    path = hub / "_系统" / "capability_audit_latest.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["path"] = str(path)
    except OSError:
        pass
    return report


def main() -> int:
    r = run_audit()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    e2e_ok = (r.get("e2e") or {}).get("ok") and (r.get("e2e_stock") or {}).get("ok")
    return 0 if e2e_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
