"""档案 SSOT（对齐管家婆 iShop · 档案菜单）。

存 erp_settings，键：
  archive_settle / archive_expense / archive_income / archive_acct
  archive_warehouse / archive_logistics / archive_address
"""
from __future__ import annotations

import time
from typing import Any

from .erp_store import ErpStore

KIND_KEYS = {
    "settle": "archive_settle",
    "expense": "archive_expense",
    "income": "archive_income",
    "acct": "archive_acct",
    "warehouse": "archive_warehouse",
    "logistics": "archive_logistics",
    "address": "archive_address",
}

KIND_LABELS = {
    "settle": "结算账户",
    "expense": "费用科目",
    "income": "收入科目",
    "acct": "会计科目",
    "warehouse": "仓库档案",
    "logistics": "物流商档案",
    "address": "地址管理",
}


def _nid(prefix: str = "a") -> str:
    return f"{prefix}{int(time.time() * 1000) % 10_000_000:07d}"


def _seed_settle() -> list[dict[str, Any]]:
    names = [
        ("01040101", "现金", "KCXJ"),
        ("01040102", "支付宝", "ZFB"),
        ("01040103", "微信支付", "WXZF"),
        ("01040201", "工商银行", "GSYH"),
        ("01040202", "农业银行", "NYYH"),
        ("01040203", "中国银行", "ZGYH"),
        ("01040204", "建设银行", "JSYH"),
        ("01040205", "招商银行", "ZSYH"),
        ("01040301", "拉卡拉", "LKL"),
        ("01040401", "抖音账户", "DYZH"),
        ("01040501", "电子承兑", "DZCD"),
    ]
    rows = []
    for i, (code, name, mn) in enumerate(names, start=1):
        rows.append(
            {
                "id": f"st{i:03d}",
                "code": code,
                "name": name,
                "mnemonic": mn,
                "opening": 0.0,
                "balance": 0.0,
                "sort": i,
                "pinned": False,
                "status": "启用",
            }
        )
    return rows


def _seed_expense() -> list[dict[str, Any]]:
    # 对齐管家婆费用科目截图结构
    raw = [
        ("0405", "销售费用", "XSFY", "借方", None),
        ("040501", "运费", "YF", "借方", "0405"),
        ("040502", "装卸费", "ZXF", "借方", "0405"),
        ("040503", "包装费", "BZF", "借方", "0405"),
        ("040504", "广告宣传费", "GGXCF", "借方", "0405"),
        ("0406", "管理费用", "GLFY", "借方", None),
        ("040601", "办公费", "BGF", "借方", "0406"),
        ("040602", "差旅费", "CLF", "借方", "0406"),
        ("040603", "租金", "ZJ", "借方", "0406"),
        ("0407", "财务费用", "CWFY", "借方", None),
        ("040701", "手续费", "SXF", "借方", "0407"),
    ]
    return [
        {
            "id": f"ex{i:03d}",
            "code": c,
            "name": n,
            "mnemonic": m,
            "direction": d,
            "parent_code": p,
            "sort": i,
            "status": "启用",
        }
        for i, (c, n, m, d, p) in enumerate(raw, start=1)
    ]


def _seed_income() -> list[dict[str, Any]]:
    raw = [
        ("0303", "其他业务收入", "QTYWSR", "贷方", None),
        ("030301", "运费", "YF", "贷方", "0303"),
        ("030303", "调账收入", "TZSR", "贷方", "0303"),
        ("030304", "会员收入", "HYSR", "贷方", "0303"),
        ("030305", "活动补贴", "HDBT", "贷方", "0303"),
        ("030331", "代加工收入", "DJGSR", "贷方", "0303"),
        ("0304", "营业外收入", "YYWSR", "贷方", None),
        ("0305", "商品类收入", "SPLSR", "贷方", None),
    ]
    return [
        {
            "id": f"in{i:03d}",
            "code": c,
            "name": n,
            "mnemonic": m,
            "direction": d,
            "parent_code": p,
            "sort": i,
            "status": "启用",
        }
        for i, (c, n, m, d, p) in enumerate(raw, start=1)
    ]


