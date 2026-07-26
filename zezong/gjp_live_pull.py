"""管家婆网页会话 → 偷师详情 API → 灌入泽众（取代路径的核心拉数器）。

用法：
  1) scripts/gjp_chrome_cdp.sh 9222 并微信登录管家婆
  2) PYTHONPATH=. python -m zezong.gjp_live_pull --probe
  3) PYTHONPATH=. python -m zezong.gjp_live_pull --sync outbound --limit 200
  4) PYTHONPATH=. python -m zezong.gjp_live_pull --sync sales_return --limit 100

鉴权：优先 CDP 页面 localStorage；或环境变量 GJP_TOKEN + GJP_ESN；或 /tmp/gjp_auth.json
"""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_store import ErpStore
from .gjp_bill_sync import BILL_KINDS, LIST_BODY_TEMPLATE, apply_bill_detail

API_HOST = "https://v9754api.graspishop.com"

# 候选详情路径（偷师探针；命中后写入 SSOT）
DETAIL_CANDIDATES: dict[str, list[str]] = {
    "outbound": ["/apc/bill/salebill/detail"],
    "so": ["/apc/bill/saleorder/detail"],
    "inbound": ["/apc/bill/buybill/detail"],
    "po": ["/apc/bill/buyorder/detail"],
    "sales_return": [
        "/apc/bill/salereturn/detail",
        "/apc/bill/salereturnbill/detail",
        "/apc/bill/saleReturn/detail",
        "/apc/bill/returnsale/detail",
        "/apc/bill/SaleReturnBill/detail",
    ],
    "purchase_return": [
        "/apc/bill/buyreturn/detail",
        "/apc/bill/buyreturnbill/detail",
        "/apc/bill/buyReturn/detail",
        "/apc/bill/returnbuy/detail",
        "/apc/bill/BuyReturnBill/detail",
    ],
    "receipt": [
        "/apc/bill/receivebill/detail",
        "/apc/bill/received/detail",
        "/apc/bill/recvbill/detail",
        "/apc/bill/ReceiveBill/detail",
        "/apc/finance/receivebill/detail",
    ],
    "payment": [
        "/apc/bill/paybill/detail",
        "/apc/bill/payment/detail",
        "/apc/bill/PayBill/detail",
        "/apc/finance/paybill/detail",
    ],
    "other_expense": [
        "/apc/bill/feebill/detail",
        "/apc/bill/FeeBill/detail",
    ],
    "other_in": [
        "/apc/bill/otherinbill/detail",
        "/apc/bill/OtherInBill/detail",
    ],
    "other_out": [
        "/apc/bill/otheroutbill/detail",
        "/apc/bill/OtherOutBill/detail",
    ],
    "stock_transfer": [
        "/apc/bill/transbill/detail",
        "/apc/bill/TransBill/detail",
    ],
    "stock_adjust": [
        "/apc/bill/stockadjustbill/detail",
        "/apc/bill/StockAdjustBill/detail",
    ],
    "stock_check": [
        "/apc/bill/checkstockbill/detail",
        "/apc/bill/CheckStockBill/detail",
    ],
}

REPORT_CANDIDATES: dict[str, list[str]] = {
    "outbound": ["Bill.SaleBillPC"],
    "so": ["Bill.SaleOrderPC"],
    "inbound": ["Bill.BuyBillPC"],
    "po": ["Bill.BuyOrderPC"],
    "sales_return": [
        "Bill.SaleReturnPC",
        "Bill.SaleReturnBillPC",
        "Bill.ReturnSalePC",
    ],
    "purchase_return": [
        "Bill.BuyReturnPC",
        "Bill.BuyReturnBillPC",
        "Bill.ReturnBuyPC",
    ],
    "receipt": ["Bill.ReceiveBillPC", "Bill.ReceivedPC", "Bill.RecvBillPC", "Finance.ReceiveBillPC"],
    "payment": ["Bill.PayBillPC", "Bill.PaymentPC", "Finance.PayBillPC"],
    "other_expense": ["Bill.FeeBillPC", "Bill.FeePC", "Finance.FeeBillPC"],
    "other_in": ["Bill.OtherInBillPC", "Bill.OtherInPC"],
    "other_out": ["Bill.OtherOutBillPC", "Bill.OtherOutPC"],
}

