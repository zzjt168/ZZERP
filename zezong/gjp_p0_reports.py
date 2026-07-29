"""管家婆 1:1 · P0 报表结构补齐（资产负债表/现金/销售明细/进货分析/客户分析/超期单据）。

进销存口径近似，非法定会计；列结构对齐 crawl4ai deep 表头。
"""
from __future__ import annotations

import ast
import math
from datetime import date, datetime, timedelta
from typing import Any


def _f(v: Any) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _parse_settle_rows(raw: Any) -> list[dict[str, Any]]:
    rows_in = raw.get("rows") if isinstance(raw, dict) else raw
    out: list[dict[str, Any]] = []
    for r in rows_in or []:
        if not isinstance(r, dict):
            continue
        item = dict(r)
        name = item.get("name")
        if isinstance(name, str) and name.strip().startswith("{") and "code" in name:
            try:
                parsed = ast.literal_eval(name)
                if isinstance(parsed, dict):
                    item = {**item, **parsed}
            except Exception:  # noqa: BLE001
                pass
        code = str(item.get("code") or item.get("id") or "").strip() or "—"
        nm = str(item.get("name") or code).strip()
        if nm.startswith("{") and "name" in item and item.get("code"):
            nm = str(item.get("name"))
        out.append(
            {
                "code": code,
                "name": nm,
                "opening": _f(item.get("opening")),
                "balance": _f(item.get("balance") if item.get("balance") is not None else item.get("opening")),
            }
        )
    return out


def balance_sheet_rows(
    *,
    cash: float,
    ar: float,
    inv: float,
    ap: float,
    prev_cash: float,
    prev_ar: float,
    prev_inv: float,
    prev_ap: float,
) -> list[dict[str, Any]]:
    """GJP: 项目编号 | 项目名称 | 期初余额 | 本期金额 | 期末余额."""
    assets_open = prev_cash + prev_ar + prev_inv
    assets_close = cash + ar + inv
    liab_open = prev_ap
    liab_close = ap
    equity_open = assets_open - liab_open
    equity_close = assets_close - liab_close

    def row(no: str, name: str, opening: float, closing: float, *, section: bool = False) -> dict[str, Any]:
        curr = round(closing - opening, 2)
        return {
            "item_no": no,
            "item_name": name,
            "item": name.strip("【】　"),
            "opening_balance": round(opening, 2),
            "curr_amt": curr,
            "closing_balance": round(closing, 2),
            "section": section,
            "bold": section or "合计" in name or name.startswith("【"),
        }

    return [
        row("01", "【资产】", assets_open, assets_close, section=True),
        row("0101", "　货币资金", prev_cash, cash),
        row("0102", "　应收账款", prev_ar, ar),
        row("0103", "　存货", prev_inv, inv),
        row("01H", "资产合计", assets_open, assets_close),
        row("02", "【负债】", liab_open, liab_close, section=True),
        row("0201", "　应付账款", prev_ap, ap),
        row("02H", "负债合计", liab_open, liab_close),
        row("05", "【权益】", equity_open, equity_close, section=True),
        row("05H", "负债和权益合计", liab_open + equity_open, liab_close + equity_close),
    ]


