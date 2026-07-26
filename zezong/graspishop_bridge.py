"""管家婆 iShop → 泽众智管：正本镜像吸收 + 官方 API 占位。

双 App 策略（docs/DUAL_APP_GUANJIAPO.md）：
  管家婆 = 日常开单正本（继续租用）
  泽众智管 = 全量备份镜像 + 智能层

现阶段主路径：把管家婆导出的 Excel/CSV 放进
  资料库/部门台账/管家婆导出/
然后调用 absorb_graspishop_exports(cfg)。

官方 API 凭证（顾问给齐后）放：
  _系统/graspishop_credentials.local.json
勿提交 git。
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .cashflow import load_cashflow, save_cashflow


EXPORT_SUBDIR = Path("部门台账") / "管家婆导出"
SNAPSHOT_NAME = "管家婆快照.json"


def export_dir(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    d = hub / EXPORT_SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    readme = d / "放这里.txt"
    if not readme.exists():
        readme.write_text(
            "从管家婆 iShop 导出后放到本目录（可覆盖旧文件）—— 这是正本→备份的日常通道：\n"
            "1) 库存*.xlsx / ERP实时库存*.xlsx  → 仓储\n"
            "2) 应收*.xlsx / 应付*.xlsx         → 资金\n"
            "3) 账户余额*.xlsx / 资金*.xlsx     → 资金风控现金流\n"
            "4) 销售汇总*.xlsx                  → 销售作战参考\n"
            "\n"
            "在泽众智管点「吸收管家婆」或跑 absorb。\n"
            "官方 API 开通后自动拉；本目录仍作备份通道。\n"
            "策略说明：docs/DUAL_APP_GUANJIAPO.md\n",
            encoding="utf-8",
        )
    return d


def credentials_path(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    return hub / "_系统" / "graspishop_credentials.local.json"


def load_api_credentials(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = credentials_path(cfg)
    example = path.with_name("graspishop_credentials.example.json")
    if not example.exists():
        example.write_text(
            json.dumps(
                {
                    "company": "嘉兴众辉电子有限公司",
                    "product": "iShop旗舰版",
                    "app_key": "",
                    "app_secret": "",
                    "sign_key": "",
                    "access_token": "",
                    "notes": "向管家婆顾问申请开放平台后填写；勿提交 git",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _read_xlsx(path: Path) -> list[dict[str, Any]]:
    """读 Excel：自动跳过标题行，定位真正表头（含「仓库/商品/单据」等）。"""
    try:
        import openpyxl
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("需要 openpyxl：pip install openpyxl") from e

    # read_only 对管家婆导出的合并标题行常读不全，改普通模式
    wb = openpyxl.load_workbook(path, read_only=False, data_only=True)
    ws = wb.active
    raw_rows: list[tuple[Any, ...]] = []
    for row in ws.iter_rows(values_only=True):
        raw_rows.append(tuple(row))
    wb.close()
    if not raw_rows:
        return []

    header_keys = ("仓库", "商品", "单据", "客户", "供应商", "应收", "应付", "货号", "编号", "数量", "金额")
    header_idx = 0
    best_score = -1
    for i, row in enumerate(raw_rows[:40]):
        cells = [str(c or "").strip() for c in row]
        joined = " ".join(cells)
        # 管家婆库存导出：真正表头含「仓库名称」「商品名称」
        if "仓库名称" in cells and ("商品名称" in cells or "商品编号" in cells):
            header_idx = i
            break
        if "单据编号" in cells and "单据类型" in cells:
            header_idx = i
            break
        hit = sum(1 for c in cells if any(k in c for k in header_keys))
        # 排除「筛选时间」这类统计行
        if "筛选时间" in cells or "操作员" in cells and "全部时间" in cells:
            continue
        if hit > best_score and hit >= 3:
            best_score = hit
            header_idx = i

    headers = [str(h or "").strip() for h in raw_rows[header_idx]]
    out: list[dict[str, Any]] = []
    for row in raw_rows[header_idx + 1 :]:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue
        # 跳过汇总/筛选信息行
        first = str(row[0] or "").strip()
        if first in {"筛选时间", "实时库存", "合计", "总计"}:
            continue
        item: dict[str, Any] = {}
        for i, h in enumerate(headers):
            if not h:
                continue
            item[h] = row[i] if i < len(row) else None
        if any(v is not None and str(v).strip() != "" for v in item.values()):
            out.append(item)
    return out


def _num(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("¥", "").replace("元", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def _classify(path: Path) -> str:
    n = path.name.lower()
    if any(k in n for k in ("经营历程", "流水", "managecourse", "ledger")):
        return "ledger"
    if any(k in n for k in ("库存", "存货", "warehouse")):
        return "inventory"
    if "应收" in n:
        return "receivable"
    if "应付" in n:
        return "payable"
    if any(k in n for k in ("账户", "余额", "资金", "现金", "银行")):
        return "balance"
    if any(k in n for k in ("销售", "销货", "出库")):
        return "sales"
    if any(k in n for k in ("采购", "进货")):
        return "purchase"
    return "other"


# 经营历程 typename → 泽众 doc_type
LEDGER_TYPE_MAP = {
    "销售订单": "so",
    "销售单": "outbound",
    "进货订单": "po",
    "进货单": "inbound",
    "收款单": "receipt",
    "付款单": "payment",
    "销售退货单": "sales_return",
    "进货退货单": "purchase_return",
    "其他入库单": "other_in",
    "其它入库单": "other_in",
    "其他出库单": "other_out",
    "其它出库单": "other_out",
    "库存调整单": "stock_adjust",
    "移仓单": "stock_transfer",
    "移仓单（原调拨单）": "stock_transfer",
    "盘点单": "stock_check",
    "其他费用单": "other_expense",
}


def _read_ledger_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("rows"), list):
        return data["rows"]
    return []


def absorb_ledger_rows(
    rows: list[dict[str, Any]],
    cfg: dict[str, Any] | None = None,
    *,
    limit: int | None = None,
) -> dict[str, Any]:
    """把经营历程镜像进 erp_store.documents（已存在单号则跳过）。"""
    from .erp_store import ErpStore

    store = ErpStore(cfg)
    inserted = 0
    skipped = 0
    partners = 0
    typed: dict[str, int] = {}
    err_samples: list[str] = []
    use = rows[:limit] if limit else rows
    for r in use:
        typename = str(r.get("typename") or "").strip()
        doc_type = LEDGER_TYPE_MAP.get(typename)
        billno = str(r.get("billno") or "").strip()
        if not doc_type or not billno:
            skipped += 1
            continue
        typed[typename] = typed.get(typename, 0) + 1
        partner = str(r.get("custname") or r.get("supname") or "").strip()
        kind = "customer" if r.get("custname") else ("supplier" if r.get("supname") else "both")
        partner_id = None
        if partner:
            partner_id = store.upsert_partner(partner, kind=kind)
            partners += 1
        wh = str(r.get("outstore") or r.get("outstorename") or r.get("instore") or r.get("instorename") or "默认仓")
        billid = r.get("billid")
        billid_s = str(billid) if billid is not None else None
        try:
            with store._conn() as con:
                exist = con.execute(
                    "SELECT id, gjp_bill_id FROM documents WHERE doc_no=?", (billno,)
                ).fetchone()
                if exist:
                    # 已有单号：补 billid（详情同步依赖）
                    if billid_s and not str(exist["gjp_bill_id"] or "").strip():
                        con.execute(
                            "UPDATE documents SET gjp_bill_id=?, salesperson=COALESCE(NULLIF(salesperson,''), ?) WHERE id=?",
                            (billid_s, str(r.get("empname") or "") or None, exist["id"]),
                        )
                    skipped += 1
                    continue
                con.execute(
                    """INSERT INTO documents(
                        doc_type,doc_no,doc_date,partner_id,partner_name,status,
                        total_qty,total_amt,warehouse,remark,created_by,created_at,confirmed_at,confirmed_by,
                        salesperson,gjp_bill_id,gjp_state
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        doc_type,
                        billno,
                        str(r.get("billdate") or "")[:10],
                        partner_id,
                        partner or None,
                        "confirmed",
                        float(r.get("qty") or 0),
                        float(r.get("total") or 0),
                        wh or "默认仓",
                        str(r.get("remarks") or r.get("empname") or "")[:500],
                        str(r.get("username") or "管家婆镜像"),
                        store._now(),
                        store._now(),
                        "管家婆镜像",
                        str(r.get("empname") or "") or None,
                        billid_s,
                        typename,
                    ),
                )
                inserted += 1
        except Exception as e:  # noqa: BLE001
            skipped += 1
            if len(err_samples) < 5:
                err_samples.append(f"{billno}:{e}")
    # 再扫一遍：给已存在但缺 billid 的单补齐
    patched = 0
    with store._conn() as con:
        for r in use:
            billno = str(r.get("billno") or "").strip()
            billid = r.get("billid")
            if not billno or billid is None:
                continue
            cur = con.execute(
                "UPDATE documents SET gjp_bill_id=?, gjp_state=COALESCE(NULLIF(gjp_state,''), ?) "
                "WHERE doc_no=? AND (gjp_bill_id IS NULL OR gjp_bill_id='')",
                (str(billid), str(r.get("typename") or ""), billno),
            )
            patched += cur.rowcount or 0
    out: dict[str, Any] = {
        "inserted": inserted,
        "skipped": skipped,
        "partners_touched": partners,
        "by_type": typed,
        "billid_patched": patched,
    }
    if err_samples:
        out["err_samples"] = err_samples
    return out


