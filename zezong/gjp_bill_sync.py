"""管家婆单据详情 → 泽众落库（进货/销售 订单·正式单·退货）。"""
from __future__ import annotations

from typing import Any

from .erp_store import ErpStore
from .gjp_formula import line_from_gjp_goods

# reportname → 本地 doc_type + 详情路径
# 退货路径以直播探测为准；候选见 RETURN_API_CANDIDATES，确认后写死到此处。
BILL_KINDS = {
    "po": {
        "report": "Bill.BuyOrderPC",
        "detail": "/apc/bill/buyorder/detail",
        "doc_type": "po",
    },
    "inbound": {
        "report": "Bill.BuyBillPC",
        "detail": "/apc/bill/buybill/detail",
        "doc_type": "inbound",
    },
    "so": {
        "report": "Bill.SaleOrderPC",
        "detail": "/apc/bill/saleorder/detail",
        "doc_type": "so",
    },
    "outbound": {
        "report": "Bill.SaleBillPC",
        "detail": "/apc/bill/salebill/detail",
        "doc_type": "outbound",
    },
    # 2026-07-25 直播探针确认
    "sales_return": {
        "report": "Bill.SaleReturnPC",
        "detail": "/apc/bill/salereturn/detail",
        "doc_type": "sales_return",
        "verified": True,
    },
    "purchase_return": {
        "report": "Bill.BuyReturnPC",
        "detail": "/apc/bill/buyreturn/detail",
        "doc_type": "purchase_return",
        "verified": True,
    },
    "receipt": {
        "report": "Bill.RecvBillPC",
        "detail": "/apc/bill/recvbill/detail",
        "doc_type": "receipt",
        "verified": True,
    },
    "payment": {
        "report": "Bill.PayBillPC",
        "detail": "/apc/bill/paybill/detail",
        "doc_type": "payment",
        "verified": True,
    },
    # 2026-07-25 详情命中；列表 reportname 待钉死
    "other_expense": {
        "report": "Bill.FeeBillPC",
        "detail": "/apc/bill/feebill/detail",
        "doc_type": "other_expense",
        "verified": True,
    },
    # 2026-07-25 列表+详情钉死
    "other_in": {
        "report": "Bill.OtherInBillPC",
        "detail": "/apc/bill/otherinbill/detail",
        "doc_type": "other_in",
        "verified": True,
    },
    "other_out": {
        "report": "Bill.OtherOutBillPC",
        "detail": "/apc/bill/otheroutbill/detail",
        "doc_type": "other_out",
        "verified": True,
    },
    # 2026-07-25 前端包 + 直播探针：移仓 TransBill / 调整 StockAdjustBill / 盘点 CheckStockBill
    "stock_transfer": {
        "report": "Bill.TransBillPC",
        "detail": "/apc/bill/transbill/detail",
        "doc_type": "stock_transfer",
        "verified": True,
    },
    "stock_adjust": {
        "report": "Bill.StockAdjustBillPC",
        "detail": "/apc/bill/stockadjustbill/detail",
        "doc_type": "stock_adjust",
        "verified": True,
    },
    "stock_check": {
        "report": "Bill.CheckStockBillPC",
        "detail": "/apc/bill/checkstockbill/detail",
        "doc_type": "stock_check",
        "verified": True,
    },
}

RETURN_API_CANDIDATES = {
    "sales_return": {
        "reports": [
            "Bill.SaleReturnBillPC",
            "Bill.SaleReturnPC",
            "Bill.SaleBillReturnPC",
            "Bill.SaleTHPC",
        ],
        "details": [
            "/apc/bill/salereturnbill/detail",
            "/apc/bill/salereturn/detail",
            "/apc/bill/saleReturn/detail",
            "/apc/bill/saleth/detail",
        ],
    },
    "purchase_return": {
        "reports": [
            "Bill.BuyReturnBillPC",
            "Bill.BuyReturnPC",
            "Bill.BuyBillReturnPC",
            "Bill.BuyTHPC",
        ],
        "details": [
            "/apc/bill/buyreturnbill/detail",
            "/apc/bill/buyreturn/detail",
            "/apc/bill/buyReturn/detail",
            "/apc/bill/buyth/detail",
        ],
    },
}

