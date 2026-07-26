#!/usr/bin/env python3
"""模拟员工试用一天：走销售/进货/库存/收付款，收集不合理处与 bug。"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

BASE = "http://127.0.0.1:8765"
USER = "张正博"  # 实际老板：全权限试用（含操作员分权）


@dataclass
class Finding:
    severity: str  # fatal | bug | ux
    where: str
    detail: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    ok_steps: list[str] = field(default_factory=list)

    def add(self, severity: str, where: str, detail: str) -> None:
        self.findings.append(Finding(severity, where, detail))

    def step(self, msg: str) -> None:
        self.ok_steps.append(msg)


class Client:
    def __init__(self) -> None:
        self.token = ""

    def call(self, method: str, path: str, body: dict | None = None) -> dict[str, Any]:
        data = None
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-Zezong-Token"] = self.token
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except Exception:
                return {"ok": False, "error": f"HTTP {e.code}: {raw[:200]}"}


def stock_of(c: Client, sku: str, warehouse: str) -> float:
    j = c.call("GET", "/api/erp/inventory?q=" + urllib.parse.quote(sku))
    for r in j.get("rows") or []:
        if (r.get("sku") or "") == sku and (r.get("warehouse") or "") == warehouse:
            return float(r.get("stock_qty") if r.get("stock_qty") is not None else r.get("qty") or 0)
    return 0.0


def partner_bal(c: Client, kind: str, name: str) -> float | None:
    j = c.call("GET", f"/api/erp/partner-balances?kind={kind}")
    for r in j.get("rows") or []:
        if (r.get("name") or "") == name:
            return float(r.get("balance") or 0)
    return None


def main() -> int:
    rep = Report()
    c = Client()

    # 0) health
    h = c.call("GET", "/api/health")
    if not h.get("ok", True) and "error" in h:
        # health may not have ok
        pass
    if isinstance(h, dict) and h.get("error") == "请先登录":
        rep.add("bug", "health", "健康检查也要登录不合理")
    else:
        rep.step("服务可达 /api/health")

    # 1) login
    login = c.call("POST", "/api/login", {"user": USER, "password": ""})
    if not login.get("ok"):
        # try first user
        users = c.call("GET", "/api/users")
        names = users.get("users") or []
        if not names:
            print("无法登录：无用户")
            return 2
        login = c.call("POST", "/api/login", {"user": names[0], "password": ""})
    if not login.get("ok"):
        rep.add("fatal", "login", login.get("error") or "登录失败")
        print(json.dumps({"findings": [f.__dict__ for f in rep.findings]}, ensure_ascii=False, indent=2))
        return 1
    c.token = login["token"]
    rep.step(f"登录成功：{login.get('user')}")

    # 2) menu live clicks sanity — sample APIs staff would hit
    menu = c.call("GET", "/api/erp/menu")
    if not menu.get("ok") and "nav" not in menu and "items" not in str(menu):
        rep.add("bug", "menu", f"菜单接口异常: {menu}")
    else:
        rep.step("菜单可拉")

    # 3) pick a real product with stock
    inv = c.call("GET", "/api/erp/inventory")
    rows = inv.get("rows") or []
    if not rows:
        rep.add("fatal", "inventory", "库存为空，无法试用开单")
    else:
        # prefer positive stock
        pick = None
        for r in rows:
            q = float(r.get("stock_qty") if r.get("stock_qty") is not None else r.get("qty") or 0)
            if q >= 5:
                pick = r
                break
        if not pick:
            pick = rows[0]
        sku = pick.get("sku") or ""
        name = pick.get("name") or sku
        wh = pick.get("warehouse") or "默认仓"
        before = stock_of(c, sku, wh)
        rep.step(f"选用商品 {sku} {name} @ {wh} 库存={before}")

        # 4) sales order + outbound
        so = c.call(
            "POST",
            "/api/erp/docs",
            {
                "type": "so",
                "partner": "试用客户-模拟",
                "warehouse": wh,
                "note": "trial-sim",
                "lines": [{"sku": sku, "product_name": name, "qty": 1, "price": 12.5}],
            },
        )
        if not so.get("ok"):
            rep.add("fatal", "so", so.get("error") or str(so))
        else:
            so_id = so["doc"]["id"]
            so_c = c.call("POST", "/api/erp/docs/confirm", {"id": so_id})
            mid = stock_of(c, sku, wh)
            if mid != before:
                rep.add("bug", "so-confirm", f"销售订单过账不该动库存，但 {before}→{mid}")
            else:
                rep.step(f"销售订单过账不动库存 OK ({so['doc'].get('doc_no')})")

            out = c.call(
                "POST",
                "/api/erp/docs",
                {
                    "type": "outbound",
                    "partner": "试用客户-模拟",
                    "warehouse": wh,
                    "note": "trial-sim-out",
                    "lines": [{"sku": sku, "product_name": name, "qty": 1, "price": 12.5}],
                },
            )
            if not out.get("ok"):
                rep.add("fatal", "outbound", out.get("error") or str(out))
            else:
                oid = out["doc"]["id"]
                oc = c.call("POST", "/api/erp/docs/confirm", {"id": oid})
                if not oc.get("ok"):
                    rep.add("fatal", "outbound-confirm", oc.get("error") or str(oc))
                else:
                    after = stock_of(c, sku, wh)
                    if abs(after - (before - 1)) > 0.001:
                        rep.add(
                            "fatal",
                            "outbound-stock",
                            f"销售过账库存不对：期望 {before-1} 实际 {after}",
                        )
                    else:
                        rep.step(f"销售单过账库存 -1 OK ({oc['doc'].get('doc_no')}) → {after}")

                    # void restore
                    vd = c.call("POST", "/api/erp/docs/void", {"id": oid})
                    if not vd.get("ok"):
                        rep.add("fatal", "void", vd.get("error") or str(vd))
                    else:
                        restored = stock_of(c, sku, wh)
                        if abs(restored - before) > 0.001:
                            rep.add(
                                "fatal",
                                "void-stock",
                                f"作废后库存回不来：期望 {before} 实际 {restored}",
                            )
                        else:
                            rep.step(f"销售单作废库存回滚 OK → {restored}")

        # 5) inbound
        before2 = stock_of(c, sku, wh)
        inn = c.call(
            "POST",
            "/api/erp/docs",
            {
                "type": "inbound",
                "partner": "试用供应商-模拟",
                "warehouse": wh,
                "note": "trial-sim-in",
                "lines": [{"sku": sku, "product_name": name, "qty": 2, "price": 8}],
            },
        )
        if not inn.get("ok"):
            rep.add("bug", "inbound", inn.get("error") or str(inn))
        else:
            ic = c.call("POST", "/api/erp/docs/confirm", {"id": inn["doc"]["id"]})
            after2 = stock_of(c, sku, wh)
            if not ic.get("ok"):
                rep.add("bug", "inbound-confirm", ic.get("error") or str(ic))
            elif abs(after2 - (before2 + 2)) > 0.001:
                rep.add("fatal", "inbound-stock", f"进货过账库存不对：期望 {before2+2} 实际 {after2}")
            else:
                rep.step(f"进货单过账 +2 OK → {after2}")
                # cleanup void
                c.call("POST", "/api/erp/docs/void", {"id": inn["doc"]["id"]})
                if abs(stock_of(c, sku, wh) - before2) > 0.001:
                    rep.add("bug", "inbound-void", "进货作废库存未回滚")
                else:
                    rep.step("进货作废回滚 OK")

        # 6) transfer
        wh_b = "试用仓B"
        before_a = stock_of(c, sku, wh)
        # ensure stock
        adj = c.call(
            "POST",
            "/api/erp/docs",
            {
                "type": "stock_adjust",
                "partner": "系统",
                "warehouse": wh,
                "note": "trial-adj",
                "lines": [{"sku": sku, "product_name": name, "qty": 5, "price": 0}],
            },
        )
        if adj.get("ok"):
            c.call("POST", "/api/erp/docs/confirm", {"id": adj["doc"]["id"]})
            before_a = stock_of(c, sku, wh)
        tr = c.call(
            "POST",
            "/api/erp/docs",
            {
                "type": "stock_transfer",
                "partner": "系统",
                "warehouse": wh,
                "warehouse_to": wh_b,
                "note": "trial-tr",
                "lines": [{"sku": sku, "product_name": name, "qty": 2, "price": 0}],
            },
        )
        if not tr.get("ok"):
            rep.add("bug", "transfer", tr.get("error") or str(tr))
        else:
            tc = c.call("POST", "/api/erp/docs/confirm", {"id": tr["doc"]["id"]})
            if not tc.get("ok"):
                rep.add("bug", "transfer-confirm", tc.get("error") or str(tc))
            else:
                qa = stock_of(c, sku, wh)
                qb = stock_of(c, sku, wh_b)
                if abs(qa - (before_a - 2)) > 0.001 or abs(qb - 2) > 0.001 and qb < 2:
                    # qb might have prior stock
                    if abs(qa - (before_a - 2)) > 0.001:
                        rep.add("fatal", "transfer-stock", f"移仓出库仓不对 {before_a}→{qa}")
                    else:
                        rep.step(f"移仓 OK A={qa} B={qb}")
                else:
                    rep.step(f"移仓 OK A={qa} B={qb}")
                c.call("POST", "/api/erp/docs/void", {"id": tr["doc"]["id"]})

        # 7) receipt / balance
        bal0 = partner_bal(c, "customer", "试用客户-模拟")
        # create receivable via outbound
        out2 = c.call(
            "POST",
            "/api/erp/docs",
            {
                "type": "outbound",
                "partner": "试用客户-模拟",
                "warehouse": wh,
                "note": "trial-recv",
                "lines": [{"sku": sku, "product_name": name, "qty": 1, "price": 100}],
            },
        )
        if out2.get("ok"):
            c.call("POST", "/api/erp/docs/confirm", {"id": out2["doc"]["id"]})
            bal1 = partner_bal(c, "customer", "试用客户-模拟")
            if bal1 is None:
                rep.add("bug", "balance", "销售后对账余额找不到客户")
            else:
                rep.step(f"销售后应收余额={bal1}（之前={bal0}）")
            rc = c.call(
                "POST",
                "/api/erp/docs",
                {"type": "receipt", "partner": "试用客户-模拟", "amount": 40, "note": "trial-pay"},
            )
            if not rc.get("ok"):
                rep.add("bug", "receipt", rc.get("error") or str(rc))
            else:
                rcc = c.call("POST", "/api/erp/docs/confirm", {"id": rc["doc"]["id"]})
                if not rcc.get("ok"):
                    rep.add("bug", "receipt-confirm", rcc.get("error") or str(rcc))
                else:
                    bal2 = partner_bal(c, "customer", "试用客户-模拟")
                    if bal1 is not None and bal2 is not None and abs((bal1 - 40) - bal2) > 0.05:
                        rep.add(
                            "bug",
                            "receipt-balance",
                            f"收款后余额不对：{bal1} -40 → 期望 {bal1-40} 实际 {bal2}",
                        )
                    else:
                        rep.step(f"收款后余额 OK → {bal2}")
            # cleanup void outbound+receipt if possible
            if out2.get("ok"):
                c.call("POST", "/api/erp/docs/void", {"id": out2["doc"]["id"]})
            if rc.get("ok"):
                c.call("POST", "/api/erp/docs/void", {"id": rc["doc"]["id"]})

        # cleanup adjust
        if adj.get("ok"):
            c.call("POST", "/api/erp/docs/void", {"id": adj["doc"]["id"]})

    # 8) reports staff clicks
    for path, label in [
        ("/api/erp/partner-balances?kind=customer", "客户对账"),
        ("/api/erp/partner-aging?kind=customer&days=30", "超期应收"),
        ("/api/erp/order-exec?type=so", "销订执行"),
        ("/api/erp/analysis?kind=sales&period=month", "销售分析"),
        ("/api/erp/low-stock?limit=5", "库存预警"),
        ("/api/erp/search?q=" + urllib.parse.quote("试用"), "全局搜索"),
    ]:
        j = c.call("GET", path)
        if j.get("ok") is False and j.get("error"):
            rep.add("bug", label, j.get("error") or str(j))
        else:
            rep.step(f"{label} OK")

    # 9) docs list draft filter
    drafts = c.call("GET", "/api/erp/docs?status=draft&limit=20")
    if drafts.get("ok") is False:
        rep.add("bug", "drafts", drafts.get("error") or str(drafts))
    else:
        rep.step(f"草稿列表 OK rows={len(drafts.get('rows') or [])}")

    # 10) negative stock sell — should warn or block?
    bad = c.call(
        "POST",
        "/api/erp/docs",
        {
            "type": "outbound",
            "partner": "试用客户-模拟",
            "warehouse": "不存在的仓XYZ",
            "note": "trial-neg",
            "lines": [{"sku": "NO_SUCH_SKU_TRIAL", "product_name": "不存在商品", "qty": 999, "price": 1}],
        },
    )
    if bad.get("ok"):
        bc = c.call("POST", "/api/erp/docs/confirm", {"id": bad["doc"]["id"]})
        if bc.get("ok"):
            rep.add(
                "ux",
                "negative-stock",
                "对不存在商品/仓库仍可过账出库（可能造成负库存），员工试用易翻车——应拦截或强警告",
            )
            c.call("POST", "/api/erp/docs/void", {"id": bad["doc"]["id"]})
        else:
            rep.step(f"空商品过账被拦：{bc.get('error')}")
    else:
        rep.step(f"空商品建单被拦：{bad.get('error')}")

    out = {
        "ok_steps": rep.ok_steps,
        "findings": [f.__dict__ for f in rep.findings],
        "summary": {
            "fatal": sum(1 for f in rep.findings if f.severity == "fatal"),
            "bug": sum(1 for f in rep.findings if f.severity == "bug"),
            "ux": sum(1 for f in rep.findings if f.severity == "ux"),
        },
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["summary"]["fatal"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
