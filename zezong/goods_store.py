"""商品档案（对齐管家婆 iShop 商品信息 / 编辑商品）。"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from .erp_store import erp_db_path

GOODS_SCHEMA = """
CREATE TABLE IF NOT EXISTS product_categories (
  id INTEGER PRIMARY KEY,
  parent_id INTEGER NOT NULL DEFAULT 0,
  name TEXT NOT NULL,
  level INTEGER NOT NULL DEFAULT 1,
  name_path TEXT,
  sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS product_units (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  unit_name TEXT NOT NULL,
  rate REAL NOT NULL DEFAULT 1,
  is_base INTEGER NOT NULL DEFAULT 0,
  gjp_sid INTEGER,
  UNIQUE(product_id, unit_name),
  FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS product_prices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  unit_name TEXT NOT NULL,
  price_id INTEGER NOT NULL,
  price_name TEXT NOT NULL,
  price_value REAL NOT NULL DEFAULT 0,
  UNIQUE(product_id, unit_name, price_id),
  FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS product_bounds (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  warehouse TEXT NOT NULL DEFAULT '所有仓库',
  warehouse_id INTEGER NOT NULL DEFAULT 0,
  lower_qty REAL NOT NULL DEFAULT 0,
  upper_qty REAL NOT NULL DEFAULT 0,
  UNIQUE(product_id, warehouse_id),
  FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS product_stock_wh (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  warehouse TEXT NOT NULL,
  warehouse_id INTEGER NOT NULL DEFAULT 0,
  qty REAL NOT NULL DEFAULT 0,
  cost REAL NOT NULL DEFAULT 0,
  UNIQUE(product_id, warehouse_id),
  FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_pcat_parent ON product_categories(parent_id);
CREATE INDEX IF NOT EXISTS idx_punit_pid ON product_units(product_id);
CREATE INDEX IF NOT EXISTS idx_pprice_pid ON product_prices(product_id);
"""

# sync/goods 压缩字段 → 语义（对照 GoodsDetail）
SYNC_MAP = {
    "a": "gjp_id",
    "b": "sku",
    "c": "name",
    "d": "use_multi_unit",
    "e": "mem_code",
    "f": "is_stop",
    "g": "image",
    "j": "barcode",
    "u": "unit",
    "k": "category",
    "r": "note",
    "w": "spec",
    "x": "model",
    "v": "brand",
}


class GoodsStore:
    def __init__(self, cfg: dict[str, Any] | None = None) -> None:
        self.cfg = cfg or {}
        self.path = erp_db_path(self.cfg)
        self._init()

    def _init(self) -> None:
        with self._conn() as con:
            con.executescript(GOODS_SCHEMA)
            cols = {r[1] for r in con.execute("PRAGMA table_info(products)").fetchall()}
            for col, decl in (
                ("gjp_id", "INTEGER"),
                ("barcode", "TEXT"),
                ("mem_code", "TEXT"),
                ("category", "TEXT"),
                ("category_id", "INTEGER"),
                ("supplier", "TEXT"),
                ("supplier_id", "INTEGER"),
                ("brand", "TEXT"),
                ("spec", "TEXT"),
                ("model", "TEXT"),
                ("goods_type", "TEXT DEFAULT '普通商品'"),
                ("is_stop", "INTEGER NOT NULL DEFAULT 0"),
                ("use_multi_unit", "INTEGER NOT NULL DEFAULT 0"),
                ("image", "TEXT"),
                ("trade_price", "REAL NOT NULL DEFAULT 0"),
                ("stock_qty", "REAL NOT NULL DEFAULT 0"),
                ("updated_at", "TEXT"),
            ):
                if col not in cols:
                    con.execute(f"ALTER TABLE products ADD COLUMN {col} {decl}")
            # 商品分类：source='local' 表示在泽众里新增的（管家婆同步的为空），同步按 id 覆盖时不会碰本地新增的
            ccols = {r[1] for r in con.execute("PRAGMA table_info(product_categories)").fetchall()}
            if "source" not in ccols:
                con.execute("ALTER TABLE product_categories ADD COLUMN source TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.path))
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def _now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def upsert_categories(self, rows: list[dict[str, Any]]) -> int:
        n = 0
        with self._conn() as con:
            for r in rows:
                cid = int(r.get("CID") if r.get("CID") is not None else r.get("id") or 0)
                name = str(r.get("CName") or r.get("name") or "").strip()
                if not name and cid == 0:
                    name = "未分类"
                if not name:
                    continue
                con.execute(
                    """INSERT INTO product_categories(id,parent_id,name,level,name_path,sort_order)
                       VALUES(?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET
                         parent_id=excluded.parent_id, name=excluded.name,
                         level=excluded.level, name_path=excluded.name_path,
                         sort_order=excluded.sort_order""",
                    (
                        cid,
                        int(r.get("ParID") or r.get("parent_id") or 0),
                        name,
                        int(r.get("CLevel") or r.get("level") or 1),
                        str(r.get("NameLine") or r.get("name_path") or name),
                        int(r.get("COrder") or r.get("sort_order") or 0),
                    ),
                )
                n += 1
        return n

    # ───────── 商品分类增删改（泽众本地维护，不写管家婆）─────────
    # 本地新增分类的 id 从 LOCAL_CAT_ID_BASE 起，避开管家婆同步下来的小号 id，免得同步时按 id 覆盖
    LOCAL_CAT_ID_BASE = 900000

    def _cat(self, con: sqlite3.Connection, cid: int) -> dict[str, Any] | None:
        r = con.execute("SELECT * FROM product_categories WHERE id=?", (int(cid),)).fetchone()
        return dict(r) if r else None

    def _cat_children(self, con: sqlite3.Connection, cid: int) -> list[dict[str, Any]]:
        return [dict(r) for r in con.execute("SELECT * FROM product_categories WHERE parent_id=? AND id!=?", (int(cid), int(cid))).fetchall()]

    def _cat_subtree_ids(self, con: sqlite3.Connection, cid: int) -> list[int]:
        out, stack, seen = [], [int(cid)], set()
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            out.append(cur)
            stack.extend(int(c["id"]) for c in self._cat_children(con, cur))
        return out

    def _cat_product_count(self, con: sqlite3.Connection, cid: int, name: str) -> int:
        row = con.execute(
            "SELECT COUNT(*) AS c FROM products WHERE COALESCE(category_id,0)=? OR TRIM(COALESCE(category,''))=?",
            (int(cid), name),
        ).fetchone()
        return int(row["c"] or 0)

    def _rebuild_cat_paths(self, con: sqlite3.Connection, cid: int) -> None:
        """改名 / 换父级后，重算该分类及其子孙的 level / name_path。"""
        node = self._cat(con, cid)
        if not node:
            return
        parent = self._cat(con, int(node["parent_id"] or 0)) if int(node["parent_id"] or 0) else None
        level = int(parent["level"] or 1) + 1 if parent else 1
        path = f"{parent['name_path'] or parent['name']}/{node['name']}" if parent else str(node["name"])
        con.execute("UPDATE product_categories SET level=?, name_path=? WHERE id=?", (level, path, int(cid)))
        for ch in self._cat_children(con, cid):
            self._rebuild_cat_paths(con, int(ch["id"]))

    def save_category(self, *, cid: int = 0, name: str = "", parent_id: int | None = None) -> dict[str, Any]:
        """新增（cid=0）/ 改名 / 换父级。同一父级下名称不能重复；不能挂到自己的子孙下。"""
        name = str(name or "").strip()
        if not name:
            raise ValueError("请填写分类名称")
        if "/" in name:
            raise ValueError("分类名称不能含「/」")
        cid = int(cid or 0)
        with self._conn() as con:
            if cid:
                cur = self._cat(con, cid)
                if not cur or cid == 0:
                    raise KeyError(f"分类不存在: {cid}")
            else:
                cur = None
            pid = int(parent_id) if parent_id is not None else (int(cur["parent_id"] or 0) if cur else 0)
            if pid:
                if not self._cat(con, pid):
                    raise ValueError("上级分类不存在")
                if cur and pid in self._cat_subtree_ids(con, cid):
                    raise ValueError("不能把分类移到它自己或它的子分类下面")
            dup = con.execute(
                "SELECT id FROM product_categories WHERE parent_id=? AND LOWER(TRIM(name))=LOWER(?) AND id!=?",
                (pid, name, cid),
            ).fetchone()
            if dup:
                raise ValueError(f"同级下已有分类「{name}」")
            if not cur:
                new_id = max(int(con.execute("SELECT COALESCE(MAX(id),0) AS m FROM product_categories").fetchone()["m"] or 0), self.LOCAL_CAT_ID_BASE) + 1
                order = int(con.execute("SELECT COALESCE(MAX(sort_order),0) AS m FROM product_categories WHERE parent_id=?", (pid,)).fetchone()["m"] or 0) + 1
                con.execute(
                    "INSERT INTO product_categories(id,parent_id,name,level,name_path,sort_order,source) VALUES(?,?,?,?,?,?,?)",
                    (new_id, pid, name, 1, name, order, "local"),
                )
                cid = new_id
            else:
                old_name = str(cur["name"] or "")
                con.execute("UPDATE product_categories SET name=?, parent_id=? WHERE id=?", (name, pid, cid))
                if old_name != name:
                    # 商品档案里按名称文本记分类的，同步改名（按 id 记的不用动）
                    con.execute("UPDATE products SET category=? WHERE TRIM(COALESCE(category,''))=?", (name, old_name))
            self._rebuild_cat_paths(con, cid)
            return self._cat(con, cid) or {}

    def delete_category(self, cid: int) -> dict[str, Any]:
        """删除分类：有子分类 / 有商品挂在下面都不让删（避免商品变成孤儿）；「未分类」(id=0) 不能删。"""
        cid = int(cid or 0)
        if cid == 0:
            raise ValueError("「未分类」不能删除")
        with self._conn() as con:
            cur = self._cat(con, cid)
            if not cur:
                raise KeyError(f"分类不存在: {cid}")
            kids = self._cat_children(con, cid)
            if kids:
                raise ValueError(f"「{cur['name']}」下还有 {len(kids)} 个子分类，请先删除或移走子分类")
            n = self._cat_product_count(con, cid, str(cur["name"] or ""))
            if n:
                raise ValueError(f"「{cur['name']}」下还有 {n} 个商品，请先把这些商品改到别的分类")
            con.execute("DELETE FROM product_categories WHERE id=?", (cid,))
        return {"ok": True, "deleted_id": cid, "name": cur["name"]}

    def move_category(self, cid: int, direction: str = "up") -> list[dict[str, Any]]:
        """同级内上移 / 下移（交换排序号）。"""
        cid = int(cid or 0)
        with self._conn() as con:
            cur = self._cat(con, cid)
            if not cur:
                raise KeyError(f"分类不存在: {cid}")
            sibs = [dict(r) for r in con.execute("SELECT * FROM product_categories WHERE parent_id=? AND id!=0", (int(cur["parent_id"] or 0),)).fetchall()]
            sibs.sort(key=lambda x: (int(x.get("sort_order") or 0), int(x.get("id") or 0)))
            idx = next((i for i, s in enumerate(sibs) if int(s["id"]) == cid), -1)
            j = idx - 1 if direction == "up" else idx + 1
            if idx >= 0 and 0 <= j < len(sibs):
                sibs[idx], sibs[j] = sibs[j], sibs[idx]
            for order, s in enumerate(sibs, start=1):
                con.execute("UPDATE product_categories SET sort_order=? WHERE id=?", (order, int(s["id"])))
        return self.list_categories()

    def list_categories(self) -> list[dict[str, Any]]:
        """按管家婆树序返回：父类 → 其子类（同级再按 sort_order）。"""
        with self._conn() as con:
            rows = [dict(r) for r in con.execute("SELECT * FROM product_categories").fetchall()]
        by_parent: dict[int, list[dict[str, Any]]] = {}
        for r in rows:
            pid = int(r.get("parent_id") or 0)
            by_parent.setdefault(pid, []).append(r)
        for lst in by_parent.values():
            lst.sort(key=lambda x: (int(x.get("sort_order") or 0), int(x.get("id") or 0)))

        out: list[dict[str, Any]] = []

        def walk(parent_id: int, seen: set[int]) -> None:
            if parent_id == 0 or parent_id in seen:
                return
            seen.add(parent_id)
            for r in by_parent.get(parent_id, []):
                cid = int(r.get("id") or 0)
                if not cid or cid in seen:
                    continue
                out.append(r)
                walk(cid, seen)

        # 根：parent_id=0；未分类(id=0)若存在放最后（切勿 walk(0)，会把全部根当子孙）
        roots = by_parent.get(0, [])
        roots_main = [r for r in roots if int(r.get("id") or 0) != 0]
        roots_uncat = [r for r in roots if int(r.get("id") or 0) == 0]
        seen: set[int] = set()
        for r in roots_main:
            cid = int(r.get("id") or 0)
            out.append(r)
            walk(cid, seen)
        out.extend(roots_uncat)
        return out

    def category_report(self) -> dict[str, Any]:
        """商品分类报表：树序 + 商品数（按 category 名匹配）。"""
        cats = self.list_categories()
        with self._conn() as con:
            cnt_rows = con.execute(
                """
                SELECT TRIM(COALESCE(category,'')) AS cat, COUNT(*) AS n
                FROM products
                GROUP BY TRIM(COALESCE(category,''))
                """
            ).fetchall()
        cnt = {str(r["cat"] or ""): int(r["n"] or 0) for r in cnt_rows}
        rows = []
        for c in cats:
            name = str(c.get("name") or c.get("classname") or "").strip()
            if not name:
                continue
            n = int(cnt.get(name) or 0)
            # 含子类名精确匹配不够时，用前缀粗算
            if n == 0:
                n = sum(v for k, v in cnt.items() if k.startswith(name))
            rows.append(
                {
                    "id": c.get("id"),
                    "name": name,
                    "parent_id": c.get("parent_id") or 0,
                    "sort_order": c.get("sort_order") or 0,
                    "product_count": n,
                }
            )
        uncat = int(cnt.get("") or 0)
        if uncat:
            rows.append({"id": 0, "name": "（未填分类）", "parent_id": 0, "sort_order": 99999, "product_count": uncat})
        return {
            "ok": True,
            "title": "商品分类",
            "columns": ["分类", "商品数", "父级ID"],
            "rows": rows,
            "note": "分类来自商品档案；点分类可回商品列表筛选（工作台→商品）。",
        }

    def upsert_from_list_row(self, r: dict[str, Any]) -> int:
        """BaseInfo.GoodsListPC 一行。"""
        sku = str(r.get("goodscode") or r.get("sku") or "").strip()
        name = str(r.get("goodsname") or r.get("name") or "").strip()
        if not sku and not name:
            return 0
        if not sku:
            sku = name
        gjp_id = int(r.get("goodsid") or r.get("gjp_id") or 0) or None
        stock = float(r.get("storeqty") if r.get("storeqty") is not None else r.get("stock_qty") or 0)
        unit = str(r.get("goodsunit") or r.get("unit") or "PCS")
        raw_stop = r.get("isstop")
        if raw_stop is None:
            raw_stop = r.get("statetext")
        stop_s = str(raw_stop if raw_stop is not None else "0").strip().lower()
        if stop_s in {"1", "true", "停用", "stop", "yes"}:
            is_stop = 1
        elif stop_s in {"0", "false", "启用", "enable", "no", ""}:
            is_stop = 0
        else:
            try:
                is_stop = 1 if int(float(stop_s)) else 0
            except (TypeError, ValueError):
                is_stop = 0
        cat = str(r.get("classname") or r.get("category") or "").strip()
        with self._conn() as con:
            exist = None
            if gjp_id:
                exist = con.execute("SELECT id FROM products WHERE gjp_id=?", (gjp_id,)).fetchone()
            if not exist:
                exist = con.execute("SELECT id FROM products WHERE sku=?", (sku,)).fetchone()
            def _f(key: str, *alts: str) -> float:
                for k in (key, *alts):
                    if r.get(k) is None or r.get(k) == "":
                        continue
                    try:
                        return float(r.get(k))
                    except (TypeError, ValueError):
                        continue
                return 0.0

            cost = _f("costprice", "price_1", "cost")
            price = _f("saleprice", "price_2", "price")
            trade = _f("tradeprice", "price_3", "trade_price")
            vals = dict(
                sku=sku,
                name=name or sku,
                unit=unit,
                barcode=str(r.get("barcode") or ""),
                category=cat,
                supplier=str(r.get("supname") or ""),
                is_stop=is_stop,
                stock_qty=stock,
                image=str(r.get("goodsimage") or r.get("image") or ""),
                use_multi_unit=int(r.get("usesku2") or 0),
                updated_at=self._now(),
                gjp_id=gjp_id,
                cost=cost,
                price=price,
                trade_price=trade,
                spec=str(r.get("extend_info2") or r.get("spec") or ""),
                model=str(r.get("extend_info3") or r.get("model") or ""),
                note=str(r.get("remarks") or r.get("note") or ""),
            )
            if exist:
                pid = int(exist["id"])
                con.execute(
                    """UPDATE products SET name=?, unit=?, barcode=?, category=?, supplier=?,
                       is_stop=?, stock_qty=?, image=?, use_multi_unit=?, updated_at=?, gjp_id=COALESCE(?, gjp_id),
                       cost=CASE WHEN ?>0 THEN ? ELSE cost END,
                       price=CASE WHEN ?>0 THEN ? ELSE price END,
                       trade_price=CASE WHEN ?>0 THEN ? ELSE trade_price END,
                       spec=CASE WHEN ?!='' THEN ? ELSE spec END,
                       model=CASE WHEN ?!='' THEN ? ELSE model END,
                       note=CASE WHEN ?!='' THEN ? ELSE note END
                       WHERE id=?""",
                    (
                        vals["name"], vals["unit"], vals["barcode"], vals["category"], vals["supplier"],
                        vals["is_stop"], vals["stock_qty"], vals["image"], vals["use_multi_unit"],
                        vals["updated_at"], vals["gjp_id"],
                        vals["cost"], vals["cost"], vals["price"], vals["price"],
                        vals["trade_price"], vals["trade_price"],
                        vals["spec"], vals["spec"], vals["model"], vals["model"],
                        vals["note"], vals["note"], pid,
                    ),
                )
            else:
                con.execute(
                    """INSERT INTO products(sku,name,unit,cost,price,note,created_at,gjp_id,barcode,category,
                       supplier,is_stop,stock_qty,image,use_multi_unit,updated_at,trade_price,spec,model)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        vals["sku"], vals["name"], vals["unit"], vals["cost"], vals["price"], vals["note"],
                        self._now(), vals["gjp_id"], vals["barcode"], vals["category"], vals["supplier"],
                        vals["is_stop"], vals["stock_qty"], vals["image"], vals["use_multi_unit"],
                        vals["updated_at"], vals["trade_price"], vals["spec"], vals["model"],
                    ),
                )
                pid = int(con.execute("SELECT last_insert_rowid()").fetchone()[0])
            # mirror stock into inventory
            con.execute(
                "INSERT INTO inventory(product_id,warehouse,qty,updated_at) VALUES(?,?,?,?) "
                "ON CONFLICT(product_id, warehouse) DO UPDATE SET qty=excluded.qty, updated_at=excluded.updated_at",
                (pid, str(r.get("storename") or "默认仓"), stock, self._now()),
            )
            return pid

    def upsert_from_sync_row(self, r: dict[str, Any]) -> int:
        mapped = {SYNC_MAP[k]: r[k] for k in SYNC_MAP if k in r}
        return self.upsert_from_list_row(
            {
                "goodsid": mapped.get("gjp_id"),
                "goodscode": mapped.get("sku"),
                "goodsname": mapped.get("name"),
                "goodsunit": mapped.get("unit"),
                "barcode": mapped.get("barcode"),
                "classname": mapped.get("category"),
                "isstop": mapped.get("is_stop"),
                "goodsimage": mapped.get("image"),
                "usesku2": mapped.get("use_multi_unit"),
                "storeqty": 0,
            }
        )

    def apply_detail(self, detail: dict[str, Any]) -> dict[str, Any]:
        """GoodsDetail RetObject。"""
        gjp_id = int(detail.get("GoodsID") or 0)
        sku = str(detail.get("GoodsCode") or "").strip()
        name = str(detail.get("GoodsName") or "").strip()
        if not sku:
            raise ValueError("缺少货号")
        # prices from base unit
        cost = 0.0
        sale = 0.0
        trade = 0.0
        bounds = detail.get("BoundPriceSimpleList") or []
        units_meta = []
        new_unit = detail.get("NewUnit") or {}
        base_name = str(new_unit.get("Name") or detail.get("GoodsUnit") or "PCS")
        units_meta.append({"unit_name": base_name, "rate": 1.0, "is_base": 1, "gjp_sid": new_unit.get("BaseID")})
        for it in new_unit.get("Items") or []:
            if not it.get("Used", True):
                continue
            units_meta.append(
                {
                    "unit_name": str(it.get("Name") or ""),
                    "rate": float(it.get("Rate") or 1),
                    "is_base": 0,
                    "gjp_sid": it.get("SID"),
                }
            )
        # map SKUIDStr last segment to unit
        sid_to_unit = {int(u["gjp_sid"]): u["unit_name"] for u in units_meta if u.get("gjp_sid")}
        price_rows = []
        bound_rows = []
        for bp in bounds:
            skustr = str(bp.get("SKUIDStr") or "")
            sid = 0
            parts = skustr.split("_")
            if parts:
                try:
                    sid = int(parts[-1])
                except ValueError:
                    sid = 0
            uname = sid_to_unit.get(sid) or (base_name if sid == 0 or sid == int(new_unit.get("BaseID") or 0) else str(sid))
            if sid == int(new_unit.get("BaseID") or -1) or skustr.endswith(f"_{new_unit.get('BaseID')}"):
                uname = base_name
            for p in bp.get("GoodsPriceSimpleList") or []:
                pid = int(p.get("PriceID") or 0)
                pval = float(p.get("PriceValue") or 0)
                pname = {1: "进价", 2: "零售价", 3: "批发价"}.get(pid, f"价格{pid}")
                # try from GoodsBasicInfo
                for pt in ((detail.get("GoodsBasicInfo") or {}).get("PriceTypeSimpleList") or []):
                    if int(pt.get("PriceID") or 0) == pid:
                        pname = str(pt.get("PriceName") or pname)
                price_rows.append({"unit_name": uname, "price_id": pid, "price_name": pname, "price_value": pval})
                if uname == base_name or sid == int(new_unit.get("BaseID") or 0):
                    if pid == 1:
                        cost = pval
                    elif pid == 2:
                        sale = pval
                    elif pid == 3:
                        trade = pval
            for b in bp.get("GoodsBoundSimpleList") or []:
                bound_rows.append(
                    {
                        "warehouse_id": int(b.get("StoreID") or 0),
                        "warehouse": "所有仓库" if int(b.get("StoreID") or 0) == 0 else f"仓{b.get('StoreID')}",
                        "lower_qty": float(b.get("LowerQty") or 0),
                        "upper_qty": float(b.get("UpperQty") or 0),
                    }
                )

        # 详情不含列表库存：保留已有 stock_qty，勿用 0 覆盖
        keep_stock = None
        with self._conn() as con:
            if gjp_id:
                ex = con.execute("SELECT stock_qty FROM products WHERE gjp_id=?", (gjp_id,)).fetchone()
            else:
                ex = None
            if not ex:
                ex = con.execute("SELECT stock_qty FROM products WHERE sku=?", (sku,)).fetchone()
            if ex and ex["stock_qty"] is not None:
                keep_stock = float(ex["stock_qty"])
        list_row = {
            "goodsid": gjp_id,
            "goodscode": sku,
            "goodsname": name,
            "goodsunit": base_name,
            "barcode": detail.get("BarCode"),
            "classname": detail.get("ClassNameStr"),
            "supname": detail.get("SupName"),
            "isstop": int(detail.get("IsStop") or 0),
            "usesku2": int(detail.get("UseSKU2") or 0),
            "goodsimage": (detail.get("GoodsImgSimpleList") or [{}])[0].get("ImgName") if detail.get("GoodsImgSimpleList") else "",
            "storeqty": keep_stock if keep_stock is not None else 0,
        }
        pid = self.upsert_from_list_row(list_row)
        with self._conn() as con:
            con.execute(
                """UPDATE products SET cost=?, price=?, trade_price=?, mem_code=?, brand=?, spec=?, model=?,
                   note=?, category_id=?, supplier=?, goods_type=?, use_multi_unit=?, updated_at=? WHERE id=?""",
                (
                    cost,
                    sale,
                    trade,
                    str(detail.get("MemCode") or ""),
                    str(detail.get("BrandName") or ""),
                    str(detail.get("Extend_Info2") or ""),
                    str(detail.get("Extend_Info3") or ""),
                    str(detail.get("Remarks") or ""),
                    int(detail.get("ClassID") or 0) or None,
                    str(detail.get("SupName") or ""),
                    "普通商品" if int(detail.get("GoodsType") or 0) == 0 else f"类型{detail.get('GoodsType')}",
                    int(detail.get("UseSKU2") or 0),
                    self._now(),
                    pid,
                ),
            )
            con.execute("DELETE FROM product_units WHERE product_id=?", (pid,))
            for u in units_meta:
                if not u["unit_name"]:
                    continue
                con.execute(
                    """INSERT INTO product_units(product_id,unit_name,rate,is_base,gjp_sid)
                       VALUES(?,?,?,?,?)""",
                    (pid, u["unit_name"], u["rate"], u["is_base"], u.get("gjp_sid")),
                )
            con.execute("DELETE FROM product_prices WHERE product_id=?", (pid,))
            for p in price_rows:
                con.execute(
                    """INSERT INTO product_prices(product_id,unit_name,price_id,price_name,price_value)
                       VALUES(?,?,?,?,?)""",
                    (pid, p["unit_name"], p["price_id"], p["price_name"], p["price_value"]),
                )
            con.execute("DELETE FROM product_bounds WHERE product_id=?", (pid,))
            for b in bound_rows:
                con.execute(
                    """INSERT INTO product_bounds(product_id,warehouse,warehouse_id,lower_qty,upper_qty)
                       VALUES(?,?,?,?,?)""",
                    (pid, b["warehouse"], b["warehouse_id"], b["lower_qty"], b["upper_qty"]),
                )
        return self.get_product(pid)

    def delete_product(self, product_id: int) -> dict[str, Any]:
        """删除商品：有库存或单据引用则拒绝（对齐管家婆「有业务不能乱删」）。"""
        pid = int(product_id)
        with self._conn() as con:
            row = con.execute("SELECT id, sku, name, COALESCE(stock_qty,0) AS stock_qty FROM products WHERE id=?", (pid,)).fetchone()
            if not row:
                raise KeyError(f"商品不存在: {pid}")
            inv = con.execute(
                "SELECT COALESCE(SUM(qty),0) AS q FROM inventory WHERE product_id=?",
                (pid,),
            ).fetchone()
            stock = float(inv["q"] if inv else 0) or float(row["stock_qty"] or 0)
            if abs(stock) > 0.0001:
                raise ValueError(f"库存不为 0（{stock}），不能删除。可先停用。")
            used = con.execute(
                "SELECT COUNT(*) AS n FROM document_lines WHERE product_id=? OR sku=?",
                (pid, str(row["sku"] or "")),
            ).fetchone()
            if int(used["n"] or 0) > 0:
                raise ValueError("已有单据引用该商品，不能删除。可先停用。")
            con.execute("DELETE FROM product_units WHERE product_id=?", (pid,))
            con.execute("DELETE FROM product_prices WHERE product_id=?", (pid,))
            con.execute("DELETE FROM product_bounds WHERE product_id=?", (pid,))
            con.execute("DELETE FROM product_stock_wh WHERE product_id=?", (pid,))
            con.execute("DELETE FROM inventory WHERE product_id=?", (pid,))
            con.execute("DELETE FROM products WHERE id=?", (pid,))
        return {"ok": True, "id": pid, "sku": row["sku"], "name": row["name"]}

    def get_product(self, product_id: int) -> dict[str, Any]:
        with self._conn() as con:
            row = con.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not row:
                raise KeyError(f"商品不存在: {product_id}")
            units = con.execute(
                "SELECT * FROM product_units WHERE product_id=? ORDER BY is_base DESC, rate",
                (product_id,),
            ).fetchall()
            prices = con.execute(
                "SELECT * FROM product_prices WHERE product_id=? ORDER BY unit_name, price_id",
                (product_id,),
            ).fetchall()
            bounds = con.execute(
                "SELECT * FROM product_bounds WHERE product_id=?", (product_id,)
            ).fetchall()
            stocks = con.execute(
                "SELECT * FROM product_stock_wh WHERE product_id=?", (product_id,)
            ).fetchall()
        out = dict(row)
        out["units"] = [dict(x) for x in units]
        out["prices"] = [dict(x) for x in prices]
        out["bounds"] = [dict(x) for x in bounds]
        out["stocks"] = [dict(x) for x in stocks]
        out["status_text"] = "停用" if int(out.get("is_stop") or 0) else "启用"
        return out

    def get_by_sku(self, sku: str) -> dict[str, Any] | None:
        with self._conn() as con:
            row = con.execute("SELECT id FROM products WHERE sku=?", (sku,)).fetchone()
        if not row:
            return None
        return self.get_product(int(row["id"]))

    def category_filter_names(self, category: str) -> list[str]:
        """点父类时含子类名（对齐管家婆：点「端子类」也能看到 TE/JAE 下商品）。"""
        cat = (category or "").strip()
        if not cat or cat in {"all", "全部商品", "全部分类"}:
            return []
        rows = self.list_categories()
        by_parent: dict[int, list[dict[str, Any]]] = {}
        for r in rows:
            by_parent.setdefault(int(r.get("parent_id") or 0), []).append(r)
        hit = next((r for r in rows if (r.get("name") or "") == cat), None)
        names = {cat}
        if hit:
            hid = int(hit.get("id") or 0)
            # id=0「未分类」不可再展开 parent_id=0 的根列表（会把全部分类吞进来）
            if hid:
                stack = [hid]
                seen: set[int] = set()
                while stack:
                    pid = stack.pop()
                    if pid in seen or pid == 0:
                        continue
                    seen.add(pid)
                    for ch in by_parent.get(pid, []):
                        cid = int(ch.get("id") or 0)
                        names.add(str(ch.get("name") or ""))
                        if cid:
                            stack.append(cid)
            path = str(hit.get("name_path") or "")
            if path:
                names.add(path)
        return [n for n in names if n]

    def category_subtree_ids(self, category_id: int = 0, category: str = "") -> list[int]:
        """分类树节点 id 集合（含子类）。id=0 仅表示未分类自身，不展开根列表。"""
        rows = self.list_categories()
        by_parent: dict[int, list[dict[str, Any]]] = {}
        for r in rows:
            by_parent.setdefault(int(r.get("parent_id") or 0), []).append(r)
        hit = None
        cid0 = int(category_id or 0)
        if cid0:
            hit = next((r for r in rows if int(r.get("id") or 0) == cid0), None)
        cat = (category or "").strip()
        if hit is None and cat and cat not in {"all", "全部商品", "全部分类"}:
            hit = next((r for r in rows if (r.get("name") or "") == cat), None)
        if not hit:
            return []
        root_id = int(hit.get("id") or 0)
        if root_id == 0:
            return [0]
        out: list[int] = []
        stack = [root_id]
        seen: set[int] = set()
        while stack:
            pid = stack.pop()
            if pid in seen or pid == 0:
                continue
            seen.add(pid)
            out.append(pid)
            for ch in by_parent.get(pid, []):
                kid = int(ch.get("id") or 0)
                if kid:
                    stack.append(kid)
        return out

    def list_products(
        self,
        *,
        q: str = "",
        category: str = "",
        category_id: int = 0,
        only_enabled: bool = True,
        limit: int = 500,
        offset: int = 0,
        search_fields: list[str] | None = None,
        warehouse: str = "",
        order: str = "",
    ) -> dict[str, Any]:
        where_p = ["1=1"]
        args_p: list[Any] = []
        if only_enabled:
            where_p.append("COALESCE(p.is_stop,0)=0")
        cat_ids = self.category_subtree_ids(category_id=int(category_id or 0), category=category)
        cat_names = self.category_filter_names(category)
        # 有 category_id 时补齐名称（档案里大量 category_id 为空，仍靠 category 文本）
        if cat_ids and not cat_names:
            rows = self.list_categories()
            by_id = {int(r.get("id") or 0): r for r in rows}
            for i in cat_ids:
                r = by_id.get(i)
                if not r:
                    continue
                if r.get("name"):
                    cat_names.append(str(r["name"]))
                if r.get("name_path"):
                    cat_names.append(str(r["name_path"]))
            # 去重保序
            seen_n: set[str] = set()
            cat_names = [n for n in cat_names if n and not (n in seen_n or seen_n.add(n))]
        cat_clauses: list[str] = []
        if cat_ids and any(i != 0 for i in cat_ids):
            real_ids = [i for i in cat_ids if i != 0]
            placeholders = ",".join("?" * len(real_ids))
            cat_clauses.append(f"COALESCE(p.category_id,0) IN ({placeholders})")
            args_p.extend(real_ids)
        if cat_ids == [0] or (cat_names == ["未分类"]):
            cat_clauses.append(
                "(COALESCE(p.category_id,0)=0 AND TRIM(COALESCE(p.category,'')) IN ('', '未分类'))"
            )
        if cat_names and cat_names != ["未分类"]:
            placeholders = ",".join("?" * len(cat_names))
            # 精确匹配叶子名，或 path 前缀（少数商品可能写成 端子类/TE）
            cat_clauses.append(
                f"(p.category IN ({placeholders}) OR "
                + " OR ".join(["p.category LIKE ?" for _ in cat_names])
                + ")"
            )
            args_p.extend(cat_names)
            args_p.extend([f"{n}%" for n in cat_names])
        if cat_clauses:
            where_p.append("(" + " OR ".join(cat_clauses) + ")")
        if q.strip():
            fields = search_fields
            if not fields:
                try:
                    from .erp_store import ErpStore
                    from .os_settings import product_search_fields

                    fields = product_search_fields(ErpStore(self.cfg))
                except Exception:  # noqa: BLE001
                    fields = []
            field_map = {
                "name": "p.name",
                "code": "p.sku",
                "barcode": "IFNULL(p.barcode,'')",
                "mem": "IFNULL(p.mem_code,'')",
                "spec": "IFNULL(p.spec,'')",
                "model": "IFNULL(p.model,'')",
                "brand": "IFNULL(p.brand,'')",
                "supplier": "IFNULL(p.supplier,'')",
                "spec_name": "IFNULL(p.spec,'')",
                "length": "IFNULL(p.note,'')",  # 尺寸列未独立建档时降级扫备注
                "width": "IFNULL(p.note,'')",
                "height": "IFNULL(p.note,'')",
                "weight": "IFNULL(p.note,'')",
            }
            use = [field_map[f] for f in fields if f in field_map]
            if not use:
                use = ["p.sku", "p.name", "IFNULL(p.barcode,'')", "IFNULL(p.mem_code,'')"]
            # 去重保序
            seen_f: set[str] = set()
            use = [c for c in use if not (c in seen_f or seen_f.add(c))]
            where_p.append("(" + " OR ".join([f"{c} LIKE ?" for c in use]) + ")")
            qq = f"%{q.strip()}%"
            args_p.extend([qq] * len(use))
        wh = (warehouse or "").strip()
        if wh:
            where_p.append(
                "EXISTS (SELECT 1 FROM inventory iw WHERE iw.product_id=p.id AND iw.warehouse=? AND iw.qty<>0)"
            )
            args_p.append(wh)
            stock_expr = "COALESCE((SELECT SUM(iw2.qty) FROM inventory iw2 WHERE iw2.product_id=p.id AND iw2.warehouse=?), 0)"
            stock_args: list[Any] = [wh]
        else:
            stock_expr = (
                "COALESCE(p.stock_qty, (SELECT SUM(i2.qty) FROM inventory i2 WHERE i2.product_id=p.id), 0)"
            )
            stock_args = []
        order_sql = {
            "stock_desc": "sort_stock DESC, p.sku",
            "stock_asc": "sort_stock ASC, p.sku",
        }.get((order or "").strip(), "p.sku")
        sql_where_p = " AND ".join(where_p)
        with self._conn() as con:
            total = con.execute(
                f"SELECT COUNT(*) AS c FROM products p WHERE {sql_where_p}", args_p
            ).fetchone()["c"]
            agg = con.execute(
                f"""SELECT COALESCE(SUM({stock_expr}),0) AS s,
                           COALESCE(SUM({stock_expr} * COALESCE(p.cost,0)),0) AS v
                    FROM products p
                    WHERE {sql_where_p}""",
                [*stock_args, *stock_args, *args_p],
            ).fetchone()
            stock_sum = agg["s"]
            stock_value = agg["v"]
            rows = con.execute(
                f"""SELECT p.id, p.sku, p.name, p.unit, p.cost, p.price, p.trade_price, p.barcode, p.category,
                           p.supplier, p.is_stop, p.goods_type,
                           {stock_expr} AS stock_qty,
                           {stock_expr} AS sort_stock,
                           p.image, p.use_multi_unit, p.note, p.spec, p.brand, p.model, p.gjp_id
                    FROM products p
                    WHERE {sql_where_p}
                    ORDER BY {order_sql} LIMIT ? OFFSET ?""",
                [*stock_args, *stock_args, *args_p, limit, offset],
            ).fetchall()
        # 批量补齐多单位（开单下拉用）
        pids: list[int] = []
        for r in rows:
            try:
                pid = int(r["id"])
            except (KeyError, TypeError, ValueError):
                continue
            pids.append(pid)
        unit_map: dict[int, list[dict[str, Any]]] = {}
        if pids:
            with self._conn() as con:
                placeholders = ",".join("?" * len(pids))
                urows = con.execute(
                    f"""SELECT product_id, unit_name, rate, is_base
                        FROM product_units
                        WHERE product_id IN ({placeholders})
                        ORDER BY product_id, is_base DESC, rate""",
                    pids,
                ).fetchall()
            for ur in urows:
                unit_map.setdefault(int(ur["product_id"]), []).append(
                    {"unit_name": ur["unit_name"], "rate": float(ur["rate"] or 1), "is_base": int(ur["is_base"] or 0)}
                )
        items = []
        for r in rows:
            d = dict(r)
            d["status_text"] = "停用" if int(d.get("is_stop") or 0) else "启用"
            d["units"] = unit_map.get(int(r["id"]), [])
            items.append(d)
        return {
            "total": int(total),
            "stock_sum": float(stock_sum or 0),
            "stock_value": round(float(stock_value or 0), 2),
            "rows": items,
        }

    def save_product(self, data: dict[str, Any]) -> dict[str, Any]:
        """网页编辑保存（基础信息 + 可选多单位/价格）。"""
        pid = int(data.get("id") or 0)
        sku = str(data.get("sku") or "").strip()
        name = str(data.get("name") or "").strip()
        if not sku or not name:
            raise ValueError("货号和品名必填")
        barcode = str(data.get("barcode") or "").strip()
        force_dup_name = bool(data.get("force_dup_name"))
        force_dup_barcode = bool(data.get("force_dup_barcode"))
        try:
            from .erp_store import ErpStore
            from .os_settings import dup_barcode_mode, dup_name_mode

            erp = ErpStore(self.cfg)
            n_mode = dup_name_mode(erp)
            b_mode = dup_barcode_mode(erp)
        except Exception:  # noqa: BLE001
            n_mode, b_mode = "deny", "deny"
        with self._conn() as con:
            if n_mode != "allow":
                row = con.execute(
                    "SELECT id, sku FROM products WHERE name=? AND id!=? LIMIT 1",
                    (name, pid),
                ).fetchone()
                if row:
                    tip = f"品名「{name}」已存在（货号 {row['sku']}）"
                    if n_mode == "deny":
                        raise ValueError(tip + "，基础设置不允许重复")
                    if not force_dup_name:
                        raise ValueError(f"NEED_CONFIRM:dup_name:{tip}，确认仍要保存？")
            if barcode and b_mode != "allow":
                row = con.execute(
                    "SELECT id, sku FROM products WHERE IFNULL(barcode,'')=? AND id!=? LIMIT 1",
                    (barcode, pid),
                ).fetchone()
                if row:
                    tip = f"条码「{barcode}」已存在（货号 {row['sku']}）"
                    if b_mode == "deny":
                        raise ValueError(tip + "，基础设置不允许重复")
                    if not force_dup_barcode:
                        raise ValueError(f"NEED_CONFIRM:dup_barcode:{tip}，确认仍要保存？")
            if pid:
                con.execute(
                    """UPDATE products SET sku=?, name=?, unit=?, barcode=?, mem_code=?, category=?,
                       supplier=?, brand=?, spec=?, model=?, note=?, cost=?, price=?, trade_price=?,
                       is_stop=?, use_multi_unit=?, goods_type=?, updated_at=? WHERE id=?""",
                    (
                        sku, name, str(data.get("unit") or "PCS"), str(data.get("barcode") or ""),
                        str(data.get("mem_code") or ""), str(data.get("category") or ""),
                        str(data.get("supplier") or ""), str(data.get("brand") or ""),
                        str(data.get("spec") or ""), str(data.get("model") or ""),
                        str(data.get("note") or ""), float(data.get("cost") or 0),
                        float(data.get("price") or 0), float(data.get("trade_price") or 0),
                        int(data.get("is_stop") or 0), int(data.get("use_multi_unit") or 0),
                        str(data.get("goods_type") or "普通商品"), self._now(), pid,
                    ),
                )
            else:
                con.execute(
                    """INSERT INTO products(sku,name,unit,cost,price,note,created_at,barcode,mem_code,category,
                       supplier,brand,spec,model,trade_price,is_stop,use_multi_unit,goods_type,updated_at,stock_qty)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)""",
                    (
                        sku, name, str(data.get("unit") or "PCS"), float(data.get("cost") or 0),
                        float(data.get("price") or 0), str(data.get("note") or ""), self._now(),
                        str(data.get("barcode") or ""), str(data.get("mem_code") or ""),
                        str(data.get("category") or ""), str(data.get("supplier") or ""),
                        str(data.get("brand") or ""), str(data.get("spec") or ""),
                        str(data.get("model") or ""), float(data.get("trade_price") or 0),
                        int(data.get("is_stop") or 0), int(data.get("use_multi_unit") or 0),
                        str(data.get("goods_type") or "普通商品"), self._now(),
                    ),
                )
                pid = int(con.execute("SELECT last_insert_rowid()").fetchone()[0])
            if isinstance(data.get("units"), list):
                con.execute("DELETE FROM product_units WHERE product_id=?", (pid,))
                for u in data["units"]:
                    if not isinstance(u, dict) or not u.get("unit_name"):
                        continue
                    con.execute(
                        "INSERT INTO product_units(product_id,unit_name,rate,is_base) VALUES(?,?,?,?)",
                        (pid, u["unit_name"], float(u.get("rate") or 1), int(u.get("is_base") or 0)),
                    )
            if isinstance(data.get("prices"), list):
                con.execute("DELETE FROM product_prices WHERE product_id=?", (pid,))
                for p in data["prices"]:
                    if not isinstance(p, dict):
                        continue
                    con.execute(
                        """INSERT INTO product_prices(product_id,unit_name,price_id,price_name,price_value)
                           VALUES(?,?,?,?,?)""",
                        (
                            pid, str(p.get("unit_name") or "PCS"), int(p.get("price_id") or 0),
                            str(p.get("price_name") or ""), float(p.get("price_value") or 0),
                        ),
                    )
            if isinstance(data.get("bounds"), list):
                con.execute("DELETE FROM product_bounds WHERE product_id=?", (pid,))
                for b in data["bounds"]:
                    if not isinstance(b, dict):
                        continue
                    con.execute(
                        """INSERT INTO product_bounds(product_id,warehouse,warehouse_id,lower_qty,upper_qty)
                           VALUES(?,?,?,?,?)""",
                        (
                            pid, str(b.get("warehouse") or "所有仓库"), int(b.get("warehouse_id") or 0),
                            float(b.get("lower_qty") or 0), float(b.get("upper_qty") or 0),
                        ),
                    )
        return self.get_product(pid)
