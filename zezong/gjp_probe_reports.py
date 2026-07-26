"""探针管家婆 PC 报表名（退货/收付款），把 BILL_KINDS 里未验证项钉死。

前置：
  bash scripts/gjp_chrome_cdp.sh
  在弹出的 Chrome 里微信扫码登录管家婆
  PYTHONPATH=. python -m zezong.gjp_probe_reports

或手动：
  GJP_API_BASE=https://v9754api.graspishop.com GJP_TOKEN=... GJP_ESN=... \\
    PYTHONPATH=. python -m zezong.gjp_probe_reports
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .gjp_bill_sync import BILL_KINDS, LIST_BODY_TEMPLATE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "gjp-learning" / "probe_reports.json"


def _cdp_headers() -> tuple[str, str, str] | None:
    """从已登录 Chrome 页取 token/esn/api host（需 playwright）。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    port = int(os.environ.get("GJP_CDP_PORT", "9222"))
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
            ctx = browser.contexts[0] if browser.contexts else None
            if not ctx:
                return None
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            # localStorage / cookie 常见键
            data = page.evaluate(
                """() => {
                  const pick = (obj, keys) => {
                    for (const k of keys) {
                      const v = obj[k];
                      if (v) return String(v);
                    }
                    return '';
                  };
                  const ls = { ...localStorage };
                  const token = pick(ls, ['token','Token','TOKEN','access_token']);
                  const esn = pick(ls, ['esn','ESN','Esn','enterpriseSn']);
                  let base = '';
                  try {
                    const u = new URL(location.href);
                    // 页面常跳到 web，API 在 *api.graspishop.com
                    base = ls.apiUrl || ls.ApiUrl || '';
                  } catch (e) {}
                  return { token, esn, base, href: location.href, lsKeys: Object.keys(ls).slice(0,40) };
                }"""
            )
            token = (data or {}).get("token") or ""
            esn = (data or {}).get("esn") or ""
            base = (data or {}).get("base") or os.environ.get("GJP_API_BASE", "")
            if token and esn:
                if not base:
                    base = os.environ.get("GJP_API_BASE", "https://v9754api.graspishop.com")
                return base.rstrip("/"), token, esn
            print("CDP session present but token/esn not in localStorage keys:", (data or {}).get("lsKeys"))
    except Exception as e:  # noqa: BLE001
        print("CDP connect failed:", e)
    return None


def _env_headers() -> tuple[str, str, str] | None:
    base = os.environ.get("GJP_API_BASE", "").rstrip("/")
    token = os.environ.get("GJP_TOKEN", "")
    esn = os.environ.get("GJP_ESN", "")
    if base and token and esn:
        return base, token, esn
    return None


def _post_report(base: str, token: str, esn: str, report: str) -> dict[str, Any]:
    url = f"{base}/apc/report540/summary?reportname={report}&pageindex=1&pagesize=5&ordertype=2&orderfield=billdate"
    body = json.dumps(LIST_BODY_TEMPLATE, ensure_ascii=False).encode()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "token": token,
            "esn": esn,
            "client-src": "pcweb",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        return {"RetCode": e.code, "RetMessage": e.read().decode("utf-8", errors="replace")[:200]}
    except Exception as e:  # noqa: BLE001
        return {"RetCode": -1, "RetMessage": str(e)}


def _get_detail(base: str, token: str, esn: str, path: str, bill_id: Any) -> dict[str, Any]:
    url = f"{base}{path}?billId={bill_id}&AllGroupInHead=0"
    req = urllib.request.Request(
        url,
        headers={"token": token, "esn": esn, "client-src": "pcweb"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as e:  # noqa: BLE001
        return {"RetCode": -1, "RetMessage": str(e)}


def probe() -> dict[str, Any]:
    auth = _env_headers() or _cdp_headers()
    if not auth:
        results = {
            "ok": False,
            "error": "无 token。先 bash scripts/gjp_chrome_cdp.sh 扫码登录，或设 GJP_API_BASE/GJP_TOKEN/GJP_ESN",
        }
        OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return results
    base, token, esn = auth
    results: dict[str, Any] = {"ok": True, "base": base, "kinds": {}}
    for kind, meta in BILL_KINDS.items():
        if meta.get("verified"):
            results["kinds"][kind] = {"status": "already_verified", "report": meta["report"]}
            continue
        reports = meta.get("report_candidates") or [meta["report"]]
        details = meta.get("detail_candidates") or [meta["detail"]]
        hit = None
        for report in reports:
            data = _post_report(base, token, esn, report)
            code = data.get("RetCode")
            rows = data.get("RetObject") if isinstance(data.get("RetObject"), list) else []
            ok = code in (0, "0") and isinstance(rows, list)
            entry = {
                "report": report,
                "RetCode": code,
                "RetMessage": data.get("RetMessage"),
                "rows": len(rows) if isinstance(rows, list) else 0,
                "sample_billno": (rows[0].get("billno") if rows else None),
                "sample_billid": (rows[0].get("billid") if rows else None),
            }
            if ok:
                bill_id = rows[0].get("billid") if rows else None
                detail_hit = None
                if bill_id is not None:
                    for path in details:
                        d = _get_detail(base, token, esn, path, bill_id)
                        if d.get("RetCode") in (0, "0") and d.get("RetObject"):
                            obj = d["RetObject"]
                            if isinstance(obj, list):
                                obj = obj[0] if obj else {}
                            goods = obj.get("GoodsList") or []
                            detail_hit = {
                                "path": path,
                                "BillNO": obj.get("BillNO"),
                                "goods_n": len(goods) if isinstance(goods, list) else 0,
                            }
                            break
                entry["detail"] = detail_hit
                hit = entry
                break
            # 保留失败痕迹
            results.setdefault("_fails", {}).setdefault(kind, []).append(entry)
        results["kinds"][kind] = hit or {"status": "no_hit"}
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2)[:4000])
    print(f"\n→ {OUT}")
    return results


def main() -> None:
    probe()


if __name__ == "__main__":
    main()