LIST_BODY_TEMPLATE = {
    "billdate_f": "1970-01-01",
    "billdate_t": "2035-01-01",
    "sdate_f": "1970-01-01",
    "sdate_t": "2035-01-01",
    "udate_f": "1970-01-01",
    "udate_t": "2035-01-01",
    "cdate_f": "1970-01-01",
    "cdate_t": "2035-01-01",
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


def state_to_local(statetext: str | None, state: Any = None) -> str:
    s = str(statetext or "")
    if "作废" in s:
        return "void"
    if "过账" in s or "完成" in s or "执行" in s:
        return "confirmed"
    if state in {4, 5, "4", "5"}:
        return "confirmed"
    return "draft"


def apply_list_header(store: ErpStore, row: dict[str, Any], doc_type: str) -> str | None:
    """用列表行回填/确保表头存在，返回 doc_no。"""
    billno = str(row.get("billno") or row.get("BillNO") or "").strip()
    if not billno:
        return None
    billid = row.get("billid") or row.get("BillID")
    partner = str(
        row.get("supname") or row.get("custname") or row.get("SupName") or row.get("CustName") or ""
    ).strip()
    warehouse = str(
        row.get("outstorename")
        or row.get("OutStoreName")
        or row.get("storename")
        or row.get("StoreName")
        or "默认仓"
    ).strip() or "默认仓"
    warehouse_to = str(
        row.get("instorename") or row.get("InStoreName") or row.get("warehouse_to") or ""
    ).strip()
    emp = str(row.get("empname") or row.get("EmpName") or "").strip()
    remark = str(row.get("remarks") or row.get("Remarks") or "").strip()
    billdate = str(row.get("billdate") or row.get("BillDate") or "")[:10]
    total = float(row.get("total") or row.get("Total") or 0)
    qty = float(row.get("qty") or row.get("Qty") or 0)
    status = state_to_local(row.get("statetext") or row.get("StateText"), row.get("state"))

    with store._conn() as con:  # noqa: SLF001
        exist = con.execute("SELECT id FROM documents WHERE doc_no=?", (billno,)).fetchone()
        if not exist:
            from datetime import datetime

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            con.execute(
                """INSERT INTO documents(
                    doc_type,doc_no,doc_date,partner_name,status,total_qty,total_amt,warehouse,warehouse_to,
                    remark,created_by,created_at,salesperson,gjp_bill_id,gjp_state
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    doc_type,
                    billno,
                    billdate or now[:10],
                    partner or "未命名",
                    status,
                    qty,
                    total,
                    warehouse,
                    warehouse_to or None,
                    remark,
                    emp or "gjp-sync",
                    now,
                    emp,
                    str(billid) if billid is not None else None,
                    str(row.get("statetext") or ""),
                ),
            )
        else:
            store.apply_gjp_header(
                billno,
                gjp_bill_id=str(billid) if billid is not None else None,
                gjp_state=str(row.get("statetext") or ""),
                salesperson=emp or None,
                total_amt=total if total else None,
                total_qty=qty if qty else None,
            )
            con.execute(
                """UPDATE documents SET
                    partner_name=CASE WHEN ?!='' THEN ? ELSE partner_name END,
                    warehouse=CASE WHEN ?!='' THEN ? ELSE warehouse END,
                    warehouse_to=CASE WHEN ?!='' THEN ? ELSE warehouse_to END,
                    remark=CASE WHEN ?!='' THEN ? ELSE remark END,
                    doc_date=CASE WHEN ?!='' THEN ? ELSE doc_date END,
                    status=?,
                    doc_type=?
                   WHERE doc_no=?""",
                (
                    partner,
                    partner,
                    warehouse,
                    warehouse,
                    warehouse_to,
                    warehouse_to,
                    remark,
                    remark,
                    billdate,
                    billdate,
                    status,
                    doc_type,
                    billno,
                ),
            )
    return billno


def _lines_from_finance_detail(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """收款/付款/费用单：账户行 + 费用科目行 + 核销关联单据行（无 GoodsList）。"""
    lines: list[dict[str, Any]] = []
    for fee in detail.get("FeeDetailList") or []:
        if not isinstance(fee, dict):
            continue
        total = float(fee.get("Total") or 0)
        acc_name = str(fee.get("AccName") or "费用科目").strip() or "费用科目"
        lines.append(
            {
                "sku": f"FEE-{fee.get('AccID') or fee.get('AccCode') or ''}".rstrip("-"),
                "product_name": acc_name,
                "unit": "笔",
                "qty": 1.0,
                "price": total,
                "discount": 1.0,
                "discount_price": total,
                "amount": total,
                "cost_price": 0.0,
                "cost_total": 0.0,
                "ref_doc_no": "",
                "note": str(fee.get("Remarks") or "").strip(),
            }
        )
    for acc in detail.get("AdditionalList") or []:
        if not isinstance(acc, dict):
            continue
        total = float(acc.get("Total") or 0)
        acc_name = str(acc.get("AccName") or "账户").strip() or "账户"
        lines.append(
            {
                "sku": f"ACC-{acc.get('AccID') or ''}".rstrip("-"),
                "product_name": acc_name,
                "unit": "笔",
                "qty": 1.0,
                "price": total,
                "discount": 1.0,
                "discount_price": total,
                "amount": total,
                "cost_price": 0.0,
                "cost_total": 0.0,
                "ref_doc_no": "",
                "note": str(acc.get("Remarks") or "").strip(),
            }
        )
    for row in detail.get("DetailList") or []:
        if not isinstance(row, dict):
            continue
        total = float(row.get("ChkTotal") or row.get("Total") or 0)
        bill_no = str(row.get("BillNO") or row.get("LinkBillNo") or "").strip()
        type_name = str(row.get("TypeName") or "核销").strip() or "核销"
        goods_name = str(row.get("GoodsName") or "").strip()
        if goods_name.startswith("[") and goods_name.endswith("]"):
            # 管家婆偶发把商品名打成列表字符串
            try:
                import ast

                parsed = ast.literal_eval(goods_name)
                if isinstance(parsed, (list, tuple)) and parsed:
                    goods_name = str(parsed[0])
            except Exception:  # noqa: BLE001
                pass
        name = f"{type_name} {bill_no}".strip() if bill_no else type_name
        if goods_name:
            name = f"{name} · {goods_name}"
        lines.append(
            {
                "sku": f"CHK-{row.get('RBillID') or bill_no or '0'}",
                "product_name": name[:200],
                "unit": "笔",
                "qty": float(row.get("Qty") or 1) or 1.0,
                "price": total,
                "discount": 1.0,
                "discount_price": total,
                "amount": total,
                "cost_price": 0.0,
                "cost_total": 0.0,
                "ref_doc_no": bill_no,
                "note": str(row.get("Remarks") or "").strip(),
            }
        )
    return lines


def apply_bill_detail(store: ErpStore, detail: dict[str, Any]) -> dict[str, Any]:
    """详情 RetObject → 明细落库。"""
    billno = str(detail.get("BillNO") or detail.get("billno") or "").strip()
    if not billno:
        raise ValueError("详情缺少 BillNO")
    goods = detail.get("GoodsList") or detail.get("goodsList") or []
    lines = [line_from_gjp_goods(g) for g in goods if isinstance(g, dict)]
    if not lines:
        lines = _lines_from_finance_detail(detail)
    # 财务单：过账看 Effect/State；业务单看 IsAudit
    audited = bool(detail.get("IsAudit")) or int(detail.get("Effect") or 0) == 1 or int(detail.get("State") or 0) in (1, 4)
    apply_list_header(
        store,
        {
            "billno": billno,
            "billid": detail.get("BillID"),
            "billdate": detail.get("BillDateString") or detail.get("ADateString") or "",
            "supname": detail.get("SupName"),
            "custname": detail.get("CustName"),
            "storename": detail.get("OutStoreName") or detail.get("StoreName"),
            "instorename": detail.get("InStoreName"),
            "empname": detail.get("EmpName"),
            "remarks": detail.get("Remarks"),
            "total": detail.get("Total") or detail.get("DebtTotal"),
            "qty": sum(float(x.get("qty") or 0) for x in lines),
            "statetext": "已过账" if audited else "草稿",
            "state": 4 if audited else 0,
        },
        _guess_doc_type(billno),
    )
    header = {
        "gjp_bill_id": str(detail.get("BillID") or ""),
        "salesperson": str(detail.get("EmpName") or ""),
        "gjp_state": "已过账" if audited else "",
    }
    doc = store.replace_document_lines(billno, lines)
    store.apply_gjp_header(
        billno,
        gjp_bill_id=header["gjp_bill_id"] or None,
        salesperson=header["salesperson"] or None,
        gjp_state=header["gjp_state"] or None,
    )
    wh = str(detail.get("OutStoreName") or detail.get("StoreName") or doc.get("warehouse") or "默认仓")
    wh_to = str(detail.get("InStoreName") or "").strip()
    with store._conn() as con:  # noqa: SLF001
        con.execute(
            """UPDATE documents SET partner_name=?, warehouse=?, warehouse_to=COALESCE(NULLIF(?,''), warehouse_to), remark=? WHERE doc_no=?""",
            (
                str(detail.get("SupName") or detail.get("CustName") or doc.get("partner_name") or ""),
                wh,
                wh_to,
                str(detail.get("Remarks") or doc.get("remark") or ""),
                billno,
            ),
        )
    return store.get_document(int(doc["id"]))


def _guess_doc_type(billno: str) -> str:
    """单号字头 → doc_type。必须先匹配更长/更特殊前缀（JHTD 不能当成 JHD）。"""
    u = billno.upper()
    if u.startswith("JHDD"):
        return "po"
    if u.startswith("JHTD") or u.startswith("JHTH"):
        return "purchase_return"
    if u.startswith("JHD"):
        return "inbound"
    if u.startswith("XSDD"):
        return "so"
    if u.startswith("XSTH") or u.startswith("XSTHD"):
        return "sales_return"
    if u.startswith("XSD"):
        return "outbound"
    if u.startswith("SKD"):
        return "receipt"
    if u.startswith("FKD"):
        return "payment"
    if u.startswith("FYD"):
        return "other_expense"
    if u.startswith("QTRK") or u.startswith("QTR"):
        return "other_in"
    if u.startswith("QTCK") or u.startswith("QTC"):
        return "other_out"
    if u.startswith("YCD"):
        return "stock_transfer"
    if u.startswith("KCTZ"):
        return "stock_adjust"
    if u.startswith("PDD"):
        return "stock_check"
    return "po"
