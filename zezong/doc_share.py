"""单据分享（对齐管家婆 iShop「分享给朋友」）。

生成短链 token，复制文案：
来自“公司”的“分享人”分享给您“日期”的进货订单,{url} 他还给你捎了句话：xxx【泽众智管】
"""
from __future__ import annotations

import json
import secrets
import sqlite3
from datetime import datetime
from typing import Any

from .erp_menu import company_name
from .erp_store import DOC_TYPES, ErpStore


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _ensure_table(con: sqlite3.Connection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS doc_shares (
          token TEXT PRIMARY KEY,
          document_id INTEGER NOT NULL,
          doc_no TEXT,
          doc_type TEXT,
          doc_date TEXT,
          partner_name TEXT,
          shared_by TEXT,
          company TEXT,
          snapshot_json TEXT,
          created_at TEXT NOT NULL
        )
        """
    )
    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_doc_shares_doc ON doc_shares(document_id)"
    )


def doc_type_short_label(doc_type: str) -> str:
    lab = DOC_TYPES.get(doc_type) or doc_type or "单据"
    return str(lab).split("（")[0].strip() or "单据"


def create_doc_share(
    store: ErpStore,
    doc_id: int,
    *,
    user: str,
    cfg: dict[str, Any] | None = None,
    base_url: str = "",
) -> dict[str, Any]:
    doc = store.get_document(int(doc_id))
    if not doc:
        raise KeyError("单据不存在")
    token = secrets.token_hex(16)
    company = company_name(cfg or {})
    dtype = str(doc.get("doc_type") or "")
    type_lab = doc_type_short_label(dtype)
    doc_date = str(doc.get("doc_date") or "")[:10]
    shared_by = (user or doc.get("salesperson") or doc.get("created_by") or "同事").strip()
    snapshot = {
        "id": doc.get("id"),
        "doc_no": doc.get("doc_no"),
        "doc_type": dtype,
        "type_label": type_lab,
        "doc_date": doc_date,
        "partner_name": doc.get("partner_name"),
        "warehouse": doc.get("warehouse"),
        "total_qty": doc.get("total_qty"),
        "total_amt": doc.get("total_amt"),
        "status": doc.get("status"),
        "gjp_state": doc.get("gjp_state"),
        "remark": doc.get("remark"),
        "lines": [
            {
                "sku": ln.get("sku"),
                "product_name": ln.get("product_name") or ln.get("name"),
                "unit": ln.get("unit"),
                "qty": ln.get("qty"),
                "price": ln.get("price"),
                "amount": ln.get("amount"),
                "warehouse": ln.get("warehouse"),
            }
            for ln in (doc.get("lines") or [])
        ],
    }
    with store._conn() as con:
        _ensure_table(con)
        con.execute(
            """INSERT INTO doc_shares(
                 token, document_id, doc_no, doc_type, doc_date, partner_name,
                 shared_by, company, snapshot_json, created_at
               ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                token,
                int(doc["id"]),
                str(doc.get("doc_no") or ""),
                dtype,
                doc_date,
                str(doc.get("partner_name") or ""),
                shared_by,
                company,
                json.dumps(snapshot, ensure_ascii=False),
                _now(),
            ),
        )
    origin = (base_url or "").rstrip("/")
    url = f"{origin}/share/{token}" if origin else f"/share/{token}"
    preview = (
        f"来自“{company}”的“{shared_by}”分享给您“{doc_date}”的{type_lab}"
    )
    return {
        "ok": True,
        "token": token,
        "url": url,
        "preview": preview,
        "company": company,
        "shared_by": shared_by,
        "doc_date": doc_date,
        "type_label": type_lab,
        "doc_no": doc.get("doc_no"),
        "brand": "泽众智管",
    }