def _seed_acct() -> list[dict[str, Any]]:
    raw = [
        ("01", "【资产】", "ZC", "借方", "asset", None),
        ("0101", "库存商品", "KCSP", "借方", "asset", "01"),
        ("0102", "应收账款", "YSZK", "借方", "asset", "01"),
        ("0104", "货币资金", "HBZJ", "借方", "asset", "01"),
        ("010401", "库存现金", "KCXJ", "借方", "asset", "0104"),
        ("01040101", "现金", "XJ", "借方", "asset", "010401"),
        ("01040102", "支付宝", "ZFB", "借方", "asset", "010401"),
        ("02", "【负债】", "FZ", "贷方", "liability", None),
        ("0201", "应付账款", "YFZK", "贷方", "liability", "02"),
        ("03", "【收入】", "SR", "贷方", "income", None),
        ("0303", "其他业务收入", "QTYWSR", "贷方", "income", "03"),
        ("04", "【支出】", "ZC2", "借方", "expense", None),
        ("0405", "销售费用", "XSFY", "借方", "expense", "04"),
        ("05", "【权益】", "QY", "贷方", "equity", None),
    ]
    return [
        {
            "id": f"ac{i:03d}",
            "code": c,
            "name": n,
            "mnemonic": m,
            "direction": d,
            "category": cat,
            "parent_code": p,
            "sort": i,
            "status": "启用",
        }
        for i, (c, n, m, d, cat, p) in enumerate(raw, start=1)
    ]


def _seed_warehouse(existing_names: list[str] | None = None) -> list[dict[str, Any]]:
    base = [
        ("01", "默认仓", "MRC", "", "", "", "启用", ""),
        ("QS01", "东莞企石", "DGQS", "", "秦主管", "", "启用", ""),
        ("SZ01", "苏州1仓", "SZ1C", "", "", "", "启用", ""),
        ("YP01", "样品仓", "YPC", "", "", "", "启用", ""),
        ("EZ01", "鄂州1仓", "EZ1C", "", "林凤娟", "", "启用", "鄂州中转"),
        ("SD01", "山东货良品仓", "SDHLP", "", "", "", "停用", "我们不对账 不付款"),
    ]
    names = {n for n in (existing_names or []) if n}
    rows = []
    for i, (code, name, mn, addr, contact, phone, status, note) in enumerate(base, start=1):
        rows.append(
            {
                "id": f"wh{i:03d}",
                "code": code,
                "name": name,
                "mnemonic": mn,
                "address": addr,
                "contact": contact,
                "phone": phone,
                "note": note,
                "status": status,
                "sort": i,
            }
        )
        names.discard(name)
    for j, name in enumerate(sorted(names), start=len(rows) + 1):
        rows.append(
            {
                "id": f"wh{j:03d}",
                "code": f"W{j:02d}",
                "name": name,
                "mnemonic": ErpStore._mnemonic(name),
                "address": "",
                "contact": "",
                "phone": "",
                "note": "",
                "status": "启用",
                "sort": j,
            }
        )
    return rows


def _seed_logistics() -> list[dict[str, Any]]:
    return [
        {
            "id": "lg001",
            "name": "顺丰速运",
            "code": "SF",
            "platform": "快递鸟",
            "sort": 1,
            "status": "启用",
        },
        {
            "id": "lg002",
            "name": "中通快递",
            "code": "ZTO",
            "platform": "快递鸟",
            "sort": 2,
            "status": "启用",
        },
        {
            "id": "lg003",
            "name": "圆通速递",
            "code": "YTO",
            "platform": "快递鸟",
            "sort": 3,
            "status": "启用",
        },
    ]


def _seed_address() -> list[dict[str, Any]]:
    now = "2026-01-01 10:00:00"
    return [
        {
            "id": "ad001",
            "contact": "林凤娟",
            "phone": "",
            "address": "广东省深圳市",
            "default_ship": True,
            "default_recv": False,
            "created_at": now,
            "updated_at": now,
            "sort": 1,
        }
    ]