LEARN = Path("/Users/admin/AI_Workspace/zezong-zhiguan/docs/gjp-learning")


def _auth_from_file() -> dict[str, str]:
    for p in (Path("/tmp/gjp_auth.json"), Path("/tmp/gjp_auth_probe.json")):
        if p.exists():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("token") and d.get("esn"):
                    return {"token": str(d["token"]), "esn": str(d["esn"])}
            except Exception:  # noqa: BLE001
                pass
    return {}


def auth_from_env() -> dict[str, str]:
    t = os.environ.get("GJP_TOKEN") or ""
    e = os.environ.get("GJP_ESN") or ""
    if t and e:
        return {"token": t, "esn": e}
    return _auth_from_file()


def auth_from_cdp(cdp: str = "http://127.0.0.1:9222") -> dict[str, str]:
    """从已登录 Chrome 取鉴权。API 头 token 必须用 loginInfo.JWTModelToken（不是 jwtToken）。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(cdp)
            if not browser.contexts:
                return {}
            ctx = browser.contexts[0]
            pages = [pg for pg in ctx.pages if "graspishop" in pg.url]
            page = next((pg for pg in pages if "workSpace" in pg.url), None) or (
                pages[0] if pages else (ctx.pages[0] if ctx.pages else None)
            )
            if page is None:
                return {}
            data = page.evaluate(
                """() => ({
                  loginInfo: sessionStorage.getItem('loginInfo')
                    || localStorage.getItem('loginInfo') || '',
                  esn: sessionStorage.getItem('ESN')
                    || localStorage.getItem('ESN') || '',
                })"""
            )
            token = esn = None
            li_raw = (data or {}).get("loginInfo") or ""
            if li_raw:
                try:
                    li = json.loads(li_raw)
                except Exception:
                    li = {}
                if isinstance(li, dict):
                    # 网页 API 鉴权必须用 JWTModelToken；jwtToken 会导致 RetCode -1
                    token = li.get("JWTModelToken") or li.get("token") or li.get("Token")
                    esn = li.get("ESN") or li.get("esn")
            esn = esn or (data or {}).get("esn")
            if token and esn:
                Path("/tmp/gjp_auth.json").write_text(
                    json.dumps({"token": token, "esn": esn}, ensure_ascii=False),
                    encoding="utf-8",
                )
                return {"token": str(token), "esn": str(esn)}
    except Exception as e:  # noqa: BLE001
        print("cdp_auth_fail", e)
    return {}


def resolve_auth() -> dict[str, str]:
    return auth_from_env() or auth_from_cdp()


def gjp_get(path: str, auth: dict[str, str], *, query: str = "") -> dict[str, Any]:
    url = f"{API_HOST}{path}"
    if query:
        url += ("&" if "?" in url else "?") + query
    req = urllib.request.Request(
        url,
        headers={
            "token": auth["token"],
            "esn": auth["esn"],
            "client-src": "pcweb",
            "Accept": "application/json",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gjp_post(path: str, auth: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{API_HOST}{path}",
        data=data,
        headers={
            "token": auth["token"],
            "esn": auth["esn"],
            "client-src": "pcweb",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def probe_detail_paths(kind: str, bill_id: str, auth: dict[str, str]) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    for path in DETAIL_CANDIDATES.get(kind, []):
        try:
            j = gjp_get(path, auth, query=f"billId={bill_id}")
            ok = j.get("RetCode") == 0 and isinstance(j.get("RetObject"), dict)
            hits.append(
                {
                    "path": path,
                    "ret": j.get("RetCode"),
                    "msg": j.get("RetMessage"),
                    "ok": ok,
                    "has_goods": bool((j.get("RetObject") or {}).get("GoodsList")) if ok else False,
                    "billno": (j.get("RetObject") or {}).get("BillNO") if ok else None,
                }
            )
            if ok:
                break
        except urllib.error.HTTPError as e:
            hits.append({"path": path, "http": e.code, "ok": False})
        except Exception as e:  # noqa: BLE001
            hits.append({"path": path, "error": str(e)[:120], "ok": False})
    return {"kind": kind, "bill_id": bill_id, "hits": hits}


def sync_kind(kind: str, *, limit: int = 100, auth: dict[str, str] | None = None) -> dict[str, Any]:
    auth = auth or resolve_auth()
    if not auth:
        return {"ok": False, "error": "无管家婆登录态：请 CDP 微信登录或设 GJP_TOKEN/GJP_ESN"}

    # 确保 BILL_KINDS 有 detail；探针命中则动态用
    detail_path = (BILL_KINDS.get(kind) or {}).get("detail")
    store = ErpStore(load_config())
    with store._conn() as con:  # noqa: SLF001
        rows = con.execute(
            """
            SELECT doc_no, gjp_bill_id FROM documents d
            WHERE d.doc_type=? AND d.status!='void'
              AND IFNULL(d.gjp_bill_id,'')!=''
              AND NOT EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)
            ORDER BY d.doc_date DESC
            LIMIT ?
            """,
            (kind, limit),
        ).fetchall()
    pending = [dict(r) for r in rows]
    if not pending:
        return {"ok": True, "kind": kind, "synced": 0, "pending": 0, "note": "无待补明细"}

    # 若未知 detail，先用第一条探针
    if not detail_path:
        probe = probe_detail_paths(kind, str(pending[0]["gjp_bill_id"]), auth)
        hit = next((h for h in probe["hits"] if h.get("ok")), None)
        if not hit:
            LEARN.mkdir(parents=True, exist_ok=True)
            (LEARN / f"probe_{kind}.json").write_text(
                json.dumps(probe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            return {"ok": False, "error": "详情路径未命中", "probe": probe}
        detail_path = hit["path"]
        BILL_KINDS[kind] = {
            "report": (REPORT_CANDIDATES.get(kind) or [""])[0],
            "detail": detail_path,
            "doc_type": kind,
        }

    synced = 0
    errors: list[str] = []
    for row in pending:
        bid = str(row["gjp_bill_id"])
        try:
            j = gjp_get(detail_path, auth, query=f"billId={bid}")
            if j.get("RetCode") != 0 or not isinstance(j.get("RetObject"), dict):
                errors.append(f"{row['doc_no']}: RetCode={j.get('RetCode')} {j.get('RetMessage')}")
                continue
            apply_bill_detail(store, j["RetObject"])
            synced += 1
            time.sleep(0.05)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{row['doc_no']}: {e}")
    return {
        "ok": True,
        "kind": kind,
        "detail_path": detail_path,
        "synced": synced,
        "pending": len(pending),
        "errors": errors[:10],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="探针退货/收付款详情路径")
    ap.add_argument("--sync", choices=list(DETAIL_CANDIDATES.keys()), help="同步某类空明细")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--all-empty", action="store_true", help="按缺口依次同步")
    args = ap.parse_args()

    auth = resolve_auth()
    print("auth", "ok" if auth else "MISSING")

    if args.probe:
        store = ErpStore(load_config())
        results = {}
        for kind in ("sales_return", "purchase_return", "receipt", "payment", "outbound"):
            with store._conn() as con:  # noqa: SLF001
                row = con.execute(
                    "SELECT doc_no, gjp_bill_id FROM documents WHERE doc_type=? AND IFNULL(gjp_bill_id,'')!='' LIMIT 1",
                    (kind,),
                ).fetchone()
            if not row:
                results[kind] = {"error": "no billid"}
                continue
            if not auth:
                results[kind] = {"error": "no auth", "sample": dict(row)}
                continue
            results[kind] = probe_detail_paths(kind, str(row["gjp_bill_id"]), auth)
        LEARN.mkdir(parents=True, exist_ok=True)
        out = LEARN / "probe_detail_paths.json"
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        print("wrote", out)
        return

    if args.all_empty:
        order = ["outbound", "sales_return", "purchase_return", "receipt", "payment"]
        for kind in order:
            print("===", kind, flush=True)
            print(json.dumps(sync_kind(kind, limit=args.limit, auth=auth), ensure_ascii=False), flush=True)
        return

    if args.sync:
        print(json.dumps(sync_kind(args.sync, limit=args.limit, auth=auth), ensure_ascii=False, indent=2))
        return

    ap.print_help()


if __name__ == "__main__":
    main()
