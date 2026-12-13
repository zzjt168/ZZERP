"""泽众自建轻量进销存（对标管家婆常用 6 单）。

单据：
- 进货订单 = 采购合同 (po)
- 进货单   = 入库单 (inbound)
- 销售订单 = 销售合同 (so)
- 销售单   = 出库单 (outbound)  ※老板说的「销售单」按出库理解
- 收款单 (receipt)
- 付款单 (payment)

数据：资料库 `_系统/zezong_erp.db`，全公司内网自用，不经过管家婆。
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from base64 import b64decode, b64encode
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

DOC_TYPES = {
    "po": "进货订单（采购合同）",
    "inbound": "进货单（入库单）",
    "purchase_return": "进货退货单",
    "so": "销售订单（销售合同）",
    "outbound": "销售单（出库单）",
    "sales_return": "销售退货单",
    "receipt": "收款单",
    "payment": "付款单",
    "pre_receipt": "预收款单",
    "pre_payment": "预付款单",
    "writeoff": "核销单",
    "other_expense": "其他费用单",
    "other_income": "其他收入单",
    "voucher": "会计凭证",
    "transfer": "账户转账单",
    "acct_adjust": "账户调整单",
    "other_in": "其他入库单",
    "other_out": "其他出库单",
    "stock_transfer": "移仓单",
    "stock_check": "盘点单",
    "stock_adjust": "库存调整单",
    # 期初开账（不进销售收入/进货 KPI）
    "opening_stock": "期初库存单",
    "opening_ar": "期初应收单",
    "opening_ap": "期初应付单",
}

# 弹窗联查用短名（对齐管家婆「温馨提示」表）
DOC_TYPE_SHORT = {
    "po": "进货订单",
    "inbound": "进货单",
    "purchase_return": "进货退货单",
    "so": "销售订单",
    "outbound": "销售单",
    "sales_return": "销售退货单",
}


class OrderHouseBlockError(ValueError):
    """订单（地基）仍有转出正式单（房子），禁止弃审/强制删除。"""

    def __init__(
        self,
        message: str,
        *,
        action: str,
        order_no: str,
        order_type: str,
        children: list[dict[str, Any]],
    ) -> None:
        super().__init__(message)
        self.action = action
        self.order_no = order_no
        self.order_type = order_type
        self.children = children

# 收付类（无实物库存明细；含预收/预付/核销）
CASH_DOC_TYPES = {
    "receipt",
    "payment",
    "pre_receipt",
    "pre_payment",
    "writeoff",
    "other_expense",
    "other_income",
    "voucher",
    "transfer",
    "acct_adjust",
    "opening_ar",
    "opening_ap",
}
# 订单类：明细保留成交单位（箱/盘），对齐管家婆；转进货单/销售单时再折基本单位扣库
ORDER_KEEP_UNIT_TYPES = {"po", "so"}
# 金额可正可负的资金类单据（红冲 = 符号取反，而不是一律取负）
SIGNED_CASH_DOC_TYPES = {"acct_adjust"}
# 过账时动现金流（核销只对账、不动现金）
CASHFLOW_DOC_TYPES = {"receipt", "payment", "pre_receipt", "pre_payment", "acct_adjust", "other_income"}

# 对齐管家婆 iShop 字头（见 docs/ERP_REVERSE_FROM_LEDGER.md）
DOC_PREFIX = {
    "po": "JHDD",
    "inbound": "JHD",
    "so": "XSDD",
    "outbound": "XSD",
    "receipt": "SKD",
    "payment": "FKD",
    "pre_receipt": "YSK",
    "pre_payment": "YFK",
    "writeoff": "HXD",
    "sales_return": "XSTH",
    "purchase_return": "JHTD",
    "other_in": "QTRK",
    "other_out": "QTCK",
    "stock_adjust": "KCTZ",
    "stock_transfer": "YCD",
    "stock_check": "PDD",
    "other_expense": "FYD",
    "other_income": "SRD",
    "voucher": "PZ",
    "transfer": "ZZD",
    "acct_adjust": "ZHTZ",
    "opening_stock": "QCKC",
    "opening_ar": "QCYS",
    "opening_ap": "QCYF",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS partners (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL, -- customer | supplier | both
  name TEXT NOT NULL UNIQUE,
  contact TEXT,
  phone TEXT,
  note TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  unit TEXT NOT NULL DEFAULT 'PCS',
  cost REAL NOT NULL DEFAULT 0,
  price REAL NOT NULL DEFAULT 0,
  note TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory (
  product_id INTEGER NOT NULL,
  warehouse TEXT NOT NULL DEFAULT '默认仓',
  qty REAL NOT NULL DEFAULT 0,
  avg_cost REAL NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (product_id, warehouse),
  FOREIGN KEY(product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_type TEXT NOT NULL,
  doc_no TEXT NOT NULL UNIQUE,
  doc_date TEXT NOT NULL,
  partner_id INTEGER,
  partner_name TEXT,
  status TEXT NOT NULL DEFAULT 'draft', -- draft | confirmed | void
  total_qty REAL NOT NULL DEFAULT 0,
  total_amt REAL NOT NULL DEFAULT 0,
  warehouse TEXT NOT NULL DEFAULT '默认仓',
  warehouse_to TEXT,
  ref_doc_no TEXT,
  remark TEXT,
  created_by TEXT,
  confirmed_by TEXT,
  created_at TEXT NOT NULL,
  confirmed_at TEXT,
  FOREIGN KEY(partner_id) REFERENCES partners(id)
);

CREATE TABLE IF NOT EXISTS document_lines (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  product_id INTEGER,
  sku TEXT,
  product_name TEXT NOT NULL,
  unit TEXT NOT NULL DEFAULT 'PCS',
  qty REAL NOT NULL DEFAULT 0,
  price REAL NOT NULL DEFAULT 0,
  discount REAL NOT NULL DEFAULT 1,
  discount_price REAL NOT NULL DEFAULT 0,
  amount REAL NOT NULL DEFAULT 0,
  cost_price REAL NOT NULL DEFAULT 0,
  cost_total REAL NOT NULL DEFAULT 0,
  ref_doc_no TEXT,
  book_qty REAL NOT NULL DEFAULT 0,
  note TEXT,
  FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS stock_moves (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER,
  doc_no TEXT,
  product_id INTEGER,
  sku TEXT,
  warehouse TEXT,
  qty_delta REAL NOT NULL,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_docs_type_date ON documents(doc_type, doc_date);
CREATE INDEX IF NOT EXISTS idx_docs_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_lines_doc ON document_lines(document_id);
"""


def erp_db_path(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    d = hub / "_系统"
    d.mkdir(parents=True, exist_ok=True)
    return d / "zezong_erp.db"


# 同进程内每个库文件只跑一次 migrate，避免登录/热路径反复抢 LOCK_EX
_ERP_MIGRATE_DONE: set[str] = set()

# erp_settings 读缓存：(库路径, key) → [库文件签名, 原始值, 缓存时刻, 已解析对象（懒）]；签名变了（任何写入）即失效
_SETTING_CACHE: dict[tuple[str, str], list[Any]] = {}
_SETTING_CACHE_MAX_AGE = 30.0
_SETTING_CACHE_SETTLE_NS = 50_000_000
_MISSING = object()


class ErpStore:
    def __init__(self, cfg: dict[str, Any] | None = None) -> None:
        self.cfg = cfg or {}
        self.path = erp_db_path(self.cfg)
        self._init()

    def _init(self) -> None:
        # 文件锁串行化 schema migrate，避免并发 ErpStore() 踩 inventory_mw
        key = str(self.path)
        if key in _ERP_MIGRATE_DONE:
            return
        lock_path = Path(str(self.path) + ".migrate.lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "a", encoding="utf-8") as lf:
            try:
                import fcntl

                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            except Exception:  # noqa: BLE001
                pass
            if key in _ERP_MIGRATE_DONE:
                return
            with self._conn() as con:
                con.executescript(SCHEMA)
                self._migrate(con)
            _ERP_MIGRATE_DONE.add(key)

    def _migrate(self, con: sqlite3.Connection) -> None:
        """增量列：对齐管家婆成本/折扣/关联单（旧库可升级）。"""
        doc_cols = {r[1] for r in con.execute("PRAGMA table_info(documents)").fetchall()}
        for col, decl in (
            ("cost_total", "REAL NOT NULL DEFAULT 0"),
            ("fee_total", "REAL NOT NULL DEFAULT 0"),
            ("profit_amt", "REAL NOT NULL DEFAULT 0"),
            ("gjp_bill_id", "TEXT"),
            ("gjp_state", "TEXT"),
            ("salesperson", "TEXT"),
            ("warehouse_to", "TEXT"),
            ("legal_entity_id", "TEXT"),
            ("business_case_id", "TEXT"),
            # 对齐管家婆销售单/进货单：物流信息 + 单据附件
            ("logistics_name", "TEXT"),
            ("waybill_no", "TEXT"),
            ("attachments_json", "TEXT"),
            # 物流扩展：代收/收货人地址（管家婆销售单物流信息区）
            ("shipping_json", "TEXT"),
            # 管家婆销售单：最迟还款日期（超期单据筛选）
            ("due_date", "TEXT"),
            # 销售单列表：单据来源 / 收款账户
            ("bill_source", "TEXT"),
            ("settle_account", "TEXT"),
            # 管家婆：整单优惠金额
            ("discount_amt", "REAL NOT NULL DEFAULT 0"),
            # 管家婆：整单优惠分摊 none|to_product
            ("discount_alloc", "TEXT"),
            # 管家婆销售单：本单收款 / 收款日期 / 费用
            ("paid_amt", "REAL NOT NULL DEFAULT 0"),
            ("pay_date", "TEXT"),
            # 管家婆销售/进货订单：交货日期
            ("delivery_date", "TEXT"),
        ):
            if col not in doc_cols:
                con.execute(f"ALTER TABLE documents ADD COLUMN {col} {decl}")
        try:
            con.execute(
                """
                UPDATE documents
                SET bill_source='手工开单'
                WHERE IFNULL(TRIM(bill_source),'')=''
                  AND doc_type IN ('outbound','inbound','so','po','sales_return','purchase_return')
                """
            )
        except Exception:  # noqa: BLE001
            pass
        line_cols = {r[1] for r in con.execute("PRAGMA table_info(document_lines)").fetchall()}
        for col, decl in (
            ("discount", "REAL NOT NULL DEFAULT 1"),
            ("discount_price", "REAL NOT NULL DEFAULT 0"),
            ("cost_price", "REAL NOT NULL DEFAULT 0"),
            ("cost_total", "REAL NOT NULL DEFAULT 0"),
            ("ref_doc_no", "TEXT"),
            ("book_qty", "REAL NOT NULL DEFAULT 0"),
            ("warehouse", "TEXT"),
            # 管家婆开单：明细赠品（计入数量、金额为 0）
            ("is_gift", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col not in line_cols:
                con.execute(f"ALTER TABLE document_lines ADD COLUMN {col} {decl}")
        # 往来：客户分类名（对齐管家婆销售分析「客户分类」列）
        partner_cols = {r[1] for r in con.execute("PRAGMA table_info(partners)").fetchall()}
        if "category" not in partner_cols:
            con.execute("ALTER TABLE partners ADD COLUMN category TEXT NOT NULL DEFAULT '未分类'")
        if "class_id" not in partner_cols:
            con.execute("ALTER TABLE partners ADD COLUMN class_id TEXT")
        # 库存仓维度移动加权成本
        inv_cols = {r[1] for r in con.execute("PRAGMA table_info(inventory)").fetchall()}
        if inv_cols and "avg_cost" not in inv_cols:
            con.execute("ALTER TABLE inventory ADD COLUMN avg_cost REAL NOT NULL DEFAULT 0")
            # 用商品档成本种子已有库存行（有数量且均价为 0）
            con.execute(
                """
                UPDATE inventory
                SET avg_cost = COALESCE((
                    SELECT CASE WHEN p.cost > 0 THEN p.cost ELSE 0 END
                    FROM products p WHERE p.id = inventory.product_id
                ), 0)
                WHERE IFNULL(avg_cost, 0) = 0 AND ABS(IFNULL(qty, 0)) > 0.0001
                """
            )
        # 库存：单仓 → 多仓 (product_id, warehouse)
        # 必须在同一写锁内完成；并发 ErpStore() 会互相 DROP/RENAME 踩空表 inventory_mw
        create_sql = con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='inventory'"
        ).fetchone()
        sql = (create_sql["sql"] if create_sql else "") or ""
        if sql:
            compact = sql.replace(" ", "").replace("\n", "")
            already_mw = (
                "PRIMARY KEY(product_id,warehouse)" in compact
                or "PRIMARY KEY(product_id, warehouse)" in sql.replace("\n", "")
            )
            if not already_mw and "PRIMARY KEY (product_id, warehouse)" not in sql.replace(" ", ""):
                # 再检一次：若上一并发已迁完，inventory 已是多仓主键
                create_sql2 = con.execute(
                    "SELECT sql FROM sqlite_master WHERE type='table' AND name='inventory'"
                ).fetchone()
                sql2 = (create_sql2["sql"] if create_sql2 else "") or ""
                compact2 = sql2.replace(" ", "").replace("\n", "")
                if "PRIMARY KEY(product_id,warehouse)" not in compact2:
                    try:
                        # 勿先 DROP：并发会把对方刚建的 inventory_mw 清掉
                        con.execute(
                            """CREATE TABLE IF NOT EXISTS inventory_mw (
                                 product_id INTEGER NOT NULL,
                                 warehouse TEXT NOT NULL DEFAULT '默认仓',
                                 qty REAL NOT NULL DEFAULT 0,
                                 avg_cost REAL NOT NULL DEFAULT 0,
                                 updated_at TEXT NOT NULL,
                                 PRIMARY KEY (product_id, warehouse)
                               )"""
                        )
                        inv_exists = con.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory'"
                        ).fetchone()
                        if inv_exists:
                            # 旧表可能尚无 avg_cost
                            has_avg = "avg_cost" in {
                                r[1] for r in con.execute("PRAGMA table_info(inventory)").fetchall()
                            }
                            if has_avg:
                                con.execute(
                                    """INSERT OR IGNORE INTO inventory_mw(product_id,warehouse,qty,avg_cost,updated_at)
                                       SELECT product_id, COALESCE(NULLIF(warehouse,''),'默认仓'), qty,
                                              COALESCE(avg_cost, 0),
                                              COALESCE(updated_at, ?) FROM inventory""",
                                    (self._now(),),
                                )
                            else:
                                con.execute(
                                    """INSERT OR IGNORE INTO inventory_mw(product_id,warehouse,qty,avg_cost,updated_at)
                                       SELECT product_id, COALESCE(NULLIF(warehouse,''),'默认仓'), qty,
                                              0, COALESCE(updated_at, ?) FROM inventory""",
                                    (self._now(),),
                                )
                            con.execute("DROP TABLE inventory")
                        # 仅当 inventory_mw 仍在且 inventory 已删时才 rename
                        mw_ok = con.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory_mw'"
                        ).fetchone()
                        inv_gone = not con.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='inventory'"
                        ).fetchone()
                        if mw_ok and inv_gone:
                            con.execute("ALTER TABLE inventory_mw RENAME TO inventory")
                        elif mw_ok and not inv_gone:
                            # 并发已建好多仓 inventory：丢掉临时表
                            con.execute("DROP TABLE IF EXISTS inventory_mw")
                    except sqlite3.OperationalError:
                        # 并发已迁完或中间态：清临时表，再确认多仓主键即可
                        try:
                            con.execute("DROP TABLE IF EXISTS inventory_mw")
                        except sqlite3.OperationalError:
                            pass
                        create_sql3 = con.execute(
                            "SELECT sql FROM sqlite_master WHERE type='table' AND name='inventory'"
                        ).fetchone()
                        sql3 = (create_sql3["sql"] if create_sql3 else "") or ""
                        if "PRIMARY KEY(product_id,warehouse)" not in sql3.replace(" ", "").replace(
                            "\n", ""
                        ):
                            raise
        con.execute(
            """CREATE TABLE IF NOT EXISTS erp_settings (
                 key TEXT PRIMARY KEY,
                 value TEXT NOT NULL,
                 updated_at TEXT NOT NULL
               )"""
        )
        row = con.execute("SELECT value FROM erp_settings WHERE key='return_rate'").fetchone()
        if not row:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            con.execute(
                "INSERT INTO erp_settings(key,value,updated_at) VALUES(?,?,?)",
                (
                    "return_rate",
                    json.dumps({"default_rate": 0, "warn_rate": 5, "note": ""}, ensure_ascii=False),
                    now,
                ),
            )

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.path), timeout=30)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA busy_timeout=30000")
        except sqlite3.Error:
            pass
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        finally:
            con.close()

    @contextmanager
    def _conn_immediate(self) -> Iterator[sqlite3.Connection]:
        """写锁事务：过账/动库存专用，防并发超卖。"""
        con = sqlite3.connect(str(self.path), timeout=30, isolation_level="IMMEDIATE")
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA busy_timeout=30000")
        except sqlite3.Error:
            pass
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        except Exception:
            try:
                con.rollback()
            except sqlite3.Error:
                pass
            raise
        finally:
            con.close()

    def _now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def next_doc_no(self, doc_type: str, day: str | None = None) -> str:
        """管家婆同款：{前缀}{YYMMDD}{流水4位}，例 XSDD2607240001。"""
        from .erp_docno import format_doc_no, prefixes_from_cfg, to_yymmdd

        yymmdd = to_yymmdd(day)
        prefix = prefixes_from_cfg(self.cfg).get(doc_type) or DOC_PREFIX.get(doc_type, "XX")
        with self._conn() as con:
            like = f"{prefix}{yymmdd}%"
            row = con.execute(
                "SELECT doc_no FROM documents WHERE doc_no LIKE ? ORDER BY doc_no DESC LIMIT 1",
                (like,),
            ).fetchone()
        if not row:
            return format_doc_no(prefix, yymmdd, 1)
        last = str(row["doc_no"])
        try:
            seq = int(last[-4:]) + 1
        except ValueError:
            seq = 1
        return format_doc_no(prefix, yymmdd, seq)

    def set_stock_qty(self, product_id: int, qty: float, warehouse: str = "默认仓") -> None:
        wh = warehouse or "默认仓"
        with self._conn() as con:
            exist = con.execute(
                "SELECT product_id FROM inventory WHERE product_id=? AND warehouse=?",
                (product_id, wh),
            ).fetchone()
            if exist:
                con.execute(
                    "UPDATE inventory SET qty=?, updated_at=? WHERE product_id=? AND warehouse=?",
                    (float(qty), self._now(), product_id, wh),
                )
            else:
                con.execute(
                    "INSERT INTO inventory(product_id,warehouse,qty,updated_at) VALUES(?,?,?,?)",
                    (product_id, wh, float(qty), self._now()),
                )

    # —— partners / products ——
    @staticmethod
    def _line_warehouse(ln: dict[str, Any] | None, doc_wh: str = "默认仓") -> str:
        """明细仓优先，缺省回单据抬头仓。"""
        wh = str((ln or {}).get("warehouse") or "").strip()
        return wh or (str(doc_wh or "").strip() or "默认仓")

    def _normalize_qty_to_base(
        self, sku: str, unit: str, qty: float, amount: float
    ) -> tuple[float, str, float, str]:
        """开单中间件：辅助单位 → 基本单位数量（不改 _move_stock）。

        返回 (qty_base, unit_base, price_for_base, note_tag)。
        金额保持不变；单价按基本数量回算，保证 amount ≈ qty_base * price。
        """
        unit_in = (unit or "").strip() or "PCS"
        qty_in = float(qty)
        amt = float(amount)
        if abs(qty_in) < 1e-12 or not sku:
            return qty_in, unit_in, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
        with self._conn() as con:
            prow = con.execute(
                "SELECT id, unit FROM products WHERE sku=?", (sku.strip(),)
            ).fetchone()
            if not prow:
                return qty_in, unit_in, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
            pid = int(prow["id"])
            base_unit = str(prow["unit"] or "PCS").strip() or "PCS"
            try:
                urow = con.execute(
                    """SELECT unit_name, rate, is_base FROM product_units
                       WHERE product_id=? AND unit_name=? LIMIT 1""",
                    (pid, unit_in),
                ).fetchone()
            except sqlite3.OperationalError:
                # 空库尚未建 product_units（由 goods_store 创建）
                return qty_in, unit_in, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
            if not urow:
                # 宽松匹配：PCS（个）/ 包=袋=D / 箱=X
                try:
                    from .pack_unit_parse import canonical_unit_name

                    want = canonical_unit_name(unit_in)
                    rows = con.execute(
                        "SELECT unit_name, rate, is_base FROM product_units WHERE product_id=?",
                        (pid,),
                    ).fetchall()
                except sqlite3.OperationalError:
                    return qty_in, unit_in, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
                for r in rows:
                    un = str(r["unit_name"] or "")
                    if (
                        un == unit_in
                        or un.startswith(unit_in)
                        or unit_in in un
                        or canonical_unit_name(un) == want
                    ):
                        urow = r
                        break
            if not urow:
                return qty_in, unit_in, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
            rate = float(urow["rate"] or 1.0)
            is_base = int(urow["is_base"] or 0)
            if is_base or rate <= 1.0001:
                # 已是基本单位
                bun = str(urow["unit_name"] or base_unit)
                return qty_in, bun, (amt / qty_in if abs(qty_in) > 1e-12 else 0.0), ""
            qty_base = qty_in * rate
            price_base = amt / qty_base if abs(qty_base) > 1e-12 else 0.0
            tag = f"[单位换算 {unit_in}×{rate:g}→{base_unit}]"
            return qty_base, base_unit, price_base, tag

    def upsert_partner(self, name: str, kind: str = "both", **kw: Any) -> int:
        name = name.strip()
        if not name:
            raise ValueError("往来单位名称不能为空")
        with self._conn() as con:
            exist = con.execute("SELECT id FROM partners WHERE name=?", (name,)).fetchone()
            if exist:
                # 开单带出同名客户时，禁止把联系人/电话冲成空（串档元凶之一）
                sets = ["kind=?"]
                vals: list[Any] = [kind]
                for k in ("contact", "phone", "note"):
                    if k in kw:
                        sets.append(f"{k}=?")
                        vals.append(str(kw.get(k) or ""))
                vals.append(int(exist["id"]))
                con.execute(f"UPDATE partners SET {', '.join(sets)} WHERE id=?", vals)
                return int(exist["id"])
            cur = con.execute(
                "INSERT INTO partners(kind,name,contact,phone,note,created_at) VALUES(?,?,?,?,?,?)",
                (kind, name, kw.get("contact") or "", kw.get("phone") or "", kw.get("note") or "", self._now()),
            )
            return int(cur.lastrowid)

    def get_partner(self, partner_id: int) -> dict[str, Any]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM partners WHERE id=?", (int(partner_id),)).fetchone()
        if not row:
            raise KeyError(f"往来单位不存在: {partner_id}")
        return dict(row)

    def update_partner(
        self,
        partner_id: int,
        *,
        name: str | None = None,
        kind: str | None = None,
        contact: str | None = None,
        phone: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        """按 id 改档：改名不新建；同名冲突拒绝（防串档）。"""
        pid = int(partner_id)
        with self._conn() as con:
            row = con.execute("SELECT * FROM partners WHERE id=?", (pid,)).fetchone()
            if not row:
                raise KeyError(f"往来单位不存在: {pid}")
            old = dict(row)
            new_name = (name if name is not None else old["name"]).strip()
            if not new_name:
                raise ValueError("往来单位名称不能为空")
            if new_name != old["name"]:
                clash = con.execute(
                    "SELECT id FROM partners WHERE name=? AND id!=?",
                    (new_name, pid),
                ).fetchone()
                if clash:
                    raise ValueError(f"已有同名往来「{new_name}」，不能改成它（会串档）")
            new_kind = kind if kind is not None else old["kind"]
            if new_kind not in {"customer", "supplier", "both"}:
                raise ValueError("kind 须为 customer / supplier / both")
            new_contact = old.get("contact") or "" if contact is None else str(contact)
            new_phone = old.get("phone") or "" if phone is None else str(phone)
            new_note = old.get("note") or "" if note is None else str(note)
            con.execute(
                "UPDATE partners SET name=?, kind=?, contact=?, phone=?, note=? WHERE id=?",
                (new_name, new_kind, new_contact, new_phone, new_note, pid),
            )
            # 历史单据抬头跟着改名，避免列表显示旧名像两家客户
            if new_name != old["name"]:
                con.execute(
                    "UPDATE documents SET partner_name=? WHERE partner_id=?",
                    (new_name, pid),
                )
        return self.get_partner(pid)

    def list_partners(self, kind: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as con:
            if kind:
                rows = con.execute(
                    "SELECT * FROM partners WHERE kind IN (?, 'both') ORDER BY name",
                    (kind,),
                ).fetchall()
            else:
                rows = con.execute("SELECT * FROM partners ORDER BY name").fetchall()
        return [dict(r) for r in rows]

    def upsert_product(self, sku: str, name: str, unit: str = "PCS", cost: float = 0, price: float = 0) -> int:
        sku = sku.strip() or name.strip()
        name = name.strip()
        if not name:
            raise ValueError("品名不能为空")
        with self._conn() as con:
            exist = con.execute("SELECT id, cost, price FROM products WHERE sku=?", (sku,)).fetchone()
            if exist:
                # 已有档案：禁止用 0 覆盖成本/售价；禁止用开单成交单位覆盖档案基本单位
                sets = ["name=?"]
                vals: list[Any] = [name]
                if float(cost) > 0:
                    sets.append("cost=?")
                    vals.append(float(cost))
                if float(price) > 0:
                    sets.append("price=?")
                    vals.append(float(price))
                vals.append(int(exist["id"]))
                con.execute(f"UPDATE products SET {', '.join(sets)} WHERE id=?", vals)
                return int(exist["id"])
            cur = con.execute(
                "INSERT INTO products(sku,name,unit,cost,price,note,created_at) VALUES(?,?,?,?,?,?,?)",
                (sku, name, unit, float(cost), float(price), "", self._now()),
            )
            pid = int(cur.lastrowid)
            con.execute(
                "INSERT OR IGNORE INTO inventory(product_id,warehouse,qty,updated_at) VALUES(?,?,?,?)",
                (pid, "默认仓", 0, self._now()),
            )
            return pid

    def list_products(self) -> list[dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT p.*, COALESCE(s.stock_qty,0) AS stock_qty, COALESCE(s.warehouse,'默认仓') AS warehouse
                FROM products p
                LEFT JOIN (
                  SELECT product_id, SUM(qty) AS stock_qty,
                         GROUP_CONCAT(DISTINCT warehouse) AS warehouse
                  FROM inventory GROUP BY product_id
                ) s ON s.product_id = p.id
                ORDER BY p.sku
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def inventory_rows(self) -> list[dict[str, Any]]:
        """按仓展开库存行（多仓）。口径对齐管家婆：

        - 实际库存 stock_qty = 已过账出入库后的账面（订单/草稿均不进）
        - 订单占用 reserved_qty = 已过账销售订单未发量（草稿不占）
        - 可用库存 available_qty = 实际 − 订单占用
        """
        reserved = self._reserved_qty_map()
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT p.sku, p.name, p.unit, p.cost, p.price,
                       i.warehouse, i.qty AS stock_qty, p.id AS product_id,
                       COALESCE(NULLIF(i.avg_cost, 0), p.cost, 0) AS avg_cost
                FROM inventory i
                JOIN products p ON p.id = i.product_id
                WHERE ABS(i.qty) > 0.0001
                ORDER BY p.sku, i.warehouse
                """
            ).fetchall()
        seen: set[tuple[int, str]] = set()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            qty = float(d.get("stock_qty") or 0)
            wh = str(d.get("warehouse") or "默认仓")
            key = (int(d["product_id"]), wh)
            seen.add(key)
            res = float(reserved.get(key) or 0)
            d["warehouse"] = wh
            d["qty"] = qty
            # 对外仍暴露 cost = 仓加权（报表/结存用）
            d["cost"] = float(d.get("avg_cost") or d.get("cost") or 0)
            d["reserved_qty"] = round(res, 4)
            d["available_qty"] = round(qty - res, 4)
            out.append(d)
        # 实际为 0 但仍有订单占用的行也露出（可用为负 = 超订风险）
        if reserved:
            with self._conn() as con:
                for (pid, wh), res in reserved.items():
                    if (pid, wh) in seen or res <= 0:
                        continue
                    prow = con.execute(
                        "SELECT sku, name, unit, cost, price, id AS product_id FROM products WHERE id=?",
                        (pid,),
                    ).fetchone()
                    if not prow:
                        continue
                    d = dict(prow)
                    d["warehouse"] = wh
                    d["stock_qty"] = 0.0
                    d["qty"] = 0.0
                    d["reserved_qty"] = round(res, 4)
                    d["available_qty"] = round(-res, 4)
                    out.append(d)
        out.sort(key=lambda x: (str(x.get("sku") or ""), str(x.get("warehouse") or "")))
        return out

    def _reserved_qty_map(self) -> dict[tuple[int, str], float]:
        """订单占用（管家婆可销库存口径简化版）。

        - 只认「已过账」销售订单；草稿订单/草稿出库一律不占可用
        - 占用 = 销订数量 − 已按订单号转出的已过账销售出库数量
        - 进货订单、销售订单都不改「实际库存」
        """
        with self._conn() as con:
            ordered = con.execute(
                """
                SELECT l.product_id,
                       COALESCE(NULLIF(TRIM(l.warehouse), ''), NULLIF(TRIM(d.warehouse), ''), '默认仓') AS wh,
                       SUM(l.qty) AS q
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type = 'so' AND d.status = 'confirmed'
                  AND l.product_id IS NOT NULL AND ABS(l.qty) > 0.0001
                GROUP BY l.product_id, wh
                """
            ).fetchall()
            shipped = con.execute(
                """
                SELECT l.product_id,
                       COALESCE(NULLIF(TRIM(l.warehouse), ''), NULLIF(TRIM(d.warehouse), ''), '默认仓') AS wh,
                       SUM(l.qty) AS q
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type = 'outbound' AND d.status = 'confirmed'
                  AND IFNULL(d.ref_doc_no, '') != ''
                  AND l.product_id IS NOT NULL AND ABS(l.qty) > 0.0001
                GROUP BY l.product_id, wh
                """
            ).fetchall()
        ship_map = {(int(r["product_id"]), str(r["wh"])): float(r["q"] or 0) for r in shipped}
        out: dict[tuple[int, str], float] = {}
        for r in ordered:
            key = (int(r["product_id"]), str(r["wh"]))
            open_qty = float(r["q"] or 0) - float(ship_map.get(key) or 0)
            if open_qty > 0.0001:
                out[key] = open_qty
        return out

    def warehouse_summary(self) -> dict[str, Any]:
        """仓库档案/分布：按仓汇总 SKU 数、实际数量、订单占用、可用。"""
        rows = self.inventory_rows()
        by: dict[str, dict[str, float]] = {}
        for r in rows:
            wh = str(r.get("warehouse") or "默认仓")
            b = by.setdefault(wh, {"skus": 0, "qty": 0.0, "reserved": 0.0, "available": 0.0, "amt": 0.0})
            b["skus"] += 1
            b["qty"] += float(r.get("stock_qty") or 0)
            b["reserved"] += float(r.get("reserved_qty") or 0)
            b["available"] += float(r.get("available_qty") or 0)
            b["amt"] += float(r.get("stock_qty") or 0) * float(r.get("cost") or 0)
        out_rows = [
            {
                "warehouse": k,
                "sku_count": int(v["skus"]),
                "stock_qty": round(v["qty"], 2),
                "reserved_qty": round(v["reserved"], 2),
                "available_qty": round(v["available"], 2),
                "stock_amt": round(v["amt"], 2),
            }
            for k, v in sorted(by.items(), key=lambda x: x[0])
        ]
        return {
            "ok": True,
            "title": "仓库档案 / 库存分布",
            "columns": ["仓库", "SKU数", "实际库存", "订单占用", "可用库存", "存货金额"],
            "rows": out_rows,
            "note": "对齐管家婆：实际=过账账面；占用=已过账销订未发；草稿不占；订单不改实际。",
            "formula": "available = on_hand − max(0, confirmed_SO − confirmed_outbound_by_ref)",
        }

    def cost_recalc(self, *, dry_run: bool = False) -> dict[str, Any]:
        """成本重算：按近 365 天已过账进货加权平均回写商品成本（对齐管家婆数据处理）。"""
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT p.id, p.sku, p.name, p.cost AS old_cost,
                       SUM(l.qty) AS in_qty,
                       SUM(CASE WHEN l.qty>0 THEN l.qty * COALESCE(NULLIF(l.cost_price,0), NULLIF(l.price,0), p.cost, 0) ELSE 0 END) AS in_amt
                FROM products p
                JOIN document_lines l ON l.product_id = p.id
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type='inbound' AND d.status='confirmed'
                  AND d.doc_date >= date('now','localtime','-365 day')
                  AND l.qty > 0
                GROUP BY p.id
                HAVING in_qty > 0.0001
                """
            ).fetchall()
            preview: list[dict[str, Any]] = []
            updated = 0
            for r in rows:
                qty = float(r["in_qty"] or 0)
                amt = float(r["in_amt"] or 0)
                if qty <= 0:
                    continue
                new_cost = round(amt / qty, 4)
                old = float(r["old_cost"] or 0)
                preview.append(
                    {
                        "sku": r["sku"],
                        "name": r["name"],
                        "old_cost": old,
                        "new_cost": new_cost,
                        "in_qty": round(qty, 2),
                    }
                )
                if not dry_run and abs(new_cost - old) > 1e-9:
                    con.execute(
                        "UPDATE products SET cost=? WHERE id=?",
                        (new_cost, int(r["id"])),
                    )
                    updated += 1
        changed = sum(1 for x in preview if abs(float(x["new_cost"]) - float(x["old_cost"])) > 1e-9)
        preview.sort(key=lambda x: abs(float(x["new_cost"]) - float(x["old_cost"])), reverse=True)
        return {
            "ok": True,
            "title": "成本重算",
            "dry_run": bool(dry_run),
            "updated": updated,
            "count": len(preview),
            "changed": changed,
            "rows": preview[:200],
            "note": "按近一年已过账进货单加权平均成本回写；无进货记录的商品不动。",
        }

    def stock_closing_snapshot(self) -> dict[str, Any]:
        """结存：生成当前库存快照（写入设置，可反复查看）。"""
        rows = self.inventory_rows()
        snap = {
            "at": self._now(),
            "rows": [
                {
                    "sku": r.get("sku"),
                    "name": r.get("name"),
                    "warehouse": r.get("warehouse"),
                    "qty": float(r.get("stock_qty") or 0),
                    "cost": float(r.get("cost") or 0),
                    "amt": round(float(r.get("stock_qty") or 0) * float(r.get("cost") or 0), 2),
                }
                for r in rows
                if float(r.get("stock_qty") or 0) > 0.0001
            ],
        }
        hist = self.get_setting("stock_closings", []) or []
        if not isinstance(hist, list):
            hist = []
        hist.insert(0, {"at": snap["at"], "sku_lines": len(snap["rows"]), "amt": round(sum(x["amt"] for x in snap["rows"]), 2)})
        self.set_setting("stock_closings", hist[:30])
        self.set_setting("stock_closing_latest", snap)
        return {
            "ok": True,
            "title": "结存",
            "at": snap["at"],
            "lines": len(snap["rows"]),
            "stock_amt": round(sum(x["amt"] for x in snap["rows"]), 2),
            "history": hist[:10],
            "note": "已保存当前账面结存快照（对齐管家婆数据处理·结存）。",
        }

    def stock_closing_status(self, *, rows_limit: int = 500) -> dict[str, Any]:
        """结存页只读视图：历史汇总 + 最近一次明细 + 当前账面预览（不写任何数据）。"""
        hist = self.get_setting("stock_closings", []) or []
        if not isinstance(hist, list):
            hist = []
        latest = self.get_setting("stock_closing_latest", {}) or {}
        if not isinstance(latest, dict):
            latest = {}
        live = [
            r
            for r in self.inventory_rows()
            if float(r.get("stock_qty") or 0) > 0.0001
        ]
        live_amt = round(sum(float(r.get("stock_qty") or 0) * float(r.get("cost") or 0) for r in live), 2)
        latest_rows = latest.get("rows") if isinstance(latest.get("rows"), list) else []
        return {
            "ok": True,
            "title": "结存",
            "history": hist[:30],
            "latest": {
                "at": latest.get("at") or "",
                "lines": len(latest_rows),
                "stock_amt": round(sum(float(x.get("amt") or 0) for x in latest_rows), 2),
                "rows": latest_rows[:rows_limit],
                "truncated": len(latest_rows) > rows_limit,
            },
            "preview": {"lines": len(live), "stock_amt": live_amt},
            "note": "再生成一次会覆盖「最近一次结存明细」；历史只保留每次的汇总（最多 30 条）。",
        }

    def list_warehouses(self) -> list[dict[str, Any]]:
        """仓库档案：设置里登记的仓名 + 库存里出现过的仓。"""
        configured = self.get_setting("warehouses", []) or []
        if not isinstance(configured, list):
            configured = []
        names: list[str] = []
        for n in configured:
            s = str(n or "").strip()
            if s and s not in names:
                names.append(s)
        summary_rows = self.warehouse_summary().get("rows") or []
        for r in summary_rows:
            s = str(r.get("warehouse") or "").strip()
            if s and s not in names:
                names.append(s)
        if "默认仓" not in names:
            names.insert(0, "默认仓")
        summary = {str(r.get("warehouse")): r for r in summary_rows}
        out = []
        for n in names:
            meta = summary.get(n) or {}
            out.append(
                {
                    "name": n,
                    "sku_count": int(meta.get("sku_count") or 0),
                    "stock_qty": float(meta.get("stock_qty") or 0),
                    "available_qty": float(meta.get("available_qty") or 0),
                    "stock_amt": float(meta.get("stock_amt") or 0),
                    "configured": n in [str(x) for x in configured] or n == "默认仓",
                }
            )
        return out

    def add_warehouse(self, name: str) -> list[dict[str, Any]]:
        n = str(name or "").strip()
        if not n:
            raise ValueError("请填写仓库名称")
        configured = self.get_setting("warehouses", []) or []
        if not isinstance(configured, list):
            configured = []
        if n not in [str(x) for x in configured]:
            configured.append(n)
            self.set_setting("warehouses", configured)
        return self.list_warehouses()

    def best_warehouse_for(
        self, product_id: int, *, need_qty: float = 0.0, prefer: str = ""
    ) -> tuple[str, float]:
        """选有货仓：优先 prefer（够扣），否则取库存最多的仓。"""
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT warehouse, qty FROM inventory
                WHERE product_id=? AND qty > 0.0001
                ORDER BY qty DESC
                """,
                (product_id,),
            ).fetchall()
        if not rows:
            return (prefer or "默认仓"), 0.0
        pref = (prefer or "").strip()
        if pref:
            for r in rows:
                if str(r["warehouse"]) == pref and float(r["qty"]) + 1e-9 >= float(need_qty or 0):
                    return pref, float(r["qty"])
        top = rows[0]
        return str(top["warehouse"]), float(top["qty"])

    def stock_hint_for(self, product_id: int, sku: str | None = None) -> str:
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT warehouse, qty FROM inventory
                WHERE product_id=? AND ABS(qty) > 0.0001
                ORDER BY qty DESC LIMIT 6
                """,
                (product_id,),
            ).fetchall()
        if not rows:
            return f"{sku or product_id} 各仓均无库存"
        reserved = self._reserved_qty_map()
        parts = []
        for r in rows:
            wh = str(r["warehouse"])
            on = float(r["qty"])
            res = float(reserved.get((product_id, wh)) or 0)
            avail = on - res
            if res > 0:
                parts.append(f"{wh}=实际{on:g}/订单占{res:g}/可用{avail:g}")
            else:
                parts.append(f"{wh}=实际{on:g}")
        return f"{sku or product_id}：" + "，".join(parts)

    # —— documents ——
    def create_document(
        self,
        doc_type: str,
        *,
        partner_name: str = "",
        doc_date: str | None = None,
        warehouse: str = "默认仓",
        warehouse_to: str = "",
        remark: str = "",
        created_by: str = "",
        lines: list[dict[str, Any]] | None = None,
        ref_doc_no: str = "",
        total_amt_override: float | None = None,
        allow_negative_qty: bool = False,
        gjp_state: str | None = None,
        gjp_bill_id: str | None = None,
        legal_entity_id: str = "",
        business_case_id: str = "",
        logistics_name: str = "",
        waybill_no: str = "",
        salesperson: str = "",
        discount_amt: float = 0.0,
        due_date: str = "",
        settle_account: str = "",
        discount_alloc: str = "",
        paid_amt: float = 0.0,
        pay_date: str = "",
        fee_total: float = 0.0,
        delivery_date: str = "",
    ) -> dict[str, Any]:
        if doc_type not in DOC_TYPES:
            raise ValueError(f"未知单据类型: {doc_type}")
        doc_date = doc_date or date.today().isoformat()
        doc_no = self.next_doc_no(doc_type, doc_date.replace("-", ""))
        legal_entity_id = (legal_entity_id or "").strip()
        business_case_id = (business_case_id or "").strip()
        logistics_name = (logistics_name or "").strip()
        waybill_no = (waybill_no or "").strip()
        salesperson = (salesperson or "").strip()
        due_date = (due_date or "").strip()[:10]
        settle_account = (settle_account or "").strip()
        pay_date = (pay_date or "").strip()[:10]
        delivery_date = (delivery_date or "").strip()[:10]
        alloc = str(discount_alloc or "").strip().lower()
        if alloc in {"to_product", "product", "line", "分摊到商品"}:
            alloc = "to_product"
        elif alloc in {"none", "不分摊", ""}:
            alloc = "none" if discount_alloc else ""
        else:
            alloc = "none"
        try:
            discount_amt = float(discount_amt or 0)
        except (TypeError, ValueError):
            discount_amt = 0.0
        if discount_amt < 0:
            discount_amt = 0.0
        try:
            paid_amt = float(paid_amt or 0)
        except (TypeError, ValueError):
            paid_amt = 0.0
        if paid_amt < 0:
            paid_amt = 0.0
        try:
            fee_total = float(fee_total or 0)
        except (TypeError, ValueError):
            fee_total = 0.0
        if fee_total < 0:
            fee_total = 0.0
        # 未指定法人时默认泽众主体（可被 Entity Routing 覆盖）
        if not legal_entity_id:
            legal_entity_id = "le_zezong"
        partner_id = None
        if partner_name.strip():
            kind = "supplier" if doc_type in {"po", "inbound", "purchase_return", "payment"} else "customer"
            if doc_type in CASH_DOC_TYPES:
                kind = "both"
            if doc_type == "sales_return":
                kind = "customer"
            if doc_type == "purchase_return":
                kind = "supplier"
            if doc_type in {"other_in", "other_out", "stock_transfer", "stock_check", "stock_adjust", "opening_stock"}:
                kind = "both"
            if doc_type == "opening_ar":
                kind = "customer"
            if doc_type == "opening_ap":
                kind = "supplier"
            partner_id = self.upsert_partner(partner_name.strip(), kind=kind)

        lines = lines or []
        total_qty = 0.0
        total_amt = 0.0
        norm_lines: list[dict[str, Any]] = []
        cash_types = CASH_DOC_TYPES
        for ln in lines:
            qty = float(ln.get("qty") or 0)
            price = float(ln.get("price") or 0)
            is_gift = 1 if ln.get("is_gift") in (1, True, "1", "true", "True", "是", "Y", "y") else 0
            try:
                discount = float(ln.get("discount") if ln.get("discount") is not None else 1)
            except (TypeError, ValueError):
                discount = 1.0
            # 管家婆：折扣系数 0~1；若填 95 视为 95 折
            if discount > 1.0 and discount <= 100.0:
                discount = discount / 100.0
            if discount < 0:
                discount = 0.0
            if discount > 1.0:
                discount = 1.0
            try:
                dprice = float(
                    ln.get("discount_price")
                    if ln.get("discount_price") is not None
                    else price * discount
                )
            except (TypeError, ValueError):
                dprice = price * discount
            dprice = round(dprice, 2)
            amt = float(ln.get("amount") if ln.get("amount") is not None else qty * dprice)
            amt = round(amt, 2)
            if is_gift:
                amt = 0.0
            pname = str(ln.get("product_name") or ln.get("name") or "").strip()
            sku = str(ln.get("sku") or "").strip()
            # 只填货号：从商品档补名称（避免因无 name 被静默丢行，空单过账）
            if not pname and sku and doc_type not in cash_types:
                with self._conn() as con:
                    row = con.execute(
                        "SELECT name, price, cost FROM products WHERE sku=?", (sku,)
                    ).fetchone()
                if row:
                    pname = str(row["name"] or sku)
                    if price <= 0:
                        price = float(row["price"] or 0) or float(row["cost"] or 0)
                        dprice = price * discount
                    if ln.get("amount") is None and not is_gift:
                        amt = qty * dprice
            if not sku:
                sku = pname
            # 数量铁律：非调整单禁止 <=0；红冲单允许负数量（allow_negative_qty）
            if doc_type == "stock_adjust":
                if abs(qty) < 1e-12:
                    continue
            elif doc_type == "stock_check":
                # 盘点单的数量是「实盘数量」：允许 0（盘到没有了），不允许负数
                if qty < 0:
                    raise ValueError(f"实盘数量不能为负数（{sku or pname}）")
            elif (
                not allow_negative_qty
                and doc_type not in cash_types
                and (pname or sku)
                and qty <= 0
            ):
                raise ValueError(f"明细数量必须大于 0（{sku or pname}）")
            elif allow_negative_qty and doc_type not in cash_types and (pname or sku) and abs(qty) < 1e-12:
                continue
            if not pname and doc_type not in cash_types:
                continue
            if doc_type in cash_types and not pname:
                if doc_type == "other_expense":
                    pname, sku = "费用", "FEE"
                elif doc_type == "voucher":
                    pname, sku = "凭证分录", "VCH"
                elif doc_type == "transfer":
                    pname, sku = "账户互转", "XFER"
                elif doc_type == "acct_adjust":
                    pname, sku = "账户调整", "ADJ"
                elif doc_type == "other_income":
                    pname, sku = "其他收入", "INC"
                elif doc_type == "pre_receipt":
                    pname, sku = "预收款", "PRE_R"
                elif doc_type == "pre_payment":
                    pname, sku = "预付款", "PRE_P"
                elif doc_type == "writeoff":
                    pname, sku = "核销", "WOFF"
                elif doc_type == "opening_ar":
                    pname, sku = "期初应收", "OPEN_AR"
                elif doc_type == "opening_ap":
                    pname, sku = "期初应付", "OPEN_AP"
                else:
                    pname, sku = "款项", "CASH"
            unit_raw = str(ln.get("unit") or "PCS")
            note_extra = ""
            # 库存类正式单：入口换算辅助单位→基本单位（不动 _move_stock）
            # 订单（po/so）保留箱/盘等成交单位，转单入库/出库时再折算
            if (
                doc_type not in cash_types
                and doc_type not in ORDER_KEEP_UNIT_TYPES
                and not allow_negative_qty
            ):
                qty_n, unit_n, price_n, tag = self._normalize_qty_to_base(sku, unit_raw, qty, amt)
                if tag:
                    qty = qty_n
                    unit_raw = unit_n
                    price = price_n
                    dprice = price * discount
                    note_extra = tag
                    if ln.get("amount") is None and not is_gift:
                        amt = qty * dprice
            pid = None
            if doc_type not in cash_types and pname:
                # 订单带包装价时勿回写档案成本/售价（避免箱价写进元/个）
                write_cost = (
                    price
                    if doc_type in {"inbound", "opening_stock", "other_in"}
                    and doc_type not in ORDER_KEEP_UNIT_TYPES
                    else 0
                )
                write_price = price if doc_type in {"outbound"} else 0
                pid = self.upsert_product(
                    sku,
                    pname,
                    unit_raw,
                    cost=write_cost,
                    price=write_price,
                )
            total_qty += qty
            total_amt += amt
            line_wh = str(ln.get("warehouse") or "").strip()
            note0 = str(ln.get("note") or "")
            if note_extra:
                note0 = f"{note0} {note_extra}".strip()
            norm_lines.append(
                {
                    "product_id": pid,
                    "sku": sku,
                    "product_name": pname,
                    "unit": unit_raw,
                    "qty": qty,
                    "book_qty": float(ln.get("book_qty") or 0),
                    "price": price,
                    "discount": discount,
                    "discount_price": dprice,
                    "amount": amt,
                    "note": note0,
                    "warehouse": line_wh,  # 空则稍后回落抬头仓
                    "is_gift": is_gift,
                }
            )
        if not norm_lines and doc_type not in cash_types and total_amt_override is None:
            raise ValueError("单据至少需要一行有效明细")

        if total_amt_override is not None:
            total_amt = float(total_amt_override)
            if not norm_lines and doc_type in cash_types:
                fee_name = {
                    "other_expense": "费用",
                    "voucher": "凭证分录",
                    "transfer": "账户互转",
                    "acct_adjust": "账户调整",
                    "other_income": "其他收入",
                    "pre_receipt": "预收款",
                    "pre_payment": "预付款",
                    "writeoff": "核销",
                }.get(doc_type, "款项")
                fee_sku = {
                    "other_expense": "FEE",
                    "voucher": "VCH",
                    "transfer": "XFER",
                    "acct_adjust": "ADJ",
                    "other_income": "INC",
                    "pre_receipt": "PRE_R",
                    "pre_payment": "PRE_P",
                    "writeoff": "WOFF",
                }.get(doc_type, "CASH")
                norm_lines = [
                    {
                        "product_id": None,
                        "sku": fee_sku,
                        "product_name": fee_name,
                        "unit": "笔",
                        "qty": 1,
                        "price": total_amt,
                        "amount": total_amt,
                        "note": "",
                        "warehouse": "",
                    }
                ]

        # 出库类：仅当明细未指定仓时，才允许抬头自动切仓（有按行分仓则尊重明细）
        wh = (warehouse or "").strip() or "默认仓"
        explicit_line_wh = any(str(ln.get("warehouse") or "").strip() for ln in norm_lines)
        if (
            doc_type in {"outbound", "purchase_return", "other_out"}
            and norm_lines
            and not explicit_line_wh
        ):
            first_pid = next((ln.get("product_id") for ln in norm_lines if ln.get("product_id")), None)
            first_need = float(next((ln.get("qty") for ln in norm_lines if ln.get("product_id")), 0) or 0)
            if first_pid and first_need > 0:
                with self._conn() as con:
                    row = con.execute(
                        "SELECT qty FROM inventory WHERE product_id=? AND warehouse=?",
                        (int(first_pid), wh),
                    ).fetchone()
                cur_have = float(row["qty"]) if row else 0.0
                if cur_have + 1e-9 < first_need:
                    best, have = self.best_warehouse_for(int(first_pid), need_qty=first_need, prefer="")
                    if best and best != wh and have + 1e-9 >= first_need:
                        remark = (remark or "").strip()
                        tag = f"[自动选仓 {wh}→{best}]"
                        remark = f"{remark} {tag}".strip() if remark else tag
                        wh = best

        for ln in norm_lines:
            ln["warehouse"] = self._line_warehouse(ln, wh)

        with self._conn() as con:
            cur = con.execute(
                """
                INSERT INTO documents(
                  doc_type,doc_no,doc_date,partner_id,partner_name,status,
                  total_qty,total_amt,warehouse,warehouse_to,ref_doc_no,remark,created_by,created_at,
                  legal_entity_id,business_case_id,logistics_name,waybill_no,attachments_json
                ) VALUES(?,?,?,?,?,'draft',?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    doc_type,
                    doc_no,
                    doc_date,
                    partner_id,
                    partner_name.strip(),
                    total_qty,
                    total_amt,
                    wh,
                    (warehouse_to or "").strip() or None,
                    ref_doc_no,
                    remark,
                    created_by,
                    self._now(),
                    legal_entity_id or None,
                    business_case_id or None,
                    logistics_name or None,
                    waybill_no or None,
                    "[]",
                ),
            )
            doc_id = int(cur.lastrowid)
            if gjp_state:
                con.execute(
                    "UPDATE documents SET gjp_state=? WHERE id=?",
                    (str(gjp_state).strip(), doc_id),
                )
            if gjp_bill_id:
                con.execute(
                    "UPDATE documents SET gjp_bill_id=? WHERE id=?",
                    (str(gjp_bill_id).strip(), doc_id),
                )
            if salesperson:
                con.execute(
                    "UPDATE documents SET salesperson=? WHERE id=?",
                    (salesperson, doc_id),
                )
            if discount_amt > 1e-9:
                con.execute(
                    "UPDATE documents SET discount_amt=? WHERE id=?",
                    (discount_amt, doc_id),
                )
            if alloc:
                con.execute(
                    "UPDATE documents SET discount_alloc=? WHERE id=?",
                    (alloc, doc_id),
                )
            if due_date:
                con.execute(
                    "UPDATE documents SET due_date=? WHERE id=?",
                    (due_date, doc_id),
                )
            if settle_account:
                con.execute(
                    "UPDATE documents SET settle_account=? WHERE id=?",
                    (settle_account, doc_id),
                )
            if paid_amt > 1e-9 or pay_date:
                con.execute(
                    "UPDATE documents SET paid_amt=?, pay_date=? WHERE id=?",
                    (paid_amt, pay_date or None, doc_id),
                )
            if fee_total > 1e-9:
                con.execute(
                    "UPDATE documents SET fee_total=? WHERE id=?",
                    (fee_total, doc_id),
                )
            if delivery_date:
                con.execute(
                    "UPDATE documents SET delivery_date=? WHERE id=?",
                    (delivery_date, doc_id),
                )
            # 分摊到商品：把整单优惠按行金额比例扣到明细金额
            if alloc == "to_product" and discount_amt > 1e-9 and norm_lines:
                gross = sum(float(x.get("amount") or 0) for x in norm_lines)
                if gross > 1e-9:
                    left = float(discount_amt)
                    for i, ln in enumerate(norm_lines):
                        if i == len(norm_lines) - 1:
                            share = left
                        else:
                            share = round(float(discount_amt) * float(ln.get("amount") or 0) / gross, 2)
                            left = round(left - share, 2)
                        ln["amount"] = max(0.0, round(float(ln.get("amount") or 0) - share, 2))
                    total_amt = sum(float(x.get("amount") or 0) for x in norm_lines)
                    con.execute(
                        "UPDATE documents SET total_amt=? WHERE id=?",
                        (total_amt, doc_id),
                    )
            for ln in norm_lines:
                con.execute(
                    """
                    INSERT INTO document_lines(
                      document_id,product_id,sku,product_name,unit,qty,book_qty,price,discount,discount_price,amount,note,warehouse,is_gift
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        doc_id,
                        ln["product_id"],
                        ln["sku"],
                        ln["product_name"],
                        ln["unit"],
                        ln["qty"],
                        float(ln.get("book_qty") or 0),
                        ln["price"],
                        float(ln.get("discount") if ln.get("discount") is not None else 1),
                        float(ln.get("discount_price") if ln.get("discount_price") is not None else ln["price"]),
                        ln["amount"],
                        ln["note"],
                        ln.get("warehouse") or wh,
                        int(ln.get("is_gift") or 0),
                    ),
                )
        return self.get_document(doc_id)

    def partner_open_hint(self, partner_name: str, *, kind: str = "customer") -> dict[str, Any]:
        """开单选往来时的管家婆提示：默认业务员（取最近销/进单）+ 累计欠款。"""
        name = (partner_name or "").strip()
        if not name:
            return {"ok": True, "found": False, "name": "", "salesperson": "", "balance": 0.0}
        kind = "supplier" if str(kind or "").startswith("sup") else "customer"
        types = ("po", "inbound", "purchase_return") if kind == "supplier" else ("so", "outbound", "sales_return")
        placeholders = ",".join("?" * len(types))
        with self._conn() as con:
            row = con.execute(
                f"""
                SELECT COALESCE(NULLIF(TRIM(salesperson),''), NULLIF(TRIM(created_by),''), '') AS sp,
                       doc_no, doc_type, doc_date
                FROM documents
                WHERE partner_name=? AND doc_type IN ({placeholders})
                  AND IFNULL(status,'') NOT IN ('void','cancelled')
                ORDER BY id DESC
                LIMIT 1
                """,
                (name, *types),
            ).fetchone()
        salesperson = str(row["sp"] or "") if row else ""
        contact = ""
        phone = ""
        with self._conn() as con:
            prow = con.execute(
                """
                SELECT contact, phone FROM partners
                WHERE name=? AND kind IN (?, 'both')
                ORDER BY id DESC LIMIT 1
                """,
                (name, kind),
            ).fetchone()
            if prow:
                contact = str(prow["contact"] or "")
                phone = str(prow["phone"] or "")
        balance = 0.0
        try:
            bals = self.partner_balances(kind=kind)
            rows = bals if isinstance(bals, list) else (bals.get("rows") or [])
            hit = next((r for r in rows if str(r.get("name") or "") == name), None)
            if hit:
                balance = float(hit.get("balance") or 0)
        except Exception:  # noqa: BLE001
            balance = 0.0
        return {
            "ok": True,
            "found": bool(row) or bool(contact or phone),
            "name": name,
            "kind": kind,
            "salesperson": salesperson,
            "contact": contact,
            "phone": phone,
            "balance": balance,
            "last_doc_no": str(row["doc_no"] or "") if row else "",
            "last_doc_type": str(row["doc_type"] or "") if row else "",
            "last_doc_date": str(row["doc_date"] or "") if row else "",
        }

    def doc_operation_log(self, doc_id: int) -> dict[str, Any]:
        """单据操作日志（对齐管家婆详情「操作日志」：制单/过账/改单/红冲关键节点）。"""
        d = self.get_document(doc_id)
        events: list[dict[str, Any]] = []
        created = str(d.get("created_at") or "").replace("T", " ")[:19]
        if created:
            events.append({
                "at": created,
                "action": "制单",
                "user": str(d.get("created_by") or d.get("salesperson") or "—"),
                "detail": f"新建{d.get('type_label') or d.get('doc_type') or ''} {d.get('doc_no') or ''}",
            })
        posted = str(d.get("posted_at") or d.get("confirmed_at") or "").replace("T", " ")[:19]
        if posted or str(d.get("status") or "") == "confirmed":
            events.append({
                "at": posted or created,
                "action": "过账",
                "user": str(d.get("posted_by") or d.get("confirmed_by") or d.get("salesperson") or "—"),
                "detail": f"状态→{d.get('gjp_state') or d.get('status') or '已过账'}",
            })
        updated = str(d.get("updated_at") or "").replace("T", " ")[:19]
        if updated and updated != created and updated != posted:
            events.append({
                "at": updated,
                "action": "修改",
                "user": str(d.get("updated_by") or d.get("salesperson") or "—"),
                "detail": "单据内容有更新",
            })
        gs = str(d.get("gjp_state") or "")
        if "红冲" in gs or str(d.get("status") or "") in {"red", "storno"}:
            events.append({
                "at": updated or posted or created,
                "action": "红冲",
                "user": str(d.get("posted_by") or d.get("created_by") or "—"),
                "detail": gs or "已红冲",
            })
        remark = str(d.get("remark") or "")
        for m in __import__("re").findall(r"\[改单 by ([^\]]+)\]", remark):
            events.append({
                "at": updated or created,
                "action": "改单",
                "user": m.strip() or "—",
                "detail": "草稿改单保存",
            })
        events.sort(key=lambda x: x.get("at") or "")
        return {
            "ok": True,
            "doc_id": int(doc_id),
            "doc_no": str(d.get("doc_no") or ""),
            "events": events,
            "count": len(events),
        }

    def get_document(self, doc_id: int) -> dict[str, Any]:
        with self._conn() as con:
            doc = con.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if not doc:
                raise KeyError(f"单据不存在: {doc_id}")
            lines = con.execute(
                "SELECT * FROM document_lines WHERE document_id=? ORDER BY id", (doc_id,)
            ).fetchall()
        out = dict(doc)
        out["lines"] = [dict(x) for x in lines]
        out["type_label"] = DOC_TYPES.get(out["doc_type"], out["doc_type"])
        out["salesman"] = out.get("salesperson") or out.get("created_by") or ""
        out["attachments"] = self._parse_attachments(out.get("attachments_json"))
        out["logistics_name"] = out.get("logistics_name") or ""
        out["waybill_no"] = out.get("waybill_no") or ""
        out["shipping"] = self._parse_shipping(out.get("shipping_json"))
        out["four_flow"] = self._four_flow_summary(out)
        # 订单执行：是否还能转正式单
        if out.get("doc_type") in {"so", "po"} and out.get("status") != "void":
            target = "outbound" if out["doc_type"] == "so" else "inbound"
            order_no = str(out.get("doc_no") or "")
            already = self.order_converted_qty(order_no, target_type=target)
            remain_total = 0.0
            for ln in out["lines"]:
                key = str(ln.get("sku") or ln.get("product_name") or "").strip()
                remain_total += max(0.0, float(ln.get("qty") or 0) - float(already.get(key) or 0))
            state = str(out.get("gjp_state") or "")
            out["convert_remaining_qty"] = round(remain_total, 4)
            # 公司规矩：草稿须先过账订单，再转进货单/销售单
            out["can_convert"] = (
                out.get("status") == "confirmed"
                and remain_total > 1e-9
                and state not in {"已完成", "全部调用"}
            )
            children = self.order_child_bills(order_no) if order_no else []
            out["child_bills"] = children
            out["child_bill_count"] = len(children)
            out["child_bill_nos"] = [str(c.get("doc_no") or "") for c in children[:12]]
            # 行级关联：订单行 SKU → 已转正式单号（对齐管家婆「关联单据」）
            sku_to_bills = self._order_line_related_bills(order_no, children)
            for ln in out["lines"]:
                key = str(ln.get("sku") or ln.get("product_name") or "").strip()
                related = list(sku_to_bills.get(key) or [])
                if not related and len(children) == 1:
                    # 单张转出时整单挂同一正式单，行上也能点
                    related = [str(children[0].get("doc_no") or "")]
                ln["related_doc_nos"] = [x for x in related if x]
            # 弃审/强制删除：无房子才行
            out["can_unaudit"] = out.get("status") == "confirmed" and len(children) == 0
            out["can_force_delete"] = len(children) == 0  # 草稿/已过账均可删（无转出）
            out["can_return"] = out.get("status") == "confirmed"
        else:
            out["can_convert"] = False
            out["convert_remaining_qty"] = 0
            out["child_bills"] = []
            out["child_bill_count"] = 0
            out["child_bill_nos"] = []
            out["can_unaudit"] = False
            out["can_force_delete"] = out.get("status") in {"draft", "void"}
            out["can_return"] = False
        return out

    def _order_line_related_bills(
        self, order_no: str, children: list[dict[str, Any]] | None = None
    ) -> dict[str, list[str]]:
        """订单行 SKU → 转出正式单号列表（表头/行 ref_doc_no 命中订单号）。"""
        order_no = str(order_no or "").strip()
        if not order_no:
            return {}
        child_ids = [int(c["id"]) for c in (children or []) if c.get("id")]
        if not child_ids:
            return {}
        out: dict[str, list[str]] = {}
        with self._conn() as con:
            ph = ",".join("?" for _ in child_ids)
            rows = con.execute(
                f"""
                SELECT d.doc_no, l.sku, l.product_name
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.id IN ({ph})
                  AND (
                    IFNULL(TRIM(d.ref_doc_no),'') = ?
                    OR IFNULL(TRIM(l.ref_doc_no),'') = ?
                  )
                """,
                (*child_ids, order_no, order_no),
            ).fetchall()
        for r in rows:
            doc_no = str(r["doc_no"] or "").strip()
            if not doc_no:
                continue
            for key in (
                str(r["sku"] or "").strip(),
                str(r["product_name"] or "").strip(),
            ):
                if not key:
                    continue
                bucket = out.setdefault(key, [])
                if doc_no not in bucket:
                    bucket.append(doc_no)
        return out

    @staticmethod
    def _parse_shipping(raw: Any) -> dict[str, Any]:
        """管家婆物流信息扩展字段。"""
        empty = {
            "cod_partner": "",
            "cod_amt": 0,
            "cod_fee": 0,
            "cod_fee_rate": 0,
            "receiver": "",
            "receiver_phone": "",
            "receiver_region": "",
            "receiver_address": "",
        }
        if raw is None or raw == "":
            return dict(empty)
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:  # noqa: BLE001
            return dict(empty)
        if not isinstance(data, dict):
            return dict(empty)
        out = dict(empty)
        out["cod_partner"] = str(data.get("cod_partner") or "")
        for k in ("cod_amt", "cod_fee", "cod_fee_rate"):
            try:
                out[k] = float(data.get(k) or 0)
            except (TypeError, ValueError):
                out[k] = 0.0
        out["receiver"] = str(data.get("receiver") or "")
        out["receiver_phone"] = str(data.get("receiver_phone") or "")
        out["receiver_region"] = str(data.get("receiver_region") or "")
        out["receiver_address"] = str(data.get("receiver_address") or "")
        return out

    @staticmethod
    def _parse_attachments(raw: Any) -> list[dict[str, Any]]:
        if isinstance(raw, list):
            rows = [x for x in raw if isinstance(x, dict)]
        else:
            text = str(raw or "").strip()
            if not text:
                rows = []
            else:
                try:
                    data = json.loads(text)
                except Exception:  # noqa: BLE001
                    data = []
                rows = [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []
        for a in rows:
            kind = str(a.get("kind") or a.get("flow") or "other").strip().lower()
            if kind in {"contract", "ht", "合同", "contract_flow"}:
                kind = "contract"
            elif kind in {"payment", "fund", "money", "流水", "payment_flow", "fund_flow"}:
                kind = "payment"
            elif kind in {"invoice", "fp", "发票", "invoice_flow"}:
                kind = "invoice"
            elif kind not in {"other"}:
                kind = "other"
            a["kind"] = kind
        return rows

    @staticmethod
    def _normalize_attach_kind(kind: str) -> str:
        k = str(kind or "other").strip().lower()
        alias = {
            "ht": "contract",
            "合同": "contract",
            "合同流": "contract",
            "contract_flow": "contract",
            "fund": "payment",
            "money": "payment",
            "流水": "payment",
            "资金流": "payment",
            "payment_flow": "payment",
            "fund_flow": "payment",
            "fp": "invoice",
            "发票": "invoice",
            "发票流": "invoice",
            "invoice_flow": "invoice",
        }
        k = alias.get(k, k)
        if k not in {"contract", "payment", "invoice", "other"}:
            return "other"
        return k

    def _four_flow_summary(self, doc: dict[str, Any]) -> dict[str, Any]:
        """公司规矩：合同流 + 资金流 + 发票流 + 服务流（物流单号）。"""
        atts = list(doc.get("attachments") or [])
        by = {
            "contract": [a for a in atts if a.get("kind") == "contract"],
            "payment": [a for a in atts if a.get("kind") == "payment"],
            "invoice": [a for a in atts if a.get("kind") == "invoice"],
            "other": [a for a in atts if a.get("kind") not in {"contract", "payment", "invoice"}],
        }
        waybill = str(doc.get("waybill_no") or "").strip()
        logistics = str(doc.get("logistics_name") or "").strip()
        # 备注里常见 sf… 运单，作服务流补强提示（不自动改写字段）
        remark = str(doc.get("remark") or "")
        remark_has_waybill = bool(
            re.search(r"(?i)\b(?:sf|yt|zt|yd|tt|jd|sto)\d{8,}\b", remark)
        ) or bool(re.search(r"(运单|快递|物流).{0,6}\d{6,}", remark))
        service_ready = bool(waybill) or remark_has_waybill
        dtype = str(doc.get("doc_type") or "")
        need_flows = dtype in {"so", "outbound"}
        complete = (
            (not need_flows)
            or (
                bool(by["contract"])
                and bool(by["payment"])
                and bool(by["invoice"])
                and service_ready
            )
        )
        return {
            "contract": by["contract"],
            "payment": by["payment"],
            "invoice": by["invoice"],
            "other": by["other"],
            "service": {
                "logistics_name": logistics,
                "waybill_no": waybill,
                "remark_has_waybill": remark_has_waybill,
                "ready": service_ready,
            },
            "counts": {
                "contract": len(by["contract"]),
                "payment": len(by["payment"]),
                "invoice": len(by["invoice"]),
                "other": len(by["other"]),
                "total": len(atts),
            },
            "complete": complete,
            "labels": {
                "contract": "合同流 · 订单合同/月结对账单",
                "payment": "资金流 · 客户打款流水",
                "invoice": "发票流 · 发票",
                "service": "服务流 · 物流单号",
            },
        }

    def _attachments_dir(self, doc_id: int) -> Path:
        hub = Path(self.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        root = hub / "_系统" / "zezong_doc_attachments" / str(int(doc_id))
        root.mkdir(parents=True, exist_ok=True)
        return root

    def update_document_shipping(
        self,
        doc_id: int,
        *,
        logistics_name: str | None = None,
        waybill_no: str | None = None,
        shipping: dict[str, Any] | None = None,
        user: str = "",
    ) -> dict[str, Any]:
        """更新物流商/运单号/代收收货信息（草稿与已过账均可；作废单拒绝）。"""
        doc = self.get_document(doc_id)
        if doc.get("status") == "void":
            raise ValueError("作废单不能改物流信息")
        fields: list[str] = []
        vals: list[Any] = []
        if logistics_name is not None:
            fields.append("logistics_name=?")
            vals.append((logistics_name or "").strip() or None)
        if waybill_no is not None:
            fields.append("waybill_no=?")
            vals.append((waybill_no or "").strip() or None)
        if shipping is not None and isinstance(shipping, dict):
            cur = dict(doc.get("shipping") or {})
            cur.update({k: shipping[k] for k in shipping if k in {
                "cod_partner", "cod_amt", "cod_fee", "cod_fee_rate",
                "receiver", "receiver_phone", "receiver_region", "receiver_address",
            }})
            fields.append("shipping_json=?")
            vals.append(json.dumps(self._parse_shipping(cur), ensure_ascii=False))
        if not fields:
            return doc
        vals.append(int(doc_id))
        with self._conn() as con:
            con.execute(
                f"UPDATE documents SET {', '.join(fields)} WHERE id=? AND status!='void'",
                vals,
            )
        _ = user  # 预留操作日志
        return self.get_document(doc_id)

    def add_document_attachment(
        self,
        doc_id: int,
        *,
        name: str,
        content_b64: str,
        mime: str = "",
        user: str = "",
        kind: str = "other",
    ) -> dict[str, Any]:
        """对齐管家婆：单文件 ≤10M，最多 15 个附件；kind=合同/资金/发票流。"""
        doc = self.get_document(doc_id)
        if doc.get("status") == "void":
            raise ValueError("作废单不能上传附件")
        att = list(doc.get("attachments") or [])
        if len(att) >= 15:
            raise ValueError("最多支持上传 15 个附件")
        flow_kind = self._normalize_attach_kind(kind)
        raw_name = Path(str(name or "").strip()).name or "附件"
        safe = re.sub(r"[^\w.\u4e00-\u9fff\-]+", "_", raw_name)[:120] or "file"
        payload = str(content_b64 or "")
        if "," in payload and payload.lower().startswith("data:"):
            payload = payload.split(",", 1)[1]
        try:
            data = b64decode(payload, validate=False)
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"附件内容无效: {e}") from e
        if len(data) > 10 * 1024 * 1024:
            raise ValueError("上传文件单个大小限制为 10M")
        if not data:
            raise ValueError("附件内容为空")
        file_id = uuid.uuid4().hex[:12]
        dest = self._attachments_dir(doc_id) / f"{file_id}_{safe}"
        dest.write_bytes(data)
        item = {
            "id": file_id,
            "name": raw_name,
            "size": len(data),
            "mime": (mime or "").strip() or "application/octet-stream",
            "path": str(dest),
            "kind": flow_kind,
            "uploaded_at": self._now(),
            "uploaded_by": (user or "").strip(),
        }
        att.append(item)
        with self._conn() as con:
            con.execute(
                "UPDATE documents SET attachments_json=? WHERE id=?",
                (json.dumps(att, ensure_ascii=False), int(doc_id)),
            )
        return self.get_document(doc_id)

    def remove_document_attachment(self, doc_id: int, file_id: str, *, user: str = "") -> dict[str, Any]:
        doc = self.get_document(doc_id)
        if doc.get("status") == "void":
            raise ValueError("作废单不能删附件")
        fid = str(file_id or "").strip()
        att = list(doc.get("attachments") or [])
        keep: list[dict[str, Any]] = []
        removed = None
        for a in att:
            if str(a.get("id") or "") == fid:
                removed = a
            else:
                keep.append(a)
        if removed is None:
            raise KeyError(f"附件不存在: {fid}")
        p = Path(str(removed.get("path") or ""))
        if p.is_file():
            try:
                p.unlink()
            except Exception:  # noqa: BLE001
                pass
        with self._conn() as con:
            con.execute(
                "UPDATE documents SET attachments_json=? WHERE id=?",
                (json.dumps(keep, ensure_ascii=False), int(doc_id)),
            )
        _ = user
        return self.get_document(doc_id)

    def read_document_attachment(self, doc_id: int, file_id: str) -> dict[str, Any]:
        doc = self.get_document(doc_id)
        fid = str(file_id or "").strip()
        for a in doc.get("attachments") or []:
            if str(a.get("id") or "") != fid:
                continue
            p = Path(str(a.get("path") or ""))
            if not p.is_file():
                raise FileNotFoundError(f"附件文件缺失: {fid}")
            data = p.read_bytes()
            return {
                "ok": True,
                "id": fid,
                "name": a.get("name") or p.name,
                "mime": a.get("mime") or "application/octet-stream",
                "size": len(data),
                "content_b64": b64encode(data).decode("ascii"),
            }
        raise KeyError(f"附件不存在: {fid}")

    @staticmethod
    def period_date_range(period: str, *, today: date | None = None) -> tuple[str | None, str | None]:
        """Return (d0, d1) inclusive ISO dates for period key, or (None, None) for all."""
        today = today or date.today()
        if period == "today":
            d = today.isoformat()
            return d, d
        if period == "yesterday":
            d = (today - timedelta(days=1)).isoformat()
            return d, d
        if period == "week":
            # 本周：周一至今
            d0 = (today - timedelta(days=today.weekday())).isoformat()
            return d0, today.isoformat()
        if period == "month":
            return today.replace(day=1).isoformat(), today.isoformat()
        if period == "last_month":
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            first_prev = last_prev.replace(day=1)
            return first_prev.isoformat(), last_prev.isoformat()
        if period == "last_week":
            this_monday = today - timedelta(days=today.weekday())
            last_sunday = this_monday - timedelta(days=1)
            last_monday = last_sunday - timedelta(days=6)
            return last_monday.isoformat(), last_sunday.isoformat()
        if period == "quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            d0 = today.replace(month=qm, day=1).isoformat()
            return d0, today.isoformat()
        if period == "year":
            return today.replace(month=1, day=1).isoformat(), today.isoformat()
        if period == "last_year":
            y = today.year - 1
            return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat()
        return None, None

    def _documents_where(
        self,
        doc_type: str | None = None,
        *,
        d0: str | None = None,
        d1: str | None = None,
        status: str | None = None,
        doc_types: list[str] | None = None,
        partner: str | None = None,
        warehouse: str | None = None,
        salesperson: str | None = None,
        product: str | None = None,
        remark: str | None = None,
        q: str | None = None,
        warehouses: list[str] | None = None,
    ) -> tuple[str, list[Any]]:
        """列表筛选条件 → (WHERE 子句, 参数)；list_documents / list_documents_page 共用。"""
        clauses: list[str] = []
        params: list[Any] = []
        types = [t for t in (doc_types or []) if t]
        if not types and doc_type:
            # other_io = 其他入+其他出；逗号分隔多类型
            raw = str(doc_type).strip()
            if raw == "other_io":
                types = ["other_in", "other_out"]
            elif "," in raw:
                types = [x.strip() for x in raw.split(",") if x.strip()]
            else:
                types = [raw]
        if len(types) == 1:
            clauses.append("doc_type=?")
            params.append(types[0])
        elif len(types) > 1:
            placeholders = ",".join("?" for _ in types)
            clauses.append(f"doc_type IN ({placeholders})")
            params.extend(types)
        if status:
            # 订单四态：草稿 / 已过账 / 部分调用 / 已完成
            # 进货单/销售单四态（管家婆）：草稿 / 已过账 / 已结算 / 已红冲 —— 无「部分调用」
            # status 字段：draft|confirmed|void；执行/红冲态落 gjp_state
            st = str(status).strip()
            if st in {"部分调用", "partial"}:
                clauses.append("doc_type IN ('so','po')")
                clauses.append("status='confirmed'")
                clauses.append("gjp_state=?")
                params.append("部分调用")
            elif st in {"已完成", "done", "completed", "全部调用"}:
                clauses.append("doc_type IN ('so','po')")
                clauses.append("status='confirmed'")
                clauses.append("(gjp_state=? OR gjp_state=?)")
                params.extend(["已完成", "全部调用"])
            elif st in {"已红冲", "red"}:
                clauses.append(
                    """(
                      IFNULL(TRIM(gjp_state),'') IN ('已红冲', '红冲单')
                      OR status='void'
                    )"""
                )
            elif st in {"已结算", "settled"}:
                clauses.append("status='confirmed'")
                clauses.append("IFNULL(TRIM(gjp_state),'')=?")
                params.append("已结算")
            elif st in {"已过账", "posted", "confirmed"}:
                clauses.append("status='confirmed'")
                clauses.append(
                    """(
                      (
                        doc_type IN ('so','po')
                        AND IFNULL(TRIM(gjp_state),'') IN ('', '已过账')
                      )
                      OR (
                        doc_type NOT IN ('so','po')
                        AND IFNULL(TRIM(gjp_state),'') NOT IN ('已红冲', '红冲单', '已结算')
                      )
                    )"""
                )
            elif st in {"草稿", "draft"}:
                clauses.append("status=?")
                params.append("draft")
            elif st in {"已作废", "void"}:
                # 兼容旧筛选项；正式单列表已改为「已红冲」
                clauses.append("status=?")
                params.append("void")
            elif st in {"超期单据", "overdue"}:
                # 销售单：超过3个月未收款（未结算、未红冲）
                clauses.append("doc_type='outbound'")
                clauses.append("status='confirmed'")
                clauses.append(
                    "IFNULL(TRIM(gjp_state),'') NOT IN ('已结算', '已红冲', '红冲单')"
                )
                clauses.append(
                    "date(substr(doc_date,1,10)) <= date('now','localtime','-3 months')"
                )
            else:
                clauses.append("status=?")
                params.append(st)
        else:
            # 订单「全部」：不展示本地 void（管家婆订单主流程无「已作废」档）
            if types and set(types) <= {"so", "po"}:
                clauses.append("status!='void'")
        if d0 and d1:
            clauses.append("doc_date>=? AND doc_date<=?")
            params.extend([d0, d1])
        elif d0:
            clauses.append("doc_date>=?")
            params.append(d0)
        elif d1:
            clauses.append("doc_date<=?")
            params.append(d1)
        if partner:
            clauses.append("IFNULL(partner_name,'') LIKE ?")
            params.append(f"%{str(partner).strip()}%")
        if warehouse:
            clauses.append("IFNULL(warehouse,'') LIKE ?")
            params.append(f"%{str(warehouse).strip()}%")
        if salesperson:
            clauses.append(
                "(IFNULL(salesperson,'') LIKE ? OR IFNULL(created_by,'') LIKE ?)"
            )
            sp = f"%{str(salesperson).strip()}%"
            params.extend([sp, sp])
        if remark:
            clauses.append("IFNULL(remark,'') LIKE ?")
            params.append(f"%{str(remark).strip()}%")
        if product:
            clauses.append(
                """id IN (
                  SELECT document_id FROM document_lines
                  WHERE IFNULL(product_name,'') LIKE ?
                     OR IFNULL(sku,'') LIKE ?
                     OR IFNULL(note,'') LIKE ?
                )"""
            )
            p = f"%{str(product).strip()}%"
            params.extend([p, p, p])
        if warehouses:
            clauses.append(f"IFNULL(warehouse,'') IN ({','.join('?' for _ in warehouses)})")
            params.extend(warehouses)
        if q and str(q).strip():
            esc = str(q).strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{esc}%"
            clauses.append(
                r"""(doc_no LIKE ? ESCAPE '\' OR IFNULL(partner_name,'') LIKE ? ESCAPE '\'
                   OR IFNULL(remark,'') LIKE ? ESCAPE '\' OR IFNULL(warehouse,'') LIKE ? ESCAPE '\'
                   OR id IN (
                     SELECT document_id FROM document_lines
                     WHERE IFNULL(product_name,'') LIKE ? ESCAPE '\' OR IFNULL(sku,'') LIKE ? ESCAPE '\'
                   ))"""
            )
            params.extend([like] * 6)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def list_documents(
        self,
        doc_type: str | None = None,
        limit: int = 200,
        *,
        d0: str | None = None,
        d1: str | None = None,
        status: str | None = None,
        doc_types: list[str] | None = None,
        partner: str | None = None,
        warehouse: str | None = None,
        salesperson: str | None = None,
        product: str | None = None,
        remark: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._conn() as con:
            where, params = self._documents_where(
                doc_type,
                d0=d0,
                d1=d1,
                status=status,
                doc_types=doc_types,
                partner=partner,
                warehouse=warehouse,
                salesperson=salesperson,
                product=product,
                remark=remark,
            )
            params.append(limit)
            rows = con.execute(
                f"SELECT * FROM documents{where} ORDER BY doc_date DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
            return self._decorate_documents(con, rows)

    # 服务端分页允许的排序列（前端列 prop → 库列）；其余一律回落默认序
    DOC_PAGE_SORT: dict[str, str] = {
        "docNo": "doc_no",
        "docDate": "doc_date",
        "remark": "IFNULL(remark,'')",
        "statusLabel": "status, IFNULL(gjp_state,'')",
        "partner": "IFNULL(partner_name,'')",
        "totalAmt": "total_amt",
        "warehouse": "IFNULL(warehouse,'')",
        "salesperson": "IFNULL(salesperson,'')",
        "totalQty": "total_qty",
        "paidAmt": "paid_amt",
    }

    def list_documents_page(
        self,
        doc_type: str | None = None,
        *,
        offset: int = 0,
        limit: int = 50,
        sort: str = "",
        order: str = "",
        q: str | None = None,
        warehouses: list[str] | None = None,
        d0: str | None = None,
        d1: str | None = None,
        status: str | None = None,
        partner: str | None = None,
        warehouse: str | None = None,
        salesperson: str | None = None,
        product: str | None = None,
        remark: str | None = None,
    ) -> dict[str, Any]:
        """单据列表服务端分页：一页行 + 符合条件的总张数 + 合计（数量 / 金额 / 已收付）。

        筛选条件与 list_documents 同口径（q 在这里下推到 SQL，不再是「取完 limit 条再在内存里搜」）；
        排序列走白名单，次级排序固定 id 倒序，保证翻页稳定。
        """
        offset = max(0, int(offset or 0))
        limit = max(1, min(int(limit or 50), 500))
        with self._conn() as con:
            where, params = self._documents_where(
                doc_type,
                d0=d0,
                d1=d1,
                status=status,
                partner=partner,
                warehouse=warehouse,
                salesperson=salesperson,
                product=product,
                remark=remark,
                q=q,
                warehouses=warehouses,
            )
            agg = con.execute(
                f"""SELECT COUNT(*) AS n, COALESCE(SUM(total_qty),0) AS qty,
                           COALESCE(SUM(total_amt),0) AS amt, COALESCE(SUM(paid_amt),0) AS paid
                    FROM documents{where}""",
                params,
            ).fetchone()
            col = self.DOC_PAGE_SORT.get(str(sort or "").strip())
            direction = "ASC" if str(order or "").lower().startswith("asc") else "DESC"
            if col:
                order_sql = ", ".join(f"{c.strip()} {direction}" for c in col.split(",")) + ", id DESC"
            else:
                order_sql = "doc_date DESC, id DESC"
            rows = con.execute(
                f"SELECT * FROM documents{where} ORDER BY {order_sql} LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
            out = self._decorate_documents(con, rows)
        return {
            "rows": out,
            "total": int(agg["n"] or 0),
            "offset": offset,
            "limit": limit,
            "sums": {
                "total_qty": float(agg["qty"] or 0),
                "total_amt": float(agg["amt"] or 0),
                "paid_amt": float(agg["paid"] or 0),
            },
        }

    def _decorate_documents(self, con: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
        """给列表行补商品提示 / 标签 / 来源等展示字段。"""
        # 列表轻量商品提示（高级查询/顶栏搜用）
        hints: dict[int, str] = {}
        ids = [int(r["id"]) for r in rows]
        if ids:
            ph = ",".join("?" for _ in ids)
            for lr in con.execute(
                f"""SELECT document_id,
                           GROUP_CONCAT(IFNULL(sku,'') || ' ' || IFNULL(product_name,''), ' | ') AS hint
                    FROM document_lines
                    WHERE document_id IN ({ph})
                    GROUP BY document_id""",
                ids,
            ).fetchall():
                hints[int(lr["document_id"])] = str(lr["hint"] or "")
        out = []
        for r in rows:
            d = dict(r)
            d["type_label"] = DOC_TYPES.get(d["doc_type"], d["doc_type"])
            d["product_hint"] = hints.get(int(d["id"]), "")
            d["bill_source"] = str(d.get("bill_source") or "").strip() or "手工开单"
            d["doc_source"] = d["bill_source"]
            d["settle_account"] = str(d.get("settle_account") or "").strip()
            if not d["settle_account"]:
                d["settle_account"] = str(
                    d.get("account") or d.get("pay_account") or ""
                ).strip()
            d["account"] = d["settle_account"]
            d["poster"] = str(d.get("confirmed_by") or "").strip()
            # 列表轻量标记：能否「生成进货单/销售单」（精确剩余量在详情/转单时再算）
            if d.get("doc_type") in {"so", "po"} and d.get("status") != "void":
                gs = str(d.get("gjp_state") or "").strip()
                d["can_convert"] = (
                    d.get("status") == "confirmed" and gs not in {"已完成", "全部调用"}
                )
            else:
                d["can_convert"] = False
            out.append(d)
        return out


    def confirm_document(
        self,
        doc_id: int,
        *,
        user: str = "",
        force_negative_stock: bool = False,
        force_zero_amount: bool = False,
        force_below_cost: bool = False,
    ) -> dict[str, Any]:
        doc = self.get_document(doc_id)
        if doc["status"] == "confirmed":
            return doc
        if doc["status"] == "void":
            raise ValueError("已作废单据不能确认")
        doc_type = doc["doc_type"]
        stock_types = {
            "inbound", "outbound", "sales_return", "purchase_return",
            "other_in", "other_out", "stock_adjust", "stock_transfer", "stock_check",
            "opening_stock",
        }
        if doc_type in stock_types:
            bad = [
                ln for ln in (doc.get("lines") or [])
                if float(ln.get("qty") or 0) != 0 and not ln.get("product_id")
            ]
            if bad:
                raise ValueError("明细缺少正式商品，无法过账（请从库存选货，勿手填不存在货号）")
        # 基础设置闸门：金额为 0 / 低于成本价（过账点）
        lines0 = doc.get("lines") or []
        from .os_settings import (
            allow_below_cost_mode,
            allow_zero_amount_mode,
            zero_amount_prompt_at,
        )

        z_mode = allow_zero_amount_mode(self)
        z_at = zero_amount_prompt_at(self)
        zero_lines = [
            ln for ln in lines0
            if float(ln.get("qty") or 0) > 0
            and not int(ln.get("is_gift") or 0)
            and abs(float(ln.get("qty") or 0) * float(ln.get("price") or 0)) < 1e-9
        ]
        if zero_lines and "post" in z_at:
            if z_mode == "deny":
                raise ValueError("基础设置禁止单据商品金额为 0，无法过账")
            if z_mode == "allow_prompt" and not force_zero_amount:
                raise ValueError(
                    f"NEED_CONFIRM:zero_amount:有 {len(zero_lines)} 行金额为 0，确认继续过账？"
                )
        bc_mode = allow_below_cost_mode(self)
        if doc_type in {"outbound", "other_out", "purchase_return"} and bc_mode != "allow":
            below = []
            for ln in lines0:
                if not ln.get("product_id") or float(ln.get("qty") or 0) <= 0:
                    continue
                if int(ln.get("is_gift") or 0):
                    continue
                price = float(ln.get("price") or 0)
                cost = float(ln.get("cost_price") or 0)
                if cost <= 0:
                    continue
                if price + 1e-9 < cost:
                    below.append(ln)
            if below:
                if bc_mode == "deny":
                    raise ValueError("基础设置禁止低于成本价出库，无法过账")
                if bc_mode == "allow_prompt" and not force_below_cost:
                    raise ValueError(
                        f"NEED_CONFIRM:below_cost:有 {len(below)} 行单价低于成本，确认继续过账？"
                    )
        self._force_negative_stock = bool(force_negative_stock)
        # 单事务：CAS draft→confirmed + 动库存；失败整单回滚（防双击/并发双扣）
        # 订单过账：状态→已过账（gjp_state），不动库存；正式单过账才动库存
        # IMMEDIATE 写锁：两单同时扣同一 SKU 时串行化，避免都读到 qty=1 导致超卖
        try:
            return self._confirm_document_tx(doc_id, doc=doc, doc_type=doc_type, user=user, stock_types=stock_types)
        finally:
            self._force_negative_stock = False

    def _confirm_document_tx(
        self,
        doc_id: int,
        *,
        doc: dict[str, Any],
        doc_type: str,
        user: str,
        stock_types: set[str],
    ) -> dict[str, Any]:
        with self._conn_immediate() as con:
            if doc_type in {"so", "po"}:
                cur = con.execute(
                    """UPDATE documents SET status='confirmed', confirmed_by=?, confirmed_at=?,
                       gjp_state=CASE
                         WHEN IFNULL(TRIM(gjp_state),'') IN ('','草稿') THEN '已过账'
                         ELSE gjp_state
                       END
                     WHERE id=? AND status='draft'""",
                    (user, self._now(), doc_id),
                )
            else:
                cur = con.execute(
                    "UPDATE documents SET status='confirmed', confirmed_by=?, confirmed_at=? WHERE id=? AND status='draft'",
                    (user, self._now(), doc_id),
                )
            if cur.rowcount != 1:
                latest = self.get_document(doc_id)
                if latest.get("status") == "confirmed":
                    return latest
                raise ValueError(f"单据状态不允许过账：{latest.get('status')}")
            lines = [
                dict(x)
                for x in con.execute(
                    "SELECT * FROM document_lines WHERE document_id=? ORDER BY id", (doc_id,)
                ).fetchall()
            ]
            wh = str(doc.get("warehouse") or "默认仓")
            if doc_type == "inbound" or doc_type == "sales_return" or doc_type == "other_in" or doc_type == "opening_stock":
                for ln in lines:
                    if not ln.get("product_id"):
                        continue
                    ln_wh = self._line_warehouse(ln, wh)
                    unit_cost = self._snapshot_line_cost_on_confirm(
                        con, ln, doc_type=doc_type, warehouse=ln_wh, direction="in"
                    )
                    self._move_stock(
                        con,
                        ln["product_id"],
                        ln.get("sku"),
                        ln_wh,
                        float(ln["qty"]),
                        doc,
                        unit_cost=unit_cost,
                    )
            elif doc_type == "outbound" or doc_type == "purchase_return" or doc_type == "other_out":
                for ln in lines:
                    if not ln.get("product_id"):
                        continue
                    ln_wh = self._line_warehouse(ln, wh)
                    unit_cost = self._snapshot_line_cost_on_confirm(
                        con, ln, doc_type=doc_type, warehouse=ln_wh, direction="out"
                    )
                    self._move_stock(
                        con,
                        ln["product_id"],
                        ln.get("sku"),
                        ln_wh,
                        -float(ln["qty"]),
                        doc,
                        unit_cost=unit_cost,
                    )
            elif doc_type == "stock_adjust":
                for ln in lines:
                    if not ln.get("product_id"):
                        continue
                    ln_wh = self._line_warehouse(ln, wh)
                    q = float(ln["qty"])
                    direction = "in" if q > 0 else "out"
                    unit_cost = self._snapshot_line_cost_on_confirm(
                        con, ln, doc_type=doc_type, warehouse=ln_wh, direction=direction
                    )
                    self._move_stock(
                        con,
                        ln["product_id"],
                        ln.get("sku"),
                        ln_wh,
                        q,
                        doc,
                        unit_cost=unit_cost,
                    )
            elif doc_type == "stock_transfer":
                wh_from = doc.get("warehouse") or "默认仓"
                wh_to = (doc.get("warehouse_to") or "").strip() or "默认仓"
                if wh_from == wh_to:
                    raise ValueError("移仓单出仓与入仓不能相同")
                for ln in lines:
                    if not ln.get("product_id"):
                        continue
                    q = float(ln["qty"])
                    ln_from = self._line_warehouse(ln, wh_from)
                    # 移仓：按出仓加权成本出、同成本入（入仓重算加权）
                    unit_cost = self._inventory_avg_cost(con, int(ln["product_id"]), ln_from)
                    if unit_cost <= 0:
                        unit_cost = self._product_cost(con, int(ln["product_id"]))
                    if float(ln.get("cost_price") or 0) <= 0 and unit_cost > 0:
                        self._write_line_cost(con, int(ln["id"]), unit_cost, abs(q))
                    self._move_stock(
                        con, ln["product_id"], ln.get("sku"), ln_from, -q, doc, unit_cost=unit_cost
                    )
                    self._move_stock(
                        con, ln["product_id"], ln.get("sku"), wh_to, q, doc, unit_cost=unit_cost
                    )
            elif doc_type == "stock_check":
                # 过账瞬间锁账面：以库存表为准，不信任客户端 book_qty
                for ln in lines:
                    if not ln.get("product_id"):
                        continue
                    actual = float(ln["qty"])
                    ln_wh = self._line_warehouse(ln, wh)
                    row = con.execute(
                        "SELECT qty FROM inventory WHERE product_id=? AND warehouse=?",
                        (int(ln["product_id"]), ln_wh),
                    ).fetchone()
                    book = float(row["qty"]) if row else 0.0
                    con.execute(
                        "UPDATE document_lines SET book_qty=? WHERE id=?",
                        (book, int(ln["id"])),
                    )
                    delta = actual - book
                    if abs(delta) < 1e-9:
                        continue
                    direction = "in" if delta > 0 else "out"
                    unit_cost = self._snapshot_line_cost_on_confirm(
                        con,
                        {**ln, "qty": abs(delta)},
                        doc_type=doc_type,
                        warehouse=ln_wh,
                        direction=direction,
                    )
                    self._move_stock(
                        con,
                        ln["product_id"],
                        ln.get("sku"),
                        ln_wh,
                        delta,
                        doc,
                        unit_cost=unit_cost,
                    )
            # 汇总单据成本 / 毛利（自建开单过账后必须非空路径）
            if doc_type in {
                "inbound",
                "outbound",
                "sales_return",
                "purchase_return",
                "other_in",
                "other_out",
                "stock_adjust",
                "stock_transfer",
                "stock_check",
                "opening_stock",
            }:
                self._refresh_document_cost_totals(con, doc_id)
        if doc_type in CASHFLOW_DOC_TYPES:
            amt = float(doc["total_amt"] or 0)
            if doc_type == "acct_adjust":
                self._nudge_cashflow("receipt" if amt >= 0 else "payment", abs(amt))
            elif doc_type in {"other_income", "pre_receipt"}:
                self._nudge_cashflow("receipt", amt)
            elif doc_type == "pre_payment":
                self._nudge_cashflow("payment", amt)
            else:
                self._nudge_cashflow(doc_type, amt)
        return self.get_document(doc_id)

    def void_document(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        doc = self.get_document(doc_id)
        if doc["status"] == "void":
            return doc
        # 订单：管家婆主流程无「已作废」——请用弃审 / 强制删除
        if doc.get("doc_type") in {"so", "po"}:
            raise ValueError(
                "订单没有「已作废」这一档。未转单请用「弃审」改回草稿再改；"
                "不要的单据用「强制删除」。若已转销售单/进货单，须先删掉那些正式单。"
            )
        was_confirmed = doc["status"] == "confirmed"
        if was_confirmed and doc["doc_type"] in {
            "inbound", "outbound", "sales_return", "purchase_return",
            "other_in", "other_out", "stock_adjust", "stock_transfer", "stock_check",
            "opening_stock",
        }:
            # 反冲库存（按行上已快照的 cost_price 回推加权，避免作废后均价漂）
            with self._conn() as con:
                for ln in doc["lines"]:
                    if not ln.get("product_id"):
                        continue
                    dt = doc["doc_type"]
                    doc_wh = doc.get("warehouse") or "默认仓"
                    unit_cost = float(ln.get("cost_price") or 0)
                    if dt == "stock_transfer":
                        wh_from = self._line_warehouse(ln, doc.get("warehouse") or "默认仓")
                        wh_to = (doc.get("warehouse_to") or "").strip() or "默认仓"
                        q = float(ln["qty"])
                        c = unit_cost or self._inventory_avg_cost(con, int(ln["product_id"]), wh_to)
                        self._move_stock(
                            con, ln["product_id"], ln.get("sku"), wh_to, -q, doc, note="void", unit_cost=c
                        )
                        self._move_stock(
                            con, ln["product_id"], ln.get("sku"), wh_from, q, doc, note="void", unit_cost=c
                        )
                        continue
                    ln_wh = self._line_warehouse(ln, doc_wh)
                    if dt == "stock_check":
                        delta = -(float(ln["qty"]) - float(ln.get("book_qty") or 0))
                        self._move_stock(
                            con,
                            ln["product_id"],
                            ln.get("sku"),
                            ln_wh,
                            delta,
                            doc,
                            note="void",
                            unit_cost=unit_cost or None,
                        )
                        continue
                    if dt in {"inbound", "sales_return", "other_in", "opening_stock"}:
                        delta = -float(ln["qty"])
                    elif dt == "stock_adjust":
                        delta = -float(ln["qty"])
                    else:
                        delta = float(ln["qty"])
                    self._move_stock(
                        con,
                        ln["product_id"],
                        ln.get("sku"),
                        ln_wh,
                        delta,
                        doc,
                        note="void",
                        unit_cost=unit_cost or None,
                    )
                con.execute(
                    "UPDATE documents SET status='void', remark=COALESCE(remark,'')||? WHERE id=?",
                    (f"\n[作废 by {user} {self._now()}]", doc_id),
                )
        else:
            with self._conn() as con:
                con.execute(
                    "UPDATE documents SET status='void', remark=COALESCE(remark,'')||? WHERE id=?",
                    (f"\n[作废 by {user} {self._now()}]", doc_id),
                )
        # 资金单：已过账再作废必须反冲（否则银行余额越作废越错）
        if was_confirmed and doc["doc_type"] in CASHFLOW_DOC_TYPES:
            amt = float(doc.get("total_amt") or 0)
            dt = doc["doc_type"]
            if dt == "acct_adjust":
                # 确认时：正数当收款；作废反向
                self._nudge_cashflow("payment" if amt >= 0 else "receipt", abs(amt))
            elif dt in {"other_income", "pre_receipt"}:
                self._nudge_cashflow("payment", amt)  # 反冲收款/预收
            elif dt == "receipt":
                self._nudge_cashflow("payment", amt)
            elif dt in {"payment", "pre_payment"}:
                self._nudge_cashflow("receipt", amt)
        return self.get_document(doc_id)

    def _product_cost(self, con: sqlite3.Connection, product_id: int) -> float:
        row = con.execute("SELECT cost FROM products WHERE id=?", (int(product_id),)).fetchone()
        return float(row["cost"] or 0) if row else 0.0

    def _inventory_avg_cost(
        self, con: sqlite3.Connection, product_id: int, warehouse: str
    ) -> float:
        wh = warehouse or "默认仓"
        row = con.execute(
            "SELECT avg_cost, qty FROM inventory WHERE product_id=? AND warehouse=?",
            (int(product_id), wh),
        ).fetchone()
        if not row:
            return 0.0
        avg = float(row["avg_cost"] or 0)
        if avg > 0:
            return avg
        return 0.0

    def _write_line_cost(
        self, con: sqlite3.Connection, line_id: int, unit_cost: float, qty: float
    ) -> None:
        c = round(float(unit_cost), 6)
        tot = round(c * abs(float(qty)), 4)
        con.execute(
            "UPDATE document_lines SET cost_price=?, cost_total=? WHERE id=?",
            (c, tot, int(line_id)),
        )

    def _refresh_document_cost_totals(self, con: sqlite3.Connection, doc_id: int) -> None:
        row = con.execute(
            """
            SELECT COALESCE(SUM(cost_total),0) AS ctot,
                   COALESCE(SUM(amount),0) AS amt
            FROM document_lines WHERE document_id=?
            """,
            (int(doc_id),),
        ).fetchone()
        ctot = float(row["ctot"] or 0)
        # 抬头金额以 documents.total_amt 为准（可能与行合计略有差异）
        head = con.execute(
            "SELECT total_amt FROM documents WHERE id=?", (int(doc_id),)
        ).fetchone()
        amt = float(head["total_amt"] or 0) if head else float(row["amt"] or 0)
        con.execute(
            "UPDATE documents SET cost_total=?, profit_amt=? WHERE id=?",
            (round(ctot, 4), round(amt - ctot, 4), int(doc_id)),
        )

    def estimate_sku_unit_cost(self, sku: str) -> float:
        """销退缺 CostTotal 时：取该 SKU 最近有成本的出库单价，否则商品档案成本。"""
        code = str(sku or "").strip()
        if not code:
            return 0.0
        with self._conn() as con:
            row = con.execute(
                """
                SELECT CASE WHEN l.qty != 0 THEN COALESCE(l.cost_total, 0) / l.qty ELSE 0 END AS uc
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type = 'outbound' AND d.status = 'confirmed'
                  AND l.sku = ? AND COALESCE(l.cost_total, 0) > 0
                ORDER BY d.doc_date DESC, d.id DESC
                LIMIT 1
                """,
                (code,),
            ).fetchone()
            if row and float(row["uc"] or 0) > 0:
                return float(row["uc"])
            p = con.execute(
                "SELECT cost FROM products WHERE sku=? LIMIT 1", (code,)
            ).fetchone()
            return float(p["cost"] or 0) if p else 0.0

    def estimate_return_line_cost(
        self, sku: str, *, qty: float = 0.0, amount: float = 0.0
    ) -> tuple[float, float]:
        """估算销退行成本。(cost_price, cost_total)

        优先：该 SKU 历史出库的成本/销售额比 × 本行退货金额（更接近管家婆概况冲回）；
        否则：最近出库单价 × 数量。
        """
        code = str(sku or "").strip()
        qty = float(qty or 0)
        amount = float(amount or 0)
        with self._conn() as con:
            w = con.execute(
                """
                SELECT COALESCE(SUM(l.amount),0) AS a, COALESCE(SUM(l.cost_total),0) AS c
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type='outbound' AND d.status='confirmed'
                  AND l.sku=? AND COALESCE(l.cost_total,0)>0
                """,
                (code,),
            ).fetchone()
            a, c = float(w["a"] or 0), float(w["c"] or 0)
            if amount > 0.005 and a > 0.005 and c > 0:
                ctot = round(amount * (c / a), 4)
                uc = round(ctot / qty, 6) if qty > 0 else ctot
                return uc, ctot
        uc = self.estimate_sku_unit_cost(code)
        return uc, round(uc * qty, 4) if qty > 0 else 0.0

    def backfill_sales_return_costs(
        self, *, date_from: str = "", date_to: str = "", force: bool = False
    ) -> dict[str, Any]:
        """给销退行回填估算成本，并刷新单据 cost_total。force=True 时覆盖已有成本。"""
        n_lines = 0
        n_docs = 0
        filled = 0.0
        with self._conn() as con:
            q = (
                "SELECT d.id AS doc_id, l.id AS line_id, l.sku, l.qty, l.amount, l.cost_total "
                "FROM documents d JOIN document_lines l ON l.document_id=d.id "
                "WHERE d.doc_type='sales_return' AND d.status='confirmed'"
            )
            args: list[Any] = []
            if not force:
                q += " AND COALESCE(l.cost_total,0) <= 0.0005"
            if date_from:
                q += " AND d.doc_date>=?"
                args.append(date_from)
            if date_to:
                q += " AND d.doc_date<=?"
                args.append(date_to)
            rows = con.execute(q, args).fetchall()
            touched: set[int] = set()
            for r in rows:
                uc, ctot = self.estimate_return_line_cost(
                    str(r["sku"] or ""),
                    qty=float(r["qty"] or 0),
                    amount=float(r["amount"] or 0),
                )
                if ctot <= 0:
                    continue
                con.execute(
                    "UPDATE document_lines SET cost_price=?, cost_total=? WHERE id=?",
                    (uc, ctot, int(r["line_id"])),
                )
                n_lines += 1
                filled += ctot
                touched.add(int(r["doc_id"]))
            for doc_id in touched:
                self._refresh_document_cost_totals(con, doc_id)
                n_docs += 1
        return {"ok": True, "lines": n_lines, "docs": n_docs, "cost_filled": round(filled, 2)}

    def _snapshot_line_cost_on_confirm(
        self,
        con: sqlite3.Connection,
        ln: dict[str, Any],
        *,
        doc_type: str,
        warehouse: str,
        direction: str,
    ) -> float:
        """过账瞬间写入行成本并返回用于加权的单价。

        - 出库：优先保留已有 cost_price（管家婆同步）；否则用仓加权 / 商品成本
        - 入库：优先行 cost_price，否则进货价 price，否则仓加权 / 商品成本
        - 销退入库：定案用「当前仓加权」（无则商品成本），不追原出库批次
        """
        pid = int(ln["product_id"])
        qty = abs(float(ln.get("qty") or 0))
        existing = float(ln.get("cost_price") or 0)
        avg = self._inventory_avg_cost(con, pid, warehouse)
        pcost = self._product_cost(con, pid)
        price = float(ln.get("price") or 0)

        if direction == "out":
            unit = existing if existing > 0 else (avg if avg > 0 else pcost)
        else:
            if doc_type == "sales_return":
                unit = avg if avg > 0 else (existing if existing > 0 else pcost)
            elif existing > 0:
                unit = existing
            elif price > 0 and doc_type in {"inbound", "other_in", "opening_stock", "stock_adjust", "stock_check"}:
                unit = price
            else:
                unit = avg if avg > 0 else pcost

        unit = float(unit or 0)
        # 出库/入库都把成本快照到行（已有正成本则保留数值但刷新 cost_total）
        if qty > 0 and (existing <= 0 or abs(float(ln.get("cost_total") or 0)) < 1e-9):
            if unit > 0 or doc_type in {"outbound", "purchase_return", "other_out", "sales_return"}:
                self._write_line_cost(con, int(ln["id"]), unit, qty)
        elif qty > 0 and existing > 0:
            # 同步来的成本价：只保证 cost_total = price×qty
            self._write_line_cost(con, int(ln["id"]), existing, qty)
            unit = existing
        return unit

    def _move_stock(
        self,
        con: sqlite3.Connection,
        product_id: int,
        sku: str | None,
        warehouse: str,
        qty_delta: float,
        doc: dict[str, Any],
        note: str = "",
        unit_cost: float | None = None,
    ) -> None:
        """移动库存并维护仓维度移动加权平均成本 avg_cost。

        入库(delta>0)：new_avg = (old_qty*old_avg + delta*unit_cost) / new_qty
        出库(delta<0)：数量减少，均价不变；数量归零则 avg_cost=0
        """
        wh = warehouse or "默认仓"
        pid = int(product_id)
        delta = float(qty_delta)
        con.execute(
            "INSERT OR IGNORE INTO inventory(product_id,warehouse,qty,avg_cost,updated_at) VALUES(?,?,?,?,?)",
            (pid, wh, 0, 0, self._now()),
        )
        row = con.execute(
            "SELECT qty, COALESCE(avg_cost,0) AS avg_cost FROM inventory WHERE product_id=? AND warehouse=?",
            (pid, wh),
        ).fetchone()
        old_qty = float(row["qty"] or 0) if row else 0.0
        old_avg = float(row["avg_cost"] or 0) if row else 0.0
        new_qty = old_qty + delta

        if new_qty < -0.0001 and note != "void":
            from .os_settings import allow_negative_stock_mode

            neg_mode = allow_negative_stock_mode(self)
            force_neg = bool(getattr(self, "_force_negative_stock", False))
            if neg_mode == "deny" or (neg_mode == "allow_prompt" and not force_neg):
                hint = ""
                try:
                    hint = "；" + self.stock_hint_for(pid, sku)
                except Exception:  # noqa: BLE001
                    hint = ""
                detail = f"库存不足：{(sku or product_id)} @ {wh} 过账后将为 {new_qty:g}{hint}"
                if neg_mode == "allow_prompt":
                    raise ValueError(f"NEED_CONFIRM:negative_stock:{detail}")
                raise ValueError(f"库存不足，无法过账：{(sku or product_id)} @ {wh} 过账后将为 {new_qty:g}{hint}")

        uc = float(unit_cost) if unit_cost is not None else 0.0
        if uc <= 0:
            uc = old_avg if old_avg > 0 else self._product_cost(con, pid)

        if abs(new_qty) <= 0.0001:
            new_avg = 0.0
            new_qty = 0.0
        elif delta > 0.0001:
            # 入库 / 作废出库回冲：加权
            new_avg = (old_qty * old_avg + delta * uc) / new_qty if new_qty else 0.0
            if new_avg < 0:
                new_avg = 0.0
        else:
            # 出库：均价保持；作废入库则按行成本从金额扣回
            if note == "void" and uc > 0 and old_qty > 0.0001:
                rem_amt = old_qty * old_avg - abs(delta) * uc
                new_avg = max(0.0, rem_amt / new_qty) if new_qty > 0.0001 else 0.0
            else:
                new_avg = old_avg if old_avg > 0 else uc

        con.execute(
            "UPDATE inventory SET qty=?, avg_cost=?, updated_at=? WHERE product_id=? AND warehouse=?",
            (new_qty, round(new_avg, 6), self._now(), pid, wh),
        )
        # 商品档成本：有加权则回写为参考成本（开单默认）
        if new_avg > 0:
            con.execute("UPDATE products SET cost=? WHERE id=?", (round(new_avg, 6), pid))
        con.execute(
            "INSERT INTO stock_moves(document_id,doc_no,product_id,sku,warehouse,qty_delta,created_at) VALUES(?,?,?,?,?,?,?)",
            (doc["id"], doc["doc_no"], pid, sku or "", wh, delta, self._now()),
        )

    def apply_gjp_header(
        self,
        doc_no: str,
        *,
        cost_total: float | None = None,
        fee_total: float | None = None,
        profit_amt: float | None = None,
        gjp_bill_id: str | None = None,
        gjp_state: str | None = None,
        salesperson: str | None = None,
        total_amt: float | None = None,
        total_qty: float | None = None,
    ) -> bool:
        """用管家婆列表/详情头字段回填（不删单据）。"""
        with self._conn() as con:
            row = con.execute("SELECT id FROM documents WHERE doc_no=?", (doc_no,)).fetchone()
            if not row:
                return False
            fields: list[str] = []
            vals: list[Any] = []
            for col, val in (
                ("cost_total", cost_total),
                ("fee_total", fee_total),
                ("profit_amt", profit_amt),
                ("gjp_bill_id", gjp_bill_id),
                ("gjp_state", gjp_state),
                ("salesperson", salesperson),
                ("total_amt", total_amt),
                ("total_qty", total_qty),
            ):
                if val is not None:
                    fields.append(f"{col}=?")
                    vals.append(val)
            if not fields:
                return True
            vals.append(doc_no)
            con.execute(f"UPDATE documents SET {', '.join(fields)} WHERE doc_no=?", vals)
            return True

    def replace_document_lines(
        self,
        doc_no: str,
        lines: list[dict[str, Any]],
        *,
        allow_confirmed: bool = False,
    ) -> dict[str, Any]:
        """整单替换明细（吸收管家婆详情 GoodsList）。

        本地手改：已过账单禁止改行（防账实分叉）。
        管家婆吸收：allow_confirmed=True，或当前无明细时允许首填。
        """
        with self._conn() as con:
            doc = con.execute("SELECT id, status, doc_type FROM documents WHERE doc_no=?", (doc_no,)).fetchone()
            if not doc:
                raise KeyError(f"单据不存在: {doc_no}")
            if str(doc["status"] or "") == "void":
                raise ValueError("已作废单据不能改明细")
            doc_id = int(doc["id"])
            doc_type = str(doc["doc_type"] or "")
            line_n = con.execute(
                "SELECT COUNT(*) AS c FROM document_lines WHERE document_id=?", (doc_id,)
            ).fetchone()["c"]
            if (
                str(doc["status"] or "") == "confirmed"
                and not allow_confirmed
                and int(line_n or 0) > 0
            ):
                raise ValueError("已过账单据不能直接改明细；请先作废反冲后再重录，或走红冲")
        prepared: list[dict[str, Any]] = []
        for ln in lines:
            qty = float(ln.get("qty") or 0)
            # 盘点单实盘数量允许 0（盘到没有了）；库存调整单数量可正可负（正入负出，0 丢弃）；其余单据 0 / 负数的行丢弃
            if doc_type == "stock_adjust":
                if abs(qty) < 1e-12:
                    continue
            elif qty < 0 or (qty == 0 and doc_type != "stock_check"):
                continue
            price = float(ln.get("price") or 0)
            discount = float(ln.get("discount") if ln.get("discount") is not None else 1)
            if discount > 1.0 and discount <= 100.0:
                discount = discount / 100.0
            if discount < 0:
                discount = 0.0
            if discount > 1.0:
                discount = 1.0
            dprice = float(
                ln.get("discount_price") if ln.get("discount_price") is not None else price * discount
            )
            amt = float(ln.get("amount") if ln.get("amount") is not None else qty * dprice)
            is_gift = 1 if ln.get("is_gift") in (1, True, "1", "true", "True", "是", "Y", "y") else 0
            if is_gift:
                amt = 0.0
            cprice = float(ln.get("cost_price") or 0)
            ctot = float(ln.get("cost_total") if ln.get("cost_total") is not None else qty * cprice)
            pname = str(ln.get("product_name") or ln.get("name") or "").strip() or "商品"
            sku = str(ln.get("sku") or pname).strip()
            unit_raw = str(ln.get("unit") or "PCS")
            # 正式库存单：改单/替换明细时换算辅助单位→基本单位；订单保留成交单位
            if doc_type not in CASH_DOC_TYPES and doc_type not in ORDER_KEEP_UNIT_TYPES:
                qty_in = qty
                qty_n, unit_n, price_n, tag = self._normalize_qty_to_base(sku, unit_raw, qty, amt if not is_gift else qty * dprice)
                if tag:
                    ratio = qty_n / qty_in if abs(qty_in) > 1e-12 else 1
                    qty = qty_n
                    unit_raw = unit_n
                    dprice = price_n
                    price = price_n
                    cprice = cprice / ratio if abs(ratio) > 1e-12 and abs(ratio - 1) > 1e-12 else cprice
                    ctot = qty * cprice
                    amt = 0.0 if is_gift else qty * dprice
            pid = self.upsert_product(
                sku, pname, unit_raw, cost=cprice or 0, price=dprice or price or 0
            )
            prepared.append(
                {
                    "product_id": pid,
                    "sku": sku,
                    "product_name": pname,
                    "unit": unit_raw,
                    "qty": qty,
                    "book_qty": float(ln.get("book_qty") or 0),
                    "price": price,
                    "discount": discount,
                    "discount_price": dprice,
                    "amount": amt,
                    "cost_price": cprice,
                    "cost_total": ctot,
                    "ref_doc_no": str(ln.get("ref_doc_no") or "") or None,
                    "note": str(ln.get("note") or ""),
                    "warehouse": str(ln.get("warehouse") or "").strip() or None,
                    "is_gift": is_gift,
                }
            )
        with self._conn() as con:
            st = con.execute("SELECT status, warehouse FROM documents WHERE id=?", (doc_id,)).fetchone()
            if not st:
                raise KeyError(f"单据不存在: {doc_no}")
            if str(st["status"] or "") == "void":
                raise ValueError("已作废单据不能改明细")
            line_n = con.execute(
                "SELECT COUNT(*) AS c FROM document_lines WHERE document_id=?", (doc_id,)
            ).fetchone()["c"]
            if (
                str(st["status"] or "") == "confirmed"
                and not allow_confirmed
                and int(line_n or 0) > 0
            ):
                raise ValueError("已过账单据不能直接改明细")
            doc_wh = str(st["warehouse"] or "默认仓")
            con.execute("DELETE FROM document_lines WHERE document_id=?", (doc_id,))
            total_qty = sum(x["qty"] for x in prepared)
            total_amt = sum(x["amount"] for x in prepared)
            cost_total = sum(x["cost_total"] for x in prepared)
            for ln in prepared:
                ln_wh = self._line_warehouse(ln, doc_wh)
                con.execute(
                    """INSERT INTO document_lines(
                        document_id,product_id,sku,product_name,unit,qty,book_qty,price,discount,discount_price,
                        amount,cost_price,cost_total,ref_doc_no,note,warehouse,is_gift
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        doc_id,
                        ln["product_id"],
                        ln["sku"],
                        ln["product_name"],
                        ln["unit"],
                        ln["qty"],
                        float(ln.get("book_qty") or 0),
                        ln["price"],
                        ln["discount"],
                        ln["discount_price"],
                        ln["amount"],
                        ln["cost_price"],
                        ln["cost_total"],
                        ln["ref_doc_no"],
                        ln["note"],
                        ln_wh,
                        int(ln.get("is_gift") or 0),
                    ),
                )
            con.execute(
                "UPDATE documents SET total_qty=?, total_amt=?, cost_total=?, profit_amt=? WHERE id=?",
                (total_qty, total_amt, cost_total, total_amt - cost_total, doc_id),
            )
        return self.get_document(doc_id)

    def update_draft_document(
        self,
        doc_id: int,
        *,
        partner_name: str | None = None,
        doc_date: str | None = None,
        warehouse: str | None = None,
        warehouse_to: str | None = None,
        remark: str | None = None,
        lines: list[dict[str, Any]] | None = None,
        total_amt_override: float | None = None,
        user: str = "",
        logistics_name: str | None = None,
        waybill_no: str | None = None,
    ) -> dict[str, Any]:
        """草稿改单：改抬头 + 整单换明细；已过账/作废拒绝。"""
        doc = self.get_document(doc_id)
        if doc.get("status") != "draft":
            raise ValueError(f"仅草稿可改单（当前：{doc.get('status')}）")
        doc_type = str(doc.get("doc_type") or "")
        cash_types = CASH_DOC_TYPES

        pname = partner_name if partner_name is not None else str(doc.get("partner_name") or "")
        partner_id = doc.get("partner_id")
        if partner_name is not None:
            if pname.strip():
                kind = "supplier" if doc_type in {"po", "inbound", "purchase_return", "payment"} else "customer"
                if doc_type in cash_types or doc_type in {
                    "other_in", "other_out", "stock_transfer", "stock_check", "stock_adjust",
                }:
                    kind = "both"
                if doc_type == "sales_return":
                    kind = "customer"
                if doc_type == "purchase_return":
                    kind = "supplier"
                partner_id = self.upsert_partner(pname.strip(), kind=kind)
            else:
                partner_id = None

        wh = warehouse if warehouse is not None else str(doc.get("warehouse") or "默认仓")
        wh = (wh or "").strip() or "默认仓"
        wh_to = warehouse_to if warehouse_to is not None else (doc.get("warehouse_to") or "")
        new_date = doc_date if doc_date is not None else str(doc.get("doc_date") or date.today().isoformat())
        new_remark = remark if remark is not None else str(doc.get("remark") or "")
        new_logistics = (
            (logistics_name or "").strip()
            if logistics_name is not None
            else str(doc.get("logistics_name") or "")
        )
        new_waybill = (
            (waybill_no or "").strip()
            if waybill_no is not None
            else str(doc.get("waybill_no") or "")
        )
        if user:
            tag = f"[改单 by {user} {self._now()}]"
            if tag not in new_remark:
                new_remark = f"{new_remark}\n{tag}".strip() if new_remark else tag

        with self._conn() as con:
            cur = con.execute(
                """
                UPDATE documents SET partner_id=?, partner_name=?, doc_date=?, warehouse=?, warehouse_to=?,
                  remark=?, logistics_name=?, waybill_no=?
                WHERE id=? AND status='draft'
                """,
                (
                    partner_id,
                    pname.strip(),
                    new_date,
                    wh,
                    (str(wh_to).strip() or None),
                    new_remark,
                    new_logistics or None,
                    new_waybill or None,
                    int(doc_id),
                ),
            )
            if cur.rowcount != 1:
                raise ValueError("单据状态已变，无法改单")

        if lines is not None:
            prepared: list[dict[str, Any]] = []
            for ln in lines:
                if not isinstance(ln, dict):
                    continue
                qty = float(ln.get("qty") or 0)
                if doc_type == "stock_adjust":
                    if abs(qty) < 1e-12:
                        continue
                elif doc_type == "stock_check":
                    if qty < 0:
                        raise ValueError(f"实盘数量不能为负数（{ln.get('sku') or ln.get('product_name') or ''}）")
                elif doc_type not in cash_types and qty <= 0:
                    raise ValueError(f"明细数量必须大于 0（{ln.get('sku') or ln.get('product_name') or ''}）")
                price = float(ln.get("price") or 0)
                name = str(ln.get("product_name") or ln.get("name") or "").strip()
                sku = str(ln.get("sku") or name).strip()
                if not name and doc_type not in cash_types:
                    continue
                prepared.append(
                    {
                        "sku": sku or name,
                        "product_name": name or sku,
                        "unit": str(ln.get("unit") or "PCS"),
                        "qty": qty if doc_type != "stock_adjust" else qty,
                        "book_qty": float(ln.get("book_qty") or 0),
                        "price": price,
                        "amount": float(ln.get("amount") if ln.get("amount") is not None else qty * price),
                        "discount": float(ln.get("discount") if ln.get("discount") is not None else 1),
                        "discount_price": ln.get("discount_price"),
                        "cost_price": float(ln.get("cost_price") or 0),
                        "cost_total": ln.get("cost_total"),
                        "ref_doc_no": ln.get("ref_doc_no"),
                        "note": str(ln.get("note") or ""),
                        "warehouse": str(ln.get("warehouse") or "").strip() or wh,
                        "is_gift": 1 if ln.get("is_gift") in (1, True, "1", "true", "True", "是", "Y", "y") else 0,
                    }
                )
            if not prepared and doc_type not in cash_types:
                raise ValueError("改单后至少需要一行有效明细")
            if prepared:
                self.replace_document_lines(str(doc["doc_no"]), prepared)
        elif total_amt_override is not None and doc_type in cash_types:
            amt = float(total_amt_override)
            with self._conn() as con:
                con.execute(
                    "UPDATE documents SET total_amt=?, total_qty=1 WHERE id=? AND status='draft'",
                    (amt, int(doc_id)),
                )
                # 同步唯一明细金额
                rows = con.execute(
                    "SELECT id FROM document_lines WHERE document_id=? ORDER BY id",
                    (int(doc_id),),
                ).fetchall()
                if rows:
                    con.execute(
                        "UPDATE document_lines SET qty=1, price=?, amount=? WHERE id=?",
                        (amt, amt, int(rows[0]["id"])),
                    )
                else:
                    con.execute(
                        """INSERT INTO document_lines(
                            document_id,product_id,sku,product_name,unit,qty,book_qty,price,amount,note,warehouse
                        ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (int(doc_id), None, "CASH", "款项", "笔", 1, 0, amt, amt, "", wh),
                    )
        return self.get_document(doc_id)

    def order_converted_qty(self, order_no: str, *, target_type: str) -> dict[str, float]:
        """按货号汇总：该订单已转出的已过账正式单数量。

        关联来源（管家婆）：
        1) 正式单表头 ref_doc_no = 订单号（本地转单写入）
        2) 正式单明细行 ref_doc_no = OBillNO（吸收管家婆详情时常在行上）
        """
        order_no = str(order_no or "").strip()
        if not order_no:
            return {}
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT COALESCE(NULLIF(TRIM(l.sku), ''), l.product_name) AS k,
                       SUM(l.qty) AS q, SUM(l.amount) AS a
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE d.doc_type = ?
                  AND d.status = 'confirmed'
                  AND IFNULL(TRIM(d.gjp_state),'') != '红冲单'
                  AND IFNULL(d.remark,'') NOT LIKE '红冲原单：%'
                  AND (
                    IFNULL(d.ref_doc_no, '') = ?
                    OR IFNULL(l.ref_doc_no, '') = ?
                  )
                GROUP BY k
                """,
                (target_type, order_no, order_no),
            ).fetchall()
            ordered = con.execute(
                """
                SELECT COALESCE(NULLIF(TRIM(l.sku), ''), l.product_name) AS k,
                       SUM(l.qty) AS q, SUM(l.amount) AS a
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE d.doc_no=? AND d.doc_type IN ('so','po')
                GROUP BY k
                """,
                (order_no,),
            ).fetchall()
        order_by_key = {
            str(r["k"]): (float(r["q"] or 0), float(r["a"] or 0))
            for r in ordered
        }
        out: dict[str, float] = {}
        for r in rows:
            key = str(r["k"])
            child_qty = float(r["q"] or 0)
            child_amt = float(r["a"] or 0)
            if child_qty <= 1e-9:
                continue
            order_qty, order_amt = order_by_key.get(key, (0.0, 0.0))
            # 管家婆历史多单位脏标：订单记盘/箱数，正式单记基本件数，
            # 但单位文字仍相同。只归一极端倍率，普通超收继续暴露。
            if (
                order_qty > 1e-9
                and order_amt > 1e-9
                and child_qty / order_qty >= 100
                and 0 < child_amt / order_amt <= 10
            ):
                child_qty = order_qty * child_amt / order_amt
            out[key] = child_qty
        return out

    def compute_order_exec_state(self, doc: dict[str, Any]) -> str:
        """根据已转数量计算订单展示态：草稿 / 已过账 / 部分调用 / 已完成。"""
        if doc.get("status") == "void":
            return "已作废"
        if doc.get("status") != "confirmed":
            return "草稿"
        if doc.get("doc_type") not in {"so", "po"}:
            return "已过账"
        target = "outbound" if doc["doc_type"] == "so" else "inbound"
        already = self.order_converted_qty(str(doc.get("doc_no") or ""), target_type=target)
        converted_any = False
        all_done = True
        lines = doc.get("lines") or []
        if not lines:
            # 无明细时尊重管家婆原态（若有），否则已过账
            gs = str(doc.get("gjp_state") or "").strip()
            if gs in {"部分调用", "已完成", "全部调用", "已过账"}:
                return "已完成" if gs == "全部调用" else gs
            return "已过账"
        for ln in lines:
            key = str(ln.get("sku") or ln.get("product_name") or "").strip()
            qty = float(ln.get("qty") or 0)
            done = float(already.get(key) or 0)
            if done > 1e-9:
                converted_any = True
            if qty - done > 1e-9:
                all_done = False
        if all_done and converted_any:
            return "已完成"
        if converted_any:
            return "部分调用"
        return "已过账"

    def refresh_order_exec_state(self, doc_id: int) -> dict[str, Any]:
        """重算并写回单张订单的 gjp_state。"""
        doc = self.get_document(doc_id)
        if doc.get("doc_type") not in {"so", "po"}:
            return doc
        state = self.compute_order_exec_state(doc)
        if doc.get("status") == "void":
            return doc
        with self._conn() as con:
            if doc.get("status") == "draft":
                con.execute(
                    "UPDATE documents SET gjp_state=? WHERE id=?",
                    ("草稿", doc_id),
                )
            else:
                con.execute(
                    "UPDATE documents SET gjp_state=? WHERE id=?",
                    (state, doc_id),
                )
        return self.get_document(doc_id)

    def refresh_all_order_exec_states(self, *, limit: int = 50000) -> dict[str, Any]:
        """批量：回填正式单表头关联 + 重算全部销售/进货订单执行态。"""
        backfilled = 0
        refreshed = 0
        with self._conn() as con:
            # 行上有 OBillNO、表头为空 → 回填表头（取出现最多的关联单号）
            rows = con.execute(
                """
                SELECT d.id AS doc_id,
                       (
                         SELECT l.ref_doc_no FROM document_lines l
                         WHERE l.document_id = d.id AND IFNULL(TRIM(l.ref_doc_no),'') != ''
                         GROUP BY l.ref_doc_no
                         ORDER BY SUM(l.qty) DESC
                         LIMIT 1
                       ) AS obill
                FROM documents d
                WHERE d.doc_type IN ('outbound', 'inbound')
                  AND IFNULL(TRIM(d.ref_doc_no), '') = ''
                  AND d.status != 'void'
                """
            ).fetchall()
            for r in rows:
                obill = str(r["obill"] or "").strip()
                if not obill:
                    continue
                con.execute(
                    "UPDATE documents SET ref_doc_no=? WHERE id=? AND IFNULL(TRIM(ref_doc_no),'')=''",
                    (obill, int(r["doc_id"])),
                )
                backfilled += 1
            order_ids = [
                int(x["id"])
                for x in con.execute(
                    "SELECT id FROM documents WHERE doc_type IN ('so','po') AND status!='void' ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            ]
        for oid in order_ids:
            self.refresh_order_exec_state(oid)
            refreshed += 1
        return {"ok": True, "ref_backfilled": backfilled, "orders_refreshed": refreshed}

    def convert_order_to_bill(
        self,
        doc_id: int,
        *,
        user: str = "",
        convert_qtys: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """销售订单→销售单 / 进货订单→进货单。

        convert_qtys: {货号或品名: 本次数量}；缺省则转出全部剩余。
        转出后订单：仍有剩余→部分调用；全部转完→已完成。
        """
        src = self.get_document(doc_id)
        mapping = {"so": "outbound", "po": "inbound"}
        target = mapping.get(src["doc_type"])
        if not target:
            raise ValueError("仅销售订单/进货订单可转换")
        if src.get("status") == "void":
            raise ValueError("已作废订单不能转换")
        if src.get("status") != "confirmed":
            raise ValueError("请先过账订单（草稿不能直接转进货单/销售单，须核对后再转）")
        if not src.get("lines"):
            raise ValueError("无明细，无法转换（请先同步管家婆详情或手工录入明细）")
        if str(src.get("gjp_state") or "") in {"已完成", "全部调用"}:
            raise ValueError("订单已全部转出，勿重复转换")

        order_no = str(src.get("doc_no") or "")
        already = self.order_converted_qty(order_no, target_type=target)
        qty_map = {str(k).strip(): float(v) for k, v in (convert_qtys or {}).items() if str(k).strip()}
        lines = []
        for ln in src["lines"]:
            disc = ln.get("discount")
            try:
                disc_f = float(disc) if disc is not None else 1.0
            except (TypeError, ValueError):
                disc_f = 1.0
            price = float(ln.get("price") or 0)
            dprice = ln.get("discount_price")
            dprice = float(dprice) if dprice is not None else price * disc_f
            qty = float(ln.get("qty") or 0)
            key = str(ln.get("sku") or ln.get("product_name") or "").strip()
            remain = qty - float(already.get(key) or 0)
            if remain <= 1e-9:
                continue
            if qty_map:
                # 允许用 sku 或品名指定本次数量
                want = qty_map.get(key)
                if want is None and ln.get("sku"):
                    want = qty_map.get(str(ln.get("sku")).strip())
                if want is None and ln.get("product_name"):
                    want = qty_map.get(str(ln.get("product_name")).strip())
                if want is None:
                    continue
                take = min(remain, max(0.0, float(want)))
            else:
                take = remain
            if take <= 1e-9:
                continue
            amt = take * dprice
            lines.append(
                {
                    "sku": ln.get("sku"),
                    "product_name": ln.get("product_name"),
                    "unit": ln.get("unit") or "PCS",
                    "qty": take,
                    "price": dprice,
                    "amount": amt,
                    "note": ln.get("note") or "",
                    "ref_doc_no": order_no,
                    "warehouse": ln.get("warehouse") or src.get("warehouse") or "默认仓",
                }
            )
        if not lines:
            raise ValueError("没有可转数量（请检查本次数量是否大于0，且未超出剩余）")

        if src["doc_type"] == "po":
            link_remark = f"关联进货订单：{order_no}"
            btn_label = "进货订单转进货单"
        else:
            link_remark = f"关联销售订单：{order_no}"
            btn_label = "销售订单转销售单"
        old_remark = str(src.get("remark") or "").strip()
        # 去掉历史「已转」尾注，避免无限叠加
        remark = f"{link_remark}" + (f"；{old_remark}" if old_remark and "关联" not in old_remark[:20] else "")

        new_doc = self.create_document(
            target,
            partner_name=str(src.get("partner_name") or ""),
            doc_date=str(src.get("doc_date") or date.today().isoformat()),
            warehouse=str(src.get("warehouse") or "默认仓"),
            remark=remark,
            created_by=user or str(src.get("salesperson") or src.get("created_by") or btn_label),
            lines=lines,
            ref_doc_no=order_no,
        )
        try:
            confirmed = self.confirm_document(int(new_doc["id"]), user=user or "转换")
        except Exception:
            try:
                self.void_document(int(new_doc["id"]), user=user or "转换失败回滚")
            except Exception:  # noqa: BLE001
                pass
            raise

        # 更新订单执行状态（部分调用 / 已完成）
        refreshed = self.refresh_order_exec_state(doc_id)
        with self._conn() as con:
            con.execute(
                "UPDATE documents SET remark=COALESCE(remark,'')||? WHERE id=?",
                (f"\n[已转 {confirmed['doc_no']} @ {self._now()}]", doc_id),
            )
        confirmed["source_order_state"] = refreshed.get("gjp_state")
        return confirmed

    def force_complete_order(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """强制完成：订单标为已完成，不再允许转单（剩余数量作废意向）。"""
        src = self.get_document(doc_id)
        if src.get("doc_type") not in {"so", "po"}:
            raise ValueError("仅销售订单/进货订单可强制完成")
        if src.get("status") == "void":
            raise ValueError("已作废订单不能强制完成")
        if str(src.get("gjp_state") or "") in {"已完成", "全部调用"}:
            return src
        with self._conn() as con:
            con.execute(
                "UPDATE documents SET gjp_state=?, remark=COALESCE(remark,'')||? WHERE id=?",
                (
                    "已完成",
                    f"\n[强制完成 @ {self._now()} by {user or ''}]",
                    doc_id,
                ),
            )
        return self.get_document(doc_id)

    def copy_document(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """复制单据 → 新草稿（不带原单号关联，备注注明来源）。"""
        src = self.get_document(doc_id)
        lines = []
        for ln in src.get("lines") or []:
            lines.append(
                {
                    "sku": ln.get("sku"),
                    "product_name": ln.get("product_name"),
                    "unit": ln.get("unit") or "PCS",
                    "qty": float(ln.get("qty") or 0),
                    "price": float(ln.get("price") or 0),
                    "amount": float(ln.get("amount") or 0),
                    "note": ln.get("note") or "",
                    "warehouse": ln.get("warehouse") or src.get("warehouse") or "默认仓",
                    "book_qty": float(ln.get("book_qty") or 0),
                }
            )
        old_remark = str(src.get("remark") or "").strip()
        remark = f"复制自 {src.get('doc_no') or doc_id}"
        if old_remark:
            remark = f"{remark}；{old_remark}"
        return self.create_document(
            str(src["doc_type"]),
            partner_name=str(src.get("partner_name") or ""),
            doc_date=date.today().isoformat(),
            warehouse=str(src.get("warehouse") or "默认仓"),
            warehouse_to=str(src.get("warehouse_to") or ""),
            remark=remark,
            created_by=user or str(src.get("created_by") or ""),
            lines=lines,
        )

    def order_child_bills(self, order_no: str, *, include_void: bool = False) -> list[dict[str, Any]]:
        """订单转出的「房子」：销售单/进货单/退货单（按表头或行 ref 关联）。"""
        order_no = str(order_no or "").strip()
        if not order_no:
            return []
        types = ("outbound", "inbound", "sales_return", "purchase_return")
        with self._conn() as con:
            void_sql = "" if include_void else "AND d.status!='void'"
            rows = con.execute(
                f"""
                SELECT DISTINCT d.id, d.doc_no, d.doc_type, d.status, d.total_qty, d.total_amt
                FROM documents d
                LEFT JOIN document_lines l ON l.document_id = d.id
                WHERE d.doc_type IN ({",".join("?" for _ in types)})
                  {void_sql}
                  AND (IFNULL(d.ref_doc_no,'') = ? OR IFNULL(l.ref_doc_no,'') = ?)
                ORDER BY d.id
                """,
                (*types, order_no, order_no),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            dt = str(d.get("doc_type") or "")
            d["type_label"] = DOC_TYPE_SHORT.get(dt) or DOC_TYPES.get(dt, dt)
            out.append(d)
        return out

    def find_doc_by_no(self, doc_no: str) -> dict[str, Any] | None:
        no = str(doc_no or "").strip()
        if not no:
            return None
        with self._conn() as con:
            row = con.execute(
                "SELECT id, doc_no, doc_type, status, partner_name, total_amt, doc_date "
                "FROM documents WHERE doc_no=? LIMIT 1",
                (no,),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        dt = str(d.get("doc_type") or "")
        d["type_label"] = DOC_TYPE_SHORT.get(dt) or DOC_TYPES.get(dt, dt)
        return d

    def doc_link_query(self, doc_id: int) -> dict[str, Any]:
        """单据联查：上游订单 + 下游正式单 + 同号引用（对齐管家婆联查）。"""
        src = self.get_document(doc_id)
        dtype = str(src.get("doc_type") or "")
        links: list[dict[str, Any]] = []
        seen: set[int] = set()

        def _add(row: dict[str, Any] | None, *, rel: str) -> None:
            if not row or not row.get("id"):
                return
            iid = int(row["id"])
            if iid == int(doc_id) or iid in seen:
                return
            seen.add(iid)
            links.append(
                {
                    "id": iid,
                    "doc_no": str(row.get("doc_no") or ""),
                    "doc_type": str(row.get("doc_type") or ""),
                    "type_label": str(row.get("type_label") or row.get("doc_type") or ""),
                    "status": str(row.get("status") or ""),
                    "partner_name": str(row.get("partner_name") or ""),
                    "total_amt": float(row.get("total_amt") or 0),
                    "doc_date": str(row.get("doc_date") or ""),
                    "relation": rel,
                }
            )

        if dtype in {"so", "po"}:
            for c in src.get("child_bills") or []:
                _add(c, rel="下游正式单")
        else:
            # 上游：表头/行 ref_doc_no
            nos: list[str] = []
            head_ref = str(src.get("ref_doc_no") or "").strip()
            if head_ref:
                nos.append(head_ref)
            for ln in src.get("lines") or []:
                n = str(ln.get("ref_doc_no") or "").strip()
                if n and n not in nos:
                    nos.append(n)
            for no in nos:
                hit = self.find_doc_by_no(no)
                _add(hit, rel="上游订单/来源")
            # 若本身是正式单，也可看同订单其他兄弟单
            for no in nos:
                for c in self.order_child_bills(no):
                    _add(c, rel="同订单关联单")

        return {
            "ok": True,
            "doc_id": int(doc_id),
            "doc_no": str(src.get("doc_no") or ""),
            "doc_type": dtype,
            "type_label": str(src.get("type_label") or dtype),
            "links": links,
            "count": len(links),
        }

    def sku_stock_snapshot(self, sku: str, *, warehouse: str = "") -> dict[str, Any]:
        """开单快速查库存：货号 → 实际/占用/可用（可按仓）。"""
        sku_s = str(sku or "").strip()
        if not sku_s:
            return {"ok": False, "error": "需要货号"}
        wh = str(warehouse or "").strip()
        rows = [r for r in self.inventory_rows() if str(r.get("sku") or "").strip() == sku_s]
        if wh:
            rows_wh = [r for r in rows if str(r.get("warehouse") or "") == wh]
            # 指定仓无行时仍回全仓合计，并标注
            use = rows_wh if rows_wh else rows
            scoped = "warehouse" if rows_wh else "all"
        else:
            use = rows
            scoped = "all"
        stock = sum(float(r.get("stock_qty") or 0) for r in use)
        reserved = sum(float(r.get("reserved_qty") or 0) for r in use)
        available = sum(float(r.get("available_qty") or 0) for r in use)
        by_wh = [
            {
                "warehouse": r.get("warehouse") or "",
                "stock_qty": float(r.get("stock_qty") or 0),
                "reserved_qty": float(r.get("reserved_qty") or 0),
                "available_qty": float(r.get("available_qty") or 0),
            }
            for r in rows
        ]
        name = (use[0].get("name") if use else "") or (rows[0].get("name") if rows else "")
        return {
            "ok": True,
            "found": bool(rows),
            "sku": sku_s,
            "name": name or "",
            "warehouse": wh,
            "scope": scoped,
            "stock_qty": round(stock, 4),
            "reserved_qty": round(reserved, 4),
            "available_qty": round(available, 4),
            "by_warehouse": by_wh,
        }

    def sku_stock_history(
        self,
        sku: str,
        *,
        warehouse: str = "",
        start_date: str = "",
        end_date: str = "",
        limit: int = 500,
    ) -> dict[str, Any]:
        """SKU出入库历史明细（对齐管家婆图2）。

        返回：
        - summary: 期初/入库/出库/期末
        - rows: 明细行（业务日期/业务类型/单据/数量变化等）
        """
        sku_s = str(sku or "").strip()
        if not sku_s:
            return {"ok": False, "error": "需要货号"}
        wh = str(warehouse or "").strip()

        # 获取商品信息
        with self._conn() as con:
            prod = con.execute(
                "SELECT id, sku, name, unit, cost FROM products WHERE sku=? LIMIT 1",
                (sku_s,),
            ).fetchone()
        if not prod:
            return {"ok": False, "error": f"商品 {sku_s} 不存在"}
        product_id = int(prod["id"])
        product_name = str(prod["name"] or "")
        unit = str(prod["unit"] or "PCS")
        cost = float(prod["cost"] or 0)

        # 构建查询条件
        wh_clause = ""
        wh_params: list[Any] = []
        if wh:
            wh_clause = " AND (COALESCE(NULLIF(TRIM(l.warehouse), ''), NULLIF(TRIM(d.warehouse), ''), '默认仓') = ?)"
            wh_params.append(wh)

        date_clause = ""
        date_params: list[Any] = []
        if start_date:
            date_clause += " AND d.doc_date >= ?"
            date_params.append(start_date)
        if end_date:
            date_clause += " AND d.doc_date <= ?"
            date_params.append(end_date)

        # 查询所有影响库存的单据（已过账的出入库类单据）
        with self._conn() as con:
            rows = con.execute(
                f"""
                SELECT d.id, d.doc_no, d.doc_type, d.doc_date, d.status,
                       d.partner_name, d.confirmed_at, d.confirmed_by,
                       l.qty, l.unit AS line_unit,
                       COALESCE(NULLIF(TRIM(l.warehouse), ''), NULLIF(TRIM(d.warehouse), ''), '默认仓') AS wh,
                       d.remark
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                WHERE l.product_id = ?
                  AND d.status = 'confirmed'
                  AND d.doc_type IN ('inbound', 'outbound', 'sales_return', 'purchase_return',
                                     'other_in', 'other_out', 'stock_transfer', 'stock_adjust',
                                     'opening_stock')
                  {wh_clause}
                  {date_clause}
                ORDER BY d.doc_date ASC, d.id ASC
                LIMIT ?
                """,
                [product_id] + wh_params + date_params + [limit],
            ).fetchall()

        # 业务类型映射（对齐管家婆）
        biz_type_map = {
            "inbound": ("入库", "进货单"),
            "outbound": ("出库", "销售单"),
            "sales_return": ("入库", "销售退货单"),
            "purchase_return": ("出库", "进货退货单"),
            "other_in": ("入库", "其他入库单"),
            "other_out": ("出库", "其他出库单"),
            "stock_transfer": ("移仓", "移仓单"),
            "stock_adjust": ("调整", "库存调整单"),
            "opening_stock": ("入库", "期初库存单"),
        }

        # 计算期初库存（查询开始日期之前的累计）
        opening_qty = 0.0
        if start_date:
            with self._conn() as con:
                prev = con.execute(
                    f"""
                    SELECT COALESCE(SUM(
                        CASE
                            WHEN d.doc_type IN ('inbound', 'sales_return', 'other_in', 'opening_stock') THEN l.qty
                            WHEN d.doc_type IN ('outbound', 'purchase_return', 'other_out') THEN -l.qty
                            ELSE 0
                        END
                    ), 0) AS total
                    FROM document_lines l
                    JOIN documents d ON d.id = l.document_id
                    WHERE l.product_id = ?
                      AND d.status = 'confirmed'
                      AND d.doc_date < ?
                      {wh_clause}
                    """,
                    [product_id, start_date] + wh_params,
                ).fetchone()
            opening_qty = float(prev["total"] or 0) if prev else 0.0
        else:
            # 无期初，从0开始
            opening_qty = 0.0

        # 构建明细行
        history_rows: list[dict[str, Any]] = []
        running_qty = opening_qty
        total_in = 0.0
        total_out = 0.0

        for r in rows:
            doc_type = str(r["doc_type"] or "")
            qty = float(r["qty"] or 0)
            biz_type, doc_name = biz_type_map.get(doc_type, ("其他", doc_type))

            # 计算出入库方向
            if doc_type in ("inbound", "sales_return", "other_in", "opening_stock"):
                qty_in = qty
                qty_out = 0.0
                total_in += qty
            elif doc_type in ("outbound", "purchase_return", "other_out"):
                qty_in = 0.0
                qty_out = qty
                total_out += qty
            else:
                qty_in = 0.0
                qty_out = 0.0

            qty_before = running_qty
            if qty_in > 0:
                running_qty += qty_in
            elif qty_out > 0:
                running_qty -= qty_out
            qty_after = running_qty

            history_rows.append({
                "date": str(r["doc_date"] or ""),
                "biz_type": biz_type,
                "doc_name": doc_name,
                "doc_no": str(r["doc_no"] or ""),
                "sku": sku_s,
                "product_name": product_name,
                "unit": unit,
                "qty_before": round(qty_before, 4),
                "qty_in": round(qty_in, 4),
                "qty_out": round(qty_out, 4),
                "qty_after": round(qty_after, 4),
                "warehouse": str(r["wh"] or ""),
                "partner": str(r["partner_name"] or ""),
                "confirmed_by": str(r["confirmed_by"] or ""),
                "remark": str(r["remark"] or ""),
            })

        closing_qty = opening_qty + total_in - total_out

        return {
            "ok": True,
            "sku": sku_s,
            "name": product_name,
            "warehouse": wh,
            "unit": unit,
            "cost": cost,
            "period": {
                "start": start_date or "",
                "end": end_date or "",
            },
            "summary": {
                "opening_qty": round(opening_qty, 4),
                "total_in": round(total_in, 4),
                "total_out": round(total_out, 4),
                "closing_qty": round(closing_qty, 4),
            },
            "rows": history_rows,
        }

    def _raise_house_block(self, *, action: str, src: dict[str, Any], children: list[dict[str, Any]]) -> None:
        order_no = str(src.get("doc_no") or "")
        dtype = str(src.get("doc_type") or "")
        order_lab = DOC_TYPE_SHORT.get(dtype) or DOC_TYPES.get(dtype, "订单")
        house_labs = sorted({str(c.get("type_label") or "正式单") for c in children})
        house_lab = "、".join(house_labs) if house_labs else "正式单"
        if action == "force-delete":
            msg = (
                f"{order_lab}【{order_no}】被{house_lab}调用，无法强制删除，"
                f"如需强制删除，需要先红冲{house_lab}"
            )
        else:
            msg = (
                f"{order_lab}【{order_no}】已转出{house_lab}，无法弃审。"
                f"请先处理下列正式单后再试。"
            )
        raise OrderHouseBlockError(
            msg,
            action=action,
            order_no=order_no,
            order_type=dtype,
            children=[
                {
                    "id": int(c["id"]),
                    "doc_no": str(c.get("doc_no") or ""),
                    "doc_type": str(c.get("doc_type") or ""),
                    "type_label": str(c.get("type_label") or ""),
                    "status": str(c.get("status") or ""),
                }
                for c in children
            ],
        )

    def recall_order(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """弃审（反审核）：已过账订单 → 回草稿，可改后再过账。

        地基/房子：若已有转出的销售单/进货单，禁止弃审；须先强制删除这些正式单。
        """
        src = self.get_document(doc_id)
        if src.get("doc_type") not in {"so", "po"}:
            raise ValueError("仅销售订单/进货订单支持弃审")
        if src.get("status") != "confirmed":
            raise ValueError("仅已过账订单可弃审")
        children = self.order_child_bills(str(src.get("doc_no") or ""))
        if children:
            self._raise_house_block(action="recall", src=src, children=children)
        with self._conn() as con:
            con.execute(
                """UPDATE documents SET status='draft', confirmed_by=NULL, confirmed_at=NULL,
                   gjp_state='草稿', remark=COALESCE(remark,'')||?
                 WHERE id=? AND status='confirmed'""",
                (f"\n[弃审 @ {self._now()} by {user or ''}]", doc_id),
            )
        return self.get_document(doc_id)

    def force_delete_document(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """强制删除（硬删）。

        - 订单(so/po)：无转出正式单时可删（含已过账）；有房子则拒绝
        - 正式单(出入库/退货)：已过账则先反冲库存再删（拆掉房子后订单可弃审）
        - 其它草稿/已作废：直接删
        """
        src = self.get_document(doc_id)
        dtype = str(src.get("doc_type") or "")
        doc_no = src.get("doc_no")

        if dtype in {"so", "po"}:
            children = self.order_child_bills(str(doc_no or ""))
            if children:
                self._raise_house_block(action="force-delete", src=src, children=children)
        elif dtype in {
            "inbound", "outbound", "sales_return", "purchase_return",
            "other_in", "other_out", "stock_adjust", "stock_transfer", "stock_check",
        }:
            # 已过账：先按作废反冲库存，再硬删
            if src.get("status") == "confirmed":
                self.void_document(doc_id, user=user or "强制删除前反冲")
                src = self.get_document(doc_id)
            # void 或 draft 均可硬删
        elif src.get("status") not in {"draft", "void"}:
            raise ValueError("该单据已过账：请先弃审/作废，或仅对出入库类使用强制删除")

        # 若删的是正式单，重算关联订单态
        parent_order = str(src.get("ref_doc_no") or "").strip()
        if not parent_order:
            with self._conn() as con:
                row = con.execute(
                    """SELECT ref_doc_no FROM document_lines
                       WHERE document_id=? AND IFNULL(TRIM(ref_doc_no),'')!='' LIMIT 1""",
                    (doc_id,),
                ).fetchone()
                if row:
                    parent_order = str(row["ref_doc_no"] or "").strip()

        with self._conn() as con:
            con.execute("DELETE FROM stock_moves WHERE document_id=?", (doc_id,))
            con.execute("DELETE FROM document_lines WHERE document_id=?", (doc_id,))
            con.execute("DELETE FROM documents WHERE id=?", (doc_id,))

        if parent_order:
            with self._conn() as con:
                prow = con.execute(
                    "SELECT id FROM documents WHERE doc_no=? AND doc_type IN ('so','po')",
                    (parent_order,),
                ).fetchone()
            if prow:
                try:
                    self.refresh_order_exec_state(int(prow["id"]))
                except Exception:  # noqa: BLE001
                    pass
        return {"ok": True, "deleted_id": doc_id, "doc_no": doc_no, "by": user or ""}

    def create_return_from_order(
        self,
        doc_id: int,
        *,
        user: str = "",
        convert_qtys: dict[str, float] | None = None,
        post_now: bool = True,
    ) -> dict[str, Any]:
        """兼容入口：订单退货 → create_return_document。"""
        return self.create_return_document(
            doc_id, user=user, convert_qtys=convert_qtys, post_now=post_now
        )

    def create_return_document(
        self,
        doc_id: int,
        *,
        user: str = "",
        convert_qtys: dict[str, float] | None = None,
        post_now: bool = True,
    ) -> dict[str, Any]:
        """退货：开独立退货单（销退入库 / 进退出库），不是红冲。

        来源只能是已过账销售单/进货单（订单是合同，禁止直接退）。
        状态机：草稿 →（可选立即）过账入库/出库。默认 post_now=True 方便仓库一键退货。
        """
        src = self.get_document(doc_id)
        mapping = {
            "outbound": "sales_return",
            "inbound": "purchase_return",
        }
        # 订单是合同/意向：不能直接退货；须先转销售单/进货单
        if src.get("doc_type") in {"so", "po"}:
            raise ValueError(
                "进货订单/销售订单是合同，不能直接退货。"
                "请先「转进货单/转销售单」入库出库后，再到进货单/销售单上点退货。"
            )
        target = mapping.get(src["doc_type"])
        if not target:
            raise ValueError(
                "退货只能从销售单开销售退货，或从进货单开进货退货。"
                "开错单据请用「红冲」，不要用退货。"
            )
        if src.get("status") != "confirmed":
            raise ValueError("请先过账原单再退货")
        if str(src.get("gjp_state") or "") == "已红冲":
            raise ValueError("原单已红冲，不能再开退货；红冲后请重开正确单据")
        if str(src.get("gjp_state") or "") == "红冲单" or str(src.get("remark") or "").startswith("红冲原单："):
            raise ValueError("红冲单本身不能再开退货")
        if not src.get("lines"):
            raise ValueError("原单无明细，无法退货")

        src_no = str(src.get("doc_no") or "")
        qty_map = {str(k).strip(): float(v) for k, v in (convert_qtys or {}).items() if str(k).strip()}
        lines = []
        for ln in src["lines"]:
            key = str(ln.get("sku") or ln.get("product_name") or "").strip()
            qty = abs(float(ln.get("qty") or 0))
            if qty <= 1e-9:
                continue
            if qty_map:
                want = qty_map.get(key)
                if want is None and ln.get("sku"):
                    want = qty_map.get(str(ln.get("sku")).strip())
                if want is None and ln.get("product_name"):
                    want = qty_map.get(str(ln.get("product_name")).strip())
                if want is None:
                    continue
                take = min(qty, max(0.0, float(want)))
            else:
                take = qty
            if take <= 1e-9:
                continue
            price = float(ln.get("discount_price") if ln.get("discount_price") is not None else ln.get("price") or 0)
            lines.append(
                {
                    "sku": ln.get("sku"),
                    "product_name": ln.get("product_name"),
                    "unit": ln.get("unit") or "PCS",
                    "qty": take,
                    "price": price,
                    "amount": take * price,
                    "note": ln.get("note") or "",
                    "ref_doc_no": src_no,
                    "warehouse": ln.get("warehouse") or src.get("warehouse") or "默认仓",
                }
            )
        if not lines:
            raise ValueError("没有可退数量")

        kind_lab = {
            "so": "销售订单",
            "po": "进货订单",
            "outbound": "销售单",
            "inbound": "进货单",
        }.get(src["doc_type"], "原单")
        link = f"退货←{kind_lab}：{src_no}"
        new_doc = self.create_document(
            target,
            partner_name=str(src.get("partner_name") or ""),
            doc_date=date.today().isoformat(),
            warehouse=str(src.get("warehouse") or "默认仓"),
            remark=link,
            created_by=user or str(src.get("created_by") or "退货"),
            lines=lines,
            ref_doc_no=src_no,
            gjp_state="草稿",
        )
        if not post_now:
            return new_doc
        try:
            confirmed = self.confirm_document(int(new_doc["id"]), user=user or "退货过账")
        except Exception:
            try:
                self.void_document(int(new_doc["id"]), user=user or "退货失败回滚")
            except Exception:  # noqa: BLE001
                pass
            raise
        return confirmed

    def red_storno_document(
        self, doc_id: int, *, user: str = "", auto_red_cash: bool = False
    ) -> dict[str, Any]:
        """红冲（红字冲销）：生成与原单同类型、数量/金额取反的红字单据并过账。

        - 原单保持 confirmed，标记 gjp_state=已红冲（正负成对留痕，便于审计）
        - 红字单 gjp_state=红冲单，ref 挂原单号
        - 不等于退货：不生成销退/进退业务流；不等于删除：原单不消失
        - 订单请用弃审/强制删除，禁止红冲
        - 业财：业务单若已有已过账收款/付款挂本单号，默认拦截；auto_red_cash=True 时先红冲收付款再冲本单
        """
        src = self.get_document(doc_id)
        dt = str(src.get("doc_type") or "")
        if dt in {"so", "po"}:
            raise ValueError(
                "订单不能红冲。未转单用「弃审」；不要的单用「强制删除」；"
                "客户真退货请点「退货」。"
            )
        if src.get("status") != "confirmed":
            raise ValueError("只有已过账单据才能红冲；草稿请直接作废或改单")
        if src.get("status") == "void":
            raise ValueError("已作废单据不能红冲")
        gs = str(src.get("gjp_state") or "").strip()
        remark0 = str(src.get("remark") or "")
        if gs == "已红冲":
            raise ValueError("本单已红冲，不能重复红冲")
        if gs == "红冲单" or remark0.startswith("红冲原单："):
            raise ValueError("红冲单本身不能再红冲")

        # 允许红冲的正式业务/库存/资金单（移仓盘点另议，避免双向仓位算错）
        allowed = {
            "outbound", "inbound", "sales_return", "purchase_return",
            "other_in", "other_out", "stock_adjust",
            "receipt", "payment", "other_expense", "other_income",
            "pre_receipt", "pre_payment", "acct_adjust", "writeoff",
        }
        if dt not in allowed:
            raise ValueError(f"该单据类型暂不支持红冲：{dt}。请用改单/作废或联系管理员")

        src_no = str(src.get("doc_no") or "")
        # 已有红字挂本单 → 禁止再冲
        with self._conn() as con:
            hit = con.execute(
                """SELECT id, doc_no FROM documents
                   WHERE status='confirmed' AND IFNULL(TRIM(gjp_state),'')='红冲单'
                     AND IFNULL(ref_doc_no,'')=? LIMIT 1""",
                (src_no,),
            ).fetchone()
            linked_cash = []
            if dt not in CASH_DOC_TYPES:
                linked_cash = [
                    dict(r)
                    for r in con.execute(
                        """SELECT id, doc_no, doc_type, total_amt FROM documents
                           WHERE status='confirmed'
                             AND doc_type IN ('receipt','payment','pre_receipt','pre_payment','writeoff')
                             AND IFNULL(TRIM(gjp_state),'') NOT IN ('已红冲','红冲单')
                             AND IFNULL(ref_doc_no,'')=?""",
                        (src_no,),
                    ).fetchall()
                ]
        if hit:
            raise ValueError(f"本单已有红冲单 {hit['doc_no']}，不能重复红冲")
        if linked_cash and not auto_red_cash:
            nos = "、".join(str(x["doc_no"]) for x in linked_cash[:5])
            raise ValueError(
                f"本单已有已过账收付款（{nos}），请先红冲收付款，"
                f"或使用 auto_red_cash 联动红冲后再冲本单"
            )
        if linked_cash and auto_red_cash:
            for cash in linked_cash:
                self.red_storno_document(int(cash["id"]), user=user or "业财联动红冲")

        lines = []
        for ln in src.get("lines") or []:
            qty = float(ln.get("qty") or 0)
            if abs(qty) < 1e-12 and dt not in CASH_DOC_TYPES:
                continue
            price = float(ln.get("discount_price") if ln.get("discount_price") is not None else ln.get("price") or 0)
            amt = float(ln.get("amount") if ln.get("amount") is not None else qty * price)
            lines.append(
                {
                    "sku": ln.get("sku"),
                    "product_name": ln.get("product_name") or ln.get("name"),
                    "unit": ln.get("unit") or "PCS",
                    "qty": -qty if dt not in CASH_DOC_TYPES else qty,
                    # 账户调整单金额可正可负：红冲 = 符号取反（原先一律 -abs()，负数调整红冲会得到同号对冲单）
                    "price": price if dt not in CASH_DOC_TYPES else (-(price if price else amt) if dt in SIGNED_CASH_DOC_TYPES else -abs(price if price else amt)),
                    "amount": -amt,
                    "book_qty": float(ln.get("book_qty") or 0),
                    "note": (ln.get("note") or "") + f" [红冲←{src_no}]",
                    "warehouse": ln.get("warehouse") or src.get("warehouse") or "默认仓",
                    "ref_doc_no": src_no,
                }
            )
        if not lines and dt not in CASH_DOC_TYPES:
            raise ValueError("原单无明细，无法红冲")

        red_remark = f"红冲原单：{src_no}"
        kwargs: dict[str, Any] = {
            "partner_name": str(src.get("partner_name") or ""),
            "doc_date": date.today().isoformat(),
            "warehouse": str(src.get("warehouse") or "默认仓"),
            "warehouse_to": str(src.get("warehouse_to") or ""),
            "remark": red_remark,
            "created_by": user or str(src.get("created_by") or "红冲"),
            "lines": lines or None,
            "ref_doc_no": src_no,
            "allow_negative_qty": True,
            "gjp_state": "红冲单",
        }
        if dt in CASH_DOC_TYPES:
            src_total = float(src.get("total_amt") or 0)
            red_total = -src_total if dt in SIGNED_CASH_DOC_TYPES else -abs(src_total)
            kwargs["total_amt_override"] = red_total
            if not lines:
                kwargs["lines"] = [
                    {
                        "product_name": "红冲款项",
                        "sku": "RED",
                        "qty": 1,
                        "price": red_total,
                        "amount": red_total,
                    }
                ]

        new_doc = self.create_document(dt, **kwargs)
        try:
            confirmed = self.confirm_document(int(new_doc["id"]), user=user or "红冲过账")
        except Exception:
            try:
                self.void_document(int(new_doc["id"]), user=user or "红冲失败回滚")
            except Exception:  # noqa: BLE001
                pass
            raise

        tag = f"\n[已红冲 → {confirmed.get('doc_no')} by {user or ''} {self._now()}]"
        with self._conn() as con:
            con.execute(
                """UPDATE documents SET gjp_state='已红冲',
                   remark=COALESCE(remark,'')||? WHERE id=?""",
                (tag, doc_id),
            )
        out = self.get_document(doc_id)
        return {
            "ok": True,
            "original": out,
            "red": confirmed,
            "doc": confirmed,
        }

    def _nudge_cashflow(self, doc_type: str, amount: float) -> None:
        try:
            from .cashflow import load_cashflow, save_cashflow

            m = load_cashflow(self.cfg)
            if doc_type == "receipt":
                m["bank_balance"] = float(m.get("bank_balance") or 0) + amount
                m["receivables"] = max(0.0, float(m.get("receivables") or 0) - amount)
            else:
                m["bank_balance"] = float(m.get("bank_balance") or 0) - amount
                m["payables"] = max(0.0, float(m.get("payables") or 0) - amount)
            m["notes"] = (m.get("notes") or "") + f"\n[进销存{doc_type} {amount:.2f} @ {self._now()}]"
            save_cashflow(m, self.cfg, user="进销存")
        except Exception:  # noqa: BLE001
            pass

    def dashboard(self, period: str = "all", *, lite: bool = False, user: str | None = None) -> dict[str, Any]:
        """经营概况。period: all|today|yesterday|week|month|quarter|year —— 对齐管家婆首页 KPI。
        lite=True：只算 KPI/待办计数，跳过趋势/爆款/环比（司令台用）。
        """
        d0, d1 = self.period_date_range(period)
        user_s = (user or "").strip()

        with self._conn() as con:
            counts = {}
            for t in DOC_TYPES:
                counts[t] = con.execute(
                    "SELECT COUNT(*) AS c FROM documents WHERE doc_type=? AND status!='void'",
                    (t,),
                ).fetchone()["c"]
            stock_skus = con.execute("SELECT COUNT(*) AS c FROM inventory WHERE qty!=0").fetchone()["c"]
            stock_qty = con.execute("SELECT COALESCE(SUM(qty),0) AS s FROM inventory").fetchone()["s"]
            draft = con.execute("SELECT COUNT(*) AS c FROM documents WHERE status='draft'").fetchone()["c"]
            today = date.today().isoformat()
            draft_today = con.execute(
                "SELECT COUNT(*) AS c FROM documents WHERE status='draft' AND doc_date=?",
                (today,),
            ).fetchone()["c"]
            void_count = con.execute("SELECT COUNT(*) AS c FROM documents WHERE status='void'").fetchone()["c"]
            today_out_row = con.execute(
                """
                SELECT COUNT(*) AS c, ROUND(COALESCE(SUM(total_amt),0),2) AS amt
                FROM documents
                WHERE doc_type='outbound' AND status='confirmed' AND doc_date=?
                """,
                (today,),
            ).fetchone()
            today_out_cnt = int(today_out_row["c"] or 0)
            today_out_amt = float(today_out_row["amt"] or 0)
            open_orders = con.execute(
                """
                SELECT COUNT(*) AS c FROM documents
                WHERE doc_type IN ('so','po') AND status='confirmed'
                  AND IFNULL(gjp_state,'') IN ('部分调用','已过账')
                """
            ).fetchone()["c"]
            # 审核中心：泽众以「过账」当审核。待审=全部草稿；我提交=我制单的草稿；拒绝≈作废；知会=低库存
            if user_s:
                my_draft = con.execute(
                    """
                    SELECT COUNT(*) AS c FROM documents
                    WHERE status='draft'
                      AND (IFNULL(created_by,'')=? OR IFNULL(salesperson,'')=?)
                    """,
                    (user_s, user_s),
                ).fetchone()["c"]
                my_void = con.execute(
                    """
                    SELECT COUNT(*) AS c FROM documents
                    WHERE status='void'
                      AND (IFNULL(created_by,'')=? OR IFNULL(salesperson,'')=?)
                    """,
                    (user_s, user_s),
                ).fetchone()["c"]
            else:
                my_draft = draft_today
                my_void = int(void_count or 0)

            def _sum(doc_type: str) -> float:
                # 财务/经营 KPI 只认已过账，草稿不进收入/成本/收付
                if d0 and d1:
                    row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                        "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                        (doc_type, d0, d1),
                    ).fetchone()
                else:
                    row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                        "WHERE doc_type=? AND status='confirmed'",
                        (doc_type,),
                    ).fetchone()
                return float(row["s"] or 0)

            # 管家婆 BusinessRealTimeSurvey 同构算法 → zezong.gjp_kpi.overview_kpi
            from .gjp_kpi import overview_kpi

            def _sum_cost(doc_type: str) -> float:
                if d0 and d1:
                    row = con.execute(
                        "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                        "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                        (doc_type, d0, d1),
                    ).fetchone()
                else:
                    row = con.execute(
                        "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                        "WHERE doc_type=? AND status='confirmed'",
                        (doc_type,),
                    ).fetchone()
                return float(row["s"] or 0)

            kpi = overview_kpi(
                outbound_amt=_sum("outbound"),
                sales_return_amt=_sum("sales_return"),
                other_in_amt=_sum("other_in"),
                outbound_cost=_sum_cost("outbound"),
                sales_return_cost=_sum_cost("sales_return"),
                other_expense_amt=_sum("other_expense"),
                other_out_amt=_sum("other_out"),
            )
            sales_amt = float(kpi["sales_amt"])
            sales_cost = float(kpi["sales_cost"])
            cost_missing = bool(kpi["cost_missing"])
            cost_basis = str(kpi["cost_basis"])
            receipt_amt = _sum("receipt")
            expense_amt = float(kpi["expense_amt"])
            payment_amt = _sum("payment")
            profit_amt = float(kpi["profit_amt"])

        low_stock = 0 if lite else self._low_stock_count()
        overdue_partners_n = 0 if lite else int(self._overdue_partner_count())
        mom = {} if lite else self._kpi_mom(period)
        yoy = {} if lite else self._kpi_yoy(period)

        return {
            "counts": counts,
            "stock_skus": stock_skus,
            "stock_qty": float(stock_qty or 0),
            "draft": draft,
            "db": str(self.path),
            "labels": DOC_TYPES,
            "period": period,
            "sales_amt": sales_amt,
            "sales_cost": sales_cost,
            "receipt_amt": receipt_amt,
            "expense_amt": expense_amt,
            "payment_amt": payment_amt,
            "profit_amt": profit_amt,
            "cost_missing": cost_missing,
            "cost_basis": cost_basis,
            "kpi_basis": "gjp_business_realtime_survey",
            "kpi_formula": kpi.get("formula") or "",
            "kpi_parts": {
                "sales_gross": kpi.get("sales_gross"),
                "sales_return": kpi.get("sales_return"),
                "other_in_amt": kpi.get("other_in_amt"),
                "outbound_cost": kpi.get("outbound_cost"),
                "sales_return_cost": kpi.get("sales_return_cost"),
                "other_expense_amt": kpi.get("other_expense_amt"),
                "other_out_amt": kpi.get("other_out_amt"),
            },
            "mom": mom,
            "yoy": yoy,
            "product_count": 0 if lite else self._product_count(),
            "trend": [] if lite else self._sales_trend_months(8),
            "hot_products": [] if lite else self._hot_products(8),
            "todos": {
                "draft": draft,
                "draft_today": draft_today,
                "pending_receipt": int(counts.get("so") or 0),
                "pending_payment": int(counts.get("po") or 0),
                "low_stock": low_stock,
                # 审核中心（过账≈审核）：待审=全部草稿；我提交=我的草稿；已拒绝≈我作废；知会=低库存
                "pending_review": int(draft or 0),
                "my_submitted": int(my_draft or 0),
                "my_rejected": int(my_void or 0),
                "notify_me": low_stock,
                "today_outbound_cnt": today_out_cnt,
                "today_outbound_amt": today_out_amt,
                "open_orders": int(open_orders or 0),
                "overdue_partners": int(overdue_partners_n or 0),
                "msg_total": (
                    int(draft or 0)
                    + int(low_stock or 0)
                    + int(open_orders or 0)
                    + int(overdue_partners_n or 0)
                ),
            },
        }

    def _kpi_mom(self, period: str) -> dict[str, float | None]:
        """月环比：对本月 KPI 对比上月；其它时段暂返回 None。"""
        if period not in {"month", "all"}:
            return {"revenue": None, "sales_cost": None, "expense": None, "profit": None}
        today = date.today()
        y, m = today.year, today.month
        py, pm = (y - 1, 12) if m == 1 else (y, m - 1)

        def _month_sum(doc_type: str, yy: int, mm: int) -> float:
            d0 = f"{yy:04d}-{mm:02d}-01"
            if mm == 12:
                d1 = f"{yy + 1:04d}-01-01"
            else:
                d1 = f"{yy:04d}-{mm + 1:02d}-01"
            with self._conn() as con:
                row = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (doc_type, d0, d1),
                ).fetchone()
            return float(row["s"] or 0)

        def _mom(cur: float, prev: float) -> float | None:
            if prev == 0:
                return None
            return round((cur - prev) / abs(prev) * 100, 2)

        def _month_net_rev(yy: int, mm: int) -> float:
            return (
                _month_sum("outbound", yy, mm)
                - _month_sum("sales_return", yy, mm)
                + _month_sum("other_in", yy, mm)
            )

        def _month_cogs(yy: int, mm: int) -> float:
            d0 = f"{yy:04d}-{mm:02d}-01"
            d1 = f"{yy + 1:04d}-01-01" if mm == 12 else f"{yy:04d}-{mm + 1:02d}-01"
            with self._conn() as con:
                out_c = con.execute(
                    "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (d0, d1),
                ).fetchone()
                ret_c = con.execute(
                    "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (d0, d1),
                ).fetchone()
            return max(0.0, float(out_c["s"] or 0) - float(ret_c["s"] or 0))

        def _month_expense(yy: int, mm: int) -> float:
            return _month_sum("other_expense", yy, mm) + _month_sum("other_out", yy, mm)

        rev, rev_p = _month_net_rev(y, m), _month_net_rev(py, pm)
        cost, cost_p = _month_cogs(y, m), _month_cogs(py, pm)
        exp, exp_p = _month_expense(y, m), _month_expense(py, pm)
        profit, profit_p = rev - cost - exp, rev_p - cost_p - exp_p
        return {
            "revenue": _mom(rev, rev_p),
            "sales_cost": _mom(cost, cost_p),
            "expense": _mom(exp, exp_p),
            "profit": _mom(profit, profit_p),
        }

    def _kpi_yoy(self, period: str) -> dict[str, float | None]:
        """年同比：对本月 KPI 对比去年同月；其余时段暂返回 None。"""
        if period not in {"month", "all"}:
            return {"revenue": None, "sales_cost": None, "expense": None, "profit": None}
        today = date.today()
        y, m = today.year, today.month
        py, pm = y - 1, m  # 去年同月

        def _month_sum(doc_type: str, yy: int, mm: int) -> float:
            d0 = f"{yy:04d}-{mm:02d}-01"
            if mm == 12:
                d1 = f"{yy + 1:04d}-01-01"
            else:
                d1 = f"{yy:04d}-{mm + 1:02d}-01"
            with self._conn() as con:
                row = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (doc_type, d0, d1),
                ).fetchone()
            return float(row["s"] or 0)

        def _yoy(cur: float, prev: float) -> float | None:
            if prev == 0:
                return None
            return round((cur - prev) / abs(prev) * 100, 2)

        def _month_net_rev(yy: int, mm: int) -> float:
            return (
                _month_sum("outbound", yy, mm)
                - _month_sum("sales_return", yy, mm)
                + _month_sum("other_in", yy, mm)
            )

        def _month_cogs(yy: int, mm: int) -> float:
            d0 = f"{yy:04d}-{mm:02d}-01"
            d1 = f"{yy + 1:04d}-01-01" if mm == 12 else f"{yy:04d}-{mm + 1:02d}-01"
            with self._conn() as con:
                out_c = con.execute(
                    "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (d0, d1),
                ).fetchone()
                ret_c = con.execute(
                    "SELECT COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<?",
                    (d0, d1),
                ).fetchone()
            return max(0.0, float(out_c["s"] or 0) - float(ret_c["s"] or 0))

        def _month_expense(yy: int, mm: int) -> float:
            return _month_sum("other_expense", yy, mm) + _month_sum("other_out", yy, mm)

        rev, rev_p = _month_net_rev(y, m), _month_net_rev(py, pm)
        cost, cost_p = _month_cogs(y, m), _month_cogs(py, pm)
        exp, exp_p = _month_expense(y, m), _month_expense(py, pm)
        profit, profit_p = rev - cost - exp, rev_p - cost_p - exp_p
        return {
            "revenue": _yoy(rev, rev_p),
            "sales_cost": _yoy(cost, cost_p),
            "expense": _yoy(exp, exp_p),
            "profit": _yoy(profit, profit_p),
        }

    def _sales_trend_months(self, n: int = 8) -> list[dict[str, Any]]:
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT substr(doc_date,1,7) AS ym, ROUND(SUM(total_amt),2) AS amt
                FROM documents
                WHERE doc_type='outbound' AND status='confirmed'
                GROUP BY 1 ORDER BY 1 DESC LIMIT ?
                """,
                (n,),
            ).fetchall()
        out = [{"ym": r["ym"], "amt": float(r["amt"] or 0)} for r in rows]
        out.reverse()
        return out

    def _kpi_trend_days(self, period: str = "month") -> list[dict[str, Any]]:
        """概况经营趋势：按日收入/成本/费用/利润（对齐管家婆线图选项卡）。"""
        from datetime import datetime, timedelta

        d0, d1 = self.period_date_range(period)
        if not d0 or not d1:
            # 「全部」时取近 31 天，避免全库扫爆
            today = date.today()
            d1 = today.isoformat()
            d0 = (today - timedelta(days=30)).isoformat()
        with self._conn() as con:
            sales = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            sret = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            cost = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            ret_cost = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            other_in = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='other_in' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            expense = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type IN ('other_expense','other_out') AND status='confirmed' "
                    "AND doc_date>=? AND doc_date<=? GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
        cur = datetime.strptime(d0, "%Y-%m-%d").date()
        end = datetime.strptime(d1, "%Y-%m-%d").date()
        out: list[dict[str, Any]] = []
        while cur <= end:
            ds = cur.isoformat()
            rev = float(sales.get(ds, 0) - sret.get(ds, 0) + other_in.get(ds, 0))
            c = max(0.0, float(cost.get(ds, 0) - ret_cost.get(ds, 0)))
            e = float(expense.get(ds, 0))
            profit = rev - c - e
            margin = (profit / rev * 100.0) if abs(rev) > 0.005 else 0.0
            out.append(
                {
                    "d": ds,
                    "label": f"{cur.month}/{cur.day}",
                    "revenue": round(rev, 2),
                    "sales_cost": round(c, 2),
                    "expense": round(e, 2),
                    "profit": round(profit, 2),
                    "margin": round(margin, 2),
                }
            )
            cur += timedelta(days=1)
        return out

    def _sales_pure_trend_days(self, period: str = "month") -> list[dict[str, Any]]:
        """销售分析日趋势：实际销售/成本/毛利（不含其他入出库与费用）。"""
        from datetime import datetime, timedelta

        d0, d1 = self.period_date_range(period)
        if not d0 or not d1:
            today = date.today()
            d1 = today.isoformat()
            d0 = (today - timedelta(days=30)).isoformat()
        with self._conn() as con:
            sales = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            sret = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            cost = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
            ret_cost = {
                r["d"]: float(r["s"] or 0)
                for r in con.execute(
                    "SELECT doc_date AS d, COALESCE(SUM(cost_total),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<=? "
                    "GROUP BY 1",
                    (d0, d1),
                ).fetchall()
            }
        cur = datetime.strptime(d0, "%Y-%m-%d").date()
        end = datetime.strptime(d1, "%Y-%m-%d").date()
        out: list[dict[str, Any]] = []
        while cur <= end:
            ds = cur.isoformat()
            rev = float(sales.get(ds, 0) - sret.get(ds, 0))
            c = max(0.0, float(cost.get(ds, 0) - ret_cost.get(ds, 0)))
            g = rev - c
            margin = (g / rev * 100.0) if abs(rev) > 0.005 else 0.0
            out.append(
                {
                    "d": ds,
                    "label": f"{cur.month}/{cur.day}",
                    "revenue": round(rev, 2),
                    "sales_amt": round(rev, 2),
                    "sales_cost": round(c, 2),
                    "gross_profit": round(g, 2),
                    "margin": round(margin, 2),
                }
            )
            cur += timedelta(days=1)
        return out

    def overview_widgets(self, period: str = "month") -> dict[str, Any]:
        """概况页：账户分布 + 应收应付排行 + 日趋势（管家婆骨架）。"""
        import ast

        dash = self.dashboard(period=period)
        ar_rows = [r for r in self.partner_balances("customer") if abs(float(r.get("balance") or 0)) >= 0.01]
        ap_rows = [r for r in self.partner_balances("supplier") if abs(float(r.get("balance") or 0)) >= 0.01]
        ar_total = sum(float(r.get("balance") or 0) for r in ar_rows if float(r.get("balance") or 0) > 0)
        ap_total = sum(float(r.get("balance") or 0) for r in ap_rows if float(r.get("balance") or 0) > 0)

        # 结算账户名（兼容历史把 dict 误存成字符串的情况）
        raw = self.list_archive("settle")
        accounts: list[dict[str, Any]] = []
        for item in raw.get("rows") or []:
            name = item.get("name") if isinstance(item, dict) else str(item)
            bal = 0.0
            if isinstance(name, str) and name.strip().startswith("{"):
                try:
                    obj = ast.literal_eval(name)
                    if isinstance(obj, dict):
                        name = str(obj.get("name") or obj.get("code") or name)
                        bal = float(obj.get("balance") or obj.get("opening") or 0)
                except Exception:  # noqa: BLE001
                    pass
            name = str(name or "").strip()
            if not name:
                continue
            accounts.append({"name": name, "balance": round(bal, 2)})
        # 若账户余额全 0，把资金台账总额挂到「基本户/现金」便于骨架观感
        if accounts and all(abs(float(a.get("balance") or 0)) < 0.005 for a in accounts):
            try:
                from .cashflow import load_cashflow

                m = load_cashflow(self.cfg)
                total_cash = float(m.get("bank_balance") or 0) + float(m.get("cash_on_hand") or 0)
            except Exception:  # noqa: BLE001
                total_cash = 0.0
            if abs(total_cash) >= 0.005:
                for prefer in ("基本户", "现金", "工商银行"):
                    hit = next((a for a in accounts if a["name"] == prefer), None)
                    if hit:
                        hit["balance"] = round(total_cash, 2)
                        break
                else:
                    accounts[0]["balance"] = round(total_cash, 2)

        # 今日销售情况（管家婆概况底部）
        today = date.today().isoformat()
        with self._conn() as con:
            today_sales = float(
                con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date=?",
                    (today,),
                ).fetchone()["s"]
                or 0
            )
            today_ret = float(
                con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date=?",
                    (today,),
                ).fetchone()["s"]
                or 0
            )
            today_qty = float(
                con.execute(
                    "SELECT COALESCE(SUM(total_qty),0) AS s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date=?",
                    (today,),
                ).fetchone()["s"]
                or 0
            )
            today_bills = int(
                con.execute(
                    "SELECT COUNT(*) AS c FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date=?",
                    (today,),
                ).fetchone()["c"]
                or 0
            )

        return {
            "period": period,
            "kpi": {
                "revenue": float(dash.get("sales_amt") or 0),
                "sales_cost": float(dash.get("sales_cost") or 0),
                "expense": float(dash.get("expense_amt") or 0),
                "profit": float(dash.get("profit_amt") or 0),
                "mom": dash.get("mom") or {},
                "cost_missing": bool(dash.get("cost_missing")),
                "cost_basis": dash.get("cost_basis") or "",
                "kpi_basis": dash.get("kpi_basis") or "",
                "kpi_formula": dash.get("kpi_formula") or "",
                "kpi_parts": dash.get("kpi_parts") or {},
            },
            "trend_days": self._kpi_trend_days(period),
            "accounts": accounts[:16],
            "account_total": round(sum(float(a.get("balance") or 0) for a in accounts), 2),
            "arap": {
                "ar_total": round(ar_total, 2),
                "ap_total": round(ap_total, 2),
                "ar": [
                    {"rank": i + 1, "name": r.get("name"), "balance": float(r.get("balance") or 0)}
                    for i, r in enumerate(ar_rows[:5])
                ],
                "ap": [
                    {"rank": i + 1, "name": r.get("name"), "balance": float(r.get("balance") or 0)}
                    for i, r in enumerate(ap_rows[:5])
                ],
            },
            "sales_today": {
                "amt": round(today_sales - today_ret, 2),
                "qty": round(today_qty, 2),
                "bills": today_bills,
            },
            "hot_products": dash.get("hot_products") or [],
            "updated_at": self._now(),
        }

    def _hot_products(self, n: int = 8) -> list[dict[str, Any]]:
        """明细行为空时，用库存金额近似「热销/重点商品」。"""
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT p.name AS name, p.sku AS sku,
                       COALESCE(i.qty,0) AS qty,
                       ROUND(COALESCE(i.qty,0)*COALESCE(p.cost,0),2) AS amt
                FROM products p
                LEFT JOIN inventory i ON i.product_id=p.id
                ORDER BY amt DESC
                LIMIT ?
                """,
                (n,),
            ).fetchall()
        return [dict(r) for r in rows]


    def _overdue_partner_count(self) -> int:
        """超期应收客户户数（消息角标用，失败时返回 0）。"""
        try:
            rows = self.partner_aging("customer") or []
            return sum(1 for r in rows if float(r.get("overdue_amt") or r.get("overdue") or 0) > 0)
        except Exception:  # noqa: BLE001
            return 0

    def _low_stock_count(self) -> int:
        try:
            return len(self.low_stock_rows(limit=500))
        except Exception:  # noqa: BLE001
            return 0

    def low_stock_rows(self, *, limit: int = 50, threshold: float = 10.0) -> list[dict[str, Any]]:
        """库存预警：qty>0 且低于阈值（默认 10）。对齐管家婆库存预警列表字段。"""
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT p.sku, p.name, p.unit, p.brand, p.spec,
                       i.warehouse, i.qty AS stock_qty, p.id AS product_id,
                       COALESCE(NULLIF(i.avg_cost, 0), p.cost, 0) AS cost
                FROM inventory i
                JOIN products p ON p.id = i.product_id
                WHERE i.qty > 0 AND i.qty < ?
                  AND IFNULL(p.is_stop, 0) = 0
                ORDER BY i.qty ASC, p.sku
                LIMIT ?
                """,
                (threshold, limit),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            qty = float(d.get("stock_qty") or 0)
            cost = float(d.get("cost") or 0)
            d["warn_qty"] = threshold
            d["stock_amt"] = round(qty * cost, 2)
            out.append(d)
        return out

    def kitting_shortage_report(self, *, limit: int = 50, sku: str | None = None) -> dict[str, Any]:
        """齐套缺料（简化）：未完成销售订单剩余用量 vs 可用库存。

        无完整 BOM 时按「订单用量 − 已转销货 − 现存量」算缺口；只读复制库。
        """
        limit = max(1, min(int(limit or 50), 500))
        sku_f = (sku or "").strip()
        with self._conn() as con:
            rows = con.execute(
                """
                WITH open_so AS (
                  SELECT d.id, d.doc_no, d.partner_name, d.doc_date, d.gjp_state
                  FROM documents d
                  WHERE d.doc_type='so' AND d.status='confirmed'
                    AND IFNULL(d.gjp_state,'') IN ('部分调用','已过账')
                ),
                need AS (
                  SELECT o.doc_no, o.partner_name, o.doc_date, o.gjp_state,
                         COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) AS sku,
                         COALESCE(NULLIF(TRIM(l.product_name),''), '') AS product_name,
                         SUM(COALESCE(l.qty,0)) AS order_qty
                  FROM open_so o
                  JOIN document_lines l ON l.document_id = o.id
                  GROUP BY o.doc_no, sku
                ),
                shipped AS (
                  SELECT IFNULL(l.ref_doc_no,'') AS so_no,
                         COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) AS sku,
                         SUM(COALESCE(l.qty,0)) AS ship_qty
                  FROM documents d
                  JOIN document_lines l ON l.document_id = d.id
                  WHERE d.doc_type='outbound' AND d.status='confirmed'
                    AND IFNULL(l.ref_doc_no,'') != ''
                  GROUP BY so_no, sku
                ),
                remain AS (
                  SELECT n.doc_no, n.partner_name, n.doc_date, n.gjp_state, n.sku, n.product_name,
                         n.order_qty,
                         COALESCE(s.ship_qty, 0) AS shipped_qty,
                         MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0)) AS remain_qty
                  FROM need n
                  LEFT JOIN shipped s ON s.so_no = n.doc_no AND s.sku = n.sku
                  WHERE MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0)) > 0.0001
                ),
                agg AS (
                  SELECT sku,
                         MAX(product_name) AS product_name,
                         ROUND(SUM(remain_qty), 4) AS need_qty,
                         COUNT(DISTINCT doc_no) AS order_n,
                         GROUP_CONCAT(DISTINCT doc_no) AS doc_nos
                  FROM remain
                  GROUP BY sku
                ),
                stock AS (
                  SELECT p.sku AS sku, ROUND(SUM(COALESCE(i.qty,0)), 4) AS on_hand
                  FROM products p
                  LEFT JOIN inventory i ON i.product_id = p.id
                  GROUP BY p.sku
                )
                SELECT a.sku, a.product_name, a.need_qty,
                       COALESCE(st.on_hand, 0) AS on_hand,
                       ROUND(a.need_qty - COALESCE(st.on_hand, 0), 4) AS short_qty,
                       a.order_n, a.doc_nos
                FROM agg a
                LEFT JOIN stock st ON st.sku = a.sku
                WHERE a.need_qty - COALESCE(st.on_hand, 0) > 0.0001
                  AND (? = '' OR a.sku = ?)
                ORDER BY short_qty DESC, a.sku
                LIMIT ?
                """,
                (sku_f, sku_f, limit),
            ).fetchall()

            items: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                doc_nos = [x for x in str(d.get("doc_nos") or "").split(",") if x]
                # 明细：缺口物料涉及的订单行（来源单据）
                order_rows = con.execute(
                    """
                    WITH open_so AS (
                      SELECT d.id, d.doc_no, d.partner_name, d.doc_date, d.gjp_state
                      FROM documents d
                      WHERE d.doc_type='so' AND d.status='confirmed'
                        AND IFNULL(d.gjp_state,'') IN ('部分调用','已过账')
                    ),
                    need AS (
                      SELECT o.doc_no, o.partner_name, o.doc_date, o.gjp_state,
                             COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) AS sku,
                             SUM(COALESCE(l.qty,0)) AS order_qty
                      FROM open_so o
                      JOIN document_lines l ON l.document_id = o.id
                      WHERE COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) = ?
                      GROUP BY o.doc_no
                    ),
                    shipped AS (
                      SELECT IFNULL(l.ref_doc_no,'') AS so_no,
                             SUM(COALESCE(l.qty,0)) AS ship_qty
                      FROM documents d
                      JOIN document_lines l ON l.document_id = d.id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                        AND IFNULL(l.ref_doc_no,'') != ''
                        AND COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) = ?
                      GROUP BY so_no
                    )
                    SELECT n.doc_no, n.partner_name, n.doc_date, n.gjp_state,
                           ROUND(n.order_qty, 4) AS order_qty,
                           ROUND(COALESCE(s.ship_qty, 0), 4) AS shipped_qty,
                           ROUND(MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0)), 4) AS remain_qty
                    FROM need n
                    LEFT JOIN shipped s ON s.so_no = n.doc_no
                    WHERE MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0)) > 0.0001
                    ORDER BY n.doc_date DESC, n.doc_no DESC
                    LIMIT 40
                    """,
                    (str(d["sku"]), str(d["sku"])),
                ).fetchall()
                items.append(
                    {
                        "sku": d.get("sku") or "",
                        "product_name": d.get("product_name") or "",
                        "need_qty": float(d.get("need_qty") or 0),
                        "on_hand": float(d.get("on_hand") or 0),
                        "short_qty": float(d.get("short_qty") or 0),
                        "order_n": int(d.get("order_n") or 0),
                        "doc_nos": doc_nos,
                        "orders": [dict(x) for x in order_rows],
                        "kit_ok": False,
                        "plain": (
                            f"{d.get('product_name') or d.get('sku')} 还缺 "
                            f"{float(d.get('short_qty') or 0):g}，卡住 "
                            f"{int(d.get('order_n') or 0)} 张销售订单"
                        ),
                    }
                )

            total_short = int(
                con.execute(
                    """
                    WITH open_so AS (
                      SELECT d.id, d.doc_no FROM documents d
                      WHERE d.doc_type='so' AND d.status='confirmed'
                        AND IFNULL(d.gjp_state,'') IN ('部分调用','已过账')
                    ),
                    need AS (
                      SELECT o.doc_no,
                             COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) AS sku,
                             SUM(COALESCE(l.qty,0)) AS order_qty
                      FROM open_so o
                      JOIN document_lines l ON l.document_id = o.id
                      GROUP BY o.doc_no, sku
                    ),
                    shipped AS (
                      SELECT IFNULL(l.ref_doc_no,'') AS so_no,
                             COALESCE(NULLIF(TRIM(l.sku),''), 'PID:' || l.product_id) AS sku,
                             SUM(COALESCE(l.qty,0)) AS ship_qty
                      FROM documents d
                      JOIN document_lines l ON l.document_id = d.id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                        AND IFNULL(l.ref_doc_no,'') != ''
                      GROUP BY so_no, sku
                    ),
                    agg AS (
                      SELECT n.sku,
                             SUM(MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0))) AS need_qty
                      FROM need n
                      LEFT JOIN shipped s ON s.so_no = n.doc_no AND s.sku = n.sku
                      GROUP BY n.sku
                      HAVING SUM(MAX(0.0, n.order_qty - COALESCE(s.ship_qty, 0))) > 0.0001
                    ),
                    stock AS (
                      SELECT p.sku AS sku, SUM(COALESCE(i.qty,0)) AS on_hand
                      FROM products p
                      LEFT JOIN inventory i ON i.product_id = p.id
                      GROUP BY p.sku
                    )
                    SELECT COUNT(*) AS c
                    FROM agg a
                    LEFT JOIN stock st ON st.sku = a.sku
                    WHERE a.need_qty - COALESCE(st.on_hand, 0) > 0.0001
                    """
                ).fetchone()["c"]
                or 0
            )

        return {
            "ok": True,
            "report": "kitting_shortage",
            "title": "齐套缺料（订单用量 vs 库存）",
            "items": items,
            "count": len(items),
            "total_short_skus": total_short,
            "note": "简化齐套：未完成销售订单剩余用量对比现存量；无 BOM 时不拆半成品。只读复制库，不写原 ERP。",
            "writes_source_erp": False,
            "readonly": True,
        }

    def ar_collection_list(self, *, days: int = 30, limit: int = 100) -> dict[str, Any]:
        """应收超期催款清单：按客户汇总超期金额与天数，紧急度降序；附催款话术（仅文本）。"""
        days = max(1, min(int(days or 30), 3650))
        limit = max(1, min(int(limit or 100), 500))
        rows = self.partner_aging("customer", overdue_days=days)
        overdue = [r for r in rows if r.get("overdue") and abs(float(r.get("balance") or 0)) >= 0.01]
        items: list[dict[str, Any]] = []
        for r in overdue:
            bal = round(float(r.get("balance") or 0), 2)
            age = int(r.get("age_days") or 0)
            name = str(r.get("name") or "").strip() or "（未命名客户）"
            phone = str(r.get("phone") or "").strip()
            contact = str(r.get("contact") or "").strip()
            # 紧急度：金额权重 + 账龄权重（越大越急）
            urgency = min(99.5, 40.0 + min(abs(bal) / 50000.0, 40.0) + min(age / 10.0, 19.0))
            script = (
                f"【催款提醒·仅复制不发送】\n"
                f"尊敬的{name}"
                + (f"（{contact}）" if contact else "")
                + "：\n"
                f"贵司在我司尚有应收约 {bal:,.2f} 元，账龄已约 {age} 天（≥{days} 天超期口径）。\n"
                f"烦请尽快核对并安排回款；如已付请告知流水以便核销。\n"
                f"本条由泽众智管生成，只落泽众侧，不写入原 ERP。"
            )
            items.append(
                {
                    "partner_id": r.get("partner_id"),
                    "name": name,
                    "contact": contact,
                    "phone": phone,
                    "overdue_amt": bal,
                    "age_days": age,
                    "bucket": r.get("bucket") or "",
                    "last_bill_date": r.get("last_bill_date") or "",
                    "urgency": round(urgency, 1),
                    "script": script,
                    "plain": f"{name} 超期 {age} 天，欠约 {bal:,.0f} 元",
                }
            )
        items.sort(key=lambda x: (-float(x.get("urgency") or 0), -float(x.get("overdue_amt") or 0)))
        capped = items[:limit]
        total_amt = round(sum(float(x.get("overdue_amt") or 0) for x in items), 2)
        return {
            "ok": True,
            "report": "ar_collection_list",
            "title": "应收超期催款清单",
            "days": days,
            "items": capped,
            "count": len(capped),
            "overdue_partners": len(items),
            "overdue_amt_sum": total_amt,
            "note": "按紧急度（金额×账龄）降序；一键复制话术只复制文本，不发送、不写原 ERP。",
            "writes_source_erp": False,
            "readonly": True,
        }

    def delivery_risk_report(
        self,
        *,
        due_soon_days: int = 3,
        limit: int = 50,
        risk: str | None = None,
        doc_no: str | None = None,
    ) -> dict[str, Any]:
        """交期风险：未完成销售/进货订单里「已逾期」与「三日内到期」。

        只读复制库；文案标明风险提醒、非自动排产。无完整 APS。
        """
        soon = max(0, min(int(due_soon_days or 3), 30))
        limit = max(1, min(int(limit or 50), 500))
        risk_f = (risk or "").strip().lower()
        doc_f = (doc_no or "").strip()
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT d.id, d.doc_no, d.doc_type, d.doc_date,
                       COALESCE(d.partner_name,'') AS partner_name,
                       COALESCE(d.salesperson,'') AS salesperson,
                       COALESCE(d.gjp_state, d.status, '') AS gjp_state,
                       ROUND(COALESCE(d.total_amt,0), 2) AS total_amt,
                       ROUND(COALESCE(d.total_qty,0), 4) AS total_qty,
                       substr(TRIM(d.delivery_date), 1, 10) AS delivery_date,
                       CAST(julianday(substr(TRIM(d.delivery_date),1,10))
                            - julianday('now','localtime') AS INT) AS days_left
                FROM documents d
                WHERE d.doc_type IN ('so','po')
                  AND d.status='confirmed'
                  AND IFNULL(d.gjp_state,'') IN ('部分调用','已过账')
                  AND IFNULL(TRIM(d.delivery_date),'') != ''
                  AND length(substr(TRIM(d.delivery_date),1,10)) = 10
                  AND (? = '' OR d.doc_no = ?)
                ORDER BY
                  CASE WHEN CAST(julianday(substr(TRIM(d.delivery_date),1,10))
                                 - julianday('now','localtime') AS INT) < 0 THEN 0 ELSE 1 END,
                  CAST(julianday(substr(TRIM(d.delivery_date),1,10))
                       - julianday('now','localtime') AS INT) ASC,
                  d.doc_date ASC, d.id ASC
                LIMIT 800
                """,
                (doc_f, doc_f),
            ).fetchall()

        all_items: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            days_left = int(d.get("days_left") if d.get("days_left") is not None else 9999)
            if days_left < 0:
                bucket = "overdue"
                label = f"已逾期 {abs(days_left)} 天"
                urgency = min(99.5, 86.0 + min(abs(days_left), 40) * 0.25)
            elif days_left <= soon:
                bucket = "due_soon"
                label = f"{days_left} 日内到期" if days_left > 0 else "今日到期"
                urgency = min(94.0, 72.0 + max(0, soon - days_left) * 4.0)
            else:
                continue
            dtype = str(d.get("doc_type") or "")
            type_label = "销售订单" if dtype == "so" else ("进货订单" if dtype == "po" else dtype)
            plain = (
                f"{type_label} {d.get('doc_no')} · {d.get('partner_name') or '未填往来'} · "
                f"交期 {d.get('delivery_date')} · {label}"
            )
            all_items.append(
                {
                    "id": d.get("id"),
                    "doc_no": d.get("doc_no") or "",
                    "doc_type": dtype,
                    "type_label": type_label,
                    "doc_date": d.get("doc_date") or "",
                    "partner_name": d.get("partner_name") or "",
                    "salesperson": d.get("salesperson") or "",
                    "gjp_state": d.get("gjp_state") or "",
                    "total_amt": float(d.get("total_amt") or 0),
                    "total_qty": float(d.get("total_qty") or 0),
                    "delivery_date": d.get("delivery_date") or "",
                    "days_left": days_left,
                    "risk": bucket,
                    "risk_label": label,
                    "urgency": round(urgency, 1),
                    "plain": plain,
                }
            )

        overdue_n = sum(1 for x in all_items if x.get("risk") == "overdue")
        due_soon_n = sum(1 for x in all_items if x.get("risk") == "due_soon")
        if risk_f in {"overdue", "due_soon", "soon"}:
            want = "due_soon" if risk_f in {"due_soon", "soon"} else "overdue"
            items = [x for x in all_items if x.get("risk") == want]
        else:
            items = list(all_items)
        items.sort(key=lambda x: (-float(x.get("urgency") or 0), int(x.get("days_left") or 0)))
        capped = items[:limit]
        return {
            "ok": True,
            "report": "delivery_risk",
            "title": "交期风险（已逾期 / 三日内到期）",
            "due_soon_days": soon,
            "items": capped,
            "count": len(capped),
            "overdue_n": overdue_n,
            "due_soon_n": due_soon_n,
            "total_risk_n": overdue_n + due_soon_n,
            "note": "风险提醒，非自动排产。只读复制库未完成销售/进货订单的交货日期；不写原 ERP。",
            "disclaimer": "风险提醒，非自动排产",
            "writes_source_erp": False,
            "readonly": True,
        }

    def _product_count(self) -> int:
        try:
            with self._conn() as con:
                return int(con.execute("SELECT COUNT(*) AS c FROM products").fetchone()["c"] or 0)
        except Exception:  # noqa: BLE001
            return 0

    def _db_signature(self) -> tuple[Any, ...]:
        """库文件 + WAL 的 (mtime_ns, size)：任何进程提交写入都会让它变化，用来校验设置缓存。"""
        sig: list[Any] = []
        for suffix in ("", "-wal"):
            try:
                st = Path(str(self.path) + suffix).stat()
                sig.append((st.st_mtime_ns, st.st_size))
            except OSError:
                sig.append(None)
        return tuple(sig)

    def _setting_raw(self, key: str) -> Any:
        ck = (str(self.path), key)
        sig = self._db_signature()
        hit = _SETTING_CACHE.get(ck)
        if hit is not None and hit[0] == sig and time.monotonic() - hit[2] < _SETTING_CACHE_MAX_AGE:
            return hit
        with self._conn() as con:
            row = con.execute("SELECT value FROM erp_settings WHERE key=?", (key,)).fetchone()
        ent = [sig, row["value"] if row else _MISSING, time.monotonic(), _MISSING]
        # 刚写过（mtime 太新）的库不缓存：文件系统时间戳粒度可能让紧接着的第二次写看起来「没变」
        newest = max((x[0] for x in sig if x), default=0)
        if time.time_ns() - newest > _SETTING_CACHE_SETTLE_NS:
            _SETTING_CACHE[ck] = ent
        return ent

    def get_setting(self, key: str, default: Any = None) -> Any:
        # 菜单 / 权限 / 操作员名册每次请求会读上千次设置；原先每次新开一个 SQLite 连接。
        # 缓存「原始字符串」（每次调用重新 json.loads），调用方改返回值也不会污染缓存。
        raw = self._setting_raw(key)[1]
        if raw is _MISSING:
            return default
        try:
            return json.loads(raw)
        except Exception:  # noqa: BLE001
            return raw

    def get_setting_readonly(self, key: str, default: Any = None) -> Any:
        """同 get_setting，但返回缓存里共享的已解析对象：**调用方不得修改**。只给热路径只读用。"""
        ent = self._setting_raw(key)
        if ent[1] is _MISSING:
            return default
        if ent[3] is _MISSING:
            try:
                ent[3] = json.loads(ent[1])
            except Exception:  # noqa: BLE001
                ent[3] = ent[1]
        return ent[3]

    def set_setting(self, key: str, value: Any) -> Any:
        raw = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
        with self._conn() as con:
            con.execute(
                """INSERT INTO erp_settings(key,value,updated_at) VALUES(?,?,?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
                (key, raw, self._now()),
            )
        return self.get_setting(key)

    ARCHIVE_DEFAULTS: dict[str, list[str]] = {
        "settle": ["现金", "基本户", "支付宝", "微信"],
        "expense": ["差旅费", "快递费", "办公费", "招待费", "其他费用"],
        "income": ["其他收入", "利息收入", "废料收入"],
        "acct": [
            "1001 库存现金",
            "1002 银行存款",
            "1122 应收账款",
            "2202 应付账款",
            "1405 库存商品",
            "5001 主营业务收入",
            "5401 主营业务成本",
            "5602 管理费用",
        ],
        "logistics": ["顺丰", "德邦", "中通", "自提"],
    }

    _ARCHIVE_KEY_MAP: dict[str, tuple[str, str]] = {
        "settle": ("archive_settle", "结算账户"),
        "a_settle": ("archive_settle", "结算账户"),
        "expense": ("archive_expense", "费用科目"),
        "a_expense": ("archive_expense", "费用科目"),
        "income": ("archive_income", "收入科目"),
        "a_income": ("archive_income", "收入科目"),
        "acct": ("archive_acct", "会计科目"),
        "a_acct": ("archive_acct", "会计科目"),
        "logistics": ("archive_logistics", "物流商档案"),
        "a_logistics": ("archive_logistics", "物流商档案"),
    }

    def list_archive(self, kind: str) -> dict[str, Any]:
        """结算账户 / 费用科目 / 收入科目 / 会计科目 / 物流商（设置表，可增删）。"""
        kind = (kind or "").strip().lower()
        if kind not in self._ARCHIVE_KEY_MAP:
            return {"ok": False, "error": f"未知档案类型 {kind}"}
        skey, title = self._ARCHIVE_KEY_MAP[kind]
        default_key = skey.replace("archive_", "")
        rows = self.get_setting(skey, None)
        if not isinstance(rows, list) or not rows:
            rows = list(self.ARCHIVE_DEFAULTS.get(default_key, []))
            self.set_setting(skey, rows)
        return {
            "ok": True,
            "kind": default_key,
            "title": title,
            "rows": [{"name": str(x)} for x in rows if str(x).strip()],
            "note": "档案可增删；开单时收付款/费用可对照选用（非完整总账科目余额）。",
        }

    def add_archive_item(self, kind: str, name: str) -> dict[str, Any]:
        data = self.list_archive(kind)
        if not data.get("ok"):
            return data
        n = str(name or "").strip()
        if not n:
            return {"ok": False, "error": "请填写名称"}
        skey = f"archive_{data['kind']}"
        names = [r["name"] for r in data["rows"]]
        if n not in names:
            names.append(n)
            self.set_setting(skey, names)
        return self.list_archive(data["kind"])

    def remove_archive_item(self, kind: str, name: str) -> dict[str, Any]:
        data = self.list_archive(kind)
        if not data.get("ok"):
            return data
        n = str(name or "").strip()
        skey = f"archive_{data['kind']}"
        names = [r["name"] for r in data["rows"] if r["name"] != n]
        self.set_setting(skey, names)
        return self.list_archive(data["kind"])

    def address_book(self, *, limit: int = 500) -> dict[str, Any]:
        """地址管理：从往来档案汇总联系人/电话/备注（当地址）。"""
        limit = max(1, min(int(limit or 500), 2000))
        partners = self.list_partners(None)[:limit]
        rows = [
            {
                "name": p.get("name") or "",
                "kind": p.get("kind") or "",
                "contact": p.get("contact") or "",
                "phone": p.get("phone") or "",
                "address": p.get("note") or "",
            }
            for p in partners
        ]
        return {
            "ok": True,
            "title": "地址管理",
            "columns": ["往来", "类型", "联系人", "电话", "地址/备注"],
            "rows": rows,
            "note": "地址取自客户/供应商档案备注；改档在「客户/供应商」里保存即可。",
        }

    def doc_type_stats(self) -> dict[str, Any]:
        """单据综合统计：各类型草稿/已过账/作废笔数与金额（对齐管家婆 bill/statistics）。"""
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT doc_type,
                       SUM(CASE WHEN status='draft' THEN 1 ELSE 0 END) AS draft_n,
                       SUM(CASE WHEN status='confirmed' THEN 1 ELSE 0 END) AS conf_n,
                       SUM(CASE WHEN status='void' THEN 1 ELSE 0 END) AS void_n,
                       ROUND(SUM(CASE WHEN status='draft' THEN COALESCE(total_amt,0) ELSE 0 END),2) AS draft_amt,
                       ROUND(SUM(CASE WHEN status='confirmed' THEN COALESCE(total_amt,0) ELSE 0 END),2) AS conf_amt,
                       ROUND(SUM(CASE WHEN status='confirmed' THEN COALESCE(total_qty,0) ELSE 0 END),4) AS conf_qty,
                       MAX(CASE WHEN status='confirmed' THEN doc_date ELSE NULL END) AS last_date
                FROM documents
                GROUP BY doc_type
                ORDER BY conf_n DESC, doc_type
                """
            ).fetchall()
        out = []
        for r in rows:
            dt = r["doc_type"]
            out.append(
                {
                    "doc_type": dt,
                    "label": DOC_TYPES.get(dt, dt),
                    "draft_n": int(r["draft_n"] or 0),
                    "conf_n": int(r["conf_n"] or 0),
                    "void_n": int(r["void_n"] or 0),
                    "draft_amt": float(r["draft_amt"] or 0),
                    "conf_amt": float(r["conf_amt"] or 0),
                    "conf_qty": float(r["conf_qty"] or 0),
                    "last_date": r["last_date"] or "",
                }
            )
        return {
            "ok": True,
            "title": "单据综合统计",
            "columns": ["单据", "草稿", "已过账", "作废", "草稿金额", "过账数量", "过账金额", "最近过账日"],
            "rows": out,
            "note": "数量/金额仅汇总已过账单据；草稿金额单独列示。",
        }

    def partner_category_report(self, kind: str = "customer") -> dict[str, Any]:
        """往来分类树（对齐管家婆）；兼容旧调用名。"""
        from .partner_class_store import PartnerClassStore

        return PartnerClassStore(self).list(kind)

    @staticmethod
    def _mnemonic(name: str) -> str:
        """助记符：有限姓氏首字母表，否则取名首字拼音近似大写。"""
        # 常用姓/名首字母（够用；完整拼音库不引入依赖）
        mp = {
            "张": "Z", "陈": "C", "李": "L", "王": "W", "刘": "L", "裴": "P", "贺": "H",
            "唐": "T", "饶": "R", "马": "M", "林": "L", "付": "F", "周": "Z", "金": "J",
            "正": "Z", "博": "B", "犇": "B", "力": "L", "荣": "R", "毅": "Y", "冲": "C",
            "茂": "M", "华": "H", "凤": "F", "娟": "J", "霜": "S", "琴": "Q", "向": "X",
            "静": "J", "衣": "Y", "非": "F", "洁": "J", "小": "X", "川": "C", "亚": "Y",
            "伶": "L", "涛": "T", "阳": "Y", "经": "J", "理": "L", "管": "G", "员": "Y",
        }
        s = "".join(mp.get(ch, ch.upper() if ch.isascii() else "X") for ch in (name or "").strip())
        return (s[:8] or "XX").upper()

    def list_salespeople(self, q: str = "") -> list[dict[str, Any]]:
        """业务员档案（对齐管家婆：编号/名称/助记符/电话…）。

        空库时用管家婆 SSOT 种入；含试用污染（TRIAL- / [ZEZONG_TRIAL]）时自动换成管家婆名单。
        """
        from .gjp_salespeople_ssot import gjp_salespeople_rows

        rows = self.get_setting("salespeople", None)
        need_seed = not isinstance(rows, list) or not rows
        if isinstance(rows, list) and rows:
            # 试用/乱种数据：编号 TRIAL- 或备注带 ZEZONG_TRIAL，或明显不是管家婆源
            polluted = any(
                str(r.get("code") or "").startswith("TRIAL")
                or "[ZEZONG_TRIAL]" in str(r.get("note") or "")
                or str(r.get("source") or "") == "trial"
                for r in rows
                if isinstance(r, dict)
            )
            # 旧版从操作员花名册种的 E001/刘毅 等，且没有任何 guanjiapo 标记
            from_ops = any(
                str(r.get("id") or "").startswith("sp0") and not r.get("source")
                for r in rows
                if isinstance(r, dict)
            ) and not any(str(r.get("source") or "") == "guanjiapo" for r in rows if isinstance(r, dict))
            if polluted or from_ops:
                need_seed = True
        if need_seed:
            rows = gjp_salespeople_rows()
            self.set_setting("salespeople", rows)
        qq = (q or "").strip().lower()
        out = [dict(r) for r in rows if isinstance(r, dict)]
        out.sort(key=lambda r: int(r.get("sort") or 0) or 9999)
        if qq:
            out = [
                r
                for r in out
                if qq in str(r.get("code") or "").lower()
                or qq in str(r.get("name") or "").lower()
                or qq in str(r.get("mnemonic") or "").lower()
                or qq in str(r.get("phone") or "").lower()
            ]
        return out

    def replace_salespeople_from_gjp(self) -> dict[str, Any]:
        """强制用管家婆业务员 SSOT 整表覆盖（清试用污染）。"""
        from .gjp_salespeople_ssot import gjp_salespeople_rows

        rows = gjp_salespeople_rows()
        self.set_setting("salespeople", rows)
        return {"ok": True, "count": len(rows), "source": "guanjiapo"}

    def upsert_salesperson(self, body: dict[str, Any]) -> dict[str, Any]:
        rows = self.list_salespeople()
        sid = str(body.get("id") or "").strip()
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("请填写业务员名称")
        code = str(body.get("code") or "").strip()
        mnemonic = str(body.get("mnemonic") or "").strip() or self._mnemonic(name)
        payload = {
            "code": code,
            "name": name,
            "mnemonic": mnemonic,
            "join_date": str(body.get("join_date") or "").strip(),
            "phone": str(body.get("phone") or "").strip(),
            "email": str(body.get("email") or "").strip(),
            "note": str(body.get("note") or "").strip(),
            "status": str(body.get("status") or "启用").strip() or "启用",
            "id_card": str(body.get("id_card") or "").strip(),
        }
        if sid:
            hit = next((r for r in rows if str(r.get("id")) == sid), None)
            if not hit:
                raise KeyError(f"业务员不存在: {sid}")
            # 编号唯一
            if payload["code"]:
                clash = next(
                    (r for r in rows if str(r.get("code")) == payload["code"] and str(r.get("id")) != sid),
                    None,
                )
                if clash:
                    raise ValueError(f"编号已存在：{payload['code']}")
            hit.update(payload)
            if not hit.get("code"):
                hit["code"] = f"E{int(hit.get('sort') or 1):03d}"
            self.set_setting("salespeople", rows)
            return dict(hit)
        # 新建
        if not payload["code"]:
            n = len(rows) + 1
            payload["code"] = f"E{n:03d}"
        clash = next((r for r in rows if str(r.get("code")) == payload["code"]), None)
        if clash:
            raise ValueError(f"编号已存在：{payload['code']}")
        new_id = f"sp{int(__import__('time').time()) % 1000000:06d}"
        row = {"id": new_id, "sort": len(rows) + 1, **payload}
        rows.append(row)
        self.set_setting("salespeople", rows)
        return dict(row)

    def delete_salesperson(self, salesperson_id: str) -> bool:
        rows = self.list_salespeople()
        sid = str(salesperson_id or "").strip()
        new_rows = [r for r in rows if str(r.get("id")) != sid]
        if len(new_rows) == len(rows):
            raise KeyError(f"业务员不存在: {sid}")
        self.set_setting("salespeople", new_rows)
        return True

    def move_salesperson(self, salesperson_id: str, *, direction: str) -> list[dict[str, Any]]:
        """业务员排序：up / down / top。"""
        rows = self.list_salespeople()
        sid = str(salesperson_id or "").strip()
        idx = next((i for i, r in enumerate(rows) if str(r.get("id")) == sid), -1)
        if idx < 0:
            raise KeyError(f"业务员不存在: {sid}")
        if direction == "top":
            item = rows.pop(idx)
            rows.insert(0, item)
        elif direction == "up" and idx > 0:
            rows[idx - 1], rows[idx] = rows[idx], rows[idx - 1]
        elif direction == "down" and idx < len(rows) - 1:
            rows[idx + 1], rows[idx] = rows[idx], rows[idx + 1]
        for i, r in enumerate(rows, start=1):
            r["sort"] = i
        self.set_setting("salespeople", rows)
        return rows

    def partner_balances(self, kind: str = "customer") -> list[dict[str, Any]]:
        """简易对账：按往来汇总应收/应付（仅已过账单据）。

        客户应收 ≈ 期初应收 + 销售单 − 销售退货 − 收款
        供应商应付 ≈ 期初应付 + 进货单 − 进货退货 − 付款

        GROUP BY 一次聚合，避免按往来 N+1（数百户时从数秒降到毫秒级）。
        """
        kind = "supplier" if kind == "supplier" else "customer"
        if kind == "customer":
            plus_types = ("outbound", "opening_ar")
            minus_types = ("sales_return", "receipt")
            partner_filter = "customer"
        else:
            plus_types = ("inbound", "opening_ap")
            minus_types = ("purchase_return", "payment")
            partner_filter = "supplier"

        with self._conn() as con:
            partners = {
                str(r["name"]): r
                for r in con.execute(
                    "SELECT id, name, contact, phone, note FROM partners WHERE kind IN (?, 'both') ORDER BY name",
                    (partner_filter,),
                ).fetchall()
                if r["name"]
            }

            def _agg(types: tuple[str, ...]) -> dict[str, float]:
                if not types:
                    return {}
                ph = ",".join("?" * len(types))
                out: dict[str, float] = {}
                for row in con.execute(
                    f"SELECT partner_name AS n, COALESCE(SUM(total_amt),0) AS s FROM documents "
                    f"WHERE doc_type IN ({ph}) AND status='confirmed' "
                    f"AND partner_name IS NOT NULL AND TRIM(partner_name) != '' "
                    f"GROUP BY partner_name",
                    types,
                ).fetchall():
                    out[str(row["n"])] = float(row["s"] or 0)
                return out

            debit_map = _agg(plus_types)
            credit_map = _agg(minus_types)
            names = set(partners) | set(debit_map) | set(credit_map)
            rows_out: list[dict[str, Any]] = []
            for name in names:
                debits = float(debit_map.get(name) or 0)
                credits = float(credit_map.get(name) or 0)
                bal = debits - credits
                if abs(bal) < 0.005 and debits < 0.005:
                    continue
                p = partners.get(name)
                rows_out.append(
                    {
                        "partner_id": (p["id"] if p else None),
                        "name": name,
                        "contact": (p["contact"] if p else "") or "",
                        "phone": (p["phone"] if p else "") or "",
                        "debit": round(debits, 2),
                        "credit": round(credits, 2),
                        "balance": round(bal, 2),
                        "kind": kind,
                        "label": "应收" if kind == "customer" else "应付",
                        "basis": "confirmed_only",
                    }
                )
            rows_out.sort(key=lambda r: abs(float(r["balance"])), reverse=True)
            return rows_out

    def partner_aging(self, kind: str = "customer", *, overdue_days: int = 30) -> list[dict[str, Any]]:
        """超期应收/应付：按往来余额 + 最近一笔已过账单日期估账龄。

        账龄基准与对账一致：只认 confirmed，不把草稿算最近业务日。
        """
        from datetime import date as _date

        balances = self.partner_balances(kind)
        today = _date.today()
        bill_type = "outbound" if kind != "supplier" else "inbound"
        out: list[dict[str, Any]] = []
        with self._conn() as con:
            last_map: dict[str, str] = {}
            for row in con.execute(
                "SELECT partner_name AS n, MAX(doc_date) AS d FROM documents "
                "WHERE doc_type=? AND status='confirmed' "
                "AND partner_name IS NOT NULL AND TRIM(partner_name) != '' "
                "GROUP BY partner_name",
                (bill_type,),
            ).fetchall():
                if row["n"] and row["d"]:
                    last_map[str(row["n"])] = str(row["d"])[:10]
            for b in balances:
                name = b["name"]
                last = last_map.get(name) or ""
                age = 0
                if last:
                    try:
                        y, m, d = [int(x) for x in last.split("-")]
                        age = max(0, (today - _date(y, m, d)).days)
                    except Exception:  # noqa: BLE001
                        age = 0
                bucket = "当期"
                if age >= overdue_days * 3:
                    bucket = f"{overdue_days * 3}+天"
                elif age >= overdue_days * 2:
                    bucket = f"{overdue_days * 2}-{overdue_days * 3}天"
                elif age >= overdue_days:
                    bucket = f"{overdue_days}-{overdue_days * 2}天"
                elif age > 0:
                    bucket = f"0-{overdue_days}天"
                item = dict(b)
                item.update(
                    {
                        "last_bill_date": last,
                        "age_days": age,
                        "bucket": bucket,
                        "overdue": age >= overdue_days and abs(float(b.get("balance") or 0)) >= 0.01,
                        "age_basis": "confirmed_only",
                    }
                )
                out.append(item)
        out.sort(key=lambda r: (0 if r.get("overdue") else 1, -int(r.get("age_days") or 0)))
        return out

    def last_trade_price(
        self,
        *,
        doc_side: str = "sell",
        partner_id: int | None = None,
        partner_name: str = "",
        product_id: int | None = None,
        sku: str = "",
    ) -> dict[str, Any]:
        """开单取价：该往来最近一笔已过账销/进单价（对齐管家婆「上次售价/进价」）。"""
        sell = str(doc_side or "sell").lower() not in {"buy", "purchase", "po", "inbound"}
        doc_type = "outbound" if sell else "inbound"
        sku_s = (sku or "").strip()
        partner_s = (partner_name or "").strip()
        pid = int(product_id or 0)
        part_id = int(partner_id or 0)
        if not sku_s and not pid:
            return {"ok": False, "error": "需要货号或商品"}
        with self._conn() as con:
            cond = ["d.doc_type=?", "d.status='confirmed'", "COALESCE(l.price,0)>0"]
            args: list[Any] = [doc_type]
            if pid > 0:
                cond.append("l.product_id=?")
                args.append(pid)
            elif sku_s:
                cond.append("IFNULL(l.sku,'')=?")
                args.append(sku_s)
            if part_id > 0:
                cond.append("d.partner_id=?")
                args.append(part_id)
            elif partner_s:
                cond.append("IFNULL(d.partner_name,'')=?")
                args.append(partner_s)
            sql = f"""
                SELECT l.price AS price, d.doc_date, d.doc_no, d.partner_name, l.sku, l.product_name
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE {' AND '.join(cond)}
                ORDER BY d.doc_date DESC, d.id DESC, l.id DESC
                LIMIT 1
            """
            row = con.execute(sql, args).fetchone()
            # 无该往来成交价时，回退全库最近成交价
            if row is None and (part_id > 0 or partner_s):
                cond2 = ["d.doc_type=?", "d.status='confirmed'", "COALESCE(l.price,0)>0"]
                args2: list[Any] = [doc_type]
                if pid > 0:
                    cond2.append("l.product_id=?")
                    args2.append(pid)
                elif sku_s:
                    cond2.append("IFNULL(l.sku,'')=?")
                    args2.append(sku_s)
                sql2 = f"""
                    SELECT l.price AS price, d.doc_date, d.doc_no, d.partner_name, l.sku, l.product_name
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    WHERE {' AND '.join(cond2)}
                    ORDER BY d.doc_date DESC, d.id DESC, l.id DESC
                    LIMIT 1
                """
                row = con.execute(sql2, args2).fetchone()
                fallback = True
            else:
                fallback = False
            if row is None:
                return {"ok": True, "found": False, "side": "sell" if sell else "buy"}
            return {
                "ok": True,
                "found": True,
                "side": "sell" if sell else "buy",
                "fallback_global": fallback,
                "price": float(row["price"] or 0),
                "doc_date": row["doc_date"] or "",
                "doc_no": row["doc_no"] or "",
                "partner_name": row["partner_name"] or "",
                "sku": row["sku"] or sku_s,
                "product_name": row["product_name"] or "",
            }

    def trade_price_history(
        self,
        *,
        doc_side: str = "sell",
        partner_id: int | None = None,
        partner_name: str = "",
        product_id: int | None = None,
        sku: str = "",
        limit: int = 8,
    ) -> dict[str, Any]:
        """开单「历史成交价」：该往来（不足则全库）最近 N 笔已过账单价。"""
        sell = str(doc_side or "sell").lower() not in {"buy", "purchase", "po", "inbound"}
        doc_type = "outbound" if sell else "inbound"
        sku_s = (sku or "").strip()
        partner_s = (partner_name or "").strip()
        pid = int(product_id or 0)
        part_id = int(partner_id or 0)
        lim = max(1, min(int(limit or 8), 30))
        if not sku_s and not pid:
            return {"ok": False, "error": "需要货号或商品"}

        def _fetch(con, *, with_partner: bool) -> list[dict[str, Any]]:
            cond = ["d.doc_type=?", "d.status='confirmed'", "COALESCE(l.price,0)>0"]
            args: list[Any] = [doc_type]
            if pid > 0:
                cond.append("l.product_id=?")
                args.append(pid)
            elif sku_s:
                cond.append("IFNULL(l.sku,'')=?")
                args.append(sku_s)
            if with_partner:
                if part_id > 0:
                    cond.append("d.partner_id=?")
                    args.append(part_id)
                elif partner_s:
                    cond.append("IFNULL(d.partner_name,'')=?")
                    args.append(partner_s)
                else:
                    return []
            sql = f"""
                SELECT l.price AS price, d.doc_date, d.doc_no, d.partner_name, l.sku, l.product_name, l.qty
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE {' AND '.join(cond)}
                ORDER BY d.doc_date DESC, d.id DESC, l.id DESC
                LIMIT ?
            """
            args.append(lim)
            return [
                {
                    "price": float(r["price"] or 0),
                    "doc_date": r["doc_date"] or "",
                    "doc_no": r["doc_no"] or "",
                    "partner_name": r["partner_name"] or "",
                    "sku": r["sku"] or sku_s,
                    "product_name": r["product_name"] or "",
                    "qty": float(r["qty"] or 0),
                }
                for r in con.execute(sql, args).fetchall()
            ]

        with self._conn() as con:
            rows = _fetch(con, with_partner=bool(part_id > 0 or partner_s))
            scoped = "partner" if rows else "none"
            if not rows:
                rows = _fetch(con, with_partner=False)
                scoped = "global" if rows else "none"
            return {
                "ok": True,
                "side": "sell" if sell else "buy",
                "scope": scoped,
                "rows": rows,
                "found": bool(rows),
            }

    def order_exec(self, order_type: str = "so", *, limit: int = 200) -> list[dict[str, Any]]:
        """订单执行表：订单数量 vs 已转正式单数量（按 ref_doc_no 关联）。

        口径与 order_converted_qty / 执行态一致：
        - 只计已过账正式单（不含草稿、不含作废）
        - 排除红冲单
        - 表头或明细行 ref_doc_no 任一命中订单号即计入
        """
        order_type = "po" if order_type == "po" else "so"
        bill_type = "inbound" if order_type == "po" else "outbound"
        with self._conn() as con:
            orders = con.execute(
                """
                SELECT id, doc_no, doc_date, partner_name, total_qty, total_amt, status, gjp_state,
                       salesperson, warehouse, created_by
                FROM documents
                WHERE doc_type=? AND status!='void'
                ORDER BY doc_date DESC, id DESC
                LIMIT ?
                """,
                (order_type, limit),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for o in orders:
                ono = o["doc_no"]
                fulfilled = con.execute(
                    """
                    SELECT COALESCE(SUM(d.total_qty),0) q,
                           COALESCE(SUM(d.total_amt),0) a,
                           COUNT(DISTINCT d.id) n
                    FROM documents d
                    WHERE d.doc_type=?
                      AND d.status='confirmed'
                      AND IFNULL(TRIM(d.gjp_state),'') != '红冲单'
                      AND IFNULL(d.remark,'') NOT LIKE '红冲原单：%'
                      AND (
                        IFNULL(d.ref_doc_no,'') = ?
                        OR EXISTS (
                          SELECT 1 FROM document_lines l
                          WHERE l.document_id=d.id AND IFNULL(l.ref_doc_no,'')=?
                        )
                      )
                    """,
                    (bill_type, ono, ono),
                ).fetchone()
                oq = float(o["total_qty"] or 0)
                converted = self.order_converted_qty(str(ono or ""), target_type=bill_type)
                fq = sum(converted.values())
                pct = round(100.0 * fq / oq, 1) if oq > 0 else (100.0 if fq > 0 else 0.0)
                doc = {
                    "id": o["id"],
                    "doc_no": ono,
                    "doc_type": order_type,
                    "status": o["status"],
                    "gjp_state": o["gjp_state"],
                    "lines": [
                        dict(x)
                        for x in con.execute(
                            "SELECT sku, product_name, qty FROM document_lines WHERE document_id=?",
                            (int(o["id"]),),
                        ).fetchall()
                    ],
                }
                exec_state = self.compute_order_exec_state(doc)
                explain = ""
                if fq > oq + 1e-6 and oq > 0:
                    explain = "已转数量大于订单（可能多次超转/补单，需人工核）"
                elif o["status"] == "draft" and fq > 0:
                    explain = "订单仍是草稿但已有过账正式单关联"
                open_qty = max(0.0, oq - fq)
                open_amt = max(0.0, float(o["total_amt"] or 0) - float(fulfilled["a"] or 0))
                days_open = 0
                try:
                    if o["doc_date"]:
                        days_open = max(0, (date.today() - date.fromisoformat(str(o["doc_date"])[:10])).days)
                except Exception:  # noqa: BLE001
                    days_open = 0
                out.append(
                    {
                        "order_id": o["id"],
                        "doc_no": ono,
                        "doc_date": o["doc_date"],
                        "partner_name": o["partner_name"] or "",
                        "salesperson": (o["salesperson"] or o["created_by"] or ""),
                        "warehouse": o["warehouse"] or "",
                        "status": o["status"],
                        "gjp_state": o["gjp_state"] or "",
                        "exec_state": exec_state,
                        "order_qty": oq,
                        "order_amt": float(o["total_amt"] or 0),
                        "fulfilled_qty": fq,
                        "fulfilled_amt": float(fulfilled["a"] or 0),
                        "open_qty": round(open_qty, 4),
                        "open_amt": round(open_amt, 2),
                        "days_open": days_open,
                        "bill_count": int(fulfilled["n"] or 0),
                        "exec_pct": pct,
                        "order_type": order_type,
                        "bill_type": bill_type,
                        "explain": explain,
                        "basis": "confirmed_ref_header_or_line",
                    }
                )
            return out

    def analysis_summary(
        self, kind: str = "sales", *, period: str = "month", dim: str = "overview",
        warehouse: str = "",
    ) -> dict[str, Any]:
        """进货/销售分析摘要。

        dim:
          - overview：KPI + 热销（旧行为）
          - salesperson / partner / product：对齐管家婆销售分析维度明细（含销售毛利）
        """
        dash = self.dashboard(period=period)
        counts = dash.get("counts") or {}
        dim = (dim or "overview").strip().lower()
        warehouse = (warehouse or "").strip()
        if dim in {"salesman", "emp", "员工", "业务员"}:
            dim = "salesperson"
        if dim in {"customer", "客户"}:
            dim = "partner"
        if dim in {"partner_category", "客户分类"}:
            dim = "partner_category"
        if dim in {"goods", "sku", "商品"}:
            dim = "product"
        if dim in {"partner_product", "客户商品", "按客户商品统计"}:
            dim = "partner_product"

        if kind == "purchase":
            from .gjp_p0_reports import enrich_purchase_with_goods, purchase_product_rows

            inbound_amt = 0.0
            inbound_qty = 0.0
            ret_amt = 0.0
            bill_count = 0
            with self._conn() as con:
                d0, d1 = self.period_date_range(period)
                wh_sql = ""
                wh_args: list[Any] = []
                if warehouse:
                    wh_sql = " AND COALESCE(NULLIF(TRIM(warehouse),''),'默认仓') = ?"
                    wh_args = [warehouse]
                if d0 and d1:
                    inbound_amt = float(
                        con.execute(
                            "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                            "WHERE doc_type='inbound' AND status!='void' AND doc_date>=? AND doc_date<=?" + wh_sql,
                            (d0, d1, *wh_args),
                        ).fetchone()["s"]
                        or 0
                    )
                    qty_row = con.execute(
                        "SELECT COALESCE(SUM(qty),0) q FROM document_lines dl JOIN documents d ON d.id=dl.document_id "
                        "WHERE d.doc_type='inbound' AND d.status!='void' AND d.doc_date>=? AND d.doc_date<=?"
                        + (wh_sql.replace("warehouse", "d.warehouse") if wh_sql else ""),
                        (d0, d1, *wh_args),
                    ).fetchone()
                    if qty_row: inbound_qty = float(qty_row["q"] or 0)
                    ret_row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                        "WHERE doc_type='purchase_return' AND status!='void' AND doc_date>=? AND doc_date<=?" + wh_sql,
                        (d0, d1, *wh_args),
                    ).fetchone()
                    if ret_row: ret_amt = float(ret_row["s"] or 0)
                    bill_row = con.execute(
                        "SELECT COUNT(*) c FROM documents "
                        "WHERE doc_type='inbound' AND status!='void' AND doc_date>=? AND doc_date<=?" + wh_sql,
                        (d0, d1, *wh_args),
                    ).fetchone()
                    if bill_row: bill_count = int(bill_row["c"] or 0)
                else:
                    inbound_amt = float(
                        con.execute(
                            "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                            "WHERE doc_type='inbound' AND status!='void'" + wh_sql,
                            (*wh_args,),
                        ).fetchone()["s"]
                        or 0
                    )
                    qty_row = con.execute(
                        "SELECT COALESCE(SUM(qty),0) q FROM document_lines dl JOIN documents d ON d.id=dl.document_id "
                        "WHERE d.doc_type='inbound' AND d.status!='void'"
                        + (wh_sql.replace("warehouse", "d.warehouse") if wh_sql else ""),
                        (*wh_args,),
                    ).fetchone()
                    if qty_row: inbound_qty = float(qty_row["q"] or 0)
                    ret_row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                        "WHERE doc_type='purchase_return' AND status!='void'" + wh_sql,
                        (*wh_args,),
                    ).fetchone()
                    if ret_row: ret_amt = float(ret_row["s"] or 0)
                    bill_row = con.execute(
                        "SELECT COUNT(*) c FROM documents "
                        "WHERE doc_type='inbound' AND status!='void'" + wh_sql,
                        (*wh_args,),
                    ).fetchone()
                    if bill_row: bill_count = int(bill_row["c"] or 0)
                prod_rows = purchase_product_rows(con, d0, d1, warehouse=warehouse)
            # 补品牌/规格/型号/分类
            goods_by_sku: dict[str, dict[str, Any]] = {}
            try:
                from .goods_store import GoodsStore

                gs = GoodsStore(self.cfg)
                for g in (gs.list_products(limit=5000, only_enabled=False) or {}).get("rows") or []:
                    sku = str(g.get("sku") or "")
                    if sku:
                        goods_by_sku[sku] = g
            except Exception:  # noqa: BLE001
                try:
                    with self._conn() as con:
                        if con.execute(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='products'"
                        ).fetchone():
                            for g in con.execute(
                                "SELECT sku, name, unit, brand, spec, model, category FROM products"
                            ).fetchall():
                                goods_by_sku[str(g["sku"])] = dict(g)
                except Exception:  # noqa: BLE001
                    pass
            prod_rows = enrich_purchase_with_goods(prod_rows, goods_by_sku)
            # 分类汇总
            cat_map: dict[str, dict[str, Any]] = {}
            for r in prod_rows:
                cat = str(r.get("category") or "未分类")
                bucket = cat_map.setdefault(
                    cat, {"category": cat, "qty": 0.0, "amt": 0.0, "cost_amt": 0.0, "sku_count": 0}
                )
                bucket["qty"] += float(r.get("qty") or 0)
                bucket["amt"] += float(r.get("amt") or 0)
                bucket["cost_amt"] += float(r.get("cost_amt") or 0)
                bucket["sku_count"] += 1
            cat_rows = sorted(cat_map.values(), key=lambda x: abs(float(x.get("amt") or 0)), reverse=True)
            for c in cat_rows:
                q = float(c["qty"] or 0)
                c["avg_price"] = round(float(c["amt"]) / q, 4) if abs(q) > 0.0001 else 0.0
                c["amt"] = round(float(c["amt"]), 2)
                c["cost_amt"] = round(float(c["cost_amt"]), 2)
            return {
                "kind": "purchase",
                "period": period,
                "dim": dim if dim in {"product", "category"} else "product",
                "warehouse": warehouse or "",
                "date_from": d0,
                "date_to": d1,
                "kpis": {
                    "amt": inbound_amt,
                    "qty": inbound_qty,
                    "ret_amt": ret_amt,
                    "bills": bill_count,
                    "inbound_amt": inbound_amt,
                    "payment_amt": dash.get("payment_amt"),
                    "counts": {
                        "po": counts.get("po"),
                        "inbound": counts.get("inbound"),
                        "payment": counts.get("payment"),
                    },
                },
                "rows": prod_rows,
                "category_rows": cat_rows,
                "trend": dash.get("trend") or [],
            }

        # 销售分析 = 纯销货（不含其他入/出库）；概况四卡另走 dashboard
        from .gjp_kpi import SALES_PURE_FORMULA_ZH, sales_pure_kpi

        d0, d1 = self.period_date_range(period)
        with self._conn() as con:
            def _amt(doc_type: str) -> float:
                if d0 and d1:
                    row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                        "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                        (doc_type, d0, d1),
                    ).fetchone()
                else:
                    row = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                        "WHERE doc_type=? AND status='confirmed'",
                        (doc_type,),
                    ).fetchone()
                return float(row["s"] or 0)

            def _cost(doc_type: str) -> float:
                if d0 and d1:
                    row = con.execute(
                        "SELECT COALESCE(SUM(cost_total),0) s FROM documents "
                        "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                        (doc_type, d0, d1),
                    ).fetchone()
                else:
                    row = con.execute(
                        "SELECT COALESCE(SUM(cost_total),0) s FROM documents "
                        "WHERE doc_type=? AND status='confirmed'",
                        (doc_type,),
                    ).fetchone()
                return float(row["s"] or 0)

            def _cnt(doc_type: str) -> int:
                if d0 and d1:
                    row = con.execute(
                        "SELECT COUNT(*) c FROM documents "
                        "WHERE doc_type=? AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                        (doc_type, d0, d1),
                    ).fetchone()
                else:
                    row = con.execute(
                        "SELECT COUNT(*) c FROM documents "
                        "WHERE doc_type=? AND status='confirmed'",
                        (doc_type,),
                    ).fetchone()
                return int(row["c"] or 0)

            pure = sales_pure_kpi(
                outbound_amt=_amt("outbound"),
                sales_return_amt=_amt("sales_return"),
                outbound_cost=_cost("outbound"),
                sales_return_cost=_cost("sales_return"),
            )
            out_cnt = _cnt("outbound")
            ret_cnt = _cnt("sales_return")

        sales_amt = float(pure["sales_amt"])
        sales_cost = float(pure["sales_cost"])
        gross = float(pure["gross_profit"])
        margin = round(gross / sales_amt * 100.0, 2) if abs(sales_amt) > 0.005 else 0.0
        out: dict[str, Any] = {
            "kind": "sales",
            "period": period,
            "dim": dim,
            "formula": SALES_PURE_FORMULA_ZH,
            "kpis": {
                "sales_amt": sales_amt,
                "sales_cost": sales_cost,
                "gross_profit": gross,
                "margin_pct": margin,
                "receipt_amt": dash.get("receipt_amt"),
                "cost_missing": bool(dash.get("cost_missing")),
                "outbound_count": out_cnt,
                "return_count": ret_cnt,
                "counts": {
                    "so": counts.get("so"),
                    "outbound": out_cnt,
                    "sales_return": ret_cnt,
                    "receipt": counts.get("receipt"),
                },
            },
            "hot_products": dash.get("hot_products") or [],
            "trend": dash.get("trend") or [],
            # 销售分析日趋势：纯销货（不含其他入库），与概况四卡趋势区分
            "trend_days": self._sales_pure_trend_days(period) if period != "all" else [],
            "date_from": d0,
            "date_to": d1,
        }
        if dim in {"salesperson", "partner", "partner_category", "product", "partner_product"}:
            out["rows"] = self._sales_analysis_dim_rows(dim, period)
            tot_amt = sum(float(r.get("sales_amt") or 0) for r in out["rows"])
            tot_cost = sum(float(r.get("sales_cost") or 0) for r in out["rows"])
            tot_gross = sum(float(r.get("gross_profit") or 0) for r in out["rows"])
            out["totals"] = {
                "sales_count": sum(int(r.get("sales_count") or 0) for r in out["rows"]),
                "qty": sum(float(r.get("qty") or 0) for r in out["rows"]),
                "out_qty": sum(float(r.get("out_qty") or 0) for r in out["rows"]),
                "ret_qty": sum(float(r.get("ret_qty") or 0) for r in out["rows"]),
                "sales_amt": tot_amt,
                "sales_cost": tot_cost,
                "cost": sum(float(r.get("cost") or 0) for r in out["rows"]),
                "gross_profit": tot_gross,
                "margin_pct": round(tot_gross / tot_amt * 100.0, 2) if abs(tot_amt) > 0.005 else 0.0,
                "discount_amt": sum(float(r.get("discount_amt") or 0) for r in out["rows"]),
                "ar_balance": sum(float(r.get("ar_balance") or 0) for r in out["rows"]),
                "receipt_amt": sum(float(r.get("receipt_amt") or 0) for r in out["rows"]),
                "out_amt": sum(float(r.get("out_amt") or 0) for r in out["rows"]),
                "ret_amt": sum(float(r.get("ret_amt") or 0) for r in out["rows"]),
            }
        elif dim == "overview":
            # 概况页：同期 TOP 商品（纯销货）供排行卡使用
            out["rows"] = self._sales_analysis_dim_rows("product", period)[:20]
            out["totals"] = {
                "sales_count": out_cnt,
                "qty": 0.0,
                "sales_amt": sales_amt,
                "sales_cost": sales_cost,
                "gross_profit": gross,
                "margin_pct": margin,
            }
        return out

    def _sales_analysis_dim_rows(self, dim: str, period: str) -> list[dict[str, Any]]:
        """销售分析维度：纯销货口径（出库−销退；成本净退货）——学管家婆冲回，不含其他入/出库。"""
        from .gjp_kpi import sales_pure_kpi

        d0, d1 = self.period_date_range(period)
        date_sql = ""
        args: list[Any] = []
        if d0 and d1:
            date_sql = " AND d.doc_date>=? AND d.doc_date<=?"
            args.extend([d0, d1])

        if dim == "salesperson":
            key_sql = (
                "COALESCE(NULLIF(TRIM(d.salesperson),''), NULLIF(TRIM(d.created_by),''), '(未填)')"
            )
            label = "salesperson"
        elif dim == "partner":
            key_sql = "COALESCE(NULLIF(TRIM(d.partner_name),''), '(未填往来)')"
            label = "partner_name"
        elif dim == "partner_category":
            # 客户分类汇总：按 partners.category 聚合
            with self._conn() as con:
                sql = f"""
                SELECT COALESCE(NULLIF(TRIM(p.category),''), '(未分类)') AS dim_key,
                       COUNT(DISTINCT CASE WHEN d.doc_type='outbound' THEN d.id END) AS sales_count,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE 0 END),0) AS out_qty,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_qty ELSE 0 END),0) AS ret_qty,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty
                                         WHEN d.doc_type='sales_return' THEN -d.total_qty ELSE 0 END),0) AS qty,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE 0 END),0) AS out_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_amt ELSE 0 END),0) AS ret_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.cost_total ELSE 0 END),0) AS out_cost,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.cost_total ELSE 0 END),0) AS ret_cost
                FROM documents d
                LEFT JOIN partners p ON p.name=d.partner_name AND p.kind IN ('customer','both')
                WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
                GROUP BY 1
                ORDER BY (out_amt - ret_amt) DESC
                """
                rows = con.execute(sql, args).fetchall()
            total_amt = sum(
                float(sales_pure_kpi(
                    outbound_amt=float(r["out_amt"] or 0),
                    sales_return_amt=float(r["ret_amt"] or 0),
                    outbound_cost=float(r["out_cost"] or 0),
                    sales_return_cost=float(r["ret_cost"] or 0),
                )["sales_amt"])
                for r in rows
            ) or 1.0
            out = []
            for r in rows:
                k = sales_pure_kpi(
                    outbound_amt=float(r["out_amt"] or 0),
                    sales_return_amt=float(r["ret_amt"] or 0),
                    outbound_cost=float(r["out_cost"] or 0),
                    sales_return_cost=float(r["ret_cost"] or 0),
                )
                amt = float(k["sales_amt"])
                gross = float(k["gross_profit"])
                out.append({
                    "name": r["dim_key"],
                    "partner_category": r["dim_key"],
                    "sales_count": int(r["sales_count"] or 0),
                    "qty": float(r["qty"] or 0),
                    "out_qty": float(r["out_qty"] or 0),
                    "ret_qty": float(r["ret_qty"] or 0),
                    "out_amt": float(r["out_amt"] or 0),
                    "ret_amt": float(r["ret_amt"] or 0),
                    "sales_amt": amt,
                    "sales_cost": float(k["sales_cost"]),
                    "gross_profit": gross,
                    "margin_pct": round(gross / amt * 100.0, 2) if abs(amt) > 0.005 else 0.0,
                    "share_pct": round(100.0 * amt / total_amt, 2),
                })
            return out
        elif dim == "partner_product":
            with self._conn() as con:
                sql = f"""
                SELECT COALESCE(NULLIF(TRIM(d.partner_name),''), '(未填往来)') AS partner_name,
                       COALESCE(NULLIF(TRIM(p.category),''), '未分类') AS partner_category,
                       COALESCE(NULLIF(TRIM(l.sku),''), '(无货号)') AS sku,
                       MAX(COALESCE(NULLIF(TRIM(l.product_name),''), l.sku, '(未填)')) AS product_name,
                       COUNT(DISTINCT CASE WHEN d.doc_type='outbound' THEN d.id END) AS sales_count,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.qty
                                         WHEN d.doc_type='sales_return' THEN -l.qty ELSE 0 END),0) AS qty,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.amount ELSE 0 END),0) AS out_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN l.amount ELSE 0 END),0) AS ret_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.cost_total ELSE 0 END),0) AS out_cost,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN l.cost_total ELSE 0 END),0) AS ret_cost
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                LEFT JOIN partners p ON p.name=d.partner_name AND p.kind IN ('customer','both')
                WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
                GROUP BY 1, 2, 3
                ORDER BY (out_amt - ret_amt) DESC
                LIMIT 200
                """
                rows = con.execute(sql, args).fetchall()
            out = []
            for r in rows:
                k = sales_pure_kpi(
                    outbound_amt=float(r["out_amt"] or 0),
                    sales_return_amt=float(r["ret_amt"] or 0),
                    outbound_cost=float(r["out_cost"] or 0),
                    sales_return_cost=float(r["ret_cost"] or 0),
                )
                amt = float(k["sales_amt"])
                gross = float(k["gross_profit"])
                out.append(
                    {
                        "partner_name": r["partner_name"],
                        "partner_category": r["partner_category"],
                        "sku": r["sku"],
                        "product_name": r["product_name"],
                        "name": f"{r['partner_name']} · {r['product_name']}",
                        "sales_count": int(r["sales_count"] or 0),
                        "qty": float(r["qty"] or 0),
                        "out_amt": float(r["out_amt"] or 0),
                        "ret_amt": float(r["ret_amt"] or 0),
                        "sales_amt": amt,
                        "sales_cost": float(k["sales_cost"]),
                        "gross_profit": gross,
                        "margin_pct": round(gross / amt * 100.0, 2) if abs(amt) > 0.005 else 0.0,
                        "share_pct": 0.0,
                    }
                )
            total_amt = sum(float(x["sales_amt"]) for x in out) or 1.0
            for x in out:
                x["share_pct"] = round(100.0 * float(x["sales_amt"]) / total_amt, 2)
            return out
        else:
            with self._conn() as con:
                sql = f"""
                SELECT COALESCE(NULLIF(TRIM(l.sku),''), '(无货号)') AS sku,
                       MAX(COALESCE(NULLIF(TRIM(l.product_name),''), l.sku, '(未填)')) AS product_name,
                       COUNT(DISTINCT CASE WHEN d.doc_type='outbound' THEN d.id END) AS sales_count,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.qty
                                         WHEN d.doc_type='sales_return' THEN -l.qty ELSE 0 END),0) AS qty,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.amount ELSE 0 END),0) AS out_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN l.amount ELSE 0 END),0) AS ret_amt,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN l.cost_total ELSE 0 END),0) AS out_cost,
                       COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN l.cost_total ELSE 0 END),0) AS ret_cost
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
                GROUP BY 1
                ORDER BY (out_amt - ret_amt) DESC
                LIMIT 200
                """
                rows = con.execute(sql, args).fetchall()
            out = []
            for r in rows:
                k = sales_pure_kpi(
                    outbound_amt=float(r["out_amt"] or 0),
                    sales_return_amt=float(r["ret_amt"] or 0),
                    outbound_cost=float(r["out_cost"] or 0),
                    sales_return_cost=float(r["ret_cost"] or 0),
                )
                amt = float(k["sales_amt"])
                gross = float(k["gross_profit"])
                out.append(
                    {
                        "sku": r["sku"],
                        "product_name": r["product_name"],
                        "name": r["product_name"],
                        "sales_count": int(r["sales_count"] or 0),
                        "qty": float(r["qty"] or 0),
                        "out_amt": float(r["out_amt"] or 0),
                        "ret_amt": float(r["ret_amt"] or 0),
                        "sales_amt": amt,
                        "sales_cost": float(k["sales_cost"]),
                        "gross_profit": gross,
                        "margin_pct": round(gross / amt * 100.0, 2) if abs(amt) > 0.005 else 0.0,
                        "share_pct": 0.0,
                    }
                )
            total_amt = sum(float(x["sales_amt"]) for x in out) or 1.0
            for x in out:
                x["share_pct"] = round(100.0 * float(x["sales_amt"]) / total_amt, 2)
            return out

        with self._conn() as con:
            sql = f"""
            SELECT {key_sql} AS dim_key,
                   COUNT(CASE WHEN d.doc_type='outbound' THEN 1 END) AS sales_count,
                   COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE 0 END),0) AS out_qty,
                   COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_qty ELSE 0 END),0) AS ret_qty,
                   COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty
                                     WHEN d.doc_type='sales_return' THEN -d.total_qty ELSE 0 END),0) AS qty,
                   COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE 0 END),0) AS out_amt,
                   COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_amt ELSE 0 END),0) AS ret_amt,
                   COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.cost_total ELSE 0 END),0) AS out_cost,
                   COALESCE(SUM(CASE WHEN d.doc_type='sales_return' THEN d.cost_total ELSE 0 END),0) AS ret_cost,
                   MIN(CASE WHEN d.doc_type IN ('outbound','sales_return') THEN d.doc_date END) AS first_trade_date,
                   MAX(CASE WHEN d.doc_type IN ('outbound','sales_return') THEN d.doc_date END) AS last_trade_date
            FROM documents d
            WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
            GROUP BY 1
            ORDER BY (out_amt - ret_amt) DESC
            LIMIT 200
            """
            rows = con.execute(sql, args).fetchall()
            # 期间回款（仅客户维度用）
            receipt_map: dict[str, float] = {}
            if dim == "partner":
                rsql = (
                    "SELECT COALESCE(NULLIF(TRIM(partner_name),''),'(未填往来)') AS n, "
                    "COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE status='confirmed' AND doc_type='receipt'"
                )
                rargs: list[Any] = []
                if d0 and d1:
                    rsql += " AND doc_date>=? AND doc_date<=?"
                    rargs.extend([d0, d1])
                rsql += " GROUP BY 1"
                for rr in con.execute(rsql, rargs).fetchall():
                    receipt_map[str(rr["n"])] = float(rr["s"] or 0)
            # 业务员：折扣额（原价−成交价）+ 期间回款（按业务员归集，估应收）
            discount_map: dict[str, float] = {}
            sp_receipt_map: dict[str, float] = {}
            if dim == "salesperson":
                dsql = f"""
                SELECT {key_sql} AS dim_key,
                       COALESCE(SUM(CASE
                         WHEN d.doc_type='outbound'
                           THEN (COALESCE(l.price,0)*COALESCE(l.qty,0) - COALESCE(l.amount,0))
                         WHEN d.doc_type='sales_return'
                           THEN -(COALESCE(l.price,0)*COALESCE(l.qty,0) - COALESCE(l.amount,0))
                         ELSE 0 END),0) AS discount_amt
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
                GROUP BY 1
                """
                for rr in con.execute(dsql, args).fetchall():
                    discount_map[str(rr["dim_key"] or "")] = float(rr["discount_amt"] or 0)
                # 回款：有业务员字段则直接归集；否则按「该客户本期主销业务员」分摊
                rsql2 = (
                    "SELECT COALESCE(NULLIF(TRIM(salesperson),''), NULLIF(TRIM(created_by),''), '') AS sp, "
                    "COALESCE(NULLIF(TRIM(partner_name),''), '') AS pn, "
                    "COALESCE(SUM(total_amt),0) AS s FROM documents "
                    "WHERE status='confirmed' AND doc_type='receipt'"
                )
                rargs2: list[Any] = []
                if d0 and d1:
                    rsql2 += " AND doc_date>=? AND doc_date<=?"
                    rargs2.extend([d0, d1])
                rsql2 += " GROUP BY 1, 2"
                # 本期各客户主销业务员
                primary_sp: dict[str, str] = {}
                primary_sp_amt: dict[str, float] = {}
                psql = f"""
                SELECT COALESCE(NULLIF(TRIM(partner_name),''), '') AS pn,
                       {key_sql} AS sp,
                       COALESCE(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt
                                         WHEN d.doc_type='sales_return' THEN -d.total_amt ELSE 0 END),0) AS amt
                FROM documents d
                WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return')
                  AND partner_name IS NOT NULL AND TRIM(partner_name)!=''{date_sql}
                GROUP BY 1, 2
                """
                for pr in con.execute(psql, args).fetchall():
                    pn = str(pr["pn"] or "")
                    sp = str(pr["sp"] or "")
                    amt = float(pr["amt"] or 0)
                    if not pn:
                        continue
                    if amt > float(primary_sp_amt.get(pn, -1e18)):
                        primary_sp[pn] = sp
                        primary_sp_amt[pn] = amt
                for rr in con.execute(rsql2, rargs2).fetchall():
                    sp = str(rr["sp"] or "").strip()
                    pn = str(rr["pn"] or "").strip()
                    s = float(rr["s"] or 0)
                    if not sp:
                        sp = str(primary_sp.get(pn) or "(未填)")
                    if not sp:
                        sp = "(未填)"
                    sp_receipt_map[sp] = sp_receipt_map.get(sp, 0.0) + s
        bal_map: dict[str, float] = {}
        cat_map: dict[str, str] = {}
        discount_partner_map: dict[str, float] = {}
        if dim == "partner":
            for b in self.partner_balances("customer"):
                bal_map[str(b.get("name") or "")] = float(b.get("balance") or 0)
            with self._conn() as con:
                for pr in con.execute(
                    "SELECT name, COALESCE(NULLIF(TRIM(category),''), '未分类') AS cat "
                    "FROM partners WHERE kind IN ('customer','both')"
                ).fetchall():
                    cat_map[str(pr["name"] or "")] = str(pr["cat"] or "未分类")
            # 优惠 = sum(l.price*l.qty - l.amount) per partner
            dsql = f"""
            SELECT COALESCE(NULLIF(TRIM(d.partner_name),''),'(未填往来)') AS dim_key,
                   COALESCE(SUM(CASE
                     WHEN d.doc_type='outbound'
                       THEN (COALESCE(l.price,0)*COALESCE(l.qty,0) - COALESCE(l.amount,0))
                     WHEN d.doc_type='sales_return'
                       THEN -(COALESCE(l.price,0)*COALESCE(l.qty,0) - COALESCE(l.amount,0))
                     ELSE 0 END),0) AS discount_amt
            FROM document_lines l
            JOIN documents d ON d.id=l.document_id
            WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return'){date_sql}
            GROUP BY 1
            """
            dargs: list[Any] = list(args) if args else []
            with self._conn() as con2:
                for dr in con2.execute(dsql, dargs).fetchall():
                    discount_partner_map[str(dr["dim_key"] or "")] = float(dr["discount_amt"] or 0)
        out = []
        for r in rows:
            k = sales_pure_kpi(
                outbound_amt=float(r["out_amt"] or 0),
                sales_return_amt=float(r["ret_amt"] or 0),
                outbound_cost=float(r["out_cost"] or 0),
                sales_return_cost=float(r["ret_cost"] or 0),
            )
            amt = float(k["sales_amt"])
            gross = float(k["gross_profit"])
            name = str(r["dim_key"] or "")
            disc = round(float(discount_map.get(name, 0.0)), 2) if dim == "salesperson" else (
                round(float(discount_partner_map.get(name, 0.0)), 2) if dim == "partner" else 0.0
            )
            receipt_sp = float(sp_receipt_map.get(name, 0.0)) if dim == "salesperson" else 0.0
            # 业务员应收 ≈ 本期实际销售 − 本期归集回款（下限 0，对齐管家婆「未结清」观感）
            ar_sp = round(max(0.0, amt - receipt_sp), 2) if dim == "salesperson" else None
            first_trade = r["first_trade_date"] if dim == "partner" else None
            last_trade = r["last_trade_date"] if dim == "partner" else None
            # 成本(元) = 出库成本（未减退货），销售成本(元) = 出库成本−退货成本（已减退货）
            cost_before_return = float(r["out_cost"] or 0) if dim in ("partner", "salesperson") else None
            row = {
                label: name,
                "name": name,
                "partner_category": cat_map.get(name, "未分类") if dim == "partner" else None,
                "sales_count": int(r["sales_count"] or 0),
                "qty": float(r["qty"] or 0),
                "out_qty": float(r["out_qty"] or 0),
                "ret_qty": float(r["ret_qty"] or 0),
                "out_amt": float(r["out_amt"] or 0),
                "ret_amt": float(r["ret_amt"] or 0),
                "sales_amt": amt,
                "sales_cost": float(k["sales_cost"]),
                "gross_profit": gross,
                "margin_pct": round(gross / amt * 100.0, 2) if abs(amt) > 0.005 else 0.0,
                "cost": round(cost_before_return, 2) if cost_before_return is not None else None,
                "cost_comment": "出库成本未减退货" if cost_before_return is not None else None,
                "discount_amt": disc,
                "share_pct": 0.0,
                "receipt_amt_period": round(receipt_sp, 2) if dim == "salesperson" else None,
                "ar_balance": (
                    round(bal_map.get(name, 0.0), 2) if dim == "partner"
                    else ar_sp
                ),
                "receipt_amt": round(receipt_map.get(name, 0.0), 2) if dim == "partner" else (
                    round(receipt_sp, 2) if dim == "salesperson" else None
                ),
                "invoice_amt": None,  # 管家婆字段，本地库暂未持
                "pre_receive": None,  # 管家婆字段，本地库暂未持
                "un_invoice": None,  # 管家婆字段，本地库暂未持
                "first_trade_date": first_trade,
                "last_trade_date": last_trade,
            }
            out.append(row)
        total_amt = sum(float(x["sales_amt"]) for x in out) or 1.0
        for x in out:
            x["share_pct"] = round(100.0 * float(x["sales_amt"]) / total_amt, 2)
        return out

    @staticmethod
    def _shift_range_years(d0: str | None, d1: str | None, years: int = -1) -> tuple[str | None, str | None]:
        """把闭区间日期整体平移 N 年（用于同比）。"""
        if not d0 or not d1:
            return None, None

        def _shift(iso: str) -> str:
            d = date.fromisoformat(iso[:10])
            try:
                return d.replace(year=d.year + years).isoformat()
            except ValueError:
                # 2/29 → 2/28
                return d.replace(year=d.year + years, day=28).isoformat()

        return _shift(d0), _shift(d1)

    @staticmethod
    def _pct_change(cur: float, prev: float | None) -> float | None:
        if prev is None:
            return None
        if abs(float(prev)) < 1e-9:
            return None
        return round((float(cur) - float(prev)) / abs(float(prev)) * 100, 2)

    def _sales_net_totals(
        self,
        d0: str | None,
        d1: str | None,
        *,
        biz_type: str = "",
    ) -> dict[str, float]:
        """期间内净销售 KPI：金额/数量/毛利（已过账出库−销退）。"""
        from .gjp_kpi import sales_pure_kpi

        where = "status='confirmed' AND doc_type IN ('outbound','sales_return')"
        args: list[Any] = []
        if d0 and d1:
            where += " AND doc_date>=? AND doc_date<=?"
            args.extend([d0, d1])
        biz_map = {"wholesale": "wholesale", "retail": "retail"}
        with self._conn() as con:
            if biz_type in biz_map:
                try:
                    con.execute("SELECT biz_type FROM documents LIMIT 0")
                    where += " AND COALESCE(biz_type,'') = ?"
                    args.append(biz_map[biz_type])
                except Exception:  # noqa: BLE001
                    pass
            row = con.execute(
                f"""
                SELECT
                  ROUND(SUM(CASE WHEN doc_type='outbound' THEN total_qty ELSE 0 END), 4) AS out_qty,
                  ROUND(SUM(CASE WHEN doc_type='sales_return' THEN total_qty ELSE 0 END), 4) AS ret_qty,
                  ROUND(SUM(CASE WHEN doc_type='outbound' THEN total_amt ELSE 0 END), 2) AS out_amt,
                  ROUND(SUM(CASE WHEN doc_type='sales_return' THEN total_amt ELSE 0 END), 2) AS ret_amt,
                  ROUND(SUM(CASE WHEN doc_type='outbound' THEN cost_total ELSE 0 END), 2) AS out_cost,
                  ROUND(SUM(CASE WHEN doc_type='sales_return' THEN cost_total ELSE 0 END), 2) AS ret_cost
                FROM documents
                WHERE {where}
                """,
                args,
            ).fetchone()
        k = sales_pure_kpi(
            outbound_amt=float(row["out_amt"] or 0),
            sales_return_amt=float(row["ret_amt"] or 0),
            outbound_cost=float(row["out_cost"] or 0),
            sales_return_cost=float(row["ret_cost"] or 0),
        )
        actual_qty = float(row["out_qty"] or 0) - float(row["ret_qty"] or 0)
        return {
            "sales_amt": float(k["sales_amt"]),
            "actual_qty": round(actual_qty, 4),
            "gross": float(k["gross_profit"]),
            "ar": float(k["sales_amt"]),
            "profit": float(k["gross_profit"]),
            "out_qty": float(row["out_qty"] or 0),
            "ret_qty": float(row["ret_qty"] or 0),
        }

    def _sales_mom_yoy(
        self,
        period: str,
        d0: str | None,
        d1: str | None,
        *,
        biz_type: str = "",
        cur: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """销售报表 KPI 环比/同比（百分点）。"""
        cur = cur or self._sales_net_totals(d0, d1, biz_type=biz_type)
        prev_key = self._prev_period_key(period)
        prev_d0, prev_d1 = self.period_date_range(prev_key) if prev_key else (None, None)
        prev = self._sales_net_totals(prev_d0, prev_d1, biz_type=biz_type) if prev_d0 else None
        y0, y1 = self._shift_range_years(d0, d1, -1)
        yoy = self._sales_net_totals(y0, y1, biz_type=biz_type) if y0 else None
        keys = ("sales_amt", "actual_qty", "gross", "ar", "profit")
        mom_pct = {k: self._pct_change(cur.get(k, 0), (prev or {}).get(k) if prev else None) for k in keys}
        yoy_pct = {k: self._pct_change(cur.get(k, 0), (yoy or {}).get(k) if yoy else None) for k in keys}
        return {
            "mom": mom_pct,
            "yoy": yoy_pct,
            "prev_period": prev_key,
            "prev_date_from": prev_d0,
            "prev_date_to": prev_d1,
            "yoy_date_from": y0,
            "yoy_date_to": y1,
        }

    def sales_report(
        self, kind: str = "daily", *, period: str = "month", limit: int = 500,
        biz_type: str = "", granularity: str = "day",
        rank_dim: str = "product", order_by: str = "amt",
    ) -> dict[str, Any]:
        """销售类报表（对齐管家婆：日报 / 排行 / 明细，不再互相借用同一薄页）。
        - biz_type: ""=全部, "wholesale"=批发, "retail"=零售
        - granularity: "day"|"week"|"month"|"quarter"|"year" 聚合粒度
        - rank_dim: product|partner|salesperson；order_by: amt|qty
        """
        kind = (kind or "daily").strip().lower()
        if kind in {"r_sales_daily", "day", "日报"}:
            kind = "daily"
        if kind in {"r_sales_rank", "ranking", "排行"}:
            kind = "rank"
        if kind in {"r_sales_detail", "明细", "lines"}:
            kind = "detail"
        limit = max(1, min(int(limit or 500), 2000))
        d0, d1 = self.period_date_range(period)
        from .gjp_kpi import SALES_PURE_FORMULA_ZH, sales_pure_kpi

        basis = "仅已过账销售单/销退；草稿不计；成本净退货（对齐管家婆）"

        if kind == "daily":
            with self._conn() as con:
                where = "d.status='confirmed' AND d.doc_type IN ('outbound','sales_return')"
                args: list[Any] = []
                if d0 and d1:
                    where += " AND d.doc_date>=? AND d.doc_date<=?"
                    args.extend([d0, d1])
                # 批发/零售业务过滤（列不存在时跳过，保留全部数据）
                biz_map = {"wholesale": "wholesale", "retail": "retail"}
                has_biz_col = False
                if biz_type in biz_map:
                    try:
                        con.execute("SELECT biz_type FROM documents LIMIT 0")
                        has_biz_col = True
                    except Exception:  # noqa: BLE001
                        pass
                if biz_type in biz_map and has_biz_col:
                    where += " AND COALESCE(d.biz_type,'') = ?"
                    args.append(biz_map[biz_type])
                # 聚合粒度
                gran = granularity or "day"
                if gran == "week":
                    day_expr = "STRFTIME('%Y-W%W', d.doc_date)"
                elif gran == "month":
                    day_expr = "STRFTIME('%Y-%m', d.doc_date)"
                elif gran == "quarter":
                    day_expr = "STRFTIME('%Y', d.doc_date) || '-Q' || CAST((CAST(STRFTIME('%m', d.doc_date) AS INTEGER)+2)/3 AS TEXT)"
                elif gran == "year":
                    day_expr = "STRFTIME('%Y', d.doc_date)"
                else:
                    day_expr = "d.doc_date"
                rows = con.execute(
                    f"""
                    SELECT {day_expr} AS day,
                           SUM(CASE WHEN d.doc_type='outbound' THEN 1 ELSE 0 END) AS out_cnt,
                           SUM(CASE WHEN d.doc_type='sales_return' THEN 1 ELSE 0 END) AS ret_cnt,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE 0 END), 4) AS out_qty,
                           ROUND(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_qty ELSE 0 END), 4) AS ret_qty,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE 0 END), 2) AS out_amt,
                           ROUND(SUM(CASE WHEN d.doc_type='sales_return' THEN d.total_amt ELSE 0 END), 2) AS ret_amt,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.cost_total ELSE 0 END), 2) AS out_cost,
                           ROUND(SUM(CASE WHEN d.doc_type='sales_return' THEN d.cost_total ELSE 0 END), 2) AS ret_cost
                    FROM documents d
                    WHERE {where}
                    GROUP BY day
                    ORDER BY day DESC
                    LIMIT ?
                    """,
                    (*args, limit),
                ).fetchall()
            out_rows = []
            tot = {"out_amt": 0.0, "ret_amt": 0.0, "sales_amt": 0.0, "cost": 0.0, "gross": 0.0}
            for r in rows:
                out_amt = float(r["out_amt"] or 0)
                ret_amt = float(r["ret_amt"] or 0)
                k = sales_pure_kpi(
                    outbound_amt=out_amt,
                    sales_return_amt=ret_amt,
                    outbound_cost=float(r["out_cost"] or 0),
                    sales_return_cost=float(r["ret_cost"] or 0),
                )
                sales = float(k["sales_amt"])
                cost = float(k["sales_cost"])
                gross = float(k["gross_profit"])
                tot["out_amt"] += out_amt
                tot["ret_amt"] += ret_amt
                tot["sales_amt"] += sales
                tot["cost"] += cost
                tot["gross"] += gross
                out_rows.append(
                    {
                        "day": r["day"],
                        "out_cnt": int(r["out_cnt"] or 0),
                        "ret_cnt": int(r["ret_cnt"] or 0),
                        "out_qty": float(r["out_qty"] or 0),
                        "ret_qty": float(r["ret_qty"] or 0),
                        "out_amt": out_amt,
                        "ret_amt": ret_amt,
                        "sales_amt": round(sales, 2),
                        "cost": round(cost, 2),
                        "gross_profit": round(gross, 2),
                        "ar": round(sales, 2),  # 应收=实际销售金额
                        "profit": round(gross, 2),  # 利润=毛利（暂不考虑费用分摊）
                    }
                )
            cur_tot = self._sales_net_totals(d0, d1, biz_type=biz_type)
            cmp = self._sales_mom_yoy(period, d0, d1, biz_type=biz_type, cur=cur_tot)
            return {
                "ok": True,
                "kind": "daily",
                "title": "销售日报",
                "period": period,
                "biz_type": biz_type or "",
                "granularity": granularity or "day",
                "date_from": d0,
                "date_to": d1,
                "note": f"{basis}。{SALES_PURE_FORMULA_ZH}",
                "columns": [
                    "日期", "出库单", "销退单", "出库数量", "销退数量",
                    "出库金额", "销退金额", "实际销售", "销售成本", "销售毛利",
                ],
                "rows": out_rows,
                "totals": {
                    "out_amt": round(tot["out_amt"], 2),
                    "ret_amt": round(tot["ret_amt"], 2),
                    "sales_amt": round(cur_tot["sales_amt"], 2),
                    "cost": round(cur_tot["sales_amt"] - cur_tot["gross"], 2),
                    "gross": round(cur_tot["gross"], 2),
                    "out_qty": round(cur_tot["out_qty"], 4),
                    "ret_qty": round(cur_tot["ret_qty"], 4),
                },
                "mom": cmp["mom"],
                "yoy": cmp["yoy"],
                "compare_meta": {
                    "prev_period": cmp["prev_period"],
                    "prev_date_from": cmp["prev_date_from"],
                    "prev_date_to": cmp["prev_date_to"],
                    "yoy_date_from": cmp["yoy_date_from"],
                    "yoy_date_to": cmp["yoy_date_to"],
                },
                "basis": "confirmed_only_net_return_cost",
            }

        if kind == "rank":
            # 排行维度：商品(管家婆19列) / 客户 / 业务员；排序：金额|数量
            rdim = (rank_dim or "product").strip().lower()
            if rdim in {"customer", "partner", "客户"}:
                rdim = "partner"
            elif rdim in {"sp", "person", "salesperson", "业务员"}:
                rdim = "salesperson"
            else:
                rdim = "product"
            ob = (order_by or "amt").strip().lower()
            if ob not in {"amt", "qty", "amount", "数量", "金额"}:
                ob = "amt"
            if ob in {"amount", "金额"}:
                ob = "amt"
            if ob in {"数量"}:
                ob = "qty"

            if rdim in {"partner", "salesperson"}:
                with self._conn() as con:
                    wheres = ["d.status='confirmed'", "d.doc_type IN ('outbound','sales_return')"]
                    args_r: list[Any] = []
                    if d0 and d1:
                        wheres.append("d.doc_date>=? AND d.doc_date<=?")
                        args_r.extend([d0, d1])
                    where_clause = " AND ".join(wheres)
                    if rdim == "partner":
                        key_expr = "COALESCE(NULLIF(TRIM(d.partner_name),''), '（未填）')"
                        key_lab = "客户"
                    else:
                        key_expr = "COALESCE(NULLIF(TRIM(d.salesperson),''), NULLIF(TRIM(d.created_by),''), '（未填）')"
                        key_lab = "业务员"
                    order_sql = "qty DESC" if ob == "qty" else "sales_amt DESC"
                    rows = con.execute(
                        f"""
                        SELECT {key_expr} AS dim_name,
                               COUNT(DISTINCT d.id) AS bill_cnt,
                               ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE -d.total_qty END), 4) AS qty,
                               ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE -d.total_amt END), 2) AS sales_amt
                        FROM documents d
                        WHERE {where_clause}
                        GROUP BY dim_name
                        ORDER BY {order_sql}
                        LIMIT ?
                        """,
                        (*args_r, limit),
                    ).fetchall()
                ranked = []
                tot_amt = 0.0
                for i, r in enumerate(rows, start=1):
                    amt = float(r["sales_amt"] or 0)
                    tot_amt += amt
                    ranked.append({
                        "rank": i,
                        "dim_name": r["dim_name"],
                        "bill_cnt": int(r["bill_cnt"] or 0),
                        "base_qty": float(r["qty"] or 0),
                        "sales_amt": amt,
                    })
                for rr in ranked:
                    rr["share_pct"] = round(rr["sales_amt"] / tot_amt * 100, 2) if abs(tot_amt) > 0.005 else 0.0
                return {
                    "ok": True,
                    "kind": "rank",
                    "rank_dim": rdim,
                    "order_by": ob,
                    "title": "销售排行报表",
                    "period": period,
                    "date_from": d0,
                    "date_to": d1,
                    "note": f"{basis}。排名对象={key_lab}；按{'数量' if ob=='qty' else '金额'}排序。",
                    "columns": [key_lab, "销售笔数", "实际销售数量", "实际销售金额(元)", "占比%", "排名"],
                    "rows": ranked,
                    "totals": {"sales_amt": round(tot_amt, 2)},
                    "basis": "confirmed_only",
                }

            # 管家婆 1:1 销售排行：19 列含多单位拆解 + 库存（商品维）
            with self._conn() as con:
                con.row_factory = sqlite3.Row
                wheres: list[str] = []
                args_rank: list[Any] = []
                wheres.append("d.status='confirmed'")
                wheres.append("d.doc_type IN ('outbound','sales_return')")
                if d0 and d1:
                    wheres.append("d.doc_date>=? AND d.doc_date<=?")
                    args_rank.extend([d0, d1])
                where_clause = " AND ".join(wheres)
                order_sql = (
                    "(SUM(CASE WHEN d.doc_type='outbound' THEN l.qty ELSE 0 END)"
                    " - SUM(CASE WHEN d.doc_type='sales_return' THEN l.qty ELSE 0 END)) DESC"
                    if ob == "qty"
                    else "sales_amt DESC"
                )
                rows = con.execute(
                    f"""
                    SELECT l.product_id, l.sku, l.product_name,
                           SUM(CASE WHEN d.doc_type='outbound' THEN l.qty ELSE 0 END) AS out_qty,
                           SUM(CASE WHEN d.doc_type='sales_return' THEN l.qty ELSE 0 END) AS ret_qty,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN l.amount ELSE 0 END)
                               - SUM(CASE WHEN d.doc_type='sales_return' THEN l.amount ELSE 0 END), 2) AS sales_amt,
                           COUNT(DISTINCT d.id) AS sales_count
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    WHERE {where_clause}
                    GROUP BY l.product_id, l.sku, l.product_name
                    ORDER BY {order_sql}
                    LIMIT ?
                    """,
                    (*args_rank, limit),
                ).fetchall()

                # 预取多单位配置
                unit_map: dict[int, list[dict]] = {}
                all_pids = [r["product_id"] for r in rows if r["product_id"]]
                if all_pids:
                    placeholders = ",".join(["?" for _ in all_pids])
                    # product_units 属商品增强表；旧库/最小测试库可能尚未建表。
                    # 排行仍应可用，此时退化为 products.unit 基本单位展示。
                    try:
                        unit_rows = con.execute(
                            f"SELECT product_id, unit_name, rate, is_base FROM product_units WHERE product_id IN ({placeholders}) ORDER BY product_id, rate ASC",
                            all_pids,
                        ).fetchall()
                    except sqlite3.OperationalError as exc:
                        if "no such table: product_units" not in str(exc):
                            raise
                        unit_rows = []
                    for ur in unit_rows:
                        pid = ur["product_id"]
                        unit_map.setdefault(pid, []).append({
                            "unit_name": ur["unit_name"],
                            "rate": float(ur["rate"] or 0),
                            "is_base": bool(ur["is_base"]),
                        })

                # 预取库存（全仓合计）
                inv_map: dict[int, dict[str, float]] = {}
                if all_pids:
                    inv_rows = con.execute(
                        f"SELECT product_id, SUM(qty) AS on_hand FROM inventory WHERE product_id IN ({placeholders}) GROUP BY product_id",
                        all_pids,
                    ).fetchall()
                    for ir in inv_rows:
                        inv_map[ir["product_id"]] = {"on_hand": float(ir["on_hand"] or 0)}

                # 预取产品元信息（品牌/规格/型号/基本单位）
                prod_map = {}
                if all_pids:
                    product_cols = {
                        str(x["name"])
                        for x in con.execute("PRAGMA table_info(products)").fetchall()
                    }
                    optional = [c for c in ("brand", "spec", "model", "unit") if c in product_cols]
                    select_cols = ", ".join(["id", "sku", "name", *optional])
                    prod_rows = con.execute(
                        f"SELECT {select_cols} FROM products WHERE id IN ({placeholders})",
                        all_pids,
                    ).fetchall()
                    for pr in prod_rows:
                        prod_map[pr["id"]] = dict(pr)

            ranked = []
            for i, r in enumerate(rows, start=1):
                pid = r["product_id"]
                net_qty = max(0.0, float(r["out_qty"] or 0) - float(r["ret_qty"] or 0))
                sales_amt = float(r["sales_amt"] or 0)
                avg_price = round(sales_amt / net_qty, 4) if net_qty > 0.005 else 0.0

                units = unit_map.get(pid, [])
                # 找基本单位
                base_unit = next((u for u in units if u["is_base"]), None)
                base_unit_name = base_unit["unit_name"] if base_unit else (prod_map.get(pid, {}).get("unit") or "个")
                # 辅助单位（非 base，按 rate 升序）
                aux_units = sorted([u for u in units if not u["is_base"]], key=lambda x: x["rate"])
                # 数量-整件散包：从大到小拆解 net_qty
                box_parts = []
                remaining = net_qty
                for au in reversed(aux_units):
                    rate = au["rate"]
                    if rate > 0.005:
                        cnt = int(remaining // rate)
                        if cnt > 0:
                            box_parts.insert(0, f"{cnt}{au['unit_name']}")
                            remaining -= cnt * rate
                if remaining > 0.005:
                    box_parts.append(f"{int(round(remaining))}{base_unit_name}")
                qty_display = " ".join(box_parts) if box_parts else f"0{base_unit_name}"

                # 辅助单位销售数量（按 rate 拆解）
                aux_data = []
                for au in aux_units:
                    rate = au["rate"]
                    if rate > 0.005:
                        cnt = net_qty / rate
                        aux_data.append({
                            "unit_name": au["unit_name"],
                            "cnt": round(cnt, 4),
                            "cnt_ceil": int(-(-cnt // 1)),  # 向上取整
                        })
                # 保证至少 3 个辅助单位列
                while len(aux_data) < 3:
                    aux_data.append({"unit_name": "", "cnt": 0, "cnt_ceil": 0})

                inv = inv_map.get(pid, {"on_hand": 0.0})
                prod = prod_map.get(pid, {})
                ranked.append({
                    "rank": i,
                    "sku": prod.get("sku") or r["sku"],
                    "name": prod.get("name") or r["product_name"],
                    "brand": prod.get("brand") or "",
                    "spec": prod.get("spec") or "",
                    "model": prod.get("model") or "",
                    "qty_display": qty_display,
                    "base_unit": base_unit_name,
                    "base_qty": net_qty,
                    "avg_price": avg_price,
                    "sales_amt": round(sales_amt, 2),
                    "aux1_name": aux_data[0]["unit_name"],
                    "aux1_cnt": aux_data[0]["cnt"],
                    "aux1_ceil": aux_data[0]["cnt_ceil"],
                    "aux2_name": aux_data[1]["unit_name"],
                    "aux2_cnt": aux_data[1]["cnt"],
                    "aux2_ceil": aux_data[1]["cnt_ceil"],
                    "aux3_name": aux_data[2]["unit_name"],
                    "aux3_cnt": aux_data[2]["cnt"],
                    "aux3_ceil": aux_data[2]["cnt_ceil"],
                    "on_hand": round(inv.get("on_hand", 0.0), 2),
                    "available": round(inv.get("on_hand", 0.0), 2),  # 可用库存暂时=实际库存
                })

            total_sales = sum(rr["sales_amt"] for rr in ranked)
            for rr in ranked:
                rr["share_pct"] = (
                    round(float(rr["sales_amt"]) / total_sales * 100.0, 2)
                    if abs(total_sales) > 0.005
                    else 0.0
                )
            return {
                "ok": True,
                "kind": "rank",
                "rank_dim": "product",
                "order_by": ob,
                "title": "销售排行报表",
                "period": period,
                "date_from": d0,
                "date_to": d1,
                "note": f"{basis}。排名对象=商品；按{'数量' if ob=='qty' else '金额'}排序；含多单位拆解与库存。",
                "columns": [
                    "商品编号", "商品名称", "品牌", "规格", "型号",
                    "数量-整件散包", "基本单位", "基本数量", "均价", "实际销售金额(元)",
                    "辅助单位1-销售数量", "辅助单位1-销售数量(向上取整)",
                    "辅助单位2-销售数量", "辅助单位2-销售数量(向上取整)",
                    "辅助单位3-销售数量", "辅助单位3-销售数量(向上取整)",
                    "实际库存", "可用库存", "排名",
                ],
                "rows": ranked,
                "totals": {
                    "sales_amt": round(total_sales, 2),
                },
                "basis": "confirmed_only",
            }

        # detail — 管家婆按明细统计（出库+销退）
        from .gjp_p0_reports import enrich_sales_detail_row

        with self._conn() as con:
            where = "d.doc_type IN ('outbound','sales_return') AND d.status='confirmed'"
            args2: list[Any] = []
            if d0 and d1:
                where += " AND d.doc_date>=? AND d.doc_date<=?"
                args2.extend([d0, d1])
            rows = con.execute(
                f"""
                SELECT d.doc_date, d.doc_no, d.doc_type, d.partner_name, d.remark,
                       COALESCE(NULLIF(TRIM(d.salesperson),''), NULLIF(TRIM(d.created_by),''), '') AS salesperson,
                       l.sku, l.product_name, l.unit, l.qty, l.price, l.amount,
                       COALESCE(l.cost_price,0) AS cost_price,
                       COALESCE(l.cost_total,0) AS cost_total,
                       COALESCE(l.note,'') AS line_note,
                       d.warehouse
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE {where}
                ORDER BY d.doc_date DESC, d.id DESC, l.id
                LIMIT ?
                """,
                (*args2, limit),
            ).fetchall()
        # 商品基本单位（同库 products 若存在）
        sku_unit: dict[str, str] = {}
        try:
            with self._conn() as con:
                if con.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='products'"
                ).fetchone():
                    for pr in con.execute("SELECT sku, unit FROM products WHERE sku IS NOT NULL").fetchall():
                        sku_unit[str(pr["sku"])] = str(pr["unit"] or "PCS")
        except Exception:  # noqa: BLE001
            pass
        out_rows = []
        for r in rows:
            base = {
                "doc_date": r["doc_date"],
                "doc_no": r["doc_no"],
                "doc_type": r["doc_type"],
                "partner_name": r["partner_name"] or "",
                "salesperson": r["salesperson"] or "",
                "sku": r["sku"] or "",
                "product_name": r["product_name"] or "",
                "unit": r["unit"] or "",
                "base_unit": sku_unit.get(str(r["sku"] or ""), r["unit"] or "PCS"),
                "qty": float(r["qty"] or 0),
                "price": float(r["price"] or 0),
                "amount": float(r["amount"] or 0),
                "cost_price": float(r["cost_price"] or 0),
                "cost_total": float(r["cost_total"] or 0),
                "warehouse": r["warehouse"] or "",
                "remark": r["remark"] or r["line_note"] or "",
                "batch": "",
            }
            out_rows.append(enrich_sales_detail_row(base))
        # KPI 用全量期间合计（不受 limit 截断），环比/同比才诚实
        cur_tot = self._sales_net_totals(d0, d1, biz_type=biz_type)
        cmp = self._sales_mom_yoy(period, d0, d1, biz_type=biz_type, cur=cur_tot)
        return {
            "ok": True,
            "kind": "detail",
            "title": "销售明细表",
            "period": period,
            "date_from": d0,
            "date_to": d1,
            "note": f"{basis}。对齐管家婆「按明细统计」列；含出库与销退。最多 {limit} 行。",
            "columns": [
                "业务日期", "商品编号", "单据编号", "单据名称", "客户", "业务员", "商品名称",
                "基本单位", "单位", "销售数量", "销售单价(元)", "销售金额(元)",
                "退货数量", "退货单价(元)", "退货金额(元)",
                "实际销售数量", "实际销售金额(元)", "成本金额(元)", "销售毛利(元)",
                "备注", "批次", "毛利率", "利润率",
            ],
            "rows": out_rows,
            "totals": {
                "sales_amt": round(cur_tot["sales_amt"], 2),
                "actual_qty": round(cur_tot["actual_qty"], 4),
                "gross": round(cur_tot["gross"], 2),
                "ar": round(cur_tot["ar"], 2),
                "profit": round(cur_tot["profit"], 2),
            },
            "mom": cmp["mom"],
            "yoy": cmp["yoy"],
            "compare_meta": {
                "prev_period": cmp["prev_period"],
                "prev_date_from": cmp["prev_date_from"],
                "prev_date_to": cmp["prev_date_to"],
                "yoy_date_from": cmp["yoy_date_from"],
                "yoy_date_to": cmp["yoy_date_to"],
            },
            "basis": "confirmed_only",
        }

    def purchase_report(
        self, kind: str = "daily", *, period: str = "month", limit: int = 500,
        granularity: str = "day",
    ) -> dict[str, Any]:
        """进货类报表（对齐管家婆：进货走势 / 进货明细表）。"""
        kind = (kind or "daily").strip().lower()
        if kind in {"r_purchase_trend", "trend", "走势", "daily", "day"}:
            kind = "daily"
        if kind in {"r_purchase_detail", "明细", "detail", "lines"}:
            kind = "detail"
        limit = max(1, min(int(limit or 500), 2000))
        d0, d1 = self.period_date_range(period)
        basis = "仅已过账进货单/进退；草稿不计。实际进货=进货−进退。"

        if kind == "daily":
            with self._conn() as con:
                where = "d.status='confirmed' AND d.doc_type IN ('inbound','purchase_return')"
                args: list[Any] = []
                if d0 and d1:
                    where += " AND d.doc_date>=? AND d.doc_date<=?"
                    args.extend([d0, d1])
                gran = granularity or "day"
                if gran == "week":
                    day_expr = "STRFTIME('%Y-W%W', d.doc_date)"
                elif gran == "month":
                    day_expr = "STRFTIME('%Y-%m', d.doc_date)"
                elif gran == "year":
                    day_expr = "STRFTIME('%Y', d.doc_date)"
                else:
                    day_expr = "d.doc_date"
                rows = con.execute(
                    f"""
                    SELECT {day_expr} AS day,
                           SUM(CASE WHEN d.doc_type='inbound' THEN 1 ELSE 0 END) AS in_cnt,
                           SUM(CASE WHEN d.doc_type='purchase_return' THEN 1 ELSE 0 END) AS ret_cnt,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN d.total_qty ELSE 0 END), 4) AS in_qty,
                           ROUND(SUM(CASE WHEN d.doc_type='purchase_return' THEN d.total_qty ELSE 0 END), 4) AS ret_qty,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN d.total_amt ELSE 0 END), 2) AS in_amt,
                           ROUND(SUM(CASE WHEN d.doc_type='purchase_return' THEN d.total_amt ELSE 0 END), 2) AS ret_amt
                    FROM documents d
                    WHERE {where}
                    GROUP BY day
                    ORDER BY day DESC
                    LIMIT ?
                    """,
                    (*args, limit),
                ).fetchall()
            out_rows = []
            tot = {"in_amt": 0.0, "ret_amt": 0.0, "purchase_amt": 0.0, "in_qty": 0.0, "ret_qty": 0.0}
            for r in rows:
                in_amt = float(r["in_amt"] or 0)
                ret_amt = float(r["ret_amt"] or 0)
                in_qty = float(r["in_qty"] or 0)
                ret_qty = float(r["ret_qty"] or 0)
                net_amt = round(in_amt - ret_amt, 2)
                net_qty = round(in_qty - ret_qty, 4)
                tot["in_amt"] += in_amt
                tot["ret_amt"] += ret_amt
                tot["purchase_amt"] += net_amt
                tot["in_qty"] += in_qty
                tot["ret_qty"] += ret_qty
                out_rows.append(
                    {
                        "day": r["day"],
                        "in_cnt": int(r["in_cnt"] or 0),
                        "ret_cnt": int(r["ret_cnt"] or 0),
                        "in_qty": in_qty,
                        "ret_qty": ret_qty,
                        "in_amt": in_amt,
                        "ret_amt": ret_amt,
                        "purchase_amt": net_amt,
                        "purchase_qty": net_qty,
                        "ap": net_amt,
                    }
                )
            return {
                "ok": True,
                "kind": "daily",
                "title": "进货走势",
                "period": period,
                "granularity": gran,
                "date_from": d0,
                "date_to": d1,
                "note": basis,
                "columns": ["时间", "实际进货数量", "实际进货金额(元)", "进货金额(元)", "进退金额(元)", "应付(元)"],
                "rows": out_rows,
                "totals": {
                    "purchase_amt": round(tot["purchase_amt"], 2),
                    "in_amt": round(tot["in_amt"], 2),
                    "ret_amt": round(tot["ret_amt"], 2),
                    "purchase_qty": round(tot["in_qty"] - tot["ret_qty"], 4),
                },
                "basis": "confirmed_only",
            }

        # detail
        with self._conn() as con:
            where = "d.doc_type IN ('inbound','purchase_return') AND d.status='confirmed'"
            args2: list[Any] = []
            if d0 and d1:
                where += " AND d.doc_date>=? AND d.doc_date<=?"
                args2.extend([d0, d1])
            rows = con.execute(
                f"""
                SELECT d.id AS doc_id, d.doc_date, d.doc_no, d.doc_type, d.partner_name, d.remark, d.warehouse,
                       COALESCE(NULLIF(TRIM(d.salesperson),''), NULLIF(TRIM(d.created_by),''), '') AS salesperson,
                       l.sku, l.product_name, l.unit, l.qty, l.price, l.amount,
                       COALESCE(l.cost_price,0) AS cost_price,
                       COALESCE(l.cost_total,0) AS cost_total,
                       COALESCE(l.note,'') AS line_note
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                WHERE {where}
                ORDER BY d.doc_date DESC, d.id DESC, l.id
                LIMIT ?
                """,
                (*args2, limit),
            ).fetchall()
        out_rows = []
        tot_amt = 0.0
        tot_qty = 0.0
        for r in rows:
            dtype = str(r["doc_type"] or "")
            qty = float(r["qty"] or 0)
            amt = float(r["amount"] or 0)
            sign = -1 if dtype == "purchase_return" else 1
            in_qty = qty if sign > 0 else 0.0
            ret_qty = qty if sign < 0 else 0.0
            in_amt = amt if sign > 0 else 0.0
            ret_amt = amt if sign < 0 else 0.0
            net_qty = sign * qty
            net_amt = sign * amt
            tot_qty += net_qty
            tot_amt += net_amt
            out_rows.append(
                {
                    "id": r["doc_id"],
                    "doc_date": r["doc_date"],
                    "doc_no": r["doc_no"],
                    "doc_type": dtype,
                    "doc_type_name": "进货退货单" if dtype == "purchase_return" else "进货单",
                    "partner_name": r["partner_name"] or "",
                    "salesperson": r["salesperson"] or "",
                    "warehouse": r["warehouse"] or "",
                    "sku": r["sku"] or "",
                    "product_name": r["product_name"] or "",
                    "unit": r["unit"] or "PCS",
                    "in_qty": in_qty,
                    "in_price": float(r["price"] or 0) if sign > 0 else 0.0,
                    "in_amt": in_amt,
                    "ret_qty": ret_qty,
                    "ret_price": float(r["price"] or 0) if sign < 0 else 0.0,
                    "ret_amt": ret_amt,
                    "purchase_qty": net_qty,
                    "purchase_amt": net_amt,
                    "remark": r["remark"] or r["line_note"] or "",
                }
            )
        return {
            "ok": True,
            "kind": "detail",
            "title": "进货明细表",
            "period": period,
            "date_from": d0,
            "date_to": d1,
            "note": basis,
            "columns": [
                "业务日期", "单据编号", "单据名称", "供应商", "业务员", "入库仓库",
                "货号", "品名", "单位",
                "进货数量", "进货单价(元)", "进货金额(元)",
                "退货数量", "退货单价(元)", "退货金额(元)",
                "实际进货数量", "实际进货金额(元)", "备注",
            ],
            "rows": out_rows,
            "totals": {"purchase_amt": round(tot_amt, 2), "purchase_qty": round(tot_qty, 4)},
            "basis": "confirmed_only",
        }

    def profit_analysis(
        self, dim: str = "salesperson", *, period: str = "month", limit: int = 500
    ) -> dict[str, Any]:
        """销售利润分析（对齐管家婆 #/profit/analysis/table · #/sale/profit/analysis）。

        维度：业务员 / 客户 / 商品。口径：已过账销售单−销退；毛利=金额−成本。
        """
        dim = (dim or "salesperson").strip().lower()
        if dim in {"sp", "person", "salesman", "业务员"}:
            dim = "salesperson"
        if dim in {"customer", "partner", "客户"}:
            dim = "partner"
        if dim in {"sku", "goods", "product", "商品"}:
            dim = "product"
        if dim not in {"salesperson", "partner", "product"}:
            dim = "salesperson"
        limit = max(1, min(int(limit or 500), 2000))
        d0, d1 = self.period_date_range(period)
        where = "d.status='confirmed' AND d.doc_type IN ('outbound','sales_return')"
        args: list[Any] = []
        if d0 and d1:
            where += " AND d.doc_date>=? AND d.doc_date<=?"
            args.extend([d0, d1])
        if dim == "salesperson":
            key_expr = "COALESCE(NULLIF(TRIM(d.salesperson),''), NULLIF(TRIM(d.created_by),''), '（未填）')"
            key_label = "业务员"
            from_sql = f"""
                SELECT {key_expr} AS dim_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE -d.total_qty END), 4) AS qty,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE -d.total_amt END), 2) AS amt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(d.cost_total,0)
                                      ELSE -COALESCE(d.cost_total,0) END), 2) AS cost_amt
                FROM documents d
                WHERE {where}
                GROUP BY dim_name
                ORDER BY amt DESC
                LIMIT ?
            """
        elif dim == "partner":
            key_label = "客户"
            from_sql = f"""
                SELECT COALESCE(NULLIF(TRIM(d.partner_name),''), '（未填）') AS dim_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_qty ELSE -d.total_qty END), 4) AS qty,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN d.total_amt ELSE -d.total_amt END), 2) AS amt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(d.cost_total,0)
                                      ELSE -COALESCE(d.cost_total,0) END), 2) AS cost_amt
                FROM documents d
                WHERE {where}
                GROUP BY dim_name
                ORDER BY amt DESC
                LIMIT ?
            """
        else:
            key_label = "商品"
            from_sql = f"""
                SELECT COALESCE(NULLIF(TRIM(l.sku),''), '（无货号）') AS dim_name,
                       MAX(COALESCE(NULLIF(TRIM(l.product_name),''), p.name, '')) AS product_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN l.qty ELSE -l.qty END), 4) AS qty,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN l.amount ELSE -l.amount END), 2) AS amt,
                       ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(l.cost_total,0)
                                      ELSE -COALESCE(l.cost_total,0) END), 2) AS cost_amt
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                LEFT JOIN products p ON p.id=l.product_id
                WHERE {where}
                GROUP BY dim_name
                ORDER BY amt DESC
                LIMIT ?
            """
        with self._conn() as con:
            rows = con.execute(from_sql, (*args, limit)).fetchall()
        out = []
        tot = {"bill_cnt": 0, "qty": 0.0, "amt": 0.0, "cost_amt": 0.0, "gross": 0.0}
        for r in rows:
            amt = float(r["amt"] or 0)
            cost = float(r["cost_amt"] or 0)
            gross = round(amt - cost, 2)
            margin = round(gross / amt * 100, 2) if abs(amt) >= 0.01 else None
            tot["bill_cnt"] += int(r["bill_cnt"] or 0)
            tot["qty"] += float(r["qty"] or 0)
            tot["amt"] += amt
            tot["cost_amt"] += cost
            tot["gross"] += gross
            item = {
                "dim_name": r["dim_name"],
                "bill_cnt": int(r["bill_cnt"] or 0),
                "qty": float(r["qty"] or 0),
                "amt": amt,
                "cost_amt": cost,
                "gross": gross,
                "margin_pct": margin,
            }
            if dim == "product":
                item["product_name"] = r["product_name"] or ""
            out.append(item)
        tot_amt = round(tot["amt"], 2)
        tot_margin = round(tot["gross"] / tot["amt"] * 100, 2) if abs(tot["amt"]) >= 0.01 else None
        for item in out:
            share = round(item["amt"] / tot_amt * 100, 2) if abs(tot_amt) >= 0.01 else None
            item["share_pct"] = share
        cols = [key_label]
        if dim == "product":
            cols.append("品名")
        cols.extend(
            ["销售笔数", "实际销售数量", "实际销售金额(元)", "销售成本(元)", "销售毛利(元)", "毛利率%", "占比%"]
        )
        return {
            "ok": True,
            "kind": "profit_analysis",
            "dim": dim,
            "title": "利润分析",
            "period": period,
            "date_from": d0,
            "date_to": d1,
            "note": "已过账销售−销退；毛利=金额−成本。成本未同步时毛利率偏高，勿作决算。",
            "columns": cols,
            "rows": out,
            "totals": {
                "bill_cnt": tot["bill_cnt"],
                "qty": round(tot["qty"], 4),
                "amt": tot_amt,
                "cost_amt": round(tot["cost_amt"], 2),
                "gross": round(tot["gross"], 2),
                "margin_pct": tot_margin,
            },
            "basis": "confirmed_only",
        }

    def flow_stats(
        self,
        doc_type: str = "inbound",
        *,
        dim: str = "product",
        period: str = "month",
        tag: str = "",
        limit: int = 500,
    ) -> dict[str, Any]:
        """进货单/移仓/其他入出库/拆装 等「统计」真表（对齐管家婆 inventory/*order 统计页）。

        不再只打开单据列表；按商品/仓库/日期汇总笔数·数量·金额·成本。
        """
        dtype = (doc_type or "inbound").strip().lower()
        type_map = {
            "inbound": ("inbound", "进货单统计"),
            "r_inbound_stats": ("inbound", "进货单统计"),
            "outbound": ("outbound", "销售单统计"),
            "r_outbound_stats": ("outbound", "销售单统计"),
            "sell_order_stats": ("outbound", "销售单统计"),
            "stock_transfer": ("stock_transfer", "移仓单统计"),
            "r_transfer": ("stock_transfer", "移仓单统计"),
            "other_in": ("other_in", "其他入库单统计"),
            "r_other_in_stats": ("other_in", "其他入库单统计"),
            "other_out": ("other_out", "其他出库单统计"),
            "r_other_out_stats": ("other_out", "其他出库单统计"),
            "other_io": ("other_io", "其他出入库统计"),
            "r_other_io": ("other_io", "其他出入库统计"),
            "asm": ("stock_adjust", "拆装单统计"),
            "asm_stats": ("stock_adjust", "拆装单统计"),
            "stock_adjust": ("stock_adjust", "库存调整单统计"),
        }
        dtype, title = type_map.get(dtype, (dtype, "单据统计"))
        dim = (dim or "product").strip().lower()
        if dim not in {"product", "warehouse", "day"}:
            dim = "product"
        limit = max(1, min(int(limit or 500), 2000))
        d0, d1 = self.period_date_range(period)
        tag = (tag or "").strip()
        if dtype == "stock_adjust" and not tag and title.startswith("拆装"):
            tag = "[拆装]"

        if dtype == "other_io":
            type_filter = "d.doc_type IN ('other_in','other_out')"
            type_args: list[Any] = []
        else:
            type_filter = "d.doc_type=?"
            type_args = [dtype]

        where = f"d.status='confirmed' AND {type_filter}"
        args: list[Any] = list(type_args)
        if d0 and d1:
            where += " AND d.doc_date>=? AND d.doc_date<=?"
            args.extend([d0, d1])
        if tag:
            where += " AND COALESCE(d.remark,'') LIKE ?"
            args.append(f"%{tag}%")

        if dim == "day":
            sql = f"""
                SELECT d.doc_date AS dim_key,
                       '' AS dim_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(COALESCE(d.total_qty,0)), 4) AS qty,
                       ROUND(SUM(COALESCE(d.total_amt,0)), 2) AS amt,
                       ROUND(SUM(COALESCE(d.cost_total,0)), 2) AS cost_amt
                FROM documents d
                WHERE {where}
                GROUP BY d.doc_date
                ORDER BY d.doc_date DESC
                LIMIT ?
            """
            cols = ["业务日期", "笔数", "数量", "金额(元)", "成本(元)"]
        elif dim == "warehouse":
            sql = f"""
                SELECT COALESCE(NULLIF(TRIM(d.warehouse),''), '（未填）') AS dim_key,
                       COALESCE(NULLIF(TRIM(d.warehouse2),''), '') AS dim_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(COALESCE(d.total_qty,0)), 4) AS qty,
                       ROUND(SUM(COALESCE(d.total_amt,0)), 2) AS amt,
                       ROUND(SUM(COALESCE(d.cost_total,0)), 2) AS cost_amt
                FROM documents d
                WHERE {where}
                GROUP BY dim_key, dim_name
                ORDER BY amt DESC, qty DESC
                LIMIT ?
            """
            if dtype == "stock_transfer":
                cols = ["调出仓库", "调入仓库", "笔数", "数量", "金额(元)", "成本(元)"]
            else:
                cols = ["仓库", "笔数", "数量", "金额(元)", "成本(元)"]
        else:
            sql = f"""
                SELECT COALESCE(NULLIF(TRIM(l.sku),''), '（无货号）') AS dim_key,
                       MAX(COALESCE(NULLIF(TRIM(l.product_name),''), p.name, '')) AS dim_name,
                       COUNT(DISTINCT d.id) AS bill_cnt,
                       ROUND(SUM(l.qty), 4) AS qty,
                       ROUND(SUM(l.amount), 2) AS amt,
                       ROUND(SUM(COALESCE(l.cost_total,0)), 2) AS cost_amt
                FROM document_lines l
                JOIN documents d ON d.id=l.document_id
                LEFT JOIN products p ON p.id=l.product_id
                WHERE {where}
                GROUP BY dim_key
                ORDER BY amt DESC, qty DESC
                LIMIT ?
            """
            cols = ["货号", "品名", "笔数", "数量", "金额(元)", "成本(元)"]

        with self._conn() as con:
            # warehouse2 may not exist on older schemas
            try:
                rows = con.execute(sql, (*args, limit)).fetchall()
            except sqlite3.OperationalError as exc:
                if "warehouse2" in str(exc) and dim == "warehouse":
                    sql2 = f"""
                        SELECT COALESCE(NULLIF(TRIM(d.warehouse),''), '（未填）') AS dim_key,
                               '' AS dim_name,
                               COUNT(DISTINCT d.id) AS bill_cnt,
                               ROUND(SUM(COALESCE(d.total_qty,0)), 4) AS qty,
                               ROUND(SUM(COALESCE(d.total_amt,0)), 2) AS amt,
                               ROUND(SUM(COALESCE(d.cost_total,0)), 2) AS cost_amt
                        FROM documents d
                        WHERE {where}
                        GROUP BY dim_key
                        ORDER BY amt DESC, qty DESC
                        LIMIT ?
                    """
                    rows = con.execute(sql2, (*args, limit)).fetchall()
                    cols = ["仓库", "笔数", "数量", "金额(元)", "成本(元)"]
                else:
                    raise

        out = []
        tot = {"bill_cnt": 0, "qty": 0.0, "amt": 0.0, "cost_amt": 0.0}
        for r in rows:
            item = {
                "dim_key": r["dim_key"],
                "dim_name": r["dim_name"] or "",
                "bill_cnt": int(r["bill_cnt"] or 0),
                "qty": float(r["qty"] or 0),
                "amt": float(r["amt"] or 0),
                "cost_amt": float(r["cost_amt"] or 0),
            }
            tot["bill_cnt"] += item["bill_cnt"]
            tot["qty"] += item["qty"]
            tot["amt"] += item["amt"]
            tot["cost_amt"] += item["cost_amt"]
            out.append(item)

        return {
            "ok": True,
            "kind": "flow_stats",
            "doc_type": dtype,
            "dim": dim,
            "tag": tag,
            "title": title,
            "period": period,
            "date_from": d0,
            "date_to": d1,
            "note": "仅已过账单据；按所选维度汇总。拆装类用备注标签过滤。",
            "columns": cols,
            "rows": out,
            "totals": {
                "bill_cnt": tot["bill_cnt"],
                "qty": round(tot["qty"], 4),
                "amt": round(tot["amt"], 2),
                "cost_amt": round(tot["cost_amt"], 2),
            },
            "basis": "confirmed_only",
        }

    def finance_statements(self, kind: str = "pl", *, period: str = "month") -> dict[str, Any]:
        """三大报表（进销存口径硬刷版，非完整会计准则，但数字来自真实单据）。

        - pl 利润表：收入 − 成本 − 费用（含其他收入、上期对比）
        - balance 资产负债表：存货+应收+现金 vs 应付+权益（轧差）
        - cf 现金流量表：收款 − 付款 − 费用 + 其他收入
        """
        kind = (kind or "pl").strip().lower()
        if kind in {"r_pl", "profit", "income_statement"}:
            kind = "pl"
        if kind in {"r_balance", "bs", "balance_sheet"}:
            kind = "balance"
        if kind in {"r_cf", "cashflow", "cash_flow"}:
            kind = "cf"

        dash = self.dashboard(period=period)
        prev_period = self._prev_period_key(period)
        prev_dash = self.dashboard(period=prev_period) if prev_period else {}
        ar = sum(float(r.get("balance") or 0) for r in self.partner_balances("customer") if float(r.get("balance") or 0) > 0)
        ap = sum(float(r.get("balance") or 0) for r in self.partner_balances("supplier") if float(r.get("balance") or 0) > 0)
        inv_amt = 0.0
        with self._conn() as con:
            row = con.execute(
                """
                SELECT COALESCE(SUM(i.qty * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0)),0) AS s
                FROM inventory i
                LEFT JOIN products p ON p.id=i.product_id
                """
            ).fetchone()
            inv_amt = float(row["s"] or 0)
        cash = 0.0
        try:
            from .cashflow import load_cashflow

            m = load_cashflow(self.cfg)
            cash = float(m.get("bank_balance") or 0) + float(m.get("cash_on_hand") or 0)
        except Exception:  # noqa: BLE001
            cash = 0.0
        # 结算账户期初/余额作补充口径
        settle_cash = 0.0
        try:
            settle = self.get_setting("archive_settle") or {}
            rows_s = settle.get("rows") if isinstance(settle, dict) else settle
            for r in rows_s or []:
                settle_cash += float(r.get("balance") or r.get("opening") or 0)
        except Exception:  # noqa: BLE001
            settle_cash = 0.0
        if abs(cash) < 0.01 and abs(settle_cash) > 0.01:
            cash = settle_cash

        sales = float(dash.get("sales_amt") or 0)
        cost = float(dash.get("sales_cost") or 0)
        expense = float(dash.get("expense_amt") or 0)
        receipt = float(dash.get("receipt_amt") or 0)
        payment = float(dash.get("payment_amt") or 0)
        d0, d1 = self.period_date_range(period)
        with self._conn() as con:
            if d0 and d1:
                oi = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='other_income' AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                    (d0, d1),
                ).fetchone()
                og = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                    (d0, d1),
                ).fetchone()
                sr = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                    (d0, d1),
                ).fetchone()
                oin = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='other_in' AND status='confirmed' AND doc_date>=? AND doc_date<=?",
                    (d0, d1),
                ).fetchone()
            else:
                oi = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='other_income' AND status='confirmed'"
                ).fetchone()
                og = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='outbound' AND status='confirmed'"
                ).fetchone()
                sr = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='sales_return' AND status='confirmed'"
                ).fetchone()
                oin = con.execute(
                    "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                    "WHERE doc_type='other_in' AND status='confirmed'"
                ).fetchone()
            other_income = float(oi["s"] or 0)
            sales_gross = float(og["s"] or 0)
            sales_return = float(sr["s"] or 0)
            other_in_amt = float(oin["s"] or 0)

        # dash.sales_amt 已含其他入库；利润表不再重复加 other_income 到同一口径
        # （other_income=其他收入单 ≠ other_in=其他入库）
        gross = sales - cost
        profit = sales - cost - expense + other_income
        cost_missing = bool(dash.get("cost_missing"))
        basis = "仅已过账单据（confirmed）；草稿不计入"

        if kind == "pl":
            # 管家婆经营情况式：项目编号 | 项目名称 | 上期结余 | 本期增加 | 结余金额
            # 上期结余 = 期初至今累计 − 本期；结余 = 上期结余 + 本期增加
            cum_income = sales  # 默认 fallback
            cum_expense = cost + expense
            if d0:
                with self._conn() as con:
                    # 累计收入（期初至 d0 前一天）
                    cum = con.execute(
                        """
                        SELECT COALESCE(SUM(total_amt),0) AS s FROM documents
                        WHERE doc_type IN ('outbound','other_in') AND status='confirmed' AND doc_date < ?
                        """, (d0,)
                    ).fetchone()
                    prev_income = float(cum["s"] or 0)
                    # 累计退货
                    cum_ret = con.execute(
                        "SELECT COALESCE(SUM(total_amt),0) AS s FROM documents WHERE doc_type='sales_return' AND status='confirmed' AND doc_date < ?",
                        (d0,)
                    ).fetchone()
                    prev_income -= float(cum_ret["s"] or 0)
                    # 累计支出（费用单 + 其他出库 + 销售成本）
                    cum_exp = con.execute(
                        """
                        SELECT COALESCE(SUM(total_amt),0) AS s FROM documents
                        WHERE doc_type IN ('other_expense','other_out') AND status='confirmed' AND doc_date < ?
                        """, (d0,)
                    ).fetchone()
                    prev_expense = float(cum_exp["s"] or 0)
                    # 累计销售成本（出库成本 − 退货成本）
                    prev_cost = 0.0
                    cum_cost_out = con.execute(
                        "SELECT COALESCE(SUM(dl.cost_total),0) AS s FROM document_lines dl JOIN documents d ON d.id=dl.document_id WHERE d.doc_type='outbound' AND d.status='confirmed' AND d.doc_date < ?",
                        (d0,)
                    ).fetchone()
                    prev_cost += float(cum_cost_out["s"] or 0)
                    cum_cost_ret = con.execute(
                        "SELECT COALESCE(SUM(dl.cost_total),0) AS s FROM document_lines dl JOIN documents d ON d.id=dl.document_id WHERE d.doc_type='sales_return' AND d.status='confirmed' AND d.doc_date < ?",
                        (d0,)
                    ).fetchone()
                    prev_cost -= float(cum_cost_ret["s"] or 0)
                    prev_expense += prev_cost
                    cum_income = prev_income
                    cum_expense = prev_expense

            income_curr_add = sales
            expense_curr_add = cost + expense
            income_balance = round(cum_income + income_curr_add, 2)
            expense_balance = round(cum_expense + expense_curr_add, 2)

            rows = [
                {"item_no": "03", "item_name": "【收入】", "item": "营业收入", "prev_balance": round(cum_income, 2), "curr_add": round(income_curr_add, 2), "balance": income_balance},
                {"item_no": "04", "item_name": "【支出】", "item": "营业成本及费用", "prev_balance": round(cum_expense, 2), "curr_add": round(expense_curr_add, 2), "balance": expense_balance},
                {"item_no": "05", "item_name": "销售毛利", "item": "销售毛利", "prev_balance": 0.0, "curr_add": round(gross, 2), "balance": round(gross, 2)},
                {"item_no": "06", "item_name": "营业利润", "item": "营业利润", "prev_balance": 0.0, "curr_add": round(profit, 2), "balance": round(profit, 2)},
            ]
            note = (
                f"{basis}。对齐管家婆经营情况：收入=上期累计+本期（出库−销退+其他入库）；"
                f"支出=上期累计+本期（费用单+其他出库+销售成本净额）。"
                + (f" 对比期间：{prev_period}。" if prev_period else "")
                + (" ⚠销售成本尚未同步，利润偏高，勿当正式决算。" if cost_missing else "")
                + " 进销存口径，非完整会计准则总账利润表。"
            )
            # 管家婆收入/支出占比分析：按业务分类拆分明细
            income_items = [
                {"label": "主营业务收入", "amt": round(sales_gross - sales_return, 2)},
                {"label": "其他业务收入", "amt": round(other_in_amt, 2)},
                {"label": "付款优惠", "amt": 0},
                {"label": "营业外收入", "amt": round(other_income, 2)},
                {"label": "商品类收入", "amt": 0},
            ]
            income_total = round(sum(x["amt"] for x in income_items), 2) or 1
            for x in income_items:
                x["pct"] = round(x["amt"] / income_total * 100, 2)
            expense_items = [
                {"label": "主营业务成本", "amt": round(cost, 2)},
                {"label": "财务费用", "amt": round(expense, 2)},
                {"label": "收款优惠", "amt": 0},
                {"label": "积分支付", "amt": 0},
                {"label": "储值赠送", "amt": 0},
                {"label": "其他", "amt": 0},
            ]
            expense_total = round(sum(x["amt"] for x in expense_items), 2) or 1
            for x in expense_items:
                x["pct"] = round(x["amt"] / expense_total * 100, 2)

            return {
                "ok": True,
                "kind": "pl",
                "title": "利润表（经营情况式）",
                "period": period,
                "prev_period": prev_period,
                "date_from": d0,
                "date_to": d1,
                "note": note,
                "formula": "income = cum_income + curr_add_income; expense = cum_expense + curr_add_expense; "
                "balance = prev_balance + curr_add",
                "cost_missing": cost_missing,
                "basis": "confirmed_only",
                "rows": rows,
                "income_items": income_items,
                "expense_items": expense_items,
                "kpis": {
                    # 兼容旧 API 消费方；经营情况式页面继续使用 income/profit。
                    "sales": round(sales, 2),
                    "gross": round(gross, 2),
                    "profit": round(income_curr_add - expense_curr_add, 2),
                    "income": round(income_curr_add, 2),
                    "cost": round(cost, 2),
                    "expense": round(expense_curr_add, 2),
                    "income_balance": income_balance,
                    "expense_balance": expense_balance,
                    "prev_income": round(cum_income, 2),
                    "prev_expense": round(cum_expense, 2),
                },
            }

        if kind == "cf":
            from .gjp_p0_reports import cashflow_account_rows, cashflow_time_rows

            settle_raw = self.get_setting("archive_settle") or {}
            try:
                arch = self.list_archive("settle")
                if arch.get("rows"):
                    settle_raw = arch
            except Exception:  # noqa: BLE001
                pass
            acct_rows = cashflow_account_rows(
                settle_raw,
                receipt=receipt,
                other_income=other_income,
                payment=payment,
                expense=expense,
            )
            with self._conn() as con:
                time_rows = cashflow_time_rows(con, d0, d1)
            net = receipt + other_income - payment - expense
            return {
                "ok": True,
                "kind": "cf",
                "title": "现金流量表",
                "period": period,
                "prev_period": prev_period,
                "date_from": d0,
                "date_to": d1,
                "note": f"{basis}。按结算账户科目维（流水暂归集到首账户）；时间维按日流入/流出。",
                "formula": "net = receipt + other_income − payment − expense",
                "basis": "confirmed_only",
                "view": "account",
                "rows": acct_rows,
                "time_rows": time_rows,
                "kpis": {
                    "receipt": receipt,
                    "other_income": other_income,
                    "payment": payment,
                    "expense": expense,
                    "net": net,
                    "cash": cash,
                    "settle_cash": settle_cash,
                    "opening": round(sum(float(r.get("opening") or 0) for r in acct_rows), 2),
                    "inflow": round(receipt + other_income, 2),
                    "outflow": round(payment + expense, 2),
                    "balance": round(cash, 2),
                },
            }

        # balance — 管家婆 5 列：编号/名称/期初/本期/期末
        from .gjp_p0_reports import balance_sheet_rows

        prev_cash = cash
        prev_ar = ar
        prev_inv = inv_amt
        prev_ap = ap
        if prev_dash:
            # 上期现金/应收应付粗估：用上期 dashboard 无法直接给现金时，期初≈期末−本期净变（存货用当前倒推）
            try:
                from .cashflow import load_cashflow

                # 无历史快照时：期初用「当前 − 本期净增加」近似；本期净增加暂用 0（列仍齐）
                prev_cash = cash
            except Exception:  # noqa: BLE001
                pass
            prev_ar_list = self.partner_balances("customer")
            # 无法重建历史余额时：期初=期末（本期金额=0），保证 5 列结构；有 prev_dash 销售时仍展示期末
            prev_ar = ar
            prev_ap = ap
            prev_inv = inv_amt
        assets = inv_amt + ar + cash
        liab = ap
        equity = assets - liab
        rows = balance_sheet_rows(
            cash=cash,
            ar=ar,
            inv=inv_amt,
            ap=ap,
            prev_cash=prev_cash,
            prev_ar=prev_ar,
            prev_inv=prev_inv,
            prev_ap=prev_ap,
        )
        # 若有上期 dashboard，用上期销售/费用粗调权益观感不够稳——保持结构优先
        return {
            "ok": True,
            "kind": "balance",
            "title": "资产负债表",
            "period": period,
            "prev_period": prev_period,
            "date_from": d0,
            "date_to": d1,
            "note": f"{basis}。列对齐管家婆：项目编号/名称/期初/本期/期末。进销存轧差口径。",
            "formula": "assets = inv + AR + cash; equity = assets − AP",
            "basis": "confirmed_only",
            "rows": rows,
            "kpis": {
                "assets": assets,
                "liabilities": liab,
                "equity": equity,
                "inventory": inv_amt,
                "ar": ar,
                "ap": ap,
                "cash": cash,
            },
        }

    def overdue_bills(self, kind: str = "customer", *, days: int = 30, limit: int = 500) -> dict[str, Any]:
        """超期应收/应付 · 单据逐笔（对齐管家婆 overdue 表头）。"""
        from .gjp_p0_reports import overdue_bill_rows

        kind = "supplier" if kind in {"supplier", "payable", "ap"} else "customer"
        days = max(1, min(int(days or 30), 3650))
        limit = max(1, min(int(limit or 500), 2000))
        with self._conn() as con:
            rows = overdue_bill_rows(con, kind=kind, days=days, limit=limit)
        return {
            "ok": True,
            "kind": kind,
            "side": "应付" if kind == "supplier" else "应收",
            "days": days,
            "title": "超期应付款" if kind == "supplier" else "超期应收款",
            "columns": [
                "单据类型", "单据编号",
                "供应商名称" if kind == "supplier" else "客户名称",
                "业务日期", "单据金额", "付款期限" if kind == "supplier" else "收款期限",
                "未结算金额", "制单人",
            ],
            "rows": rows,
            "count": len(rows),
            "note": f"账龄≥{days}天且仍有余额；无逐单核销关系时，退货/收付款按往来方 FIFO（最早单据优先）抵扣。",
        }

    def customer_analysis(self, *, period: str = "month", limit: int = 500) -> dict[str, Any]:
        """客户分析 13 列（不再借用客户分层）。"""
        from .gjp_p0_reports import customer_analysis_rows, period_shift_month

        d0, d1 = self.period_date_range(period)
        prev0, prev1 = period_shift_month(d0, d1, months=-1)
        yoy0, yoy1 = period_shift_month(d0, d1, years=-1)
        bal_map = {
            str(b.get("name") or ""): float(b.get("balance") or 0)
            for b in self.partner_balances("customer")
        }
        with self._conn() as con:
            rows = customer_analysis_rows(
                con,
                d0=d0,
                d1=d1,
                prev0=prev0,
                prev1=prev1,
                yoy0=yoy0,
                yoy1=yoy1,
                bal_map=bal_map,
                limit=limit,
            )
        return {
            "ok": True,
            "kind": "r_customer_analysis",
            "title": "客户分析",
            "period": period,
            "date_from": d0,
            "date_to": d1,
            "columns": [
                "客户名称", "交易次数", "拿货SKU数", "首次交易时间", "最近一次交易时间",
                "未交易天数", "本期交易金额", "上期交易金额", "去年同期交易金额",
                "累计应收", "交易金额环比", "交易金额年同比",
            ],
            "rows": rows,
            "note": "对齐管家婆客户分析列；环比/同比按期间平移估算。",
        }

    @staticmethod
    def _prev_period_key(period: str) -> str | None:
        """粗略上期：month→上月用 last_month；today→yesterday；其余返回 None。"""
        p = (period or "month").strip().lower()
        mapping = {
            "today": "yesterday",
            "month": "last_month",
            "week": "last_week",
            "year": "last_year",
        }
        return mapping.get(p)

    def voucher_ledger(self, *, limit: int = 200) -> dict[str, Any]:
        """凭证簿：手工凭证单 + 由进销存单据自动生成的分录预览。"""
        limit = max(1, min(int(limit or 200), 500))
        manual = self.list_documents(doc_type="voucher", limit=limit)
        auto: list[dict[str, Any]] = []
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT doc_no, doc_type, doc_date, partner_name, total_amt, status, created_by
                FROM documents
                WHERE status='confirmed' AND doc_type IN (
                  'outbound','inbound','receipt','payment','other_expense','sales_return','purchase_return'
                )
                ORDER BY doc_date DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        map_entry = {
            "outbound": ("借：应收账款 / 贷：主营业务收入", "销售出库"),
            "inbound": ("借：库存商品 / 贷：应付账款", "进货入库"),
            "receipt": ("借：银行存款 / 贷：应收账款", "收款"),
            "payment": ("借：应付账款 / 贷：银行存款", "付款"),
            "other_expense": ("借：费用 / 贷：银行存款", "费用"),
            "sales_return": ("借：主营业务收入 / 贷：应收账款/库存", "销退"),
            "purchase_return": ("借：应付账款 / 贷：库存商品", "进退"),
        }
        for r in rows:
            entry, lab = map_entry.get(r["doc_type"], ("分录", r["doc_type"]))
            auto.append(
                {
                    "doc_no": r["doc_no"],
                    "doc_date": r["doc_date"],
                    "partner_name": r["partner_name"],
                    "amount": r["total_amt"],
                    "entry": entry,
                    "label": lab,
                    "source": "auto",
                    "created_by": r["created_by"],
                }
            )
        return {
            "ok": True,
            "title": "会计凭证簿",
            "manual": manual,
            "auto": auto,
            "note": "手工凭证可开单过账；下方为进销存单据自动对照分录（只读）。",
        }

    # —— 价格跟踪报表（对齐管家婆：进货价格跟踪 / 销售价格跟踪）——
    PRICE_TRACK_HIDE_KEY = "price_track_hidden"

    def _price_track_side(self, side: str) -> str:
        s = str(side or "buy").strip().lower()
        if s in {"sell", "sale", "sales", "outbound", "销售", "销售价格跟踪"}:
            return "sell"
        return "buy"

    def _price_track_hide_set(self) -> set[str]:
        raw = self.get_setting(self.PRICE_TRACK_HIDE_KEY, [])
        if not isinstance(raw, list):
            return set()
        return {str(x) for x in raw if str(x).strip()}

    def _price_track_hide_key(self, side: str, partner: str, sku: str, product_name: str) -> str:
        sku_s = str(sku or "").strip()
        name_s = str(product_name or "").strip()
        return f"{side}|{str(partner or '').strip()}|{sku_s or name_s}"

    def price_track_list(
        self,
        *,
        side: str = "buy",
        partner: str = "",
        product: str = "",
        page: int = 1,
        page_size: int = 50,
        hidden_only: bool = False,
    ) -> dict[str, Any]:
        """进货/销售价格跟踪列表：按往来方+商品取最近一笔已过账单价。

        hidden_only=True：只列「已隐藏」的行（用来恢复；默认列表恒过滤已隐藏行）。
        """
        side_n = self._price_track_side(side)
        doc_type = "outbound" if side_n == "sell" else "inbound"
        partner_q = str(partner or "").strip()
        product_q = str(product or "").strip()
        page = max(1, int(page or 1))
        page_size = max(1, min(int(page_size or 50), 200))
        hidden = self._price_track_hide_set()

        with self._conn() as con:
            # 最近一笔：同往来方+货号（无货号则用品名）按日期/单号取最新
            rows = con.execute(
                """
                SELECT
                  d.partner_name AS partner,
                  COALESCE(NULLIF(l.sku, ''), '') AS sku,
                  COALESCE(NULLIF(l.product_name, ''), COALESCE(p.name, '')) AS product_name,
                  COALESCE(p.brand, '') AS brand,
                  COALESCE(p.spec, '') AS spec,
                  COALESCE(p.model, '') AS model,
                  COALESCE(NULLIF(l.note, ''), '') AS batch,
                  ROUND(COALESCE(l.price, 0), 4) AS last_price,
                  d.doc_date AS last_date,
                  d.doc_no AS last_doc_no,
                  d.id AS doc_id
                FROM document_lines l
                JOIN documents d ON d.id = l.document_id
                LEFT JOIN products p ON p.sku = l.sku AND IFNULL(l.sku, '') != ''
                JOIN (
                  SELECT
                    d2.partner_name AS partner_name,
                    COALESCE(NULLIF(l2.sku, ''), l2.product_name) AS gkey,
                    MAX(d2.doc_date || printf('%012d', d2.id) || printf('%012d', l2.id)) AS mk
                  FROM document_lines l2
                  JOIN documents d2 ON d2.id = l2.document_id
                  WHERE d2.doc_type = ?
                    AND d2.status = 'confirmed'
                    AND ABS(COALESCE(l2.qty, 0)) > 0.0000001
                    AND IFNULL(d2.partner_name, '') != ''
                  GROUP BY d2.partner_name, COALESCE(NULLIF(l2.sku, ''), l2.product_name)
                ) mx ON mx.partner_name = d.partner_name
                   AND mx.gkey = COALESCE(NULLIF(l.sku, ''), l.product_name)
                   AND (d.doc_date || printf('%012d', d.id) || printf('%012d', l.id)) = mx.mk
                WHERE d.doc_type = ?
                  AND d.status = 'confirmed'
                ORDER BY d.doc_date DESC, d.id DESC
                """,
                (doc_type, doc_type),
            ).fetchall()

        out: list[dict[str, Any]] = []
        for r in rows:
            row = dict(r)
            hk = self._price_track_hide_key(side_n, row.get("partner") or "", row.get("sku") or "", row.get("product_name") or "")
            if (hk in hidden) != bool(hidden_only):
                continue
            if partner_q and partner_q not in str(row.get("partner") or ""):
                continue
            blob = f"{row.get('sku') or ''} {row.get('product_name') or ''}"
            if product_q and product_q not in blob:
                continue
            # 批次：行备注里像批次的留下，否则空（对齐管家婆有批次列）
            batch = str(row.get("batch") or "").strip()
            if batch and len(batch) > 40:
                batch = batch[:40]
            row["batch"] = batch
            row["side"] = side_n
            row["hide_key"] = hk
            row["hidden"] = hk in hidden
            out.append(row)

        total = len(out)
        start = (page - 1) * page_size
        page_rows = out[start : start + page_size]
        partner_label = "客户名称" if side_n == "sell" else "供应商名称"
        date_label = "最近销售时间" if side_n == "sell" else "最近进货时间"
        return {
            "ok": True,
            "side": side_n,
            "title": "销售价格跟踪" if side_n == "sell" else "进货价格跟踪",
            "partner_label": partner_label,
            "date_label": date_label,
            "columns": [
                partner_label,
                "品名",
                "品牌",
                "规格",
                "型号",
                "批次",
                "最近单价",
                date_label,
            ],
            "rows": page_rows,
            "total": total,
            "page": page,
            "page_size": page_size,
            "page_count": max(1, (total + page_size - 1) // page_size) if total else 1,
            "hidden_only": bool(hidden_only),
            "hidden_total": len(hidden),
            "note": "口径：已过账进货单/销售单按「往来方+商品」取最近一笔单价；删除=本机隐藏（不改单据），可在「已隐藏」里恢复。",
        }

    def price_track_detail(
        self,
        *,
        side: str = "buy",
        partner: str = "",
        sku: str = "",
        product_name: str = "",
        limit: int = 100,
    ) -> dict[str, Any]:
        """某往来方+商品的历史进/销单价明细。"""
        side_n = self._price_track_side(side)
        doc_type = "outbound" if side_n == "sell" else "inbound"
        partner_s = str(partner or "").strip()
        sku_s = str(sku or "").strip()
        name_s = str(product_name or "").strip()
        limit = max(1, min(int(limit or 100), 500))
        if not partner_s:
            return {"ok": False, "error": "缺少往来方"}
        with self._conn() as con:
            if sku_s:
                rows = con.execute(
                    """
                    SELECT d.doc_date, d.doc_no, d.status,
                           COALESCE(l.sku, '') AS sku,
                           COALESCE(l.product_name, '') AS product_name,
                           COALESCE(l.unit, '') AS unit,
                           ROUND(COALESCE(l.qty, 0), 4) AS qty,
                           ROUND(COALESCE(l.price, 0), 4) AS price,
                           ROUND(COALESCE(l.amount, COALESCE(l.qty,0)*COALESCE(l.price,0)), 2) AS amount,
                           COALESCE(d.created_by, '') AS created_by,
                           COALESCE(l.note, '') AS note
                    FROM document_lines l
                    JOIN documents d ON d.id = l.document_id
                    WHERE d.doc_type = ?
                      AND d.status = 'confirmed'
                      AND d.partner_name = ?
                      AND l.sku = ?
                    ORDER BY d.doc_date DESC, d.id DESC, l.id DESC
                    LIMIT ?
                    """,
                    (doc_type, partner_s, sku_s, limit),
                ).fetchall()
            else:
                rows = con.execute(
                    """
                    SELECT d.doc_date, d.doc_no, d.status,
                           COALESCE(l.sku, '') AS sku,
                           COALESCE(l.product_name, '') AS product_name,
                           COALESCE(l.unit, '') AS unit,
                           ROUND(COALESCE(l.qty, 0), 4) AS qty,
                           ROUND(COALESCE(l.price, 0), 4) AS price,
                           ROUND(COALESCE(l.amount, COALESCE(l.qty,0)*COALESCE(l.price,0)), 2) AS amount,
                           COALESCE(d.created_by, '') AS created_by,
                           COALESCE(l.note, '') AS note
                    FROM document_lines l
                    JOIN documents d ON d.id = l.document_id
                    WHERE d.doc_type = ?
                      AND d.status = 'confirmed'
                      AND d.partner_name = ?
                      AND COALESCE(NULLIF(l.sku, ''), l.product_name) = ?
                    ORDER BY d.doc_date DESC, d.id DESC, l.id DESC
                    LIMIT ?
                    """,
                    (doc_type, partner_s, name_s, limit),
                ).fetchall()
        return {
            "ok": True,
            "side": side_n,
            "partner": partner_s,
            "sku": sku_s,
            "product_name": name_s,
            "title": f"{'销售' if side_n == 'sell' else '进货'}价格明细 · {partner_s}",
            "columns": ["业务日期", "单号", "货号", "品名", "单位", "数量", "单价", "金额", "制单人", "备注"],
            "rows": [dict(r) for r in rows],
        }

    def price_track_hide(self, *, side: str, keys: list[dict[str, Any]] | None = None, hide: bool = True) -> dict[str, Any]:
        """本机隐藏/恢复跟踪行（不删进销存单据）。"""
        side_n = self._price_track_side(side)
        cur = self._price_track_hide_set()
        changed = 0
        for item in keys or []:
            if not isinstance(item, dict):
                continue
            hk = str(item.get("hide_key") or "").strip()
            if not hk:
                hk = self._price_track_hide_key(
                    side_n,
                    str(item.get("partner") or ""),
                    str(item.get("sku") or ""),
                    str(item.get("product_name") or ""),
                )
            if hide:
                if hk not in cur:
                    cur.add(hk)
                    changed += 1
            else:
                if hk in cur:
                    cur.discard(hk)
                    changed += 1
        self.set_setting(self.PRICE_TRACK_HIDE_KEY, sorted(cur))
        return {"ok": True, "side": side_n, "changed": changed, "hidden_count": len(cur)}

    def biz_report(self, kind: str, *, limit: int = 200) -> dict[str, Any]:
        """杂项业务报表：历史库存流水 / 业务员业绩 / 复购 / 操作员日报 / 客户分层 / 品牌."""
        kind = (kind or "").strip()
        limit = max(1, min(int(limit or 200), 500))
        if kind in {"r_price_track", "price_track"}:
            # 兼容旧入口：默认进货跟踪第一页
            data = self.price_track_list(side="buy", page=1, page_size=min(limit, 200))
            data["kind"] = kind
            return data
        with self._conn() as con:
            if kind in {"cost_report", "r_cost_report", "inventory_cost"}:
                # 对齐管家婆「成本重算报告」：现有库存×成本均价（仓维度）
                rows = con.execute(
                    """
                    SELECT p.sku, p.name, i.warehouse,
                           ROUND(COALESCE(i.qty,0), 4) AS qty,
                           ROUND(COALESCE(NULLIF(i.avg_cost,0), p.cost, 0), 4) AS unit_cost,
                           ROUND(COALESCE(i.qty,0) * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0), 2) AS cost_amt,
                           COALESCE(p.unit, '') AS unit
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    WHERE ABS(COALESCE(i.qty,0)) > 0.0001
                    ORDER BY cost_amt DESC, p.sku
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = [dict(r) for r in rows]
                tot_qty = round(sum(float(r.get("qty") or 0) for r in out), 4)
                tot_amt = round(sum(float(r.get("cost_amt") or 0) for r in out), 2)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "成本重算报告",
                    "columns": ["货号", "品名", "仓库", "单位", "库存数量", "成本均价(元)", "库存成本(元)"],
                    "rows": out,
                    "totals": {"qty": tot_qty, "cost_amt": tot_amt, "sku_cnt": len(out)},
                    "note": "按仓现有库存×成本均价；均价优先取库存移动加权，缺省回落商品成本。重算后可再刷新本表。",
                }

            if kind in {"slow_moving", "r_slow_moving", "unsold"}:
                # 滞销/未销售分析（对齐管家婆「未销售天数」类报表）
                days_min = 0
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           ROUND(COALESCE(i.on_hand,0), 4) AS stock_qty,
                           ROUND(COALESCE(i.on_hand,0) * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0), 2) AS stock_amt,
                           mx.last_sell_date,
                           CASE WHEN mx.last_sell_date IS NULL THEN NULL
                                ELSE CAST(julianday('now','localtime') - julianday(mx.last_sell_date) AS INT)
                           END AS days_unsold,
                           COALESCE(s.bill_cnt,0) AS bill_cnt,
                           ROUND(COALESCE(s.qty,0),4) AS sell_qty,
                           ROUND(COALESCE(s.amt,0),2) AS sell_amt,
                           COALESCE(r.ret_cnt,0) AS ret_cnt,
                           ROUND(COALESCE(r.ret_qty,0),4) AS ret_qty,
                           ROUND(COALESCE(r.ret_amt,0),2) AS ret_amt,
                           ROUND(COALESCE(s.amt,0) - COALESCE(r.ret_amt,0),2) AS net_amt,
                           ROUND(COALESCE(s.cost,0) - COALESCE(r.ret_cost,0),2) AS net_cost
                    FROM products p
                    LEFT JOIN (
                      SELECT product_id, SUM(qty) AS on_hand,
                             SUM(qty * COALESCE(avg_cost,0)) / NULLIF(SUM(CASE WHEN qty>0 THEN qty ELSE 0 END),0) AS avg_cost
                      FROM inventory GROUP BY product_id
                    ) i ON i.product_id=p.id
                    LEFT JOIN (
                      SELECT l.product_id, MAX(d.doc_date) AS last_sell_date
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                      GROUP BY l.product_id
                    ) mx ON mx.product_id=p.id
                    LEFT JOIN (
                      SELECT l.product_id, COUNT(DISTINCT d.id) AS bill_cnt,
                             SUM(l.qty) AS qty, SUM(l.amount) AS amt, SUM(COALESCE(l.cost_total,0)) AS cost
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                        AND d.doc_date >= date('now','localtime','-365 day')
                      GROUP BY l.product_id
                    ) s ON s.product_id=p.id
                    LEFT JOIN (
                      SELECT l.product_id, COUNT(DISTINCT d.id) AS ret_cnt,
                             SUM(l.qty) AS ret_qty, SUM(l.amount) AS ret_amt, SUM(COALESCE(l.cost_total,0)) AS ret_cost
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.doc_type='sales_return' AND d.status='confirmed'
                        AND d.doc_date >= date('now','localtime','-365 day')
                      GROUP BY l.product_id
                    ) r ON r.product_id=p.id
                    WHERE COALESCE(i.on_hand,0) > 0.0001
                       OR COALESCE(s.qty,0) > 0.0001
                       OR mx.last_sell_date IS NOT NULL
                    ORDER BY
                      CASE WHEN mx.last_sell_date IS NULL THEN 1 ELSE 0 END DESC,
                      CASE WHEN mx.last_sell_date IS NULL THEN 999999
                           ELSE CAST(julianday('now','localtime') - julianday(mx.last_sell_date) AS INT)
                      END DESC,
                      stock_amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    net = float(d.get("net_amt") or 0)
                    cost = float(d.get("net_cost") or 0)
                    d["profit"] = round(net - cost, 2)
                    d["qty_total"] = round(float(d.get("sell_qty") or 0) - float(d.get("ret_qty") or 0), 4)
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "滞销/未销售分析",
                    "columns": [
                        "货号", "品名", "最近销售日期", "未销售天数", "库存数量", "库存金额(元)",
                        "销售笔数", "销售数量", "销售金额(元)", "退货笔数", "退货数量", "退货金额(元)",
                        "合计数量", "合计金额(元)", "利润(元)",
                    ],
                    "rows": out,
                    "note": "有库存或近一年有销退记录的商品；未销售天数=今天−最近销售出库日；从未销售显示为空。",
                }

            if kind in {"stock_abc", "r_stock_abc", "abc"}:
                # 库存金额 ABC：累计占比 A≤70% B≤90% 其余 C
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           ROUND(SUM(COALESCE(i.qty,0)), 4) AS qty,
                           ROUND(SUM(COALESCE(i.qty,0) * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0)), 2) AS cost_amt
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    WHERE ABS(COALESCE(i.qty,0)) > 0.0001
                    GROUP BY p.id
                    HAVING ABS(cost_amt) > 0.005
                    ORDER BY cost_amt DESC
                    LIMIT ?
                    """,
                    (min(limit, 2000),),
                ).fetchall()
                items = [dict(r) for r in rows]
                total = sum(float(x.get("cost_amt") or 0) for x in items) or 1.0
                cum = 0.0
                a = b = c = 0
                out = []
                for x in items:
                    amt = float(x.get("cost_amt") or 0)
                    cum_before_pct = round(cum / total * 100, 2)
                    cum += amt
                    share = round(amt / total * 100, 2)
                    cum_pct = round(cum / total * 100, 2)
                    if cum_before_pct < 70.0:
                        abc = "A"
                        a += 1
                    elif cum_before_pct < 90.0:
                        abc = "B"
                        b += 1
                    else:
                        abc = "C"
                        c += 1
                    x["abc"] = abc
                    x["share_pct"] = share
                    x["cum_pct"] = cum_pct
                    out.append(x)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "库存ABC分析",
                    "columns": ["货号", "品名", "库存数量", "库存成本(元)", "占比%", "累计占比%", "ABC"],
                    "rows": out,
                    "totals": {"sku_cnt": len(out), "cost_amt": round(total, 2), "a": a, "b": b, "c": c},
                    "note": "按库存成本金额降序；累计≤70%为A，70–90%为B，其余为C（经典帕累托）。",
                }

            if kind in {"stock_history", "r_stock_hist"}:
                rows = con.execute(
                    """
                    SELECT m.created_at, m.doc_no, m.sku, p.name AS product_name,
                           m.warehouse, m.qty_delta
                    FROM stock_moves m
                    LEFT JOIN products p ON p.id=m.product_id
                    ORDER BY m.id DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {"ok": True, "kind": kind, "title": "历史库存（流水）", "columns": ["时间", "单号", "货号", "品名", "仓库", "变动"], "rows": [dict(r) for r in rows]}

            if kind in {"turnover", "r_turn"}:
                # 粗周转：近 90 天出库数量 / 当前实际库存（按 SKU）
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           ROUND(COALESCE(i.on_hand,0),2) AS stock_qty,
                           ROUND(COALESCE(o.out_qty,0),2) AS out_90d,
                           CASE WHEN COALESCE(i.on_hand,0) > 0.0001
                                THEN ROUND(COALESCE(o.out_qty,0) / i.on_hand, 2)
                                ELSE NULL END AS turns
                    FROM products p
                    LEFT JOIN (
                      SELECT product_id, SUM(qty) AS on_hand FROM inventory GROUP BY product_id
                    ) i ON i.product_id=p.id
                    LEFT JOIN (
                      SELECT l.product_id, SUM(l.qty) AS out_qty
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                        AND d.doc_date >= date('now','localtime','-90 day')
                        AND l.product_id IS NOT NULL
                      GROUP BY l.product_id
                    ) o ON o.product_id=p.id
                    WHERE COALESCE(i.on_hand,0) > 0.0001 OR COALESCE(o.out_qty,0) > 0.0001
                    ORDER BY CASE WHEN turns IS NULL THEN 1 ELSE 0 END, turns DESC, out_90d DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    turns = d.get("turns")
                    # 周转天数 ≈ 90 / 周转次数；无出库则空
                    if turns is not None and float(turns) > 0.0001:
                        d["turn_days"] = round(90.0 / float(turns), 1)
                    else:
                        d["turn_days"] = None
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "库存周转率报表",
                    "columns": ["货号", "品名", "实际库存", "90天出库量", "周转次数", "周转天数"],
                    "rows": out,
                    "note": "周转次数≈近90天出库量÷当前库存；周转天数≈90÷周转次数（管家婆同口径粗算）。",
                    "formula": "turns ≈ out_90d / on_hand · days ≈ 90 / turns",
                }

            if kind in {"negative_stock", "r_neg_stock", "stock_negative"}:
                # 负库存清单（对齐管家婆库存查询「负库存」筛选项）
                rows = con.execute(
                    """
                    SELECT p.sku, p.name, i.warehouse,
                           ROUND(COALESCE(i.qty,0), 4) AS qty,
                           ROUND(COALESCE(NULLIF(i.avg_cost,0), p.cost, 0), 4) AS unit_cost,
                           ROUND(COALESCE(i.qty,0) * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0), 2) AS cost_amt,
                           COALESCE(p.unit,'') AS unit,
                           COALESCE(p.brand,'') AS brand,
                           COALESCE(p.spec,'') AS spec
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    WHERE COALESCE(i.qty,0) < -0.0001
                    ORDER BY i.qty ASC, ABS(i.qty * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0)) DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = [dict(r) for r in rows]
                tot_qty = round(sum(float(x.get("qty") or 0) for x in out), 4)
                tot_amt = round(sum(float(x.get("cost_amt") or 0) for x in out), 2)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "负库存查询",
                    "columns": ["货号", "品名", "品牌", "规格", "仓库", "负库存数量", "成本均价(元)", "库存金额(元)", "单位"],
                    "rows": out,
                    "totals": {"sku_cnt": len(out), "qty": tot_qty, "cost_amt": tot_amt},
                    "note": "账面数量小于 0 的仓×SKU；多因红冲/盘点/历史导入不一致，需盘点或调整对平。",
                }

            if kind in {"r_purchase_rank", "purchase_rank"}:
                # 进货排行：按商品汇总近90天进货净额
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(TRIM(l.sku),''),'(无货号)') AS sku,
                           MAX(COALESCE(NULLIF(TRIM(l.product_name),''), l.sku, '(未填)')) AS name,
                           MAX(COALESCE(p.brand,'')) AS brand,
                           MAX(COALESCE(p.spec,'')) AS spec,
                           MAX(COALESCE(l.unit, p.unit, '')) AS unit,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN l.qty
                                          WHEN d.doc_type='purchase_return' THEN -l.qty ELSE 0 END), 4) AS qty,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN l.amount
                                          WHEN d.doc_type='purchase_return' THEN -l.amount ELSE 0 END), 2) AS amt,
                           COUNT(DISTINCT d.id) AS bill_cnt
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    LEFT JOIN products p ON p.id=l.product_id
                    WHERE d.status='confirmed' AND d.doc_type IN ('inbound','purchase_return')
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY 1
                    HAVING ABS(qty) > 0.0001 OR ABS(amt) > 0.005
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "进货排行报表",
                    "columns": ["排名", "货号", "品名", "品牌", "规格", "单位", "进货笔数", "净进货数量", "净进货金额(元)"],
                    "rows": out,
                    "note": "近90天已过账进货−进退；按净金额降序。",
                }

            if kind in {"r_supplier_rank", "supplier_rank"}:
                # 供应商排行：近90天进货净额按供应商
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(TRIM(d.partner_name),''),'(未填)') AS name,
                           COUNT(DISTINCT d.id) AS bill_cnt,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN COALESCE(d.total_qty,0)
                                          WHEN d.doc_type='purchase_return' THEN -COALESCE(d.total_qty,0)
                                          ELSE 0 END), 4) AS qty,
                           ROUND(SUM(CASE WHEN d.doc_type='inbound' THEN COALESCE(d.total_amt,0)
                                          WHEN d.doc_type='purchase_return' THEN -COALESCE(d.total_amt,0)
                                          ELSE 0 END), 2) AS amt,
                           MAX(d.doc_date) AS last_date
                    FROM documents d
                    WHERE d.status='confirmed' AND d.doc_type IN ('inbound','purchase_return')
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY 1
                    HAVING ABS(amt) > 0.005 OR ABS(qty) > 0.0001
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "供应商排行报表",
                    "columns": ["排名", "供应商", "进货笔数", "净进货数量", "净进货金额(元)", "最近进货日"],
                    "rows": out,
                    "note": "近90天已过账进货−进退，按供应商净金额排行（对齐管家婆进货侧排行习惯）。",
                }

            if kind in {"zero_stock", "r_zero_stock", "stock_zero"}:
                # 零库存商品：账面合计≈0 且未停用
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COALESCE(p.brand,'') AS brand,
                           COALESCE(p.spec,'') AS spec,
                           COALESCE(p.unit,'') AS unit,
                           COALESCE(p.category,'') AS category,
                           ROUND(COALESCE(i.on_hand,0), 4) AS qty,
                           mx.last_biz_date,
                           CASE WHEN mx.last_biz_date IS NULL THEN NULL
                                ELSE CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT)
                           END AS idle_days
                    FROM products p
                    LEFT JOIN (
                      SELECT product_id, SUM(COALESCE(qty,0)) AS on_hand
                      FROM inventory GROUP BY product_id
                    ) i ON i.product_id=p.id
                    LEFT JOIN (
                      SELECT l.product_id, MAX(d.doc_date) AS last_biz_date
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.status='confirmed'
                        AND d.doc_type IN ('inbound','outbound','other_in','other_out','stock_transfer','stock_adjust','stock_check','sales_return','purchase_return')
                      GROUP BY l.product_id
                    ) mx ON mx.product_id=p.id
                    WHERE ABS(COALESCE(i.on_hand,0)) <= 0.0001
                      AND COALESCE(p.is_stop, 0) = 0
                    ORDER BY
                      CASE WHEN mx.last_biz_date IS NULL THEN 1 ELSE 0 END,
                      idle_days DESC,
                      p.sku
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = [dict(r) for r in rows]
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "零库存查询",
                    "columns": ["货号", "品名", "品牌", "规格", "分类", "单位", "账面库存", "最近业务日", "空库天数"],
                    "rows": out,
                    "totals": {"sku_cnt": len(out)},
                    "note": "未停用且各仓合计库存≈0 的商品；对齐管家婆库存查询「零库存」筛选项的报表化入口。",
                }

            if kind in {"stock_dist", "r_stock_dist", "inventory_dist"}:
                # 真·库存分布：SKU×仓（多仓商品优先），对齐管家婆「库存分布表」
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COALESCE(NULLIF(TRIM(i.warehouse),''),'默认仓') AS warehouse,
                           COALESCE(p.unit,'') AS unit,
                           COALESCE(p.brand,'') AS brand,
                           ROUND(COALESCE(i.qty,0), 4) AS qty,
                           ROUND(COALESCE(i.avg_cost,0), 4) AS unit_cost,
                           ROUND(COALESCE(i.qty,0)*COALESCE(i.avg_cost,0), 2) AS cost_amt,
                           (
                             SELECT COUNT(1) FROM inventory i2
                             WHERE i2.product_id=p.id AND ABS(COALESCE(i2.qty,0)) > 0.0001
                           ) AS wh_cnt,
                           ROUND((
                             SELECT SUM(COALESCE(i3.qty,0)) FROM inventory i3 WHERE i3.product_id=p.id
                           ), 4) AS total_qty
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    WHERE ABS(COALESCE(i.qty,0)) > 0.0001
                      AND COALESCE(p.is_stop, 0) = 0
                    ORDER BY wh_cnt DESC, ABS(COALESCE(i.qty,0)) DESC, p.sku, warehouse
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = [dict(r) for r in rows]
                multi = len({r["sku"] for r in out if int(r.get("wh_cnt") or 0) > 1})
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "库存分布表",
                    "columns": ["货号", "品名", "品牌", "仓库", "单位", "本仓库存", "成本均价", "库存金额", "占用仓数", "全仓合计"],
                    "rows": out,
                    "totals": {
                        "row_cnt": len(out),
                        "multi_wh_sku": multi,
                        "qty": round(sum(float(r.get("qty") or 0) for r in out), 4),
                        "cost_amt": round(sum(float(r.get("cost_amt") or 0) for r in out), 2),
                    },
                    "note": "按仓展开有库存的 SKU；多仓商品排前。仓库汇总仍可用「仓库档案」侧栏。",
                }

            if kind in {"r_customer_rank", "customer_rank"}:
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(TRIM(d.partner_name),''),'(未填)') AS name,
                           COUNT(DISTINCT d.id) AS bill_cnt,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(d.total_qty,0)
                                          WHEN d.doc_type='sales_return' THEN -COALESCE(d.total_qty,0)
                                          ELSE 0 END), 4) AS qty,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(d.total_amt,0)
                                          WHEN d.doc_type='sales_return' THEN -COALESCE(d.total_amt,0)
                                          ELSE 0 END), 2) AS amt,
                           MAX(d.doc_date) AS last_date
                    FROM documents d
                    WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return')
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY 1
                    HAVING ABS(amt) > 0.005 OR ABS(qty) > 0.0001
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "客户排行报表",
                    "columns": ["排名", "客户", "销售笔数", "净销售数量", "净销售金额(元)", "最近成交日"],
                    "rows": out,
                    "note": "近90天已过账销售−销退，按客户净金额排行（对称供应商排行）。",
                }

            if kind in {"r_return_rank", "return_rank", "sales_return_rank"}:
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COALESCE(p.brand,'') AS brand,
                           COALESCE(p.unit,'') AS unit,
                           COUNT(DISTINCT d.id) AS bill_cnt,
                           ROUND(SUM(COALESCE(l.qty,0)), 4) AS qty,
                           ROUND(SUM(COALESCE(l.qty,0)*COALESCE(NULLIF(l.price,0),0)), 2) AS amt,
                           MAX(d.doc_date) AS last_date
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    JOIN products p ON p.id=l.product_id
                    WHERE d.status='confirmed' AND d.doc_type='sales_return'
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY p.id
                    HAVING ABS(qty) > 0.0001
                    ORDER BY amt DESC, qty DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "销售退货排行",
                    "columns": ["排名", "货号", "品名", "品牌", "单位", "退货笔数", "退货数量", "退货金额(元)", "最近退货日"],
                    "rows": out,
                    "note": "近90天已过账销售退货，按商品退货金额排行——方便盯高退货 SKU。",
                }

            if kind in {"r_purchase_return_rank", "purchase_return_rank"}:
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COALESCE(p.brand,'') AS brand,
                           COALESCE(p.unit,'') AS unit,
                           COUNT(DISTINCT d.id) AS bill_cnt,
                           ROUND(SUM(COALESCE(l.qty,0)), 4) AS qty,
                           ROUND(SUM(COALESCE(l.qty,0)*COALESCE(NULLIF(l.price,0),0)), 2) AS amt,
                           MAX(d.doc_date) AS last_date
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    JOIN products p ON p.id=l.product_id
                    WHERE d.status='confirmed' AND d.doc_type='purchase_return'
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY p.id
                    HAVING ABS(qty) > 0.0001
                    ORDER BY amt DESC, qty DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "进货退货排行",
                    "columns": ["排名", "货号", "品名", "品牌", "单位", "退货笔数", "退货数量", "退货金额(元)", "最近退货日"],
                    "rows": out,
                    "note": "近90天已过账进货退货，按商品退货金额排行。",
                }

            if kind in {"r_gross_rank", "gross_rank", "profit_rank"}:
                # 毛利排行：近90天销售−销退，按商品毛利
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COALESCE(p.brand,'') AS brand,
                           COALESCE(p.unit,'') AS unit,
                           COUNT(DISTINCT d.id) AS bill_cnt,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(l.qty,0)
                                          WHEN d.doc_type='sales_return' THEN -COALESCE(l.qty,0)
                                          ELSE 0 END), 4) AS qty,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(l.qty,0)*COALESCE(NULLIF(l.price,0),0)
                                          WHEN d.doc_type='sales_return' THEN -COALESCE(l.qty,0)*COALESCE(NULLIF(l.price,0),0)
                                          ELSE 0 END), 2) AS amt,
                           ROUND(SUM(CASE WHEN d.doc_type='outbound' THEN COALESCE(l.qty,0)*COALESCE(NULLIF(l.cost_price,0), COALESCE(p.cost,0))
                                          WHEN d.doc_type='sales_return' THEN -COALESCE(l.qty,0)*COALESCE(NULLIF(l.cost_price,0), COALESCE(p.cost,0))
                                          ELSE 0 END), 2) AS cost_amt
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    JOIN products p ON p.id=l.product_id
                    WHERE d.status='confirmed' AND d.doc_type IN ('outbound','sales_return')
                      AND d.doc_date >= date('now','localtime','-90 day')
                    GROUP BY p.id
                    HAVING ABS(amt) > 0.005
                    ORDER BY (amt - cost_amt) DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    amt = float(d.get("amt") or 0)
                    cost = float(d.get("cost_amt") or 0)
                    gross = round(amt - cost, 2)
                    d["rank"] = i
                    d["gross"] = gross
                    d["gross_rate"] = round((gross / amt * 100.0), 2) if abs(amt) > 0.005 else None
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "毛利排行报表",
                    "columns": ["排名", "货号", "品名", "品牌", "单位", "销售笔数", "净销售数量", "净销售额(元)", "成本(元)", "毛利(元)", "毛利率%"],
                    "rows": out,
                    "note": "近90天销售−销退按商品汇总；毛利=销售额−成本。成本缺同步时毛利仅供参考。",
                }

            if kind in {"r_receipt_stats", "receipt_stats"}:
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(TRIM(partner_name),''),'(未填)') AS name,
                           COUNT(*) AS bill_cnt,
                           ROUND(SUM(COALESCE(total_amt,0)), 2) AS amt,
                           MAX(doc_date) AS last_date
                    FROM documents
                    WHERE status='confirmed' AND doc_type='receipt'
                      AND doc_date >= date('now','localtime','-365 day')
                    GROUP BY 1
                    HAVING ABS(amt) > 0.005
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "收款统计",
                    "columns": ["排名", "客户", "收款笔数", "收款金额(元)", "最近收款日"],
                    "rows": out,
                    "note": "近365天已过账收款单，按客户汇总（收款周期常长于进销，故用一年窗）。",
                    "totals": {"amt": round(sum(float(r.get("amt") or 0) for r in out), 2), "cnt": len(out)},
                }

            if kind in {"r_payment_stats", "payment_stats"}:
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(TRIM(partner_name),''),'(未填)') AS name,
                           COUNT(*) AS bill_cnt,
                           ROUND(SUM(COALESCE(total_amt,0)), 2) AS amt,
                           MAX(doc_date) AS last_date
                    FROM documents
                    WHERE status='confirmed' AND doc_type='payment'
                      AND doc_date >= date('now','localtime','-365 day')
                    GROUP BY 1
                    HAVING ABS(amt) > 0.005
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for i, r in enumerate(rows, 1):
                    d = dict(r)
                    d["rank"] = i
                    out.append(d)
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "付款统计",
                    "columns": ["排名", "供应商", "付款笔数", "付款金额(元)", "最近付款日"],
                    "rows": out,
                    "note": "近365天已过账付款单，按供应商汇总。",
                    "totals": {"amt": round(sum(float(r.get("amt") or 0) for r in out), 2), "cnt": len(out)},
                }

            if kind in {"r_open_orders", "open_orders", "unfinished_orders"}:
                # 未完成订单：已过账但未全部转完（部分调用/已过账）
                rows = con.execute(
                    """
                    SELECT d.id, d.doc_no, d.doc_type, d.doc_date,
                           COALESCE(d.partner_name,'') AS partner_name,
                           COALESCE(d.warehouse,'') AS warehouse,
                           COALESCE(NULLIF(TRIM(d.salesperson),''), d.created_by, '') AS salesperson,
                           COALESCE(d.gjp_state, d.status, '') AS state,
                           ROUND(COALESCE(d.total_qty,0), 4) AS qty,
                           ROUND(COALESCE(d.total_amt,0), 2) AS amt,
                           COALESCE(d.remark,'') AS remark
                    FROM documents d
                    WHERE d.doc_type IN ('so','po') AND d.status='confirmed'
                      AND IFNULL(d.gjp_state,'') IN ('部分调用','已过账')
                    ORDER BY
                      CASE WHEN d.gjp_state='部分调用' THEN 0 ELSE 1 END,
                      d.doc_date DESC, d.id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["type_label"] = "销售订单" if d.get("doc_type") == "so" else "进货订单"
                    out.append(d)
                so_n = sum(1 for r in out if r.get("doc_type") == "so")
                po_n = sum(1 for r in out if r.get("doc_type") == "po")
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "未完成订单表",
                    "columns": ["类型", "单号", "日期", "往来", "仓库", "业务员", "状态", "数量", "金额(元)", "备注"],
                    "rows": out,
                    "totals": {"so_n": so_n, "po_n": po_n, "amt": round(sum(float(r.get("amt") or 0) for r in out), 2)},
                    "note": "已过账但尚未「已完成」的销售/进货订单（部分调用或仅过账未转完）。对齐管家婆订单跟踪关注未执行。",
                }

            if kind in {"r_sales_perf", "sales_perf"}:
                # 对齐管家婆「业务员业绩分析」：笔数/数量/金额/成本/毛利/优惠
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(salesperson,''), NULLIF(created_by,''), '未填') AS person,
                           COUNT(*) AS bill_cnt,
                           ROUND(SUM(COALESCE(total_qty,0)),2) AS qty,
                           ROUND(SUM(COALESCE(total_amt,0)),2) AS amt,
                           ROUND(SUM(COALESCE(cost_total,0)),2) AS cost_amt,
                           ROUND(SUM(COALESCE(total_amt,0) - COALESCE(cost_total,0)),2) AS gross,
                           ROUND(SUM(COALESCE(fee_total,0)),2) AS discount_amt
                    FROM documents
                    WHERE doc_type='outbound' AND status='confirmed'
                    GROUP BY person
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "业务员业绩分析",
                    "columns": ["业务员", "销售笔数", "实际销售数量", "实际销售金额(元)", "销售成本(元)", "销售毛利(元)", "优惠/费用(元)"],
                    "rows": [dict(r) for r in rows],
                    "note": "按已过账销售出库单汇总；毛利=金额−成本；优惠列取单据费用合计。",
                }

            if kind in {"stock_aging", "r_stock_age"}:
                # 库龄：有库存 SKU×仓，最近业务日期距今天数（无流水记为「未追踪」）
                rows = con.execute(
                    """
                    SELECT p.sku, p.name, i.warehouse,
                           ROUND(COALESCE(i.qty,0),2) AS stock_qty,
                           ROUND(COALESCE(i.qty,0)*COALESCE(i.avg_cost,0),2) AS stock_amt,
                           mx.last_biz_date,
                           CASE WHEN mx.last_biz_date IS NULL THEN NULL
                                ELSE CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT)
                           END AS age_days,
                           CASE
                             WHEN mx.last_biz_date IS NULL THEN '未追踪'
                             WHEN CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT) <= 30 THEN '0-30天'
                             WHEN CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT) <= 60 THEN '31-60天'
                             WHEN CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT) <= 90 THEN '61-90天'
                             WHEN CAST(julianday('now','localtime') - julianday(mx.last_biz_date) AS INT) <= 180 THEN '91-180天'
                             ELSE '180天以上'
                           END AS age_bucket
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    LEFT JOIN (
                      SELECT l.product_id,
                             CASE WHEN IFNULL(l.warehouse,'')='' THEN NULL ELSE l.warehouse END AS warehouse,
                             MAX(d.doc_date) AS last_biz_date
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.status='confirmed'
                        AND d.doc_type IN ('inbound','outbound','sales_return','purchase_return',
                                           'other_in','other_out','stock_adjust','stock_check','stock_transfer')
                        AND l.product_id IS NOT NULL
                      GROUP BY l.product_id, CASE WHEN IFNULL(l.warehouse,'')='' THEN NULL ELSE l.warehouse END
                    ) mx ON mx.product_id=i.product_id
                         AND (mx.warehouse IS NULL OR mx.warehouse=i.warehouse)
                    WHERE COALESCE(i.qty,0) > 0.0001
                    ORDER BY CASE WHEN age_days IS NULL THEN 1 ELSE 0 END, age_days DESC, stock_amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "库存库龄分析",
                    "columns": ["货号", "品名", "仓库", "库存数量", "库存金额(元)", "最近业务日期", "库龄(天)", "库龄分段"],
                    "rows": [dict(r) for r in rows],
                    "note": "库龄=今天−该SKU在本仓最近一次已过账进销存单据日期；无流水标「未追踪」。",
                }

            if kind in {"r_psi", "psi"}:
                # 进销存综合（本期粗算）：期末库存 + 本期进/销数量 → 推算期初
                rows = con.execute(
                    """
                    SELECT p.sku, p.name, i.warehouse,
                           ROUND(COALESCE(i.qty,0) - COALESCE(mv.in_qty,0) + COALESCE(mv.out_qty,0), 2) AS open_qty,
                           ROUND(COALESCE(mv.in_qty,0),2) AS in_qty,
                           ROUND(COALESCE(mv.out_qty,0),2) AS out_qty,
                           ROUND(COALESCE(i.qty,0),2) AS end_qty,
                           ROUND(COALESCE(i.qty,0)*COALESCE(i.avg_cost,0),2) AS end_amt
                    FROM inventory i
                    JOIN products p ON p.id=i.product_id
                    LEFT JOIN (
                      SELECT l.product_id,
                             CASE WHEN IFNULL(l.warehouse,'')='' THEN '默认仓' ELSE l.warehouse END AS warehouse,
                             SUM(CASE WHEN d.doc_type IN ('inbound','sales_return','other_in','stock_check')
                                           AND d.doc_date >= date('now','localtime','start of month')
                                      THEN COALESCE(l.qty,0) ELSE 0 END) AS in_qty,
                             SUM(CASE WHEN d.doc_type IN ('outbound','purchase_return','other_out')
                                           AND d.doc_date >= date('now','localtime','start of month')
                                      THEN COALESCE(l.qty,0) ELSE 0 END) AS out_qty
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.status='confirmed' AND l.product_id IS NOT NULL
                      GROUP BY l.product_id, CASE WHEN IFNULL(l.warehouse,'')='' THEN '默认仓' ELSE l.warehouse END
                    ) mv ON mv.product_id=i.product_id AND mv.warehouse=i.warehouse
                    WHERE COALESCE(i.qty,0) > 0.0001
                       OR COALESCE(mv.in_qty,0) > 0.0001
                       OR COALESCE(mv.out_qty,0) > 0.0001
                    ORDER BY ABS(COALESCE(mv.out_qty,0))+ABS(COALESCE(mv.in_qty,0)) DESC, end_amt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "进销存综合分析",
                    "columns": ["货号", "品名", "仓库", "期初数量", "本期入库", "本期出库", "期末数量", "期末金额(元)"],
                    "rows": [dict(r) for r in rows],
                    "note": "本期=本自然月已过账；期初≈期末−入库+出库（近似，含调整/盘点进侧）。",
                    "formula": "open ≈ end − in + out（本月）",
                }

            if kind in {"r_repurchase", "repurchase"}:
                from .os_settings import repurchase_exception_days

                idle_days = repurchase_exception_days(self)
                rows = con.execute(
                    """
                    SELECT partner_name AS name,
                           COUNT(*) AS bill_cnt,
                           ROUND(SUM(COALESCE(total_amt,0)),2) AS amt,
                           MIN(doc_date) AS first_date,
                           MAX(doc_date) AS last_date,
                           CAST(julianday(MAX(doc_date)) - julianday(MIN(doc_date)) AS INT) AS span_days,
                           CAST(julianday('now') - julianday(MAX(doc_date)) AS INT) AS idle_days,
                           CASE WHEN COUNT(*) <= 1 THEN 0
                                ELSE ROUND(100.0 * (COUNT(*) - 1) / COUNT(*), 1)
                           END AS repurchase_rate,
                           CASE WHEN CAST(julianday('now') - julianday(MAX(doc_date)) AS INT) >= ?
                                THEN '异常' ELSE '正常' END AS exception_flag
                    FROM documents
                    WHERE doc_type='outbound' AND status!='void' AND IFNULL(partner_name,'')!=''
                    GROUP BY partner_name
                    HAVING COUNT(*)>=1
                    ORDER BY idle_days DESC, bill_cnt DESC, amt DESC
                    LIMIT ?
                    """,
                    (idle_days, limit),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "复购率统计",
                    "columns": [
                        "客户", "成交单数", "成交金额(元)", "首次成交", "最近成交",
                        "间隔天数", "未成交天数", "复购率%", "复购异常",
                    ],
                    "rows": [dict(r) for r in rows],
                    "note": (
                        f"复购异常=近 {idle_days} 天未成交（基础设置·客户复购异常天数）；"
                        "复购率≈(成交单数−1)/成交单数×100%；仅统计销售出库（不含作废）。"
                    ),
                }

            if kind in {"r_gift", "gift"}:
                rows = con.execute(
                    """
                    SELECT d.doc_date, d.doc_no, d.partner_name AS partner,
                           COALESCE(NULLIF(l.sku,''), '—') AS sku,
                           COALESCE(NULLIF(l.product_name,''), '—') AS name,
                           ROUND(COALESCE(l.qty,0),2) AS qty,
                           ROUND(COALESCE(l.cost_total, COALESCE(l.qty,0)*COALESCE(l.cost_price,0)),2) AS cost_amt,
                           COALESCE(NULLIF(l.note,''), NULLIF(d.remark,''), '零单价出库') AS note,
                           COALESCE(NULLIF(d.salesperson,''), d.created_by, '') AS salesperson
                    FROM document_lines l
                    JOIN documents d ON d.id=l.document_id
                    WHERE d.doc_type='outbound' AND d.status='confirmed'
                      AND COALESCE(l.qty,0)>0
                      AND (COALESCE(l.price,0)=0 OR IFNULL(l.note,'') LIKE '%赠%'
                           OR IFNULL(d.remark,'') LIKE '%赠%')
                    ORDER BY d.doc_date DESC, d.id DESC, l.id
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "赠品报表",
                    "columns": ["业务日期", "销售单号", "客户", "货号", "品名", "数量", "成本金额(元)", "备注", "业务员"],
                    "rows": [dict(r) for r in rows],
                    "note": "口径：已过账销售单中单价为0，或备注含「赠」的明细行（含辅材赠送）。",
                }

            if kind in {"r_share_hist", "share_hist"}:
                try:
                    from .doc_share import list_doc_shares
                    shares = list_doc_shares(self, limit=limit)
                except Exception:
                    shares = []
                rows = [
                    {
                        "shared_at": s.get("created_at"),
                        "type_label": s.get("type_label"),
                        "doc_no": s.get("doc_no"),
                        "partner_name": s.get("partner_name"),
                        "shared_by": s.get("shared_by"),
                        "channel": s.get("channel") or "链接分享",
                        "doc_date": s.get("doc_date"),
                    }
                    for s in shares
                ]
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "分享历史",
                    "columns": ["分享时间", "单据类型", "单据编号", "往来单位", "分享人", "渠道", "业务日期"],
                    "rows": rows,
                    "note": "来自本机「分享给朋友」记录；无分享时为空。",
                }

            if kind in {"r_dist_analysis", "dist_analysis"}:
                # 铺货分析：SKU 铺到多少仓 / 多少客户 + 近期销量
                rows = con.execute(
                    """
                    SELECT p.sku, p.name,
                           COUNT(DISTINCT CASE WHEN COALESCE(i.qty,0)>0.0001 THEN i.warehouse END) AS wh_cnt,
                           ROUND(SUM(CASE WHEN COALESCE(i.qty,0)>0 THEN i.qty ELSE 0 END),2) AS stock_qty,
                           COALESCE(cv.partner_cnt,0) AS partner_cnt,
                           ROUND(COALESCE(cv.sell_qty,0),2) AS sell_qty_90d,
                           ROUND(COALESCE(cv.sell_amt,0),2) AS sell_amt_90d
                    FROM products p
                    LEFT JOIN inventory i ON i.product_id=p.id
                    LEFT JOIN (
                      SELECT l.sku,
                             COUNT(DISTINCT NULLIF(d.partner_name,'')) AS partner_cnt,
                             SUM(l.qty) AS sell_qty,
                             SUM(l.amount) AS sell_amt
                      FROM document_lines l
                      JOIN documents d ON d.id=l.document_id
                      WHERE d.doc_type='outbound' AND d.status='confirmed'
                        AND d.doc_date >= date('now','localtime','-90 day')
                        AND IFNULL(l.sku,'')!=''
                      GROUP BY l.sku
                    ) cv ON cv.sku=p.sku
                    WHERE COALESCE(p.is_stop,0)=0
                    GROUP BY p.id
                    HAVING wh_cnt > 0 OR partner_cnt > 0 OR sell_qty_90d > 0
                    ORDER BY partner_cnt DESC, wh_cnt DESC, sell_amt_90d DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "铺货分析",
                    "columns": ["货号", "品名", "铺货仓库数", "库存数量", "近90天客户数", "近90天销量", "近90天销售额(元)"],
                    "rows": [dict(r) for r in rows],
                    "note": "铺货仓库数=有库存的仓数；客户数/销量取近90天已过账销售。",
                }

            if kind in {"r_op_daily", "op_daily"}:
                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(created_by,''),'系统') AS person,
                           doc_type,
                           SUM(CASE WHEN status='draft' THEN 1 ELSE 0 END) AS draft_n,
                           SUM(CASE WHEN status='confirmed' THEN 1 ELSE 0 END) AS conf_n,
                           SUM(CASE WHEN status='void' THEN 1 ELSE 0 END) AS void_n,
                           COUNT(*) AS cnt,
                           ROUND(SUM(CASE WHEN status!='void' THEN COALESCE(total_qty,0) ELSE 0 END),2) AS qty,
                           ROUND(SUM(CASE WHEN status!='void' THEN COALESCE(total_amt,0) ELSE 0 END),2) AS amt
                    FROM documents
                    WHERE date(doc_date)=date('now','localtime')
                    GROUP BY person, doc_type
                    ORDER BY person, conf_n DESC, cnt DESC
                    """
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "操作员日报（今日）",
                    "columns": ["操作员", "单据类型", "草稿", "已过账", "作废", "合计笔数", "数量", "金额(元)"],
                    "rows": [dict(r) for r in rows],
                    "note": "按今日业务日期汇总；含草稿/过账/作废分列。",
                }

            if kind in {"r_income", "income"}:
                rows = con.execute(
                    """
                    SELECT substr(doc_date,1,7) AS ym,
                           COUNT(*) AS cnt,
                           ROUND(SUM(COALESCE(total_qty,0)),2) AS qty,
                           ROUND(SUM(COALESCE(total_amt,0)),2) AS amt,
                           COUNT(DISTINCT NULLIF(partner_name,'')) AS partner_cnt,
                           COUNT(DISTINCT COALESCE(NULLIF(salesperson,''), NULLIF(created_by,''))) AS sp_cnt
                    FROM documents
                    WHERE doc_type='receipt' AND status!='void'
                    GROUP BY ym
                    ORDER BY ym DESC
                    LIMIT 24
                    """
                ).fetchall()
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "收入报表（收款）",
                    "columns": ["月份", "收款笔数", "单据数量", "收款金额(元)", "客户数", "业务员数"],
                    "rows": [dict(r) for r in rows],
                    "note": "按收款单业务月汇总（不含作废）。",
                }

            if kind in {"r_expense", "expense"}:
                by_month = con.execute(
                    """
                    SELECT substr(doc_date,1,7) AS ym,
                           COUNT(*) AS cnt,
                           ROUND(SUM(COALESCE(total_amt,0)),2) AS amt
                    FROM documents
                    WHERE doc_type='other_expense' AND status!='void'
                    GROUP BY ym
                    ORDER BY ym DESC
                    LIMIT 18
                    """
                ).fetchall()
                by_subject = con.execute(
                    """
                    SELECT COALESCE(NULLIF(partner_name,''), NULLIF(TRIM(remark),''), '未填科目/摘要') AS subject,
                           COUNT(*) AS cnt,
                           ROUND(SUM(COALESCE(total_amt,0)),2) AS amt,
                           MAX(doc_date) AS last_date
                    FROM documents
                    WHERE doc_type='other_expense' AND status!='void'
                    GROUP BY subject
                    ORDER BY amt DESC
                    LIMIT ?
                    """,
                    (max(1, limit - 18),),
                ).fetchall()
                rows = [{"section": "按月", "ym": r["ym"], "subject": "", "cnt": r["cnt"], "amt": r["amt"], "last_date": ""} for r in by_month]
                rows += [
                    {
                        "section": "按科目/摘要",
                        "ym": "",
                        "subject": r["subject"],
                        "cnt": r["cnt"],
                        "amt": r["amt"],
                        "last_date": r["last_date"] or "",
                    }
                    for r in by_subject
                ]
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "费用报表",
                    "columns": ["分段", "月份", "科目/摘要", "笔数", "金额(元)", "最近日期"],
                    "rows": rows,
                    "note": "其他费用单汇总：上段按月，下段按往来/摘要（管家婆费用科目近似）。",
                }

            if kind in {"r_tier", "tier"}:
                bals = self.partner_balances("customer")
                tiers = {"高额应收(≥1万)": 0, "中额(1千-1万)": 0, "小额(<1千)": 0, "无余额": 0}
                detail = []
                for b in bals:
                    bal = abs(float(b.get("balance") or 0))
                    if bal >= 10000:
                        t = "高额应收(≥1万)"
                    elif bal >= 1000:
                        t = "中额(1千-1万)"
                    elif bal >= 0.01:
                        t = "小额(<1千)"
                    else:
                        t = "无余额"
                    tiers[t] += 1
                    if bal >= 0.01:
                        detail.append(
                            {
                                "tier": t,
                                "name": b.get("name"),
                                "balance": b.get("balance"),
                                "contact": b.get("contact") or "",
                                "phone": b.get("phone") or "",
                            }
                        )
                detail.sort(key=lambda x: -abs(float(x.get("balance") or 0)))
                rows = [{"tier": k, "name": "（分层合计）", "balance": None, "count": v, "contact": "", "phone": ""} for k, v in tiers.items()]
                for d in detail[: max(0, limit - 4)]:
                    rows.append({**d, "count": None})
                return {
                    "ok": True,
                    "kind": kind,
                    "title": "客户分层管理",
                    "columns": ["分层", "客户", "户数", "应收余额(元)", "联系人", "电话"],
                    "rows": rows,
                    "note": "按累计应收绝对值分层；下方列出有余额客户明细。",
                }

                rows = con.execute(
                    """
                    SELECT COALESCE(NULLIF(brand,''), NULLIF(supplier,''), '未填品牌') AS brand,
                           COUNT(*) AS cnt
                    FROM products
                    GROUP BY brand
                    ORDER BY cnt DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {"ok": True, "kind": kind, "title": "品牌管理", "columns": ["品牌/供应商", "商品数"], "rows": [dict(r) for r in rows]}

            if kind in {"price_level"}:
                rows = con.execute(
                    """
                    SELECT sku, name, ROUND(COALESCE(cost,0),4) AS cost,
                           ROUND(COALESCE(price,0),4) AS price,
                           ROUND(COALESCE(trade_price,0),4) AS trade_price
                    FROM products
                    WHERE COALESCE(is_stop,0)=0
                    ORDER BY name
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return {"ok": True, "kind": kind, "title": "价格等级（成本/售价/批发）", "columns": ["货号", "品名", "成本", "售价", "批发"], "rows": [dict(r) for r in rows]}

            if kind in {"r_profit_analysis", "profit_analysis"}:
                # 与利润表同口径，供 biz-report 探针/外部调用
                return self.finance_statements("pl", period="month")

            if kind in {"operators", "salesperson"}:
                from .access import known_users, roles_of, dept_display

                rows = [
                    {"name": u, "dept": dept_display(u) or "", "roles": "、".join(roles_of(u) or [])}
                    for u in known_users()
                ]
                return {"ok": True, "kind": kind, "title": "操作员/业务员", "columns": ["姓名", "部门", "岗位"], "rows": rows}

        return {"ok": False, "error": f"未知报表: {kind}", "rows": []}

    def export_snapshot(self) -> Path:
        hub = Path(self.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        out = hub / "部门台账" / "进销存" / "erp_snapshot.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": self._now(),
            "dashboard": self.dashboard(),
            "recent": self.list_documents(limit=50),
            "inventory": self.inventory_rows()[:500],
        }
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return out