def _heal_str_dict(val: Any) -> Any:
    """修复误把整行 dict 写成 name/mnemonic 字符串的脏数据。"""
    if not isinstance(val, str):
        return val
    s = val.strip()
    if not (s.startswith("{") and ("'name'" in s or '"name"' in s)):
        return val
    try:
        import ast

        obj = ast.literal_eval(s)
        if isinstance(obj, dict):
            return obj
    except Exception:  # noqa: BLE001
        pass
    return val


def _heal_archive_row(row: dict[str, Any]) -> bool:
    """若 name/mnemonic 被写成整行字典字符串，拆回字段。返回是否改动。"""
    changed = False
    raw_name = row.get("name")
    healed = _heal_str_dict(raw_name)
    if isinstance(healed, dict):
        # 优先用内嵌真名
        for k, v in healed.items():
            if k == "name":
                row["name"] = v
                changed = True
            elif k not in row or row.get(k) in (None, "", raw_name) or (
                isinstance(row.get(k), str) and str(row.get(k)).strip().startswith("{")
            ):
                row[k] = v
                changed = True
        if not isinstance(row.get("name"), str) or str(row.get("name")).startswith("{"):
            row["name"] = str(healed.get("name") or row.get("code") or "未命名")
            changed = True
    for fld in ("mnemonic", "code", "contact", "address", "note", "platform"):
        hv = _heal_str_dict(row.get(fld))
        if isinstance(hv, dict):
            # 脏字段直接丢掉嵌套，改用字典内对应键或清空
            row[fld] = hv.get(fld) or hv.get("name") or ""
            changed = True
        elif isinstance(row.get(fld), str) and str(row.get(fld)).strip().startswith("{"):
            row[fld] = ""
            changed = True
    return changed


