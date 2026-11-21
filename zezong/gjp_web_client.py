"""管家婆网页 API 客户端（偷师通道）→ 灌入泽众 ERP。

会话来源（任选）：
1) 资料库 `_系统/gjp_web_session.local.json`  （token + esn，gitignore）
2) 环境变量 GJP_TOKEN / GJP_ESN
3) 仅落库：`_系统/gjp_live_pull/*.json`（浏览器已拉好的包，无需再带密钥）

用法：
  PYTHONPATH=. python -m zezong.gjp_web_client --from-pull
  PYTHONPATH=. python -m zezong.gjp_web_client --live --kinds outbound,so,inbound,po --pagesize 50
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_store import ErpStore
from .gjp_bill_sync import (
    BILL_KINDS,
    LIST_BODY_TEMPLATE,
    RETURN_API_CANDIDATES,
    apply_bill_detail,
    apply_list_header,
)

API_BASE_DEFAULT = "https://v9756api.graspishop.com"


DEFAULT_DATA_HUB = "/Users/kk/zzerp/data"


class SessionExpiredError(RuntimeError):
    """管家婆网页会话失效（RetCode -11 等）。"""

    def __init__(self, message: str = "登录已经失效，请重新登录", *, code: Any = -11):
        super().__init__(message)
        self.code = code


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or DEFAULT_DATA_HUB)


def session_path(cfg: dict[str, Any] | None = None) -> Path:
    return _hub(cfg or {}) / "_系统" / "gjp_web_session.local.json"


def sync_alert_path(cfg: dict[str, Any] | None = None) -> Path:
    return _hub(cfg or {}) / "_系统" / "sync_alert.json"


def write_sync_alert(payload: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = sync_alert_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {
        "at": datetime.now().isoformat(timespec="seconds"),
        **payload,
    }
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def clear_sync_alert(cfg: dict[str, Any] | None = None) -> None:
    path = sync_alert_path(cfg)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def read_sync_alert(cfg: dict[str, Any] | None = None) -> dict[str, Any] | None:
    path = sync_alert_path(cfg)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _raise_if_session_dead(j: Any, *, where: str = "") -> None:
    if not isinstance(j, dict):
        return
    code = j.get("RetCode")
    if code is None:
        code = j.get("retCode")
    try:
        code_i = int(code) if code is not None and str(code).lstrip("-").isdigit() else None
    except (TypeError, ValueError):
        code_i = None
    msg = str(j.get("RetMessage") or j.get("retMessage") or "")
    dead = (
        code_i in (-11, 11)
        or ("登录已经失效" in msg)
        or ("版本错误" in msg)
        or ("重新登录" in msg and code_i not in (0, None))
    )
    if dead:
        raise SessionExpiredError(msg or "登录已经失效，请重新登录", code=code_i if code_i is not None else -11)


def probe_session(cfg: dict[str, Any] | None = None, *, timeout: int = 12) -> dict[str, Any]:
    """轻量探针：POST 一张销售单列表，确认会话是否仍有效。"""
    cfg = cfg or load_config()
    session = load_session(cfg)
    if not session.get("token") or not session.get("esn"):
        return {
            "ok": False,
            "has_token": False,
            "expired": True,
            "code": None,
            "message": "缺少网页会话 token/esn",
        }
    base = session["api_base"].rstrip("/")
    meta = BILL_KINDS.get("outbound") or {"report": "Bill.SaleBillPC"}
    url = (
        f"{base}/apc/report540/summary?reportname={meta['report']}"
        f"&pageindex=1&pagesize=1&ordertype=0&orderfield=billdate"
    )
    body: dict[str, Any] = {"filter": ""}
    headers = _session_headers(session)
    try:
        j = _http_json("POST", url, headers=headers, body=body, timeout=timeout)
        _raise_if_session_dead(j, where="probe")
        code = j.get("RetCode")
        # 成功：RetCode 0/缺省，或带有列表对象
        has_payload = bool(j.get("RetObject") or j.get("retObject") or j.get("Data"))
        if code not in (0, "0", None) and not has_payload:
            return {
                "ok": False,
                "has_token": True,
                "expired": False,
                "code": code,
                "message": str(j.get("RetMessage") or "探针失败")[:200],
            }
        return {
            "ok": True,
            "has_token": True,
            "expired": False,
            "code": code if code is not None else 0,
            "message": str(j.get("RetMessage") or "ok")[:200],
        }
    except SessionExpiredError as e:
        return {
            "ok": False,
            "has_token": True,
            "expired": True,
            "code": getattr(e, "code", -11),
            "message": str(e)[:200],
        }
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "has_token": True,
            "expired": False,
            "code": None,
            "message": f"{type(e).__name__}: {e}"[:200],
        }


def pull_dir(cfg: dict[str, Any] | None = None) -> Path:
    d = _hub(cfg or {}) / "_系统" / "gjp_live_pull"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_session(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    token = (os.environ.get("GJP_TOKEN") or "").strip()
    esn = (os.environ.get("GJP_ESN") or "").strip()
    base = (os.environ.get("GJP_API_BASE") or "").strip()
    path = session_path(cfg)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            token = token or str(raw.get("token") or "").strip()
            esn = esn or str(raw.get("esn") or "").strip()
            base = base or str(raw.get("api_base") or "").strip()
        except Exception:  # noqa: BLE001
            pass
    return {
        "token": token,
        "esn": esn,
        "api_base": base or API_BASE_DEFAULT,
    }


def save_session(token: str, esn: str, cfg: dict[str, Any] | None = None, **extra: Any) -> Path:
    path = session_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "api_base": API_BASE_DEFAULT,
        "token": token,
        "esn": esn,
        **extra,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return path


def _http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    body: dict[str, Any] | None = None,
    timeout: int = 60,
) -> Any:
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {url}: {e.read()[:300]!r}") from e
    return json.loads(raw) if raw else {}


def _session_headers(session: dict[str, str]) -> dict[str, str]:
    return {
        "Content-Type": "application/json;charset=UTF-8",
        "token": session["token"],
        "esn": session["esn"],
        "client-src": "pcweb",
        "X-Locale": "zh-CN",
        "BizTimeZone": "Asia/Shanghai",
        "Currency": "CNY",
    }


def _row_billdate(row: dict[str, Any]) -> str:
    return str(row.get("billdate") or row.get("BillDate") or "")[:10]


def fetch_bill_list(
    kind: str,
    session: dict[str, str],
    *,
    pageindex: int = 1,
    pagesize: int = 50,
    date_from: str = "2026-01-01",
    date_to: str = "2035-01-01",
) -> list[dict[str, Any]]:
    """拉单据列表。

    现网 v9756：POST body 带 billdate_f/sdate_f/udate_f 会「系统繁忙」；
    用空 body + ordertype=0（新→旧），再按 date_from/date_to 本地过滤。
    """
    meta = BILL_KINDS[kind]
    base = session["api_base"].rstrip("/")
    url = (
        f"{base}/apc/report540/summary?reportname={meta['report']}"
        f"&pageindex={pageindex}&pagesize={pagesize}&ordertype=0&orderfield=billdate"
    )
    # 刻意不用 LIST_BODY_TEMPLATE 的日期字段（会触发系统繁忙）
    body: dict[str, Any] = {
        "mshopid": "",
        "deptid": "",
        "supid": "",
        "custid": "",
        "storeid": "",
        "goodsid": "",
        "empid": "",
        "detailremarks": "",
        "billremarks": "",
        "toAudit": "",
        "filter": "",
    }
    j = _http_json("POST", url, headers=_session_headers(session), body=body)
    _raise_if_session_dead(j, where=f"list:{kind}")
    # 非会话死但仍失败：把 RetMessage 抛给上层，避免当空页假成功
    code = j.get("RetCode")
    if code not in (0, "0", None) and not (j.get("RetObject") or j.get("retObject") or j.get("Data")):
        raise RuntimeError(f"list:{kind} RetCode={code} {j.get('RetMessage')}")
    rows = j.get("RetObject") or j.get("retObject") or j.get("Data") or []
    if isinstance(rows, dict):
        rows = rows.get("List") or rows.get("list") or []
    out = [r for r in rows if isinstance(r, dict)]
    df = (date_from or "")[:10]
    dt = (date_to or "")[:10]
    if df or dt:
        filtered: list[dict[str, Any]] = []
        for r in out:
            d = _row_billdate(r)
            if not d:
                filtered.append(r)
                continue
            if df and d < df:
                continue
            if dt and d > dt:
                continue
            filtered.append(r)
        return filtered
    return out


def fetch_bill_list_all(
    kind: str,
    session: dict[str, str],
    *,
    pagesize: int = 100,
    date_from: str = "2020-01-01",
    date_to: str = "2035-01-01",
    max_pages: int = 400,
) -> list[dict[str, Any]]:
    """翻页拉列表（ordertype=0 新→旧）。增量时可在日期早于 date_from 时提前停。"""
    all_rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    df = (date_from or "")[:10]
    for page in range(1, max(1, int(max_pages)) + 1):
        # 不过滤地拉页，再本地裁；便于「整页都早于水位」时停翻
        rows = fetch_bill_list(
            kind,
            session,
            pageindex=page,
            pagesize=pagesize,
            date_from="",
            date_to="",
        )
        if not rows:
            break
        stop_early = False
        kept_on_page = 0
        for r in rows:
            d = _row_billdate(r)
            if df and d and d < df:
                stop_early = True
                continue
            if date_to and d and d > str(date_to)[:10]:
                continue
            key = str(r.get("billid") or r.get("BillID") or r.get("billno") or r.get("BillNO") or "")
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            all_rows.append(r)
            kept_on_page += 1
        if stop_early and kept_on_page == 0:
            break
        if len(rows) < pagesize:
            break
    return all_rows


def fetch_bill_detail(kind: str, bill_id: Any, session: dict[str, str]) -> dict[str, Any]:
    meta = BILL_KINDS[kind]
    base = session["api_base"].rstrip("/")
    url = f"{base}{meta['detail']}?billId={bill_id}"
    headers = _session_headers(session)
    j = _http_json("GET", url, headers=headers)
    _raise_if_session_dead(j, where=f"detail:{kind}")
    detail = j.get("RetObject") or j.get("retObject") or j
    if not isinstance(detail, dict):
        raise RuntimeError(f"详情格式异常 billId={bill_id}")
    # 详情偶发把失败壳当 RetObject
    if "RetCode" in detail and detail.get("RetCode") not in (0, "0", None):
        _raise_if_session_dead(detail, where=f"detail-shell:{kind}")
    return detail


def ingest_pack(store: ErpStore, kind: str, list_rows: list[dict[str, Any]], details: list[dict[str, Any]]) -> dict[str, Any]:
    headers_n = 0
    for row in list_rows:
        if apply_list_header(store, row, kind):
            headers_n += 1
    details_n = 0
    errors: list[str] = []
    for d in details:
        try:
            apply_bill_detail(store, d)
            details_n += 1
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:160])
    return {"kind": kind, "headers": headers_n, "details": details_n, "errors": errors[:5]}


def return_api_override_path(cfg: dict[str, Any] | None = None) -> Path:
    # 与其它偷师 SSOT 同目录（不依赖 data_hub 软链）
    return Path(__file__).resolve().parents[1] / "docs" / "gjp-learning" / "return_api_live.json"


def apply_return_api_overrides(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """把已探测确认的退货 report/detail 写进内存 BILL_KINDS。"""
    path = return_api_override_path(cfg)
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    applied: dict[str, Any] = {}
    for kind in ("sales_return", "purchase_return"):
        hit = raw.get(kind) or {}
        report = hit.get("report")
        detail = hit.get("detail")
        if report and detail and kind in BILL_KINDS:
            BILL_KINDS[kind]["report"] = str(report)
            BILL_KINDS[kind]["detail"] = str(detail)
            applied[kind] = {"report": report, "detail": detail}
    return applied


def discover_return_apis(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """直播探测销售/进货退货的列表 reportname + 详情 path，落盘 return_api_live.json。"""
    cfg = cfg or load_config()
    session = load_session(cfg)
    if not session.get("token") or not session.get("esn"):
        return {"ok": False, "error": "缺少管家婆网页会话（先登录再探测）"}

    base = session["api_base"].rstrip("/")
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "token": session["token"],
        "esn": session["esn"],
        "client-src": "pcweb",
    }
    body = dict(LIST_BODY_TEMPLATE)
    body["billdate_f"] = "2024-01-01"
    body["billdate_t"] = "2035-01-01"
    found: dict[str, Any] = {}
    probe_log: dict[str, Any] = {}

    for kind, cand in RETURN_API_CANDIDATES.items():
        probe_log[kind] = {"lists": {}, "details": {}}
        chosen_report = None
        sample_billid = None
        for report in cand["reports"]:
            url = (
                f"{base}/apc/report540/summary?reportname={report}"
                f"&pageindex=1&pagesize=5&ordertype=1&orderfield=billdate"
            )
            try:
                j = _http_json("POST", url, headers=headers, body=body)
            except Exception as e:  # noqa: BLE001
                probe_log[kind]["lists"][report] = {"error": str(e)[:160]}
                continue
            rows = j.get("RetObject") or j.get("retObject") or j.get("Data") or []
            if isinstance(rows, dict):
                rows = rows.get("List") or rows.get("list") or []
            rows = [r for r in rows if isinstance(r, dict)]
            probe_log[kind]["lists"][report] = {
                "code": j.get("RetCode"),
                "msg": j.get("RetMessage"),
                "n": len(rows),
            }
            if rows and chosen_report is None:
                chosen_report = report
                sample_billid = rows[0].get("billid") or rows[0].get("BillID")
                probe_log[kind]["sample"] = {
                    "billno": rows[0].get("billno") or rows[0].get("BillNO"),
                    "billid": sample_billid,
                }

        if not chosen_report or sample_billid is None:
            continue

        chosen_detail = None
        for detail_path in cand["details"]:
            url = f"{base}{detail_path}?billId={sample_billid}"
            try:
                j = _http_json("GET", url, headers=headers)
            except Exception as e:  # noqa: BLE001
                probe_log[kind]["details"][detail_path] = {"error": str(e)[:160]}
                continue
            detail = j.get("RetObject") or j.get("retObject")
            goods = []
            if isinstance(detail, dict):
                goods = detail.get("GoodsList") or detail.get("goodsList") or []
            ok = isinstance(detail, dict) and bool(detail.get("BillNO") or detail.get("billno"))
            probe_log[kind]["details"][detail_path] = {
                "code": j.get("RetCode"),
                "msg": j.get("RetMessage"),
                "ok": ok,
                "goods_n": len(goods) if isinstance(goods, list) else 0,
            }
            if ok and chosen_detail is None:
                chosen_detail = detail_path

        if chosen_report and chosen_detail:
            found[kind] = {
                "report": chosen_report,
                "detail": chosen_detail,
                "sample_billid": sample_billid,
            }
            BILL_KINDS[kind]["report"] = chosen_report
            BILL_KINDS[kind]["detail"] = chosen_detail

    out_path = return_api_override_path(cfg)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        **found,
        "probe_log": probe_log,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": bool(found), "found": found, "path": str(out_path), "probe_log": probe_log}


def sync_live(
    cfg: dict[str, Any],
    *,
    kinds: list[str],
    pagesize: int = 50,
    detail_limit: int = 8,
    date_from: str = "2026-06-01",
    date_to: str = "2035-01-01",
    full_cover: bool = False,
) -> dict[str, Any]:
    apply_return_api_overrides(cfg)
    session = load_session(cfg)
    if not session.get("token") or not session.get("esn"):
        return {
            "ok": False,
            "error": "缺少网页会话：请先登录管家婆网页，用浏览器钩子写入 gjp_web_session.local.json，或先 --from-pull",
        }
    store = ErpStore(cfg)
    results = []
    packs_out = []
    try:
        for kind in kinds:
            if kind not in BILL_KINDS:
                continue
            if full_cover:
                rows = fetch_bill_list_all(
                    kind,
                    session,
                    pagesize=max(pagesize, 80),
                    date_from=date_from,
                    date_to=date_to,
                )
                # 全量覆盖：列表状态全进；明细优先本页，其余交给 pending
                take_details = len(rows) if detail_limit <= 0 else min(len(rows), detail_limit)
            else:
                rows = fetch_bill_list(kind, session, pagesize=pagesize, date_from=date_from, date_to=date_to)
                take_details = min(len(rows), detail_limit)
            details = []
            for row in rows[:take_details]:
                bid = row.get("billid") or row.get("BillID")
                if bid is None:
                    continue
                try:
                    details.append(fetch_bill_detail(kind, bid, session))
                except SessionExpiredError:
                    raise
                except Exception as e:  # noqa: BLE001
                    details.append({"_error": str(e), "billid": bid})
            details_ok = [d for d in details if isinstance(d, dict) and not d.get("_error")]
            results.append(ingest_pack(store, BILL_KINDS[kind]["doc_type"], rows, details_ok))
            packs_out.append(
                {
                    "kind": kind,
                    "list_count": len(rows),
                    "details": len(details_ok),
                    "full_cover": bool(full_cover),
                }
            )
    except SessionExpiredError as e:
        return {
            "ok": False,
            "error": str(e),
            "code": getattr(e, "code", -11),
            "session_expired": True,
            "results": results,
            "full_cover": bool(full_cover),
        }
    pull_dir(cfg).joinpath("last_live_sync.json").write_text(
        json.dumps(
            {"at": datetime.now().isoformat(timespec="seconds"), "packs": packs_out, "results": results},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {"ok": True, "results": results, "dashboard": store.dashboard().get("counts"), "full_cover": bool(full_cover)}



def sync_pending_details(
    cfg: dict[str, Any],
    *,
    kinds: list[str] | None = None,
    limit_per_kind: int = 200,
    force: bool = False,
    workers: int = 6,
) -> dict[str, Any]:
    """按库内空明细+gjp_bill_id 直拉详情（取代进度的主通道）。

    force=True：即使已有明细也重拉（用于收款/付款从「合成款项」升级到真实详情）。
    workers：并行拉详情的线程数（落库仍串行，避免 SQLite 锁打架）。
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    apply_return_api_overrides(cfg)
    session = load_session(cfg)
    # 尝试从 CDP 抢救会话
    if not session.get("token") or not session.get("esn"):
        try:
            from .gjp_live_pull import auth_from_cdp

            auth = auth_from_cdp()
            if auth.get("token") and auth.get("esn"):
                save_session(auth["token"], auth["esn"], cfg)
                session = load_session(cfg)
        except Exception:  # noqa: BLE001
            pass
    if not session.get("token") or not session.get("esn"):
        return {
            "ok": False,
            "error": "缺少管家婆登录态：请微信扫码登录 CDP Chrome，或写入 gjp_web_session.local.json",
        }

    store = ErpStore(cfg)
    kinds = kinds or [
        "outbound",
        "sales_return",
        "purchase_return",
        "receipt",
        "payment",
    ]
    results: list[dict[str, Any]] = []
    for kind in kinds:
        meta = BILL_KINDS.get(kind) or {}
        detail_path = str(meta.get("detail") or "")
        doc_type = str(meta.get("doc_type") or kind)
        with store._conn() as con:  # noqa: SLF001
            if force:
                rows = con.execute(
                    """
                    SELECT doc_no, gjp_bill_id FROM documents d
                    WHERE d.doc_type=? AND d.status!='void'
                      AND IFNULL(d.gjp_bill_id,'')!=''
                    ORDER BY d.doc_date DESC
                    LIMIT ?
                    """,
                    (doc_type, limit_per_kind),
                ).fetchall()
            else:
                rows = con.execute(
                    """
                    SELECT doc_no, gjp_bill_id FROM documents d
                    WHERE d.doc_type=? AND d.status!='void'
                      AND IFNULL(d.gjp_bill_id,'')!=''
                      AND NOT EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)
                    ORDER BY d.doc_date DESC
                    LIMIT ?
                    """,
                    (doc_type, limit_per_kind),
                ).fetchall()
        pending = [dict(r) for r in rows]
        if not pending:
            results.append({"kind": kind, "synced": 0, "pending": 0})
            continue

        # 未验证路径：先探针
        if not detail_path:
            if kind in ("sales_return", "purchase_return"):
                disc = discover_return_apis(cfg)
                apply_return_api_overrides(cfg)
                detail_path = str((BILL_KINDS.get(kind) or {}).get("detail") or "")
                if not detail_path:
                    results.append({"kind": kind, "synced": 0, "pending": len(pending), "probe": disc})
                    continue
            else:
                from .gjp_live_pull import probe_detail_paths

                auth = {"token": session["token"], "esn": session["esn"]}
                probe = probe_detail_paths(kind, str(pending[0]["gjp_bill_id"]), auth)
                hit = next((h for h in probe.get("hits") or [] if h.get("ok")), None)
                if not hit:
                    results.append({"kind": kind, "synced": 0, "pending": len(pending), "probe": probe})
                    continue
                detail_path = hit["path"]
                BILL_KINDS.setdefault(kind, {})["detail"] = detail_path
                BILL_KINDS[kind]["verified"] = True

        BILL_KINDS.setdefault(kind, {})["detail"] = detail_path

        def _fetch_one(row: dict[str, Any]) -> tuple[str, dict[str, Any] | None, str]:
            try:
                detail = fetch_bill_detail(kind, row["gjp_bill_id"], session)
                return str(row["doc_no"]), detail, ""
            except Exception as e:  # noqa: BLE001
                return str(row["doc_no"]), None, f"{row['doc_no']}:{e}"[:160]

        synced = 0
        errors: list[str] = []
        n_workers = max(1, min(int(workers or 1), 12))
        with ThreadPoolExecutor(max_workers=n_workers) as pool:
            futs = [pool.submit(_fetch_one, row) for row in pending]
            for fut in as_completed(futs):
                doc_no, detail, err = fut.result()
                if err or detail is None:
                    if err:
                        errors.append(err)
                    continue
                try:
                    apply_bill_detail(store, detail)
                    synced += 1
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{doc_no}:{e}"[:160])
        results.append(
            {
                "kind": kind,
                "detail_path": detail_path,
                "synced": synced,
                "pending": len(pending),
                "force": force,
                "workers": n_workers,
                "errors": errors[:8],
            }
        )
    return {"ok": True, "results": results, "dashboard": store.dashboard().get("counts")}