def list_doc_shares(store: ErpStore, *, limit: int = 200) -> list[dict[str, Any]]:
    """分享历史列表（对齐管家婆「分享历史」）。"""
    limit = max(1, min(int(limit or 200), 500))
    with store._conn() as con:
        _ensure_table(con)
        rows = con.execute(
            """
            SELECT token, document_id, doc_no, doc_type, doc_date, partner_name,
                   shared_by, company, created_at
            FROM doc_shares
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["type_label"] = doc_type_short_label(str(d.get("doc_type") or ""))
        d["channel"] = "链接分享"
        out.append(d)
    return out


def get_share(store: ErpStore, token: str) -> dict[str, Any] | None:
    tok = (token or "").strip()
    if not tok or len(tok) > 64:
        return None
    with store._conn() as con:
        _ensure_table(con)
        row = con.execute(
            "SELECT * FROM doc_shares WHERE token=?", (tok,)
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        snap = json.loads(d.get("snapshot_json") or "{}")
    except json.JSONDecodeError:
        snap = {}
    d["snapshot"] = snap
    d["type_label"] = doc_type_short_label(str(d.get("doc_type") or ""))
    return d


def build_copy_text(
    *,
    preview: str,
    url: str,
    note: str = "",
    brand: str = "泽众智管",
) -> str:
    """对齐管家婆复制格式。"""
    note = (note or "").strip()[:50]
    base = f"{preview},{url}"
    if note:
        base = f"{base} 他还给你捎了句话：{note}"
    return f"{base}【{brand}】"


def share_page_html(share: dict[str, Any]) -> str:
    snap = share.get("snapshot") or {}
    company = share.get("company") or "公司"
    by = share.get("shared_by") or ""
    type_lab = share.get("type_label") or "单据"
    doc_no = share.get("doc_no") or snap.get("doc_no") or ""
    doc_date = share.get("doc_date") or ""
    partner = share.get("partner_name") or snap.get("partner_name") or "—"
    lines = snap.get("lines") or []
    rows = "".join(
        f"<tr><td>{ln.get('sku') or ''}</td><td>{ln.get('product_name') or ''}</td>"
        f"<td>{ln.get('unit') or ''}</td><td class='n'>{ln.get('qty') or ''}</td>"
        f"<td class='n'>{ln.get('price') or ''}</td><td class='n'>{ln.get('amount') or ''}</td></tr>"
        for ln in lines
    ) or "<tr><td colspan='6' style='color:#94a3b8;text-align:center'>暂无明细</td></tr>"
    amt = snap.get("total_amt")
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{type_lab} {doc_no} · 分享</title>
<style>
body{{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#f0f2f5;color:#1f2937}}
.wrap{{max-width:720px;margin:24px auto;padding:0 14px}}
.card{{background:#fff;border-radius:10px;padding:18px;box-shadow:0 8px 24px rgba(15,23,42,.08)}}
.h{{font-size:18px;font-weight:700;margin:0 0 6px}}
.sub{{color:#64748b;font-size:13px;margin:0 0 14px}}
.meta{{display:grid;grid-template-columns:1fr 1fr;gap:8px 16px;font-size:14px;margin-bottom:14px}}
.meta b{{color:#64748b;font-weight:500}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{border-bottom:1px solid #e5e7eb;padding:8px 6px;text-align:left}}
th{{background:#f8fafc;color:#64748b;font-weight:600}}
.n{{text-align:right}}
.foot{{margin-top:14px;color:#94a3b8;font-size:12px}}
</style></head><body>
<div class="wrap"><div class="card">
<p class="h">{type_lab} {doc_no}</p>
<p class="sub">来自“{company}”的“{by}”分享给您“{doc_date}”的{type_lab}</p>
<div class="meta">
  <div><b>业务日期</b> {doc_date or '—'}</div>
  <div><b>往来单位</b> {partner}</div>
  <div><b>仓库</b> {snap.get('warehouse') or '—'}</div>
  <div><b>金额</b> {amt if amt is not None else '—'}</div>
</div>
<table><thead><tr><th>货号</th><th>品名</th><th>单位</th><th class="n">数量</th><th class="n">单价</th><th class="n">金额</th></tr></thead>
<tbody>{rows}</tbody></table>
<p class="foot">泽众智管 · 只读分享页（对齐管家婆分享查看）</p>
</div></div></body></html>"""