class ArchiveStore:
    def __init__(self, store: ErpStore) -> None:
        self.store = store

    def _seed(self, kind: str) -> list[dict[str, Any]]:
        if kind == "settle":
            return _seed_settle()
        if kind == "expense":
            return _seed_expense()
        if kind == "income":
            return _seed_income()
        if kind == "acct":
            return _seed_acct()
        if kind == "warehouse":
            try:
                names = [str(r.get("name") or "") for r in self.store.list_warehouses()]
            except Exception:  # noqa: BLE001
                names = []
            return _seed_warehouse(names)
        if kind == "logistics":
            return _seed_logistics()
        if kind == "address":
            return _seed_address()
        return []

    def _enrich(self, kind: str, dicts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
        """补字段；结算账户旧精简档合并管家婆种子。返回 (rows, changed)。"""
        changed = False
        for i, r in enumerate(dicts, start=1):
            if _heal_archive_row(r):
                changed = True
            before = len(r)
            r.setdefault("id", _nid(kind[:2]))
            r.setdefault("sort", i)
            r.setdefault("status", "启用")
            if kind == "settle":
                if "opening" not in r:
                    r["opening"] = 0.0
                    changed = True
                if "balance" not in r:
                    r["balance"] = 0.0
                    changed = True
                r.setdefault("pinned", False)
                if not r.get("mnemonic") or str(r.get("mnemonic") or "").startswith("{"):
                    r["mnemonic"] = ErpStore._mnemonic(str(r.get("name") or ""))
                    changed = True
                else:
                    r.setdefault("mnemonic", ErpStore._mnemonic(r.get("name") or ""))
            elif kind == "logistics":
                if "platform" not in r:
                    r["platform"] = "快递鸟"
                    changed = True
                r.setdefault("code", str(r.get("code") or f"{i:02d}"))
            elif kind in {"expense", "income", "acct"}:
                r.setdefault("direction", "借方" if kind == "expense" else "贷方")
                if not r.get("mnemonic") or str(r.get("mnemonic") or "").startswith("{"):
                    r["mnemonic"] = ErpStore._mnemonic(str(r.get("name") or ""))
                    changed = True
                else:
                    r.setdefault("mnemonic", ErpStore._mnemonic(r.get("name") or ""))
            elif kind == "warehouse":
                r.setdefault("mnemonic", ErpStore._mnemonic(r.get("name") or ""))
                r.setdefault("address", "")
                r.setdefault("contact", "")
                r.setdefault("phone", "")
                r.setdefault("note", "")
            elif kind == "address":
                r.setdefault("default_ship", False)
                r.setdefault("default_recv", False)
                r.setdefault("created_at", self.store._now())
                r.setdefault("updated_at", r.get("created_at") or self.store._now())
            if len(r) != before:
                changed = True
        if kind == "settle" and len(dicts) <= 5 and not any(
            "0104" in str(r.get("code") or "") for r in dicts
        ):
            have = {str(r.get("name")) for r in dicts}
            for r in _seed_settle():
                if r["name"] not in have:
                    dicts.append(dict(r))
                    changed = True
        if kind == "logistics":
            for r in dicts:
                if not r.get("platform"):
                    r["platform"] = "快递鸟"
                    changed = True
        return dicts, changed

    def _load(self, kind: str) -> list[dict[str, Any]]:
        key = KIND_KEYS.get(kind)
        if not key:
            raise ValueError(f"未知档案类型: {kind}")
        rows = self.store.get_setting(key, None)
        if isinstance(rows, list) and rows:
            dicts = [dict(r) for r in rows if isinstance(r, dict)]
            if dicts:
                dicts, changed = self._enrich(kind, dicts)
                if changed:
                    self.store.set_setting(key, dicts)
                return dicts
            # 兼容旧版 list_archive 写入的纯字符串列表
            if all(isinstance(r, str) for r in rows):
                if kind in {"expense", "income", "acct"}:
                    seeded = self._seed(kind)
                    self.store.set_setting(key, seeded)
                    return [dict(r) for r in seeded]
                migrated: list[dict[str, Any]] = []
                for i, name in enumerate(rows, start=1):
                    n = str(name).strip()
                    if not n:
                        continue
                    row: dict[str, Any] = {
                        "id": f"{kind[:2]}{i:03d}",
                        "code": f"{i:02d}",
                        "name": n,
                        "mnemonic": ErpStore._mnemonic(n),
                        "sort": i,
                        "status": "启用",
                    }
                    if kind == "settle":
                        row.update({"opening": 0.0, "balance": 0.0, "pinned": False})
                    if kind == "logistics":
                        row["platform"] = "快递鸟"
                    migrated.append(row)
                if migrated:
                    migrated, _ = self._enrich(kind, migrated)
                    self.store.set_setting(key, migrated)
                    return migrated
        seeded = self._seed(kind)
        self.store.set_setting(key, seeded)
        return [dict(r) for r in seeded]

    def _save(self, kind: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        key = KIND_KEYS[kind]
        for i, r in enumerate(rows, start=1):
            r["sort"] = int(r.get("sort") or i)
        rows = sorted(rows, key=lambda x: (not x.get("pinned"), int(x.get("sort") or 9999)))
        for i, r in enumerate(rows, start=1):
            r["sort"] = i
        self.store.set_setting(key, rows)
        return rows

    def list(self, kind: str, *, q: str = "", category: str = "") -> dict[str, Any]:
        rows = self._load(kind)
        qq = (q or "").strip().lower()
        cat = (category or "").strip().lower()
        if cat and kind == "acct":
            if cat in {"asset", "资产", "资产类"}:
                rows = [r for r in rows if str(r.get("category") or "") == "asset" or str(r.get("code") or "").startswith("01")]
            elif cat in {"liability", "负债", "负债类"}:
                rows = [r for r in rows if str(r.get("category") or "") == "liability" or str(r.get("code") or "").startswith("02")]
            elif cat in {"income", "收入", "收入类"}:
                rows = [r for r in rows if str(r.get("category") or "") == "income" or str(r.get("code") or "").startswith("03")]
            elif cat in {"expense", "支出", "支出类", "费用"}:
                rows = [r for r in rows if str(r.get("category") or "") == "expense" or str(r.get("code") or "").startswith("04")]
            elif cat in {"equity", "权益", "权益类"}:
                rows = [r for r in rows if str(r.get("category") or "") == "equity" or str(r.get("code") or "").startswith("05")]
        if kind == "expense" and cat in {"支出", "支出类", "expense"}:
            pass  # all expense
        if kind == "income" and cat in {"收入", "收入类", "income"}:
            pass
        if qq:
            rows = [
                r
                for r in rows
                if qq in str(r.get("code") or "").lower()
                or qq in str(r.get("name") or "").lower()
                or qq in str(r.get("mnemonic") or "").lower()
                or qq in str(r.get("contact") or "").lower()
                or qq in str(r.get("phone") or "").lower()
                or qq in str(r.get("address") or "").lower()
                or qq in str(r.get("platform") or "").lower()
            ]
        # hierarchy depth for indent
        for r in rows:
            code = str(r.get("code") or "")
            parent = str(r.get("parent_code") or "")
            if parent:
                r["depth"] = 1 + (1 if len(code) > len(parent) + 2 else 0)
            else:
                r["depth"] = 0
        totals = None
        if kind == "settle":
            totals = {
                "opening": round(sum(float(r.get("opening") or 0) for r in rows), 3),
                "balance": round(sum(float(r.get("balance") or 0) for r in rows), 3),
            }
        cats = None
        if kind == "acct":
            cats = [
                {"id": "all", "label": "全部会计科目"},
                {"id": "asset", "label": "资产类"},
                {"id": "liability", "label": "负债类"},
                {"id": "income", "label": "收入类"},
                {"id": "expense", "label": "支出类"},
                {"id": "equity", "label": "权益类"},
            ]
        elif kind in {"expense", "income"}:
            cats = [
                {"id": "all", "label": "会计科目类别"},
                {"id": "expense" if kind == "expense" else "income", "label": "支出类" if kind == "expense" else "收入类"},
            ]
        return {
            "ok": True,
            "kind": kind,
            "label": KIND_LABELS.get(kind, kind),
            "rows": rows,
            "count": len(rows),
            "totals": totals,
            "categories": cats,
        }

    def upsert(self, kind: str, body: dict[str, Any]) -> dict[str, Any]:
        rows = self._load(kind)
        rid = str(body.get("id") or "").strip()
        name = str(body.get("name") or "").strip()
        if kind != "address" and not name:
            raise ValueError("请填写名称")
        if kind == "address" and not str(body.get("address") or body.get("contact") or "").strip():
            raise ValueError("请填写联系人或地址")

        def apply_common(row: dict[str, Any]) -> None:
            if "code" in body:
                row["code"] = str(body.get("code") or "").strip()
            if "name" in body or name:
                row["name"] = name or str(row.get("name") or "")
            if "mnemonic" in body:
                row["mnemonic"] = str(body.get("mnemonic") or "").strip() or ErpStore._mnemonic(row.get("name") or "")
            elif not row.get("mnemonic"):
                row["mnemonic"] = ErpStore._mnemonic(row.get("name") or "")
            if "status" in body:
                row["status"] = str(body.get("status") or "启用")
            if "note" in body:
                row["note"] = str(body.get("note") or "")
            if "direction" in body:
                row["direction"] = str(body.get("direction") or "")
            if "parent_code" in body:
                row["parent_code"] = str(body.get("parent_code") or "") or None
            if "category" in body:
                row["category"] = str(body.get("category") or "")
            if "opening" in body:
                row["opening"] = float(body.get("opening") or 0)
            if "balance" in body:
                row["balance"] = float(body.get("balance") or 0)
            if "address" in body:
                row["address"] = str(body.get("address") or "")
            if "contact" in body:
                row["contact"] = str(body.get("contact") or "")
            if "phone" in body:
                row["phone"] = str(body.get("phone") or "")
            if "platform" in body:
                row["platform"] = str(body.get("platform") or "")
            if "default_ship" in body:
                row["default_ship"] = bool(body.get("default_ship"))
            if "default_recv" in body:
                row["default_recv"] = bool(body.get("default_recv"))
            if "pinned" in body:
                row["pinned"] = bool(body.get("pinned"))

        if rid:
            hit = next((r for r in rows if str(r.get("id")) == rid), None)
            if not hit:
                raise KeyError(f"档案不存在: {rid}")
            apply_common(hit)
            if kind == "address":
                hit["updated_at"] = self.store._now()
            self._save(kind, rows)
            # 仓库名同步到可用仓列表
            if kind == "warehouse" and hit.get("status") == "启用":
                try:
                    self.store.add_warehouse(str(hit.get("name") or ""))
                except Exception:  # noqa: BLE001
                    pass
            return dict(hit)

        row: dict[str, Any] = {"id": _nid(kind[:2]), "sort": len(rows) + 1, "status": "启用"}
        if kind == "settle":
            row.update({"code": "", "name": "", "mnemonic": "", "opening": 0.0, "balance": 0.0, "pinned": False})
        elif kind in {"expense", "income", "acct"}:
            row.update({"code": "", "name": "", "mnemonic": "", "direction": "借方" if kind == "expense" else "贷方", "parent_code": None})
            if kind == "acct":
                row["category"] = str(body.get("category") or "asset")
                row["direction"] = str(body.get("direction") or "借方")
        elif kind == "warehouse":
            row.update({"code": "", "name": "", "mnemonic": "", "address": "", "contact": "", "phone": "", "note": ""})
        elif kind == "logistics":
            row.update({"name": "", "code": "", "platform": "快递鸟"})
        elif kind == "address":
            now = self.store._now()
            row.update(
                {
                    "contact": "",
                    "phone": "",
                    "address": "",
                    "default_ship": False,
                    "default_recv": False,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        apply_common(row)
        if not row.get("code") and kind != "address":
            row["code"] = f"{len(rows) + 1:02d}"
        rows.append(row)
        self._save(kind, rows)
        if kind == "warehouse" and row.get("status") == "启用":
            try:
                self.store.add_warehouse(str(row.get("name") or ""))
            except Exception:  # noqa: BLE001
                pass
        return dict(row)

    def delete(self, kind: str, item_id: str) -> bool:
        rows = self._load(kind)
        sid = str(item_id or "").strip()
        new_rows = [r for r in rows if str(r.get("id")) != sid]
        if len(new_rows) == len(rows):
            raise KeyError(f"档案不存在: {sid}")
        self._save(kind, new_rows)
        return True

    def move(self, kind: str, item_id: str, *, direction: str) -> list[dict[str, Any]]:
        rows = self._load(kind)
        sid = str(item_id or "").strip()
        idx = next((i for i, r in enumerate(rows) if str(r.get("id")) == sid), -1)
        if idx < 0:
            raise KeyError(f"档案不存在: {sid}")
        if direction == "top":
            item = rows.pop(idx)
            item["pinned"] = True
            rows.insert(0, item)
        elif direction == "up" and idx > 0:
            rows[idx - 1], rows[idx] = rows[idx], rows[idx - 1]
        elif direction == "down" and idx < len(rows) - 1:
            rows[idx + 1], rows[idx] = rows[idx], rows[idx + 1]
        return self._save(kind, rows)

    def add_child(self, kind: str, parent_id: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        if kind not in {"expense", "income", "acct"}:
            raise ValueError("仅科目档案可增加子科目")
        rows = self._load(kind)
        parent = next((r for r in rows if str(r.get("id")) == str(parent_id)), None)
        if not parent:
            raise KeyError("父科目不存在")
        body = dict(body or {})
        body["parent_code"] = parent.get("code")
        if not body.get("code"):
            kids = [r for r in rows if str(r.get("parent_code") or "") == str(parent.get("code"))]
            body["code"] = f"{parent.get('code')}{len(kids) + 1:02d}"
        if not body.get("name"):
            body["name"] = "新子科目"
        if kind == "acct":
            body.setdefault("category", parent.get("category") or "asset")
            body.setdefault("direction", parent.get("direction") or "借方")
        else:
            body.setdefault("direction", parent.get("direction") or ("借方" if kind == "expense" else "贷方"))
        return self.upsert(kind, body)
