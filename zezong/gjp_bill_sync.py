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
    # 已过账 / 部分调用 / 已完成 / 全部调用 → 本地 confirmed（执行态另存 gjp_state）
    if any(k in s for k in ("过账", "完成", "调用", "执行")):
        return "confirmed"
    if state in {4, 5, "4", "5"}:
        return "confirmed"
    if "草稿" in s or not s.strip():
        return "draft"
    return "draft"


def normalize_gjp_state(statetext: str | None, *, audited: bool | None = None) -> str:
    """管家婆订单/单据展示态归一：草稿|已过账|部分调用|已完成。"""
    s = str(statetext or "").strip()
    if "作废" in s:
        return "已作废"
    if "部分调用" in s or s == "部分":
        return "部分调用"
    if "全部调用" in s or s in {"已完成", "完成"}:
        return "已完成"
    if "已完成" in s:
        return "已完成"
    if "过账" in s:
        return "已过账"
    if "草稿" in s:
        return "草稿"
    if audited is True:
        return "已过账"
    if audited is False:
        return "草稿"
    return s or ("已过账" if audited else "草稿")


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
    raw_state = str(row.get("statetext") or row.get("StateText") or "")
    status = state_to_local(raw_state, row.get("state"))
    gjp_state = normalize_gjp_state(raw_state, audited=(status == "confirmed"))

    with store._conn() as con:  # noqa: SLF001
        exist = con.execute("SELECT id FROM documents WHERE doc_no=?", (billno,)).fetchone()
        if not exist:
            from datetime import datetime

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            con.execute(
                """INSERT INTO documents(
                    doc_type,doc_no,doc_date,partner_name,status,total_qty,total_amt,warehouse,warehouse_to,
                    remark,created_by,created_at,salesperson,gjp_bill_id,gjp_state,bill_source
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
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
                    gjp_state,
                    "管家婆同步",
                ),
            )
        else:
            # 禁止把已过账误降成草稿（详情缺 StateText 时曾把销售分析打成负数/成本为 0）
            cur = con.execute(
                "SELECT status, gjp_state FROM documents WHERE doc_no=?", (billno,)
            ).fetchone()
            cur_status = str((cur["status"] if cur else "") or "")
            cur_gs = str((cur["gjp_state"] if cur else "") or "")
            explicit_draft = "草稿" in str(raw_state or "")
            explicit_void = "作废" in str(raw_state or "") or status == "void"
            if (
                status == "draft"
                and not explicit_draft
                and not explicit_void
                and (
                    cur_status == "confirmed"
                    or any(k in cur_gs for k in ("过账", "完成", "调用"))
                )
            ):
                status = "confirmed"
                if not gjp_state or gjp_state == "草稿":
                    gjp_state = "已过账"
            store.apply_gjp_header(
                billno,
                gjp_bill_id=str(billid) if billid is not None else None,
                gjp_state=gjp_state or None,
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


def _lines_from_finance_detail(
    detail: dict[str, Any], *, doc_type: str = ""
) -> list[dict[str, Any]]:
    """收款/付款/费用单：账户行 + 费用科目行 + 核销关联单据行（无 GoodsList）。

    费用单注意：FeeDetailList=费用科目（计入金额）；AdditionalList=付款账户（与科目同额的
    资金侧，不能再加进 total_amt，否则 KPI 费用翻倍）。
    """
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
        # 费用单账户行仅作结算展示，金额记 0，避免与 FeeDetail 双计
        line_amt = 0.0 if doc_type == "other_expense" else total
        note = str(acc.get("Remarks") or "").strip()
        if doc_type == "other_expense" and total:
            note = (note + f" 结算{total:g}").strip()
        lines.append(
            {
                "sku": f"ACC-{acc.get('AccID') or ''}".rstrip("-"),
                "product_name": acc_name,
                "unit": "笔",
                "qty": 1.0,
                "price": total,
                "discount": 1.0,
                "discount_price": total,
                "amount": line_amt,
                "cost_price": 0.0,
                "cost_total": 0.0,
                "ref_doc_no": "",
                "note": note,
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
    billno_early = str(detail.get("BillNO") or detail.get("billno") or "").strip()
    dtype_early = _guess_doc_type(billno_early) if billno_early else ""
    goods = detail.get("GoodsList") or detail.get("goodsList") or []
    lines = [line_from_gjp_goods(g) for g in goods if isinstance(g, dict)]
    if not lines:
        lines = _lines_from_finance_detail(detail, doc_type=dtype_early)
    # 销退详情常缺 CostTotal：按 SKU 历史销货成本率×退货额估算，供概况净成本
    if dtype_early == "sales_return":
        for ln in lines:
            if float(ln.get("cost_total") or 0) > 0.0005:
                continue
            qty = float(ln.get("qty") or 0)
            if qty <= 0:
                continue
            uc, ctot = store.estimate_return_line_cost(
                str(ln.get("sku") or ""),
                qty=qty,
                amount=float(ln.get("amount") or 0),
            )
            if ctot > 0:
                ln["cost_price"] = uc
                ln["cost_total"] = ctot
    # 财务单：过账看 Effect/State；业务单看 IsAudit
    # 管家婆详情常缺 StateText/IsAudit，但 State=4 + Effect=1 表示已过账
    try:
        state_n = int(detail.get("State") if detail.get("State") is not None else -1)
    except (TypeError, ValueError):
        state_n = -1
    try:
        effect_n = int(detail.get("Effect") if detail.get("Effect") is not None else 0)
    except (TypeError, ValueError):
        effect_n = 0
    is_audit = detail.get("IsAudit")
    audited = (
        is_audit in (True, 1, "1", "true", "True")
        or effect_n == 1
        or state_n in (1, 4, 5)
    )
    raw_state = str(detail.get("StateText") or detail.get("statetext") or detail.get("BillStateText") or "").strip()
    # 详情若未带状态文案：已审核→已过账；有明细/金额的业务单默认按已过账，禁止误标草稿把分析打穿
    if not raw_state:
        if audited or lines:
            raw_state = "已过账"
            audited = True
        else:
            raw_state = "草稿"
    gjp_state = normalize_gjp_state(raw_state, audited=audited)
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
            "statetext": gjp_state,
            "state": 4 if (audited or "过账" in gjp_state or "完成" in gjp_state or "调用" in gjp_state) else 0,
        },
        _guess_doc_type(billno),
    )
    # 正式单表头关联订单号：优先详情 OBillNO，否则取明细行上最多的 OBillNO
    obill = str(detail.get("OBillNO") or detail.get("ObillNO") or detail.get("OrderBillNO") or "").strip()
    if not obill:
        from collections import Counter

        c = Counter(str(x.get("ref_doc_no") or "").strip() for x in lines if str(x.get("ref_doc_no") or "").strip())
        if c:
            obill = c.most_common(1)[0][0]
    header = {
        "gjp_bill_id": str(detail.get("BillID") or ""),
        "salesperson": str(detail.get("EmpName") or ""),
        "gjp_state": gjp_state,
    }
    doc = store.replace_document_lines(billno, lines, allow_confirmed=True)
    # 订单：若本地已按转出量算出部分调用/已完成，不要被「仅已过账」的详情覆盖
    dtype = _guess_doc_type(billno)
    keep_exec = False
    if dtype in {"so", "po"}:
        cur_gs = str(doc.get("gjp_state") or "")
        if cur_gs in {"部分调用", "已完成", "全部调用"} and gjp_state == "已过账":
            keep_exec = True
    # 费用单抬头金额以管家婆 Total/FeeDetail 为准（勿用科目+账户行合计）
    fee_total = None
    if dtype == "other_expense":
        from .gjp_kpi import fee_bill_amount_from_detail

        fee_total = fee_bill_amount_from_detail(detail) or None
    store.apply_gjp_header(
        billno,
        gjp_bill_id=header["gjp_bill_id"] or None,
        salesperson=header["salesperson"] or None,
        gjp_state=None if keep_exec else (header["gjp_state"] or None),
        total_amt=fee_total,
    )
    wh = str(detail.get("OutStoreName") or detail.get("StoreName") or doc.get("warehouse") or "默认仓")
    wh_to = str(detail.get("InStoreName") or "").strip()
    # 交货日期（交期风险用）：兼容管家婆常见字段名
    raw_delivery = (
        detail.get("StopDateString")
        or detail.get("DeliveryDateString")
        or detail.get("ArriveDateString")
        or detail.get("ExpectDateString")
        or detail.get("StopDate")
        or detail.get("DeliveryDate")
        or detail.get("ArriveDate")
        or detail.get("ExpectDate")
        or detail.get("delivery_date")
        or ""
    )
    delivery_date = str(raw_delivery or "").strip().replace("/", "-")[:10]
    if delivery_date and len(delivery_date) >= 10:
        delivery_date = delivery_date[:10]
    else:
        delivery_date = ""
    with store._conn() as con:  # noqa: SLF001
        con.execute(
            """UPDATE documents SET partner_name=?, warehouse=?, warehouse_to=COALESCE(NULLIF(?,''), warehouse_to),
               remark=?, ref_doc_no=COALESCE(NULLIF(?,''), ref_doc_no),
               delivery_date=CASE WHEN ?!='' THEN ? ELSE delivery_date END
               WHERE doc_no=?""",
            (
                str(detail.get("SupName") or detail.get("CustName") or doc.get("partner_name") or ""),
                wh,
                wh_to,
                str(detail.get("Remarks") or doc.get("remark") or ""),
                obill,
                delivery_date,
                delivery_date,
                billno,
            ),
        )
    out = store.get_document(int(doc["id"]))
    if dtype in {"so", "po"}:
        try:
            out = store.refresh_order_exec_state(int(out["id"]))
        except Exception:  # noqa: BLE001
            pass
    return out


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
