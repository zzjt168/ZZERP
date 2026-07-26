"""停租可执行冒烟：销售下订 → 仓库出库 → 财务收款（多角色）。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_rbac import can_write_doc, has_perm
from .erp_store import ErpStore


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("hub") or cfg.get("data_hub") or "")).expanduser()


def run(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    checks: list[dict[str, Any]] = []
    ok = True

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        if not cond:
            ok = False
        checks.append({"name": name, "ok": bool(cond), "detail": detail})

    # 分权铁律
    check("张正博可管操作员", has_perm("张正博", "erp.operators"))
    check("陈犇不管操作员", not has_perm("陈犇", "erp.operators"))
    check("销售可开销订", can_write_doc("王霜琴", "so"))
    check("销售不能出库", not can_write_doc("王霜琴", "outbound"))
    check("仓库可出库", can_write_doc("林凤娟", "outbound"))
    check("财务可收款", can_write_doc("裴衣非", "receipt"))

    sku = f"CUT-{datetime.now().strftime('%H%M%S')}"
    store.upsert_product(sku, "停租冒烟商品", unit="PCS", cost=1, price=10)
    # 仓管入库
    inbound = store.create_document(
        "inbound",
        partner_name="停租冒烟供应商",
        warehouse="默认仓",
        created_by="林凤娟",
        lines=[{"sku": sku, "product_name": "停租冒烟商品", "qty": 5, "price": 1}],
    )
    inbound = store.confirm_document(int(inbound["id"]), user="林凤娟")
    check("仓库入库过账", inbound.get("status") == "confirmed", inbound.get("doc_no", ""))

    so = store.create_document(
        "so",
        partner_name="停租冒烟客户",
        warehouse="默认仓",
        created_by="王霜琴",
        lines=[{"sku": sku, "product_name": "停租冒烟商品", "qty": 2, "price": 10}],
    )
    check("销售开销订", bool(so.get("id")), so.get("doc_no", ""))

    # 仓库转销售单
    out = store.convert_order_to_bill(int(so["id"]), user="林凤娟")
    check("仓库转出库过账", out.get("status") == "confirmed", out.get("doc_no", ""))

    receipt = store.create_document(
        "receipt",
        partner_name="停租冒烟客户",
        created_by="裴衣非",
        total_amt_override=20,
        remark="停租冒烟收款",
    )
    receipt = store.confirm_document(int(receipt["id"]), user="裴衣非")
    check("财务收款过账", receipt.get("status") == "confirmed", receipt.get("doc_no", ""))

    # 往来 / 仓库可写
    try:
        store.upsert_partner("停租冒烟客户B", kind="customer", contact="测", phone="1")
        check("往来建档", True)
    except Exception as e:  # noqa: BLE001
        check("往来建档", False, str(e))
    try:
        store.add_warehouse("停租冒烟仓")
        check("仓库建档", True)
    except Exception as e:  # noqa: BLE001
        check("仓库建档", False, str(e))

    result = {
        "ok": ok,
        "at": datetime.now().isoformat(timespec="seconds"),
        "checks": checks,
        "pass": sum(1 for c in checks if c["ok"]),
        "total": len(checks),
        "boss_line": (
            "停租冒烟全绿：可按 CUTOVER_EXECUTABLE 开试用一周"
            if ok
            else "停租冒烟有红项：先修再试用，管家婆双开别停"
        ),
        "doc": "docs/CUTOVER_EXECUTABLE.md",
    }
    hub = _hub(cfg)
    if hub and hub.exists():
        out_path = hub / "_系统" / "cutover_smoke_latest.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["path"] = str(out_path)
    return result


def main() -> None:
    r = run()
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
