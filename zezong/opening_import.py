"""期初开账导入（停租维度 D1）。

对齐 docs/OPENING_AND_COST_ACCEPTANCE.md §B：
  期初库存 / 期初应收 / 期初应付 / 现金银行期初
幂等：同一 opening_date + batch 重复导入不翻倍。

用法：
  PYTHONPATH=. python -m zezong.opening_import --date 2026-07-25 --from payload.json
  PYTHONPATH=. python -m zezong.opening_import --demo   # 沙箱演示 O1–O4
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from .archive_store import ArchiveStore
from .config import load_config
from .erp_store import ErpStore

SETTING_KEY = "opening_batches"
REMARK_TAG = "[OPENING]"


def _batch_id(opening_date: str, batch: str = "default") -> str:
    d = str(opening_date or "").strip()[:10]
    b = str(batch or "default").strip() or "default"
    return f"OPEN:{d}:{b}"


def _find_existing(store: ErpStore, bill_id: str) -> dict[str, Any] | None:
    with store._conn() as con:  # noqa: SLF001
        row = con.execute(
            "SELECT id, doc_no, status, doc_type FROM documents WHERE gjp_bill_id=? LIMIT 1",
            (bill_id,),
        ).fetchone()
    return dict(row) if row else None


def import_opening(
    store: ErpStore,
    *,
    opening_date: str,
    stock: list[dict[str, Any]] | None = None,
    ar: list[dict[str, Any]] | None = None,
    ap: list[dict[str, Any]] | None = None,
    cash: list[dict[str, Any]] | None = None,
    batch: str = "default",
    force: bool = False,
    dry_run: bool = False,
    user: str = "opening_import",
) -> dict[str, Any]:
    """导入一期初开账。

    stock 行：{sku, name?, warehouse, qty, cost}
    ar/ap 行：{partner, amount}  （正数 = 欠款）
    cash 行：{account, opening}  （结算账户名 + 期初余额）
    """
    opening_date = str(opening_date or "").strip()[:10]
    if len(opening_date) < 10:
        raise ValueError("opening_date 须为 YYYY-MM-DD")
    bid = _batch_id(opening_date, batch)
    batches = store.get_setting(SETTING_KEY, {}) or {}
    if not isinstance(batches, dict):
        batches = {}
    if bid in batches and not force:
        return {
            "ok": True,
            "skipped": True,
            "batch_id": bid,
            "reason": "本开账日已导入过（幂等）。若要重做请 --force（会再建单，慎用）",
            "prev": batches.get(bid),
        }

    stock = list(stock or [])
    ar = list(ar or [])
    ap = list(ap or [])
    cash = list(cash or [])
    created: list[dict[str, Any]] = []
    summary = {
        "stock_lines": 0,
        "stock_qty": 0.0,
        "ar_amt": 0.0,
        "ap_amt": 0.0,
        "cash_accounts": 0,
    }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "batch_id": bid,
            "opening_date": opening_date,
            "would_stock": len(stock),
            "would_ar": len(ar),
            "would_ap": len(ap),
            "would_cash": len(cash),
        }

    # —— 期初库存：按仓拆单 ——
    by_wh: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in stock:
        sku = str(row.get("sku") or "").strip()
        qty = float(row.get("qty") or 0)
        if not sku or abs(qty) < 1e-12:
            continue
        wh = str(row.get("warehouse") or "默认仓").strip() or "默认仓"
        cost = float(row.get("cost") or row.get("price") or 0)
        name = str(row.get("name") or row.get("product_name") or sku).strip()
        by_wh[wh].append(
            {
                "sku": sku,
                "product_name": name,
                "qty": qty,
                "price": cost,
                "warehouse": wh,
            }
        )
        summary["stock_lines"] += 1
        summary["stock_qty"] += qty

    for wh, lines in by_wh.items():
        bill = f"{bid}:STOCK:{wh}"
        exist = _find_existing(store, bill)
        if exist and exist.get("status") == "confirmed" and not force:
            created.append({"doc_type": "opening_stock", "skipped": True, **exist})
            continue
        doc = store.create_document(
            "opening_stock",
            partner_name="期初开账",
            doc_date=opening_date,
            warehouse=wh,
            remark=f"{REMARK_TAG} {bid}",
            created_by=user,
            lines=lines,
            gjp_bill_id=bill,
        )
        doc = store.confirm_document(int(doc["id"]), user=user)
        created.append(
            {
                "doc_type": "opening_stock",
                "id": doc["id"],
                "doc_no": doc["doc_no"],
                "warehouse": wh,
                "lines": len(lines),
            }
        )

    # —— 期初应收 / 应付：一户一单 ——
    for kind, rows, dtype in (
        ("ar", ar, "opening_ar"),
        ("ap", ap, "opening_ap"),
    ):
        for row in rows:
            partner = str(row.get("partner") or row.get("name") or "").strip()
            amt = float(row.get("amount") or row.get("balance") or 0)
            if not partner or abs(amt) < 0.005:
                continue
            bill = f"{bid}:{kind.upper()}:{partner}"
            exist = _find_existing(store, bill)
            if exist and exist.get("status") == "confirmed" and not force:
                created.append({"doc_type": dtype, "skipped": True, **exist})
                continue
            doc = store.create_document(
                dtype,
                partner_name=partner,
                doc_date=opening_date,
                remark=f"{REMARK_TAG} {bid}",
                created_by=user,
                total_amt_override=amt,
                gjp_bill_id=bill,
            )
            doc = store.confirm_document(int(doc["id"]), user=user)
            created.append(
                {"doc_type": dtype, "id": doc["id"], "doc_no": doc["doc_no"], "partner": partner, "amount": amt}
            )
            if kind == "ar":
                summary["ar_amt"] += amt
            else:
                summary["ap_amt"] += amt

    # —— 现金银行期初：写结算账户 opening ——
    if cash:
        arch = ArchiveStore(store)
        data = arch.list("settle") or {}
        rows = list(data.get("rows") or []) if isinstance(data, dict) else list(data or [])
        by_name = {str(r.get("name") or "").strip(): r for r in rows if r.get("name")}
        changed = False
        for row in cash:
            name = str(row.get("account") or row.get("name") or "").strip()
            opening = float(row.get("opening") or row.get("balance") or 0)
            if not name:
                continue
            if name in by_name:
                by_name[name]["opening"] = opening
                if "balance" not in by_name[name] or abs(float(by_name[name].get("balance") or 0)) < 1e-9:
                    by_name[name]["balance"] = opening
            else:
                new_row = {
                    "id": f"open{abs(hash(name)) % 10_000_000:07d}",
                    "code": "",
                    "name": name,
                    "mnemonic": "",
                    "opening": opening,
                    "balance": opening,
                    "pinned": False,
                }
                rows.append(new_row)
                by_name[name] = new_row
            summary["cash_accounts"] += 1
            changed = True
        if changed:
            store.set_setting("archive_settle", {"rows": rows})

    meta = {
        "batch_id": bid,
        "opening_date": opening_date,
        "summary": summary,
        "docs": created,
        "at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }
    batches[bid] = meta
    store.set_setting(SETTING_KEY, batches)
    store.set_setting("opening_date", opening_date)
    return {"ok": True, "skipped": False, **meta}


def load_payload(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("JSON 须为对象：{opening_date, stock, ar, ap, cash}")
    return raw


def demo_payload() -> dict[str, Any]:
    return {
        "opening_date": "2026-07-01",
        "batch": "demo",
        "stock": [
            {"sku": "OPEN-SKU-A", "name": "期初测A", "warehouse": "仓A", "qty": 10, "cost": 5},
            {"sku": "OPEN-SKU-B", "name": "期初测B", "warehouse": "仓A", "qty": 4, "cost": 8},
            {"sku": "OPEN-SKU-A", "name": "期初测A", "warehouse": "仓B", "qty": 3, "cost": 5},
        ],
        "ar": [{"partner": "期初客户甲", "amount": 10000}],
        "ap": [{"partner": "期初供应商乙", "amount": 3000}],
        "cash": [{"account": "期初现金", "opening": 5000}],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="泽众期初开账导入")
    ap.add_argument("--date", help="开账日 YYYY-MM-DD")
    ap.add_argument("--from", dest="src", help="JSON 文件路径")
    ap.add_argument("--batch", default="default")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--demo", action="store_true", help="用演示数据跑一遍（写临时库请用测试）")
    args = ap.parse_args(argv)

    cfg = load_config()
    store = ErpStore(cfg)

    if args.demo:
        payload = demo_payload()
    elif args.src:
        payload = load_payload(Path(args.src))
    else:
        print("需要 --from payload.json 或 --demo", file=sys.stderr)
        return 2

    opening_date = args.date or str(payload.get("opening_date") or "")
    try:
        result = import_opening(
            store,
            opening_date=opening_date,
            stock=payload.get("stock"),
            ar=payload.get("ar"),
            ap=payload.get("ap"),
            cash=payload.get("cash"),
            batch=str(payload.get("batch") or args.batch),
            force=args.force,
            dry_run=args.dry_run,
        )
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
