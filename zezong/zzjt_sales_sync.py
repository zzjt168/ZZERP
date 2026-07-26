"""zzjt.net 销售快照同步：网站询盘/订单 → 泽众智管销售作战。

优先：
1) 公共 /api/health（网站底盘）
2) Bearer AGENT_SERVICE_TOKEN → /api/agent/v1/sales-snapshot（若已部署）
3) Admin cookie：POST /api/admin/auth 后拉 trade/overview + rfqs + orders
4) 本地缓存 JSON（离线也能看上次）

凭证只从本机文件/环境变量读，不写进 git。
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar

from .config import load_config
from .product_lines import PRODUCT_LINES


DEFAULT_BASE = "https://zzjt.net"

# 产品类型 / SKU / 文案 → 三线
_LINE_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "terminal",
        re.compile(
            r"(端子|连接器|connector|terminal|高压|防水连接|szcnt|automotive)",
            re.I,
        ),
    ),
    (
        "embroidery",
        re.compile(
            r"(绣花|帽子|帽|embroidery|hat|cap|headwear|箱包|手袋|bag)",
            re.I,
        ),
    ),
    (
        "packaging",
        re.compile(
            r"(包装|礼盒|香水盒|腕表|packaging|gift\s*box|perfume|watch\s*box|纸盒)",
            re.I,
        ),
    ),
]


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def snapshot_path(cfg: dict[str, Any]) -> Path:
    return _hub(cfg) / "销售贡献" / "zzjt-sales-snapshot.json"


def credentials_path(cfg: dict[str, Any]) -> Path:
    return _hub(cfg) / "_系统" / "zzjt_credentials.local.json"


def zzjt_cfg(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    z = dict(cfg.get("zzjt") or {})
    z.setdefault("base_url", DEFAULT_BASE)
    z.setdefault("zh_home", f"{z['base_url'].rstrip('/')}/zh")
    z.setdefault("admin_rfqs_url", f"{z['base_url'].rstrip('/')}/admin/rfqs")
    z.setdefault("admin_orders_url", f"{z['base_url'].rstrip('/')}/admin/orders")
    # 三线深链（中文站类目）
    z.setdefault(
        "line_links",
        {
            "terminal": f"{z['base_url'].rstrip('/')}/zh/c/automotive-connectors",
            "embroidery": f"{z['base_url'].rstrip('/')}/zh/c/embroidery-hats",
            "packaging": f"{z['base_url'].rstrip('/')}/zh/c/luxury-packaging",
        },
    )
    return z


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 20,
    opener: Any | None = None,
) -> tuple[int, Any]:
    data = None
    hdrs = {"Accept": "application/json", "User-Agent": "zezong-zhiguan/1.0"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=hdrs, method=method)
    open_fn = opener.open if opener is not None else urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            code = getattr(resp, "status", None) or resp.getcode()
            try:
                return int(code), json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                return int(code), {"_raw": raw}
    except HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return int(e.code), json.loads(raw) if raw else {"error": str(e)}
        except json.JSONDecodeError:
            return int(e.code), {"error": str(e), "_raw": raw}
    except URLError as e:
        return 0, {"error": str(e.reason if hasattr(e, "reason") else e)}


def load_credentials(cfg: dict[str, Any]) -> dict[str, str]:
    """环境变量优先，其次资料库本地文件（gitignore）。"""
    out: dict[str, str] = {}
    email = (os.environ.get("ZZJT_ADMIN_EMAIL") or "").strip()
    password = (os.environ.get("ZZJT_ADMIN_PASSWORD") or "").strip()
    token = (os.environ.get("AGENT_SERVICE_TOKEN") or os.environ.get("ZZJT_AGENT_TOKEN") or "").strip()
    path = credentials_path(cfg)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            email = email or str(data.get("admin_email") or "").strip()
            password = password or str(data.get("admin_password") or "").strip()
            token = token or str(data.get("agent_service_token") or "").strip()
        except Exception:  # noqa: BLE001
            pass
    # config.json 可只写 email，密码仍走本地文件
    z = cfg.get("zzjt") or {}
    email = email or str(z.get("admin_email") or "").strip()
    if email:
        out["admin_email"] = email
    if password:
        out["admin_password"] = password
    if token:
        out["agent_service_token"] = token
    return out


def classify_line(text: str) -> str:
    t = str(text or "")
    for line_id, pat in _LINE_RULES:
        if pat.search(t):
            return line_id
    return "unknown"


def classify_rfq(rfq: dict[str, Any]) -> str:
    req = rfq.get("requirements") or {}
    if not isinstance(req, dict):
        req = {}
    blob = " ".join(
        [
            str(req.get("product_type") or ""),
            str(req.get("process") or ""),
            str(req.get("hat_style") or ""),
            str(req.get("material") or ""),
            str(rfq.get("note") or ""),
            str(rfq.get("rfq_no") or ""),
            " ".join(
                str((it or {}).get("requested_sku") or "")
                for it in (rfq.get("items") or [])
                if isinstance(it, dict)
            ),
        ]
    )
    return classify_line(blob)


def fetch_public_health(base_url: str) -> dict[str, Any]:
    code, data = _http_json(f"{base_url.rstrip('/')}/api/health", timeout=12)
    if code != 200 or not isinstance(data, dict):
        return {
            "ok": False,
            "http_status": code,
            "all_gates_ok": False,
            "error": data.get("error") if isinstance(data, dict) else str(data),
        }
    return {
        "ok": bool(data.get("all_gates_ok") or data.get("status") == "ok"),
        "http_status": code,
        "all_gates_ok": bool(data.get("all_gates_ok")),
        "gates": data.get("gates") or {},
        "status": data.get("status"),
    }


def fetch_agent_snapshot(base_url: str, token: str) -> dict[str, Any] | None:
    code, data = _http_json(
        f"{base_url.rstrip('/')}/api/agent/v1/sales-snapshot",
        headers={"Authorization": f"Bearer {token}"},
        timeout=25,
    )
    if code == 200 and isinstance(data, dict) and data.get("ok") is not False:
        data["_source"] = "agent_sales_snapshot"
        return data
    if code in {404, 503}:
        return None
    return {"ok": False, "http_status": code, "error": data, "_source": "agent_sales_snapshot"}


def fetch_admin_snapshot(base_url: str, email: str, password: str) -> dict[str, Any]:
    jar = CookieJar()
    opener = build_opener(HTTPCookieProcessor(jar))
    code, login = _http_json(
        f"{base_url.rstrip('/')}/api/admin/auth",
        method="POST",
        body={"email": email, "password": password},
        opener=opener,
        timeout=20,
    )
    if code != 200 or not (isinstance(login, dict) and login.get("success")):
        return {
            "ok": False,
            "http_status": code,
            "error": login if isinstance(login, dict) else {"error": "login_failed"},
            "_source": "admin_cookie",
        }

    overview_code, overview = _http_json(
        f"{base_url.rstrip('/')}/api/admin/trade/overview",
        opener=opener,
        timeout=25,
    )
    rfqs_code, rfqs_payload = _http_json(
        f"{base_url.rstrip('/')}/api/admin/rfqs",
        opener=opener,
        timeout=30,
    )
    orders_code, orders_payload = _http_json(
        f"{base_url.rstrip('/')}/api/admin/orders",
        opener=opener,
        timeout=25,
    )
    if overview_code != 200:
        return {
            "ok": False,
            "http_status": overview_code,
            "error": overview,
            "_source": "admin_cookie",
        }

    rfqs = (rfqs_payload or {}).get("rfqs") if isinstance(rfqs_payload, dict) else []
    orders = (orders_payload or {}).get("orders") if isinstance(orders_payload, dict) else []
    return {
        "ok": True,
        "_source": "admin_cookie",
        "http_status": 200,
        "pipeline": (overview or {}).get("pipeline") or {},
        "metrics": (overview or {}).get("metrics") or {},
        "alerts": (overview or {}).get("alerts") or [],
        "recentOrders": (overview or {}).get("recentOrders") or [],
        "recentRfqs": (overview or {}).get("recentRfqs") or [],
        "rfqs": rfqs if isinstance(rfqs, list) else [],
        "orders": orders if isinstance(orders, list) else [],
        "rfqs_http": rfqs_code,
        "orders_http": orders_code,
    }


def _empty_line_buckets() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for line in PRODUCT_LINES:
        out[line["id"]] = {
            "line_id": line["id"],
            "name": line["name"],
            "rfq_total": 0,
            "rfq_new": 0,
            "rfq_quoted": 0,
            "rfq_won": 0,
            "rfq_lost": 0,
            "sample": [],
        }
    out["unknown"] = {
        "line_id": "unknown",
        "name": "未归类",
        "rfq_total": 0,
        "rfq_new": 0,
        "rfq_quoted": 0,
        "rfq_won": 0,
        "rfq_lost": 0,
        "sample": [],
    }
    return out


def enrich_snapshot(raw: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    z = zzjt_cfg(cfg)
    rfqs = list(raw.get("rfqs") or [])
    # trade/overview 只有 recentRfqs 简表时，补进列表
    if not rfqs and raw.get("recentRfqs"):
        rfqs = [
            {
                "rfq_no": r.get("rfq_no"),
                "country": r.get("country"),
                "quantity": r.get("quantity"),
                "status": r.get("status"),
                "created_at": r.get("created_at"),
                "requirements": {},
                "items": [],
                "note": "",
            }
            for r in (raw.get("recentRfqs") or [])
        ]

    buckets = _empty_line_buckets()
    tagged = []
    for r in rfqs:
        if not isinstance(r, dict):
            continue
        line_id = classify_rfq(r)
        status = str(r.get("status") or "new").lower()
        b = buckets.get(line_id) or buckets["unknown"]
        b["rfq_total"] += 1
        if status == "new":
            b["rfq_new"] += 1
        elif status == "quoted":
            b["rfq_quoted"] += 1
        elif status == "won":
            b["rfq_won"] += 1
        elif status == "lost":
            b["rfq_lost"] += 1
        row = {
            "rfq_no": r.get("rfq_no"),
            "status": status,
            "country": r.get("country"),
            "quantity": r.get("quantity"),
            "email": r.get("email"),
            "line_id": line_id,
            "product_type": ((r.get("requirements") or {}) if isinstance(r.get("requirements"), dict) else {}).get(
                "product_type"
            ),
            "created_at": r.get("created_at"),
            "admin_url": f"{z['admin_rfqs_url']}?q={r.get('rfq_no') or ''}",
        }
        tagged.append(row)
        if len(b["sample"]) < 5:
            b["sample"].append(row)

    metrics = raw.get("metrics") or {}
    pipeline = raw.get("pipeline") or {}
    return {
        "ok": bool(raw.get("ok", True)),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "source": raw.get("_source") or "unknown",
        "base_url": z["base_url"],
        "zh_home": z["zh_home"],
        "admin_rfqs_url": z["admin_rfqs_url"],
        "admin_orders_url": z["admin_orders_url"],
        "line_links": z["line_links"],
        "site_split": {
            "zzjt": "端子 + 包装（国际站/独立站）",
            "rbjtglobal": "绣花（另站，后续同样接入）",
        },
        "health": raw.get("health") or {},
        "pipeline": pipeline,
        "metrics": metrics,
        "alerts": raw.get("alerts") or [],
        "by_line": buckets,
        "rfqs_tagged": tagged[:50],
        "recent_orders": raw.get("recentOrders") or raw.get("orders") or [],
        "error": raw.get("error"),
        "http_status": raw.get("http_status"),
    }


def load_cached_snapshot(cfg: dict[str, Any] | None = None) -> dict[str, Any] | None:
    cfg = cfg or load_config()
    path = snapshot_path(cfg)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def sync_zzjt_sales(cfg: dict[str, Any] | None = None, *, force: bool = True) -> dict[str, Any]:
    """拉网站销售快照并缓存。force=False 时优先返回缓存。"""
    cfg = cfg or load_config()
    z = zzjt_cfg(cfg)
    base = str(z["base_url"]).rstrip("/")
    cached = load_cached_snapshot(cfg)
    if not force and cached:
        return cached

    health = fetch_public_health(base)
    creds = load_credentials(cfg)
    raw: dict[str, Any] | None = None

    token = creds.get("agent_service_token")
    if token:
        raw = fetch_agent_snapshot(base, token)

    if (raw is None or not raw.get("ok")) and creds.get("admin_email") and creds.get("admin_password"):
        raw = fetch_admin_snapshot(base, creds["admin_email"], creds["admin_password"])

    if raw is None:
        raw = {
            "ok": health.get("ok"),
            "_source": "health_only",
            "pipeline": {},
            "metrics": {},
            "alerts": [],
            "rfqs": [],
            "orders": [],
            "recentOrders": [],
            "recentRfqs": [],
            "error": "未配置 AGENT_SERVICE_TOKEN 或管理员账号；已记录网站健康状态。",
        }

    raw["health"] = health
    if not isinstance(raw.get("ok"), bool):
        raw["ok"] = bool(health.get("ok")) and not raw.get("error")

    snap = enrich_snapshot(raw, cfg)
    out = snapshot_path(cfg)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    return snap


def credentials_hint(cfg: dict[str, Any] | None = None) -> str:
    cfg = cfg or load_config()
    path = credentials_path(cfg)
    return (
        "需要本机保存一份网站后台账号（不公开、不进 git）。\n"
        f"文件：{path.name}（在资料库「_系统」目录）\n"
        "填好后，回到销售作战点「刷新网站询盘」。"
    )