def _row_get(row: dict[str, Any], *keys: str) -> Any:
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    for key in keys:
        for k, v in row.items():
            if key in str(k):
                return v
        if key.lower() in lower:
            return lower[key.lower()]
    return None


def _import_buckets_to_erp(
    buckets: dict[str, list[dict[str, Any]]],
    cfg: dict[str, Any] | None,
) -> dict[str, Any]:
    """把导出桶写入 erp_store（库存/往来），供手机壳直接查。"""
    from .erp_store import ErpStore

    store = ErpStore(cfg)
    products = 0
    partners = 0
    for row in buckets.get("inventory") or []:
        name = str(_row_get(row, "品名", "商品名称", "商品", "存货", "name") or "").strip()
        sku = str(
            _row_get(row, "商品编号", "货号", "编码", "SKU", "条码", "编号", "sku") or name
        ).strip()
        if not name and not sku:
            continue
        if not name:
            name = sku
        qty = _num(_row_get(row, "实时库存", "数量", "库存", "结存", "qty"))
        cost = _num(_row_get(row, "成本均价", "成本", "进价", "单价"))
        price = _num(_row_get(row, "批发价", "售价", "零售价", "21+批发价"))
        wh = str(
            _row_get(row, "仓库名称", "仓库", "仓位", "warehouse") or "默认仓"
        ).strip() or "默认仓"
        pid = store.upsert_product(sku, name, cost=cost, price=price)
        store.set_stock_qty(pid, qty, warehouse=wh)
        products += 1

    for row in buckets.get("receivable") or []:
        name = str(_row_get(row, "客户", "往来单位", "单位", "名称", "name") or "").strip()
        if not name:
            continue
        store.upsert_partner(name, kind="customer", note=f"应收 {_num(_row_get(row, '应收', '欠款', '余额', '金额')):.2f}")
        partners += 1
    for row in buckets.get("payable") or []:
        name = str(_row_get(row, "供应商", "往来单位", "单位", "名称", "name") or "").strip()
        if not name:
            continue
        store.upsert_partner(name, kind="supplier", note=f"应付 {_num(_row_get(row, '应付', '欠款', '余额', '金额')):.2f}")
        partners += 1
    return {"products": products, "partners": partners}


