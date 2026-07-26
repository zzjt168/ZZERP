"""模拟员工试用：多角色 HTTP 走销订→出库→进货→移仓→收款→作废，并报告不合理点。"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE = "http://127.0.0.1:8765"


class Client:
    def __init__(self, user: str) -> None:
        self.user = user
        self.token = ""

    def call(self, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
        data = None
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-Zezong-Token"] = self.token
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            try:
                return json.loads(raw)
            except Exception:  # noqa: BLE001
                return {"ok": False, "error": f"HTTP {e.code}: {raw[:200]}"}

    def login(self) -> None:
        j = self.call("POST", "/api/login", {"user": self.user, "password": ""})
        if not j.get("ok") or not j.get("token"):
            raise RuntimeError(f"登录失败 {self.user}: {j}")
        self.token = str(j["token"])


def main() -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    ok_steps: list[str] = []

    def bug(sev: str, title: str, detail: str) -> None:
        findings.append({"sev": sev, "title": title, "detail": detail})

    sales = Client("李荣")
    wh = Client("裴向静")
    fin = Client("刘毅")
    for c in (sales, wh, fin):
        c.login()
    ok_steps.append("三角色登录：李荣/裴向静/刘毅")

    products = wh.call("GET", "/api/erp/products?limit=5&only_enabled=1")
    prow = (products.get("rows") or [None])[0]
    if not prow:
        bug("fatal", "没有商品", str(products)[:200])
        return _finish(False, findings, ok_steps)
    sku, pname = prow.get("sku") or prow.get("name"), prow.get("name")
    cust = (wh.call("GET", "/api/erp/partners?kind=customer").get("rows") or [{}])[0].get("name") or "试用客户"
    supp = (wh.call("GET", "/api/erp/partners?kind=supplier").get("rows") or [{}])[0].get("name") or "试用供应商"
    ok_steps.append(f"主数据 {sku} / {cust}")

    def stock_total() -> float:
        inv = wh.call("GET", "/api/erp/inventory?q=" + urllib.parse.quote(str(sku)))
        return sum(float(r.get("stock_qty") if r.get("stock_qty") is not None else r.get("qty") or 0) for r in (inv.get("rows") or []))

    # 销售直接出库应被拦
    bad = sales.call(
        "POST",
        "/api/erp/docs",
        {
            "type": "outbound",
            "partner": cust,
            "warehouse": "默认仓",
            "note": "trial_sim",
            "lines": [{"sku": sku, "product_name": pname, "qty": 1, "price": 9}],
        },
    )
    if bad.get("ok"):
        bug("high", "销售岗仍能开销售出库草稿", str(bad.get("doc", {}).get("doc_no")))
        sales.call("POST", "/api/erp/docs/void", {"id": bad["doc"]["id"]})
    else:
        ok_steps.append("销售不能直接出库: " + str(bad.get("error") or "")[:40])

    q0 = stock_total()
    ids: list[tuple[Client, int]] = []

    # 销订（故意写默认仓）→ 仓库转换（应自动选有货仓）
    so = sales.call(
        "POST",
        "/api/erp/docs",
        {
            "type": "so",
            "partner": cust,
            "warehouse": "默认仓",
            "note": "trial_sim so",
            "lines": [{"sku": sku, "product_name": pname, "qty": 1, "price": 9}],
        },
    )
    if not so.get("ok"):
        bug("fatal", "销售开销订失败", str(so))
        return _finish(False, findings, ok_steps)
    so_id = int(so["doc"]["id"])
    so_wh = str(so["doc"].get("warehouse") or "")
    ok_steps.append(f"销订 {so['doc']['doc_no']} 仓={so_wh}")
    if so_wh == "默认仓":
        # 若默认仓本来就没货，创建 时应已自动改仓
        inv = wh.call("GET", "/api/erp/inventory?q=" + urllib.parse.quote(str(sku)))
        at_def = sum(
            float(r.get("stock_qty") or 0)
            for r in (inv.get("rows") or [])
            if (r.get("warehouse") or "") == "默认仓"
        )
        if at_def < 1:
            bug("high", "默认仓无货时销订未自动改仓", f"warehouse={so_wh} inv={[ (r.get('warehouse'), r.get('stock_qty')) for r in (inv.get('rows') or []) ]}")

    wh.call("POST", "/api/erp/docs/confirm", {"id": so_id})
    bill = wh.call("POST", "/api/erp/docs/convert", {"id": so_id})
    if not bill.get("ok"):
        bug("fatal", "销订转出库失败", str(bill))
        return _finish(False, findings, ok_steps)
    bill_id = int(bill["doc"]["id"])
    ids.append((wh, bill_id))
    ids.append((sales, so_id))
    ok_steps.append(f"转出库 {bill['doc']['doc_no']} 仓={bill['doc'].get('warehouse')}")

    # 进货 / 移仓 / 收款
    inn = wh.call(
        "POST",
        "/api/erp/docs",
        {
            "type": "inbound",
            "partner": supp,
            "warehouse": "默认仓",
            "note": "trial_sim in",
            "lines": [{"sku": sku, "product_name": pname, "qty": 2, "price": 3}],
        },
    )
    if not inn.get("ok"):
        bug("fatal", "进货草稿失败", str(inn))
    else:
        iid = int(inn["doc"]["id"])
        if not wh.call("POST", "/api/erp/docs/confirm", {"id": iid}).get("ok"):
            bug("fatal", "进货过账失败", "")
        else:
            ids.append((wh, iid))
            ok_steps.append("进货过账")

    xfer = wh.call(
        "POST",
        "/api/erp/docs",
        {
            "type": "stock_transfer",
            "partner": "试用",
            "warehouse": "默认仓",
            "warehouse_to": "鄂州1仓",
            "note": "trial_sim xfer",
            "lines": [{"sku": sku, "product_name": pname, "qty": 1, "price": 0}],
        },
    )
    if xfer.get("ok"):
        xid = int(xfer["doc"]["id"])
        xc = wh.call("POST", "/api/erp/docs/confirm", {"id": xid})
        if xc.get("ok"):
            ids.append((wh, xid))
            ok_steps.append("移仓过账")
        else:
            bug("high", "移仓过账失败", str(xc))
            wh.call("POST", "/api/erp/docs/void", {"id": xid})
    else:
        bug("high", "移仓草稿失败", str(xfer))

    bal0 = next(
        (r for r in (fin.call("GET", "/api/erp/partner-balances?kind=customer").get("rows") or []) if r.get("name") == cust),
        None,
    )
    rc = fin.call("POST", "/api/erp/docs", {"type": "receipt", "partner": cust, "amount": 9, "note": "trial_sim rcpt"})
    if not rc.get("ok"):
        bug("fatal", "财务收款失败", str(rc))
    else:
        rid = int(rc["doc"]["id"])
        if fin.call("POST", "/api/erp/docs/confirm", {"id": rid}).get("ok"):
            ids.append((fin, rid))
            bal1 = next(
                (r for r in (fin.call("GET", "/api/erp/partner-balances?kind=customer").get("rows") or []) if r.get("name") == cust),
                None,
            )
            if bal0 and bal1:
                ok_steps.append(f"收款余额 {bal0.get('balance')}→{bal1.get('balance')}")
            else:
                ok_steps.append("收款过账")
        else:
            bug("fatal", "收款过账失败", "")

    # 销售收款应失败
    bad_r = sales.call("POST", "/api/erp/docs", {"type": "receipt", "partner": cust, "amount": 1, "note": "x"})
    if bad_r.get("ok"):
        bug("high", "销售岗能开收款草稿", "")
        sales.call("POST", "/api/erp/docs/void", {"id": bad_r["doc"]["id"]})
    else:
        ok_steps.append("销售不能收款")

    # 作废回滚
    for client, did in reversed(ids):
        v = client.call("POST", "/api/erp/docs/void", {"id": did})
        if not v.get("ok"):
            # 仓库可代作废部分销售单据
            v = wh.call("POST", "/api/erp/docs/void", {"id": did})
        if not v.get("ok"):
            bug("fatal", f"作废失败 {did}", str(v))
        else:
            ok_steps.append(f"作废 {did}")

    q1 = stock_total()
    if abs(q1 - q0) > 0.05:
        bug("fatal", "作废后库存未回起点", f"{q0}→{q1}")
    else:
        ok_steps.append(f"库存回滚 OK ({q1})")

    aging = fin.call("GET", "/api/erp/partner-aging?kind=customer&days=30")
    if not aging.get("ok"):
        bug("high", "超期应收失败", str(aging))
    else:
        ok_steps.append(f"超期应收 {aging.get('overdue_count')}")

    fatal = sum(1 for f in findings if f["sev"] == "fatal")
    high = sum(1 for f in findings if f["sev"] == "high")
    return _finish(fatal == 0, findings, ok_steps, trial_pass_sim=(fatal == 0 and high == 0))


def _finish(
    ok: bool,
    findings: list[dict[str, Any]],
    ok_steps: list[str],
    trial_pass_sim: bool | None = None,
) -> dict[str, Any]:
    fatal = sum(1 for f in findings if f["sev"] == "fatal")
    high = sum(1 for f in findings if f["sev"] == "high")
    med = sum(1 for f in findings if f["sev"] == "med")
    out = {
        "ok": ok,
        "trial_pass_sim": trial_pass_sim if trial_pass_sim is not None else (fatal == 0 and high == 0),
        "findings": findings,
        "ok_steps": ok_steps,
        "counts": {"fatal": fatal, "high": high, "med": med},
    }
    hub = Path("/Users/admin/ai-hq/泽众人效管理系统/_系统")
    hub.mkdir(parents=True, exist_ok=True)
    (hub / "trial_sim_latest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    import pprint

    pprint.pp(main())
