"""往来分类树（客户分类 / 供应商分类）——对齐管家婆 iShop。

存 erp_settings：partner_class_customer / partner_class_supplier
"""
from __future__ import annotations

import time
from typing import Any

from .gjp_partner_class_ssot import gjp_partner_class_rows


def _nid(kind: str) -> str:
    return f"pc_{kind}_{int(time.time() * 1000) % 10_000_000:07d}"


class PartnerClassStore:
    def __init__(self, erp_store: Any) -> None:
        self.store = erp_store

    def _key(self, kind: str) -> str:
        kind = "supplier" if kind == "supplier" else "customer"
        return f"partner_class_{kind}"

    def _norm_kind(self, kind: str) -> str:
        return "supplier" if kind == "supplier" else "customer"

    def _ensure_uncategorized(self, kind: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if any(str(r.get("name") or "") == "未分类" for r in rows):
            return rows
        rows = list(rows)
        rows.append(
            {
                "id": f"pc_{kind}_uncat",
                "name": "未分类",
                "parent_id": "",
                "sort": 9999,
                "system": True,
                "source": "system",
            }
        )
        return rows

    def _load(self, kind: str) -> list[dict[str, Any]]:
        kind = self._norm_kind(kind)
        raw = self.store.get_setting(self._key(kind), None)
        need = not isinstance(raw, list) or not raw
        if isinstance(raw, list) and raw:
            # 旧「备注猜分类」污染：没有 id/system 字段的扁平汇总
            polluted = any(
                not isinstance(r, dict)
                or not r.get("id")
                or ("category" in r and "name" not in r)
                or str(r.get("source") or "") == "note_guess"
                for r in raw
            )
            # 或明显不是管家婆树（只有未分类一条且带 count）
            if polluted or (
                len(raw) == 1
                and isinstance(raw[0], dict)
                and raw[0].get("category") == "未分类"
            ):
                need = True
            # 无 guanjiapo 标记且名字不像业务分类树 → 重种
            if not any(str(r.get("source") or "") == "guanjiapo" for r in raw if isinstance(r, dict)):
                names = {str(r.get("name") or r.get("category") or "") for r in raw if isinstance(r, dict)}
                if "A类(可走账期，账期风险业务全担)" not in names and "02.备选供应商" not in names:
                    # 仅当是 note_guess 风格才强制；已有手工树则保留
                    if any("count" in r or "sample" in r for r in raw if isinstance(r, dict)):
                        need = True
        if need:
            rows = gjp_partner_class_rows(kind)
            self.store.set_setting(self._key(kind), rows)
            return [dict(r) for r in rows]
        rows = [dict(r) for r in raw if isinstance(r, dict)]
        rows = self._ensure_uncategorized(kind, rows)
        return rows

    def _save(self, kind: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        kind = self._norm_kind(kind)
        for i, r in enumerate(rows, start=1):
            r["sort"] = i
        self.store.set_setting(self._key(kind), rows)
        return rows

    def replace_from_gjp(self, kind: str) -> dict[str, Any]:
        kind = self._norm_kind(kind)
        rows = gjp_partner_class_rows(kind)
        self._save(kind, rows)
        return {"ok": True, "kind": kind, "count": len(rows), "source": "guanjiapo"}

    def list(
        self,
        kind: str,
        *,
        q: str = "",
        flat: bool = True,
    ) -> dict[str, Any]:
        kind = self._norm_kind(kind)
        rows = self._load(kind)
        qq = (q or "").strip().lower()
        if qq:
            # 匹配自身或祖先名
            by_id = {str(r["id"]): r for r in rows}
            matched_ids: set[str] = set()
            for r in rows:
                if qq in str(r.get("name") or "").lower():
                    # include ancestors + self + descendants
                    cur = r
                    while cur:
                        matched_ids.add(str(cur["id"]))
                        pid = str(cur.get("parent_id") or "")
                        cur = by_id.get(pid) if pid else None
                    # descendants
                    stack = [str(r["id"])]
                    while stack:
                        pid = stack.pop()
                        for c in rows:
                            if str(c.get("parent_id") or "") == pid:
                                matched_ids.add(str(c["id"]))
                                stack.append(str(c["id"]))
            rows = [r for r in rows if str(r["id"]) in matched_ids]

        # tree order DFS
        by_parent: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_parent.setdefault(str(r.get("parent_id") or ""), []).append(r)
        for kids in by_parent.values():
            kids.sort(key=lambda x: int(x.get("sort") or 0))

        ordered: list[dict[str, Any]] = []

        def walk(pid: str, depth: int) -> None:
            for r in by_parent.get(pid, []):
                item = dict(r)
                item["depth"] = depth
                ordered.append(item)
                walk(str(r["id"]), depth + 1)

        walk("", 0)
        # orphans
        seen = {str(r["id"]) for r in ordered}
        for r in rows:
            if str(r["id"]) not in seen:
                item = dict(r)
                item["depth"] = 0
                ordered.append(item)

        title = "供应商分类" if kind == "supplier" else "客户分类"
        return {
            "ok": True,
            "kind": kind,
            "title": title,
            "rows": ordered if flat else rows,
            "count": len(ordered),
            "can_manage": True,
            "note": "对齐管家婆：树形分类 · 可新增一级/下级 · 可清空 · 可拖拽排序",
        }

    def upsert(self, kind: str, body: dict[str, Any]) -> dict[str, Any]:
        kind = self._norm_kind(kind)
        rows = self._load(kind)
        sid = str(body.get("id") or "").strip()
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("请填写分类名称")
        parent_id = str(body.get("parent_id") or "").strip()
        if parent_id and not any(str(r.get("id")) == parent_id for r in rows):
            raise KeyError("父分类不存在")
        if sid:
            row = next((r for r in rows if str(r.get("id")) == sid), None)
            if not row:
                raise KeyError("分类不存在")
            if row.get("system") and name != "未分类":
                raise ValueError("系统分类「未分类」不可改名")
            if row.get("system") and name == "未分类":
                pass
            else:
                row["name"] = name
            if not row.get("system"):
                row["parent_id"] = parent_id
            self._save(kind, rows)
            return dict(row)
        # new
        row = {
            "id": _nid(kind),
            "name": name,
            "parent_id": parent_id,
            "sort": len(rows) + 1,
            "system": False,
            "source": "manual",
        }
        rows.append(row)
        self._save(kind, rows)
        return dict(row)

    def add_child(self, kind: str, parent_id: str, name: str = "") -> dict[str, Any]:
        return self.upsert(
            kind,
            {"parent_id": str(parent_id or ""), "name": (name or "新分类").strip() or "新分类"},
        )

    def delete(self, kind: str, item_id: str) -> bool:
        kind = self._norm_kind(kind)
        rows = self._load(kind)
        sid = str(item_id or "").strip()
        row = next((r for r in rows if str(r.get("id")) == sid), None)
        if not row:
            raise KeyError("分类不存在")
        if row.get("system") or str(row.get("name")) == "未分类":
            raise ValueError("「未分类」不可删除")
        # cascade children
        drop = {sid}
        changed = True
        while changed:
            changed = False
            for r in rows:
                pid = str(r.get("parent_id") or "")
                if pid in drop and str(r["id"]) not in drop:
                    drop.add(str(r["id"]))
                    changed = True
        new_rows = [r for r in rows if str(r["id"]) not in drop]
        self._save(kind, new_rows)
        return True

    def move(self, kind: str, item_id: str, *, direction: str = "up") -> list[dict[str, Any]]:
        kind = self._norm_kind(kind)
        rows = self._load(kind)
        sid = str(item_id or "").strip()
        row = next((r for r in rows if str(r.get("id")) == sid), None)
        if not row:
            raise KeyError("分类不存在")
        pid = str(row.get("parent_id") or "")
        siblings = [r for r in rows if str(r.get("parent_id") or "") == pid]
        siblings.sort(key=lambda x: int(x.get("sort") or 0))
        idx = next((i for i, r in enumerate(siblings) if str(r["id"]) == sid), -1)
        if idx < 0:
            raise KeyError("分类不存在")
        if direction == "up" and idx > 0:
            siblings[idx - 1], siblings[idx] = siblings[idx], siblings[idx - 1]
        elif direction == "down" and idx < len(siblings) - 1:
            siblings[idx + 1], siblings[idx] = siblings[idx], siblings[idx + 1]
        elif direction == "reorder" and isinstance(direction, str):
            pass
        # rewrite sort among siblings, keep others
        order_ids = [str(r["id"]) for r in siblings]
        pos = {iid: i for i, iid in enumerate(order_ids)}
        others = [r for r in rows if str(r.get("parent_id") or "") != pid]
        siblings_sorted = sorted(siblings, key=lambda r: pos.get(str(r["id"]), 999))
        # rebuild full list: keep relative block — simpler: just reassign global sort by DFS after sibling swap
        by_id = {str(r["id"]): r for r in others + siblings_sorted}
        # actually use all rows with updated sibling order
        all_rows = list(rows)
        for i, r in enumerate(siblings_sorted):
            for ar in all_rows:
                if str(ar["id"]) == str(r["id"]):
                    ar["sort"] = (int(all_rows[0].get("sort") or 1))  # temp
        # proper: DFS from roots using new sibling order
        by_parent: dict[str, list[dict[str, Any]]] = {}
        for r in all_rows:
            by_parent.setdefault(str(r.get("parent_id") or ""), []).append(r)
        by_parent[pid] = siblings_sorted
        ordered: list[dict[str, Any]] = []

        def walk(p: str) -> None:
            for r in by_parent.get(p, []):
                ordered.append(r)
                walk(str(r["id"]))

        walk("")
        return self._save(kind, ordered)

    def reorder(self, kind: str, ordered_ids: list[str]) -> list[dict[str, Any]]:
        """按同级 id 列表重排（拖拽落点后调用）。"""
        kind = self._norm_kind(kind)
        rows = self._load(kind)
        if not ordered_ids:
            return rows
        # assume all ids share same parent
        first = next((r for r in rows if str(r["id"]) == str(ordered_ids[0])), None)
        if not first:
            raise KeyError("分类不存在")
        pid = str(first.get("parent_id") or "")
        siblings = [r for r in rows if str(r.get("parent_id") or "") == pid]
        by_id = {str(r["id"]): r for r in siblings}
        new_sibs = [by_id[i] for i in ordered_ids if i in by_id]
        # append any missing
        for r in siblings:
            if r not in new_sibs:
                new_sibs.append(r)
        by_parent: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_parent.setdefault(str(r.get("parent_id") or ""), []).append(r)
        by_parent[pid] = new_sibs
        ordered: list[dict[str, Any]] = []

        def walk(p: str) -> None:
            for r in by_parent.get(p, []):
                ordered.append(r)
                walk(str(r["id"]))

        walk("")
        return self._save(kind, ordered)

    def clear(self, kind: str) -> dict[str, Any]:
        """清空分类：只留「未分类」（对齐管家婆「清空分类」）。"""
        kind = self._norm_kind(kind)
        rows = [
            {
                "id": f"pc_{kind}_uncat",
                "name": "未分类",
                "parent_id": "",
                "sort": 1,
                "system": True,
                "source": "system",
            }
        ]
        self._save(kind, rows)
        return {"ok": True, "kind": kind, "count": 1}