def cashflow_account_rows(
    settle_raw: Any,
    *,
    receipt: float,
    other_income: float,
    payment: float,
    expense: float,
) -> list[dict[str, Any]]:
    """GJP 按科目: 科目编号|名称|期初|流入|流出|净流入|本期余额."""
    accounts = _parse_settle_rows(settle_raw)
    inflow_total = receipt + other_income
    outflow_total = payment + expense
    if not accounts:
        accounts = [{"code": "01040101", "name": "现金", "opening": 0.0, "balance": 0.0}]
    # 流水无法按账户精确归集时：全部挂到第一个账户，其余账户只展示期初/余额
    rows: list[dict[str, Any]] = []
    for i, a in enumerate(accounts):
        opening = _f(a.get("opening"))
        closing = _f(a.get("balance"))
        inflow = inflow_total if i == 0 else 0.0
        outflow = outflow_total if i == 0 else 0.0
        net = inflow - outflow
        if i == 0 and abs(closing) < 0.005 and abs(opening + net) > 0.005:
            closing = opening + net
        rows.append(
            {
                "acct_code": a.get("code") or "—",
                "acct_name": a.get("name") or "—",
                "item": a.get("name") or "—",
                "opening": round(opening, 2),
                "inflow": round(inflow, 2),
                "outflow": round(outflow, 2),
                "net_inflow": round(net, 2),
                "balance": round(closing, 2),
            }
        )
    rows.append(
        {
            "acct_code": "H",
            "acct_name": "现金净增加额",
            "item": "现金净增加额",
            "opening": round(sum(_f(r.get("opening")) for r in rows), 2),
            "inflow": round(inflow_total, 2),
            "outflow": round(outflow_total, 2),
            "net_inflow": round(inflow_total - outflow_total, 2),
            "balance": round(sum(_f(r.get("balance")) for r in rows), 2),
            "bold": True,
        }
    )
    return rows


def cashflow_time_rows(con: Any, d0: str | None, d1: str | None) -> list[dict[str, Any]]:
    """按日汇总流入/流出（时间维 Tab）。"""
    where = "status='confirmed' AND doc_type IN ('receipt','payment','other_income','other_expense')"
    args: list[Any] = []
    if d0 and d1:
        where += " AND doc_date>=? AND doc_date<=?"
        args.extend([d0, d1])
    sql = f"""
    SELECT doc_date AS d,
           COALESCE(SUM(CASE WHEN doc_type IN ('receipt','other_income') THEN total_amt ELSE 0 END),0) AS inflow,
           COALESCE(SUM(CASE WHEN doc_type IN ('payment','other_expense') THEN total_amt ELSE 0 END),0) AS outflow
    FROM documents
    WHERE {where}
    GROUP BY doc_date
    ORDER BY doc_date DESC
    LIMIT 120
    """
    out = []
    for r in con.execute(sql, args).fetchall():
        inflow = _f(r["inflow"])
        outflow = _f(r["outflow"])
        out.append(
            {
                "day": r["d"],
                "inflow": round(inflow, 2),
                "outflow": round(outflow, 2),
                "net_inflow": round(inflow - outflow, 2),
            }
        )
    return out


DOC_TYPE_ZH = {
    "outbound": "销售单",
    "sales_return": "销售退货单",
    "inbound": "进货单",
    "purchase_return": "进货退货单",
}


def enrich_sales_detail_row(r: dict[str, Any]) -> dict[str, Any]:
    """把出库/销退行扩成管家婆销售明细列。"""
    dtype = str(r.get("doc_type") or "outbound")
    qty = _f(r.get("qty"))
    amt = _f(r.get("amount"))
    price = _f(r.get("price"))
    cost = _f(r.get("cost_total"))
    is_ret = dtype == "sales_return"
    sale_qty = 0.0 if is_ret else qty
    sale_amt = 0.0 if is_ret else amt
    sale_price = 0.0 if is_ret else price
    ret_qty = qty if is_ret else 0.0
    ret_amt = amt if is_ret else 0.0
    ret_price = price if is_ret else 0.0
    actual_qty = sale_qty - ret_qty
    actual_amt = sale_amt - ret_amt
    gross = actual_amt - (cost if not is_ret else -cost)
    # 销退成本在库内多为正成本额；净成本 = 出库成本 − 退货成本
    if is_ret:
        gross = -amt + cost  # 退货冲收入加回成本
        cost_show = -cost
    else:
        cost_show = cost
        gross = amt - cost
    margin = (gross / actual_amt * 100.0) if abs(actual_amt) > 0.005 else 0.0
    return {
        **r,
        "doc_type_name": DOC_TYPE_ZH.get(dtype, dtype),
        "base_unit": r.get("base_unit") or r.get("unit") or "PCS",
        "sale_qty": sale_qty,
        "sale_price": sale_price,
        "sale_amt": sale_amt,
        "ret_qty": ret_qty,
        "ret_price": ret_price,
        "ret_amt": ret_amt,
        "actual_qty": actual_qty,
        "actual_amt": actual_amt,
        "cost_total": cost_show,
        "gross_profit": round(gross, 2),
        "remark": r.get("remark") or r.get("note") or "",
        "batch": r.get("batch") or "",
        "margin_pct": round(margin, 2),
        "profit_pct": round(margin, 2),
    }