def sync_from_pull(cfg: dict[str, Any]) -> dict[str, Any]:
    """吸收浏览器刚拉到本地的 multi_kinds / salebill 文件。"""
    root = pull_dir(cfg)
    store = ErpStore(cfg)
    results = []
    multi = root / "multi_kinds_latest.json"
    if multi.exists():
        packs = json.loads(multi.read_text(encoding="utf-8"))
        for p in packs:
            results.append(
                ingest_pack(
                    store,
                    str(p.get("kind")),
                    list(p.get("list_rows") or []),
                    list(p.get("details") or []),
                )
            )
    else:
        lst = root / "salebill_list_latest.json"
        det = root / "salebill_details_latest.json"
        if lst.exists():
            rows = json.loads(lst.read_text(encoding="utf-8"))
            details = json.loads(det.read_text(encoding="utf-8")) if det.exists() else []
            results.append(ingest_pack(store, "outbound", rows, details))
    return {"ok": True, "results": results, "dashboard": store.dashboard().get("counts")}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="管家婆网页 API → 泽众 ERP")
    p.add_argument("--from-pull", action="store_true", help="只吸收 gjp_live_pull 已落盘的包")
    p.add_argument("--live", action="store_true", help="用本地会话直拉管家婆 API")
    p.add_argument("--pending", action="store_true", help="按库内空明细+billid 灌详情（主通道）")
    p.add_argument("--discover-returns", action="store_true", help="探针退货 API")
    p.add_argument("--kinds", default="outbound,so,inbound,po")
    p.add_argument("--pagesize", type=int, default=50)
    p.add_argument("--detail-limit", type=int, default=8)
    p.add_argument("--limit", type=int, default=200, help="--pending 每类上限")
    p.add_argument("--force", action="store_true", help="--pending 时强制重拉（覆盖已有明细）")
    p.add_argument("--workers", type=int, default=6, help="并行拉详情线程数")
    args = p.parse_args(argv)
    cfg = load_config()
    if args.discover_returns:
        out = discover_return_apis(cfg)
    elif args.pending:
        out = sync_pending_details(
            cfg,
            kinds=[k.strip() for k in args.kinds.split(",") if k.strip()],
            limit_per_kind=args.limit,
            force=bool(args.force),
            workers=int(args.workers),
        )
    elif args.live:
        out = sync_live(
            cfg,
            kinds=[k.strip() for k in args.kinds.split(",") if k.strip()],
            pagesize=args.pagesize,
            detail_limit=args.detail_limit,
        )
    else:
        out = sync_from_pull(cfg)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
