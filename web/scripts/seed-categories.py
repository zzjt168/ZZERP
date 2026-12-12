"""给一次性联调库灌 3 个商品分类并归类演示商品（后端没有分类增删接口，只能直写 GoodsStore）。
只对 config.json 指向 /tmp 的一次性数据目录运行。用法：python3 web/scripts/seed-categories.py（在仓库根）"""
import sqlite3
import sys

sys.path.insert(0, ".")
from zezong.config import load_config  # noqa: E402
from zezong.goods_store import GoodsStore  # noqa: E402

cfg = load_config()
store = GoodsStore(cfg)
store.upsert_categories([
    {"id": 10, "parent_id": 0, "name": "连接器", "level": 1},
    {"id": 11, "parent_id": 10, "name": "端子", "level": 2, "name_path": "连接器/端子"},
    {"id": 20, "parent_id": 0, "name": "线材", "level": 1},
])
assign = {"T-0001": (11, "端子"), "T-0002": (11, "端子"), "H-0003": (10, "连接器"), "W-0004": (20, "线材"), "W-0005": (20, "线材")}
from zezong.erp_store import erp_db_path  # noqa: E402

con = sqlite3.connect(erp_db_path(cfg))
for sku, (cid, name) in assign.items():
    con.execute("UPDATE products SET category_id=?, category=? WHERE sku=?", (cid, name, sku))
con.commit()
print("分类已灌：", con.execute("SELECT sku, category_id FROM products ORDER BY sku").fetchall())