def overdue_bill_rows(
    con: Any,
    *,
    kind: str,
    days: int = 30,
    limit: int = 500,
) -> list[dict[str, Any]]:
    """超期按单据：按往来方 FIFO 抵扣退货/收付款后的未结余额。

    本地尚无逐单核销关系时，采用国内 ERP 常见的“最早单据优先”规则；至少不会
    把已回款客户继续显示成原单全额欠款。账龄=今天−业务日。
    """
    kind = "supplier" if kind in {"supplier", "payable", "ap"} else "customer"
    if kind == "customer":
        debit_types = ("opening_ar", "outbound")
        credit_types = ("sales_return", "receipt")
        partner_label = "客户名称"
    else:
        debit_types = ("opening_ap", "inbound")
        credit_types = ("purchase_return", "payment")
        partner_label = "供应商名称"
    today = date.today()
    ph = ",".join("?" * len(debit_types))
    rows = con.execute(
        f"""
        SELECT doc_type, doc_no, partner_name, doc_date, total_amt, created_by, salesperson
        FROM documents
        WHERE status='confirmed' AND doc_type IN ({ph})
          AND partner_name IS NOT NULL AND TRIM(partner_name) != ''
        ORDER BY partner_name ASC, doc_date ASC, id ASC
        """,
        debit_types,
    ).fetchall()
    credit_ph = ",".join("?" * len(credit_types))
    credit_rows = con.execute(
        f"""
        SELECT partner_name AS n, COALESCE(SUM(ABS(total_amt)),0) AS credit
        FROM documents
        WHERE status='confirmed' AND doc_type IN ({credit_ph})
          AND partner_name IS NOT NULL AND TRIM(partner_name)!=''
        GROUP BY partner_name
        """,
        credit_types,
    ).fetchall()
    credits = {str(r["n"]): _f(r["credit"]) for r in credit_rows}
    out: list[dict[str, Any]] = []
    for r in rows:
        pname = str(r["partner_name"] or "")
        amt = abs(_f(r["total_amt"]))
        credit = max(0.0, credits.get(pname, 0.0))
        applied = min(amt, credit)
        unsettled = max(0.0, amt - applied)
        credits[pname] = max(0.0, credit - applied)
        if unsettled < 0.005:
            continue
        try:
            d = datetime.strptime(str(r["doc_date"])[:10], "%Y-%m-%d").date()
        except Exception:  # noqa: BLE001
            continue
        age = (today - d).days
        if age < int(days or 30):
            continue
        dtype = str(r["doc_type"])
        due = (d + timedelta(days=int(days or 30))).isoformat()
        out.append(
            {
                "doc_type": dtype,
                "doc_type_name": DOC_TYPE_ZH.get(dtype, dtype),
                "doc_no": r["doc_no"],
                "partner_name": pname,
                "partner_label": partner_label,
                "doc_date": str(r["doc_date"])[:10],
                "total_amt": round(abs(_f(r["total_amt"])), 2),
                "due_date": due,
                "unsettled_amt": round(unsettled, 2),
                "created_by": r["created_by"] or r["salesperson"] or "",
                "age_days": age,
                "side": "应收" if kind == "customer" else "应付",
            }
        )
        if len(out) >= limit:
            break
    out.sort(key=lambda x: (-int(x.get("age_days") or 0), str(x.get("doc_date") or "")))
    return out