def absorb_graspishop_exports(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """扫描导出目录，生成快照，并尽量回填现金流。"""
    root = export_dir(cfg)
    files = sorted(
        [
            p
            for p in root.iterdir()
            if p.suffix.lower() in {".xlsx", ".xls", ".csv", ".json"} and not p.name.startswith("~") and not p.name.startswith("_")
        ],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    buckets: dict[str, list[dict[str, Any]]] = {
        "inventory": [],
        "receivable": [],
        "payable": [],
        "balance": [],
        "sales": [],
        "purchase": [],
        "ledger": [],
        "other": [],
    }
    ingested: list[str] = []
    errors: list[str] = []

    for path in files:
        kind = _classify(path)
        try:
            if path.suffix.lower() == ".json" and kind == "ledger":
                rows = _read_ledger_json(path)
            elif path.suffix.lower() == ".csv":
                import csv

                with path.open("r", encoding="utf-8-sig", errors="ignore") as f:
                    rows = list(csv.DictReader(f))
            elif path.suffix.lower() in {".xlsx", ".xls"}:
                rows = _read_xlsx(path)
            else:
                continue
            buckets[kind].extend(rows)
            ingested.append(f"{kind}:{path.name}:{len(rows)}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{path.name}: {e}")

    ledger_import = {"inserted": 0}
    if buckets["ledger"]:
        try:
            ledger_import = absorb_ledger_rows(buckets["ledger"], cfg)
        except Exception as e:  # noqa: BLE001
            errors.append(f"ledger_absorb: {e}")

    # 从余额/应收应付表粗算现金流
    cash_patch: dict[str, float] = {}
    bal_total = 0.0
    for row in buckets["balance"]:
        for k, v in row.items():
            if re.search(r"余额|金额|资金", str(k)):
                bal_total += _num(v)
                break
    if bal_total > 0:
        cash_patch["bank_balance"] = round(bal_total, 2)

    ar = 0.0
    for row in buckets["receivable"]:
        for k, v in row.items():
            if re.search(r"应收|欠款|余额|金额", str(k)):
                ar += _num(v)
                break
    if buckets["receivable"]:
        cash_patch["receivables"] = round(ar, 2)

    ap = 0.0
    for row in buckets["payable"]:
        for k, v in row.items():
            if re.search(r"应付|欠款|余额|金额", str(k)):
                ap += _num(v)
                break
    if buckets["payable"]:
        cash_patch["payables"] = round(ap, 2)

    if cash_patch:
        cur = load_cashflow(cfg)
        cur.update(cash_patch)
        cur["notes"] = (cur.get("notes") or "") + f"\n[管家婆导出吸收 {datetime.now():%Y-%m-%d %H:%M}]"
        save_cashflow(cur, cfg, user="管家婆吸收")

    erp_import = _import_buckets_to_erp(buckets, cfg)

    inv_qty = 0.0
    inv_amt = 0.0
    for row in buckets["inventory"]:
        for k, v in row.items():
            if "数量" in str(k):
                inv_qty += _num(v)
            if "金额" in str(k) or "成本" in str(k):
                inv_amt += _num(v)

    snap = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "graspishop_export",
        "company_hint": "海南润邦电子有限公司",
        "files": ingested,
        "errors": errors,
        "counts": {k: len(v) for k, v in buckets.items()},
        "inventory_qty_sum": round(inv_qty, 2),
        "inventory_amt_hint": round(inv_amt, 2),
        "cash_patch": cash_patch,
        "erp_import": erp_import,
        "ledger_import": ledger_import,
        "api_ready": bool(load_api_credentials(cfg).get("app_key")),
        "route_doc": "docs/ERP_REVERSE_FROM_LEDGER.md",
    }
    hub = Path((cfg or {}).get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    out = hub / "部门台账" / "管家婆导出" / SNAPSHOT_NAME
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 也写一份到仓储台账摘要
    wh = hub / "部门台账" / "仓储"
    wh.mkdir(parents=True, exist_ok=True)
    (wh / "管家婆库存摘要.json").write_text(
        json.dumps(
            {
                "updated_at": snap["generated_at"],
                "inventory_rows": snap["counts"].get("inventory", 0),
                "qty_sum": snap["inventory_qty_sum"],
                "amt_hint": snap["inventory_amt_hint"],
                "from": "graspishop_export",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return snap


def api_status(cfg: dict[str, Any] | None = None) -> str:
    creds = load_api_credentials(cfg)
    if creds.get("app_key") and creds.get("app_secret"):
        return "已配置 AppKey（可开发自动同步）"
    return "尚未开通官方 API：请顾问申请开放平台；期间用「管家婆导出」目录"
