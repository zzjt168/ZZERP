"""旧版菜单快照：把 zezong/erp_menu.py 的 FULL_MENU 落成 web/src/config/fixtures/legacy-menu.json，
供 menu.test.js 校验「新版侧栏覆盖旧版全部菜单项」。旧版菜单有增减后重跑：python3 web/scripts/dump-legacy-menu.py"""
import importlib.util
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("erp_menu", root / "zezong" / "erp_menu.py")
m = importlib.util.module_from_spec(spec)
sys.modules["erp_menu"] = m
spec.loader.exec_module(m)
out = []
for n in m.FULL_MENU:
    cols = [
        {"title": c["title"], "items": [{"id": i["id"], "title": i["title"], "can_new": bool(i["can_new"])} for i in c["items"]]}
        for c in (n.get("columns") or [])
    ]
    out.append({"id": n["id"], "title": n["title"], "columns": cols})
dst = root / "web" / "src" / "config" / "fixtures" / "legacy-menu.json"
dst.parent.mkdir(parents=True, exist_ok=True)
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(out)} groups -> {dst}")