def customer_analysis_rows(
    con: Any,
    *,
    d0: str | None,
    d1: str | None,
    prev0: str | None,
    prev1: str | None,
    yoy0: str | None,
    yoy1: str | None,
    bal_map: dict[str, float],
    limit: int = 500,
) -> list[dict[str, Any]]:
    """客户分析 13 列（对齐管家婆）。"""

    def _period_amt(a0: str | None, a1: str | None) -> dict[str, float]:
        where = "status='confirmed' AND doc_type IN ('outbound','sales_return')"
        args: list[Any] = []
        if a0 and a1:
            where += " AND doc_date>=? AND doc_date<=?"
            args.extend([a0, a1])
        sql = f"""
        SELECT COALESCE(NULLIF(TRIM(partner_name),''),'(未填)') AS n,
               COALESCE(SUM(CASE WHEN doc_type='outbound' THEN total_amt
                                 WHEN doc_type='sales_return' THEN -total_amt ELSE 0 END),0) AS amt
        FROM documents WHERE {where}
        GROUP BY 1
        """
        return {str(r["n"]): _f(r["amt"]) for r in con.execute(sql, args).fetchall()}

    curr = _period_amt(d0, d1)
    prev = _period_amt(prev0, prev1) if prev0 and prev1 else {}
    yoy = _period_amt(yoy0, yoy1) if yoy0 and yoy1 else {}

    where = "status='confirmed' AND doc_type IN ('outbound','sales_return')"
    stats = con.execute(
        f"""
        SELECT COALESCE(NULLIF(TRIM(partner_name),''),'(未填)') AS n,
               COUNT(CASE WHEN doc_type='outbound' THEN 1 END) AS trade_count,
               MIN(doc_date) AS first_trade,
               MAX(doc_date) AS last_trade
        FROM documents WHERE {where} AND partner_name IS NOT NULL AND TRIM(partner_name)!=''
        GROUP BY 1
        ORDER BY MAX(doc_date) DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()

    sku_map: dict[str, int] = {}
    for r in con.execute(
        f"""
        SELECT COALESCE(NULLIF(TRIM(d.partner_name),''),'(未填)') AS n,
               COUNT(DISTINCT COALESCE(NULLIF(TRIM(l.sku),''), l.product_name)) AS sku_n
        FROM document_lines l
        JOIN documents d ON d.id=l.document_id
        WHERE d.status='confirmed' AND d.doc_type='outbound'
          AND d.partner_name IS NOT NULL AND TRIM(d.partner_name)!=''
        GROUP BY 1
        """
    ).fetchall():
        sku_map[str(r["n"])] = int(r["sku_n"] or 0)

    today = date.today()
    out = []
    for r in stats:
        name = str(r["n"])
        curr_amt = curr.get(name, 0.0)
        prev_amt = prev.get(name, 0.0)
        yoy_amt = yoy.get(name, 0.0)
        last = str(r["last_trade"] or "")[:10]
        try:
            idle = (today - datetime.strptime(last, "%Y-%m-%d").date()).days if last else None
        except Exception:  # noqa: BLE001
            idle = None
        mom = ((curr_amt - prev_amt) / abs(prev_amt) * 100.0) if abs(prev_amt) > 0.005 else None
        yoy_pct = ((curr_amt - yoy_amt) / abs(yoy_amt) * 100.0) if abs(yoy_amt) > 0.005 else None
        out.append(
            {
                "name": name,
                "trade_count": int(r["trade_count"] or 0),
                "sku_count": sku_map.get(name, 0),
                "first_trade": str(r["first_trade"] or "")[:10],
                "last_trade": last,
                "idle_days": idle if idle is not None else "",
                "curr_amt": round(curr_amt, 2),
                "prev_amt": round(prev_amt, 2),
                "yoy_amt": round(yoy_amt, 2),
                "ar_balance": round(bal_map.get(name, 0.0), 2),
                "mom_pct": round(mom, 2) if mom is not None else None,
                "yoy_pct": round(yoy_pct, 2) if yoy_pct is not None else None,
            }
        )
    out.sort(key=lambda x: abs(_f(x.get("curr_amt"))), reverse=True)
    return out


def purchase_product_rows(
    con: Any,
    d0: str | None,
    d1: str | None,
    *,
    limit: int = 200,
    warehouse: str = "",
) -> list[dict[str, Any]]:
    """进货分析商品维 11 列。"""
    date_sql = ""
    args: list[Any] = []
    if d0 and d1:
        date_sql = " AND d.doc_date>=? AND d.doc_date<=?"
        args.extend([d0, d1])
    wh = (warehouse or "").strip()
    wh_sql = ""
    if wh:
        wh_sql = " AND COALESCE(NULLIF(TRIM(d.warehouse),''),'默认仓') = ?"
        args.append(wh)
    # goods DB may be separate — try join products in same erp db first
    sql = f"""
    SELECT COALESCE(NULLIF(TRIM(l.sku),''),'(无货号)') AS sku,
           MAX(COALESCE(NULLIF(TRIM(l.product_name),''), l.sku, '(未填)')) AS product_name,
           MAX(COALESCE(l.unit,'PCS')) AS unit,
           COALESCE(SUM(CASE WHEN d.doc_type='inbound' THEN l.qty
                             WHEN d.doc_type='purchase_return' THEN -l.qty ELSE 0 END),0) AS qty,
           COALESCE(SUM(CASE WHEN d.doc_type='inbound' THEN l.amount
                             WHEN d.doc_type='purchase_return' THEN -l.amount ELSE 0 END),0) AS amt,
           COALESCE(SUM(CASE WHEN d.doc_type='inbound' THEN COALESCE(l.cost_total,l.amount)
                             WHEN d.doc_type='purchase_return' THEN -COALESCE(l.cost_total,l.amount)
                             ELSE 0 END),0) AS cost_amt
    FROM document_lines l
    JOIN documents d ON d.id=l.document_id
    WHERE d.status='confirmed' AND d.doc_type IN ('inbound','purchase_return'){date_sql}{wh_sql}
    GROUP BY 1
    ORDER BY amt DESC
    LIMIT ?
    """
    rows = con.execute(sql, (*args, limit)).fetchall()
    out = []
    for r in rows:
        qty = _f(r["qty"])
        amt = _f(r["amt"])
        cost = _f(r["cost_amt"])
        avg = (amt / qty) if abs(qty) > 0.0001 else 0.0
        out.append(
            {
                "category": "未分类",
                "sku": r["sku"],
                "product_name": r["product_name"],
                "brand": "",
                "spec": "",
                "model": "",
                "unit": r["unit"] or "PCS",
                "qty": qty,
                "amt": round(amt, 2),
                "cost_amt": round(cost, 2),
                "avg_price": round(avg, 4),
            }
        )
    return out


def enrich_purchase_with_goods(rows: list[dict[str, Any]], goods_by_sku: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    for r in rows:
        g = goods_by_sku.get(str(r.get("sku") or "")) or {}
        r["category"] = g.get("category") or r.get("category") or "未分类"
        r["brand"] = g.get("brand") or ""
        r["spec"] = g.get("spec") or ""
        r["model"] = g.get("model") or ""
        if g.get("unit"):
            r["unit"] = g.get("unit")
    return rows


def period_shift_month(d0: str | None, d1: str | None, *, years: int = 0, months: int = -1) -> tuple[str | None, str | None]:
    """粗略平移期间（月/年），失败返回 (None,None)。"""
    if not d0 or not d1:
        return None, None
    try:
        a = datetime.strptime(d0[:10], "%Y-%m-%d").date()
        b = datetime.strptime(d1[:10], "%Y-%m-%d").date()
    except Exception:  # noqa: BLE001
        return None, None
    if years:
        try:
            a2 = a.replace(year=a.year + years)
            b2 = b.replace(year=b.year + years)
            return a2.isoformat(), b2.isoformat()
        except Exception:  # noqa: BLE001
            return None, None
    # months: use ~30d span shift by calendar month of start
    if months:
        y, m = a.year, a.month + months
        while m < 1:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1
        try:
            a2 = a.replace(year=y, month=m)
        except ValueError:
            a2 = a.replace(year=y, month=m, day=28)
        span = (b - a).days
        b2 = a2 + timedelta(days=span)
        return a2.isoformat(), b2.isoformat()
    return None, None
