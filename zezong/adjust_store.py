"""调价单 / 成本调整单（泽众侧自管，不碰管家婆原库）。

口径对齐管家婆同名单据，**草稿 + 确认两步，确认前什么都不动**：
- 调价单（kind=price）：批量调整商品档案价格（零售价 / 批发价 / 进货价）。每行三个「新价」都可以留空（= 不改）；
  确认时才写商品档案，并把确认瞬间的旧价记在行上（old_*）。不动库存、不动成本。
- 成本调整单（kind=cost）：按「商品 × 仓库」调整库存移动加权成本（inventory.avg_cost），**不改数量**；
  确认时才写库存成本，并记下当时的旧成本和数量（调整金额 = 数量 × (新成本 − 旧成本)）。

撤销（revert）只在「之后没有被别的单据改过」时允许：当前值仍等于本单的新值，才还原成旧值；否则拒绝，请另开一张调整单。
存在泽众自己的 ``zezong_erp.db`` 里（adjust_docs / adjust_lines 两张表），与 documents 完全分开，不影响收发货 / 对账 / 报表口径。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .erp_store import ErpStore

KINDS = {"price": ("TJD", "调价单"), "cost": ("CBTZ", "成本调整单")}

SCHEMA = """
CREATE TABLE IF NOT EXISTS adjust_docs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  doc_no TEXT NOT NULL UNIQUE,
  doc_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft', -- draft | confirmed | void
  remark TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL DEFAULT '',
  confirmed_by TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  confirmed_at TEXT NOT NULL DEFAULT '',
  void_by TEXT NOT NULL DEFAULT '',
  void_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS adjust_lines (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_id INTEGER NOT NULL,
  sku TEXT NOT NULL,
  product_name TEXT NOT NULL DEFAULT '',
  unit TEXT NOT NULL DEFAULT '',
  warehouse TEXT NOT NULL DEFAULT '',
  old_price REAL, old_trade REAL, old_cost REAL,
  new_price REAL, new_trade REAL, new_cost REAL,
  qty REAL NOT NULL DEFAULT 0,
  delta_amt REAL NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT '',
  FOREIGN KEY(doc_id) REFERENCES adjust_docs(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_adjust_lines_doc ON adjust_lines(doc_id);
CREATE INDEX IF NOT EXISTS idx_adjust_docs_kind ON adjust_docs(kind, doc_date);
"""


def _num(v: Any) -> float | None:
    """空 / None → None（不改）；其余转 float，不合法抛 ValueError。"""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError) as e:
        raise ValueError(f"价格 / 成本必须是数字：{v}") from e
    if f != f or f in (float("inf"), float("-inf")):
        raise ValueError("价格 / 成本不合法")
    return round(f, 6)


def _same(a: float | None, b: float | None) -> bool:
    return abs(float(a or 0) - float(b or 0)) < 1e-6


class AdjustStore:
    def __init__(self, store: ErpStore) -> None:
        self.store = store
        # 商品档案侧的列（trade_price 等）由 GoodsStore 迁移补齐，这里确保已迁移
        from .goods_store import GoodsStore

        GoodsStore(store.cfg)
        with self.store._conn() as con:  # noqa: SLF001
            con.executescript(SCHEMA)

    # ───────── 内部 ─────────

    def _meta(self, kind: str) -> tuple[str, str]:
        k = str(kind or "").strip().lower()
        if k not in KINDS:
            raise ValueError(f"未知调整单类型：{kind}")
        return KINDS[k]

    def _next_no(self, con: Any, kind: str, day: str) -> str:
        prefix = KINDS[kind][0] + day.replace("-", "")[2:]
        n = con.execute("SELECT COUNT(*) AS c FROM adjust_docs WHERE doc_no LIKE ?", (prefix + "%",)).fetchone()["c"]
        while True:
            n += 1
            no = f"{prefix}{n:04d}"
            if not con.execute("SELECT 1 FROM adjust_docs WHERE doc_no=?", (no,)).fetchone():
                return no

    def _product(self, con: Any, sku: str) -> dict[str, Any]:
        r = con.execute("SELECT id, sku, name, unit, cost, price, COALESCE(trade_price,0) AS trade_price FROM products WHERE sku=?", (sku,)).fetchone()
        if not r:
            raise ValueError(f"商品不存在：{sku}")
        return dict(r)

    def _inv(self, con: Any, product_id: int, warehouse: str) -> dict[str, Any] | None:
        r = con.execute("SELECT qty, COALESCE(avg_cost,0) AS avg_cost FROM inventory WHERE product_id=? AND warehouse=?", (product_id, warehouse)).fetchone()
        return dict(r) if r else None

    def _row(self, r: Any) -> dict[str, Any]:
        d = dict(r)
        d["kind_label"] = KINDS.get(d.get("kind"), ("", ""))[1]
        return d

    def _load(self, con: Any, doc_id: int) -> dict[str, Any]:
        r = con.execute("SELECT * FROM adjust_docs WHERE id=?", (int(doc_id),)).fetchone()
        if not r:
            raise KeyError(f"单据不存在: {doc_id}")
        doc = self._row(r)
        doc["lines"] = [dict(x) for x in con.execute("SELECT * FROM adjust_lines WHERE doc_id=? ORDER BY id", (int(doc_id),)).fetchall()]
        return doc

    # ───────── 查询 ─────────

    def list_docs(self, kind: str, *, status: str = "", q: str = "", limit: int = 500) -> list[dict[str, Any]]:
        self._meta(kind)
        sql = "SELECT d.*, (SELECT COUNT(*) FROM adjust_lines l WHERE l.doc_id=d.id) AS line_count, (SELECT COALESCE(SUM(delta_amt),0) FROM adjust_lines l WHERE l.doc_id=d.id) AS delta_amt, (SELECT GROUP_CONCAT(sku, ' ') FROM adjust_lines l WHERE l.doc_id=d.id) AS skus FROM adjust_docs d WHERE d.kind=?"
        args: list[Any] = [kind]
        if status:
            sql += " AND d.status=?"
            args.append(status)
        if q.strip():
            sql += " AND (d.doc_no LIKE ? OR d.remark LIKE ? OR EXISTS (SELECT 1 FROM adjust_lines l WHERE l.doc_id=d.id AND (l.sku LIKE ? OR l.product_name LIKE ?)))"
            like = f"%{q.strip()}%"
            args += [like, like, like, like]
        sql += " ORDER BY d.doc_date DESC, d.id DESC LIMIT ?"
        args.append(max(1, min(int(limit or 500), 2000)))
        with self.store._conn() as con:  # noqa: SLF001
            return [self._row(r) for r in con.execute(sql, args).fetchall()]

    def get(self, doc_id: int) -> dict[str, Any]:
        with self.store._conn() as con:  # noqa: SLF001
            return self._load(con, doc_id)

    # ───────── 草稿 ─────────

    def save(self, kind: str, body: dict[str, Any], *, user: str = "") -> dict[str, Any]:
        """新增（无 id）或改草稿（有 id，只能改草稿）；整单替换明细。"""
        self._meta(kind)
        lines_in = body.get("lines") if isinstance(body.get("lines"), list) else []
        doc_id = int(body.get("id") or 0)
        day = str(body.get("doc_date") or "").strip()[:10] or date.today().isoformat()
        remark = str(body.get("remark") or body.get("note") or "").strip()
        with self.store._conn() as con:  # noqa: SLF001
            prepared: list[tuple] = []
            seen: set[tuple[str, str]] = set()
            for i, ln in enumerate(lines_in, start=1):
                if not isinstance(ln, dict):
                    continue
                sku = str(ln.get("sku") or "").strip()
                if not sku:
                    continue
                p = self._product(con, sku)
                wh = str(ln.get("warehouse") or "").strip()
                if kind == "price":
                    new_price, new_trade, new_cost = _num(ln.get("new_price")), _num(ln.get("new_trade")), _num(ln.get("new_cost"))
                    if new_price is None and new_trade is None and new_cost is None:
                        raise ValueError(f"第 {i} 行（{sku}）至少要填一个新价格")
                    if any(v is not None and v < 0 for v in (new_price, new_trade, new_cost)):
                        raise ValueError(f"第 {i} 行（{sku}）价格不能为负数")
                    key = (sku, "")
                    prepared.append((sku, p["name"], p["unit"], "", p["price"], p["trade_price"], p["cost"], new_price, new_trade, new_cost, 0.0, 0.0, str(ln.get("note") or "").strip()))
                else:
                    if not wh:
                        raise ValueError(f"第 {i} 行（{sku}）请选择仓库")
                    new_cost = _num(ln.get("new_cost"))
                    if new_cost is None or new_cost < 0:
                        raise ValueError(f"第 {i} 行（{sku}）请填写不小于 0 的新成本")
                    inv = self._inv(con, int(p["id"]), wh)
                    if inv is None:
                        raise ValueError(f"第 {i} 行（{sku}）在「{wh}」没有库存记录，无法调整成本")
                    key = (sku, wh)
                    prepared.append((sku, p["name"], p["unit"], wh, None, None, inv["avg_cost"], None, None, new_cost, float(inv["qty"]), round(float(inv["qty"]) * (new_cost - float(inv["avg_cost"])), 4), str(ln.get("note") or "").strip()))
                if key in seen:
                    raise ValueError(f"第 {i} 行（{sku}{'@' + wh if wh else ''}）重复")
                seen.add(key)
            if not prepared:
                raise ValueError("请至少填写一行明细")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if doc_id:
                cur = self._load(con, doc_id)
                if cur["kind"] != kind:
                    raise ValueError("单据类型不匹配")
                if cur["status"] != "draft":
                    raise ValueError("只有草稿可以修改")
                con.execute("UPDATE adjust_docs SET doc_date=?, remark=? WHERE id=?", (day, remark, doc_id))
                con.execute("DELETE FROM adjust_lines WHERE doc_id=?", (doc_id,))
            else:
                no = self._next_no(con, kind, day)
                cur_ = con.execute(
                    "INSERT INTO adjust_docs(kind,doc_no,doc_date,status,remark,created_by,created_at) VALUES(?,?,?,?,?,?,?)",
                    (kind, no, day, "draft", remark, user, now),
                )
                doc_id = int(cur_.lastrowid)
            con.executemany(
                "INSERT INTO adjust_lines(doc_id,sku,product_name,unit,warehouse,old_price,old_trade,old_cost,new_price,new_trade,new_cost,qty,delta_amt,note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(doc_id, *row) for row in prepared],
            )
            return self._load(con, doc_id)

    def delete(self, doc_id: int) -> dict[str, Any]:
        with self.store._conn() as con:  # noqa: SLF001
            doc = self._load(con, doc_id)
            if doc["status"] == "confirmed":
                raise ValueError("已确认的单据不能删除，请先撤销")
            con.execute("DELETE FROM adjust_docs WHERE id=?", (int(doc_id),))
        return {"ok": True, "deleted_id": int(doc_id), "doc_no": doc["doc_no"]}

    # ───────── 确认 / 撤销 ─────────

    def confirm(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """确认：此刻才写商品档案价格 / 库存成本，并把当时的旧值记在行上。"""
        with self.store._conn_immediate() as con:  # noqa: SLF001
            doc = self._load(con, doc_id)
            if doc["status"] != "draft":
                raise ValueError(f"只有草稿可以确认（当前：{doc['status']}）")
            if not doc["lines"]:
                raise ValueError("没有明细，无法确认")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for ln in doc["lines"]:
                p = self._product(con, ln["sku"])
                if doc["kind"] == "price":
                    con.execute("UPDATE adjust_lines SET old_price=?, old_trade=?, old_cost=? WHERE id=?", (p["price"], p["trade_price"], p["cost"], ln["id"]))
                    con.execute(
                        "UPDATE products SET price=COALESCE(?,price), trade_price=COALESCE(?,trade_price), cost=COALESCE(?,cost), updated_at=? WHERE id=?",
                        (ln["new_price"], ln["new_trade"], ln["new_cost"], now, int(p["id"])),
                    )
                else:
                    inv = self._inv(con, int(p["id"]), ln["warehouse"])
                    if inv is None:
                        raise ValueError(f"「{ln['sku']}」在「{ln['warehouse']}」没有库存记录")
                    delta = round(float(inv["qty"]) * (float(ln["new_cost"]) - float(inv["avg_cost"])), 4)
                    con.execute("UPDATE adjust_lines SET old_cost=?, qty=?, delta_amt=? WHERE id=?", (inv["avg_cost"], inv["qty"], delta, ln["id"]))
                    con.execute(
                        "UPDATE inventory SET avg_cost=?, updated_at=? WHERE product_id=? AND warehouse=?",
                        (ln["new_cost"], now, int(p["id"]), ln["warehouse"]),
                    )
            con.execute("UPDATE adjust_docs SET status='confirmed', confirmed_by=?, confirmed_at=? WHERE id=?", (user, now, int(doc_id)))
            return self._load(con, doc_id)

    def revert(self, doc_id: int, *, user: str = "") -> dict[str, Any]:
        """撤销已确认单据：当前值仍等于本单新值才还原成旧值，否则拒绝（说明之后又被别的单据改过）。"""
        with self.store._conn_immediate() as con:  # noqa: SLF001
            doc = self._load(con, doc_id)
            if doc["status"] == "draft":
                con.execute("UPDATE adjust_docs SET status='void', void_by=?, void_at=? WHERE id=?", (user, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), int(doc_id)))
                return self._load(con, doc_id)
            if doc["status"] != "confirmed":
                raise ValueError(f"当前状态不能撤销：{doc['status']}")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            plans: list[tuple] = []
            for ln in doc["lines"]:
                p = self._product(con, ln["sku"])
                if doc["kind"] == "price":
                    for col, cur, new in (("price", p["price"], ln["new_price"]), ("trade_price", p["trade_price"], ln["new_trade"]), ("cost", p["cost"], ln["new_cost"])):
                        if new is not None and not _same(cur, new):
                            raise ValueError(f"「{ln['sku']}」的价格之后又被改过，不能撤销；请另开一张调价单")
                    plans.append(("price", ln, p))
                else:
                    inv = self._inv(con, int(p["id"]), ln["warehouse"])
                    if inv is None or not _same(inv["avg_cost"], ln["new_cost"]):
                        raise ValueError(f"「{ln['sku']}」在「{ln['warehouse']}」的成本之后又变动过，不能撤销；请另开一张成本调整单")
                    plans.append(("cost", ln, p))
            for kind, ln, p in plans:
                if kind == "price":
                    con.execute(
                        "UPDATE products SET price=CASE WHEN ? IS NULL THEN price ELSE ? END, trade_price=CASE WHEN ? IS NULL THEN trade_price ELSE ? END, cost=CASE WHEN ? IS NULL THEN cost ELSE ? END, updated_at=? WHERE id=?",
                        (ln["new_price"], ln["old_price"], ln["new_trade"], ln["old_trade"], ln["new_cost"], ln["old_cost"], now, int(p["id"])),
                    )
                else:
                    con.execute("UPDATE inventory SET avg_cost=?, updated_at=? WHERE product_id=? AND warehouse=?", (ln["old_cost"], now, int(p["id"]), ln["warehouse"]))
            con.execute("UPDATE adjust_docs SET status='void', void_by=?, void_at=? WHERE id=?", (user, now, int(doc_id)))
            return self._load(con, doc_id)
