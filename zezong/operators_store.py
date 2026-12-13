"""操作员账号 SSOT —— 对齐管家婆 iShop「操作员信息 / 账号权限」。

唯一登录键 = ``account``（与管家婆一致，可含中文组名+手机号，如 ``销售3组19890511775``）。
会话真名 = ``name``（单据 created_by、任职 APPOINTMENTS 用操作员姓名）。

字段口径见 docs/OPERATORS_SSOT.md。
名册版本：与管家婆现网同步时 bump ``REGISTRY_VERSION``。
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from .erp_store import ErpStore

SETTING_KEY = "operators_registry"
VERSION_KEY = "operators_registry_version"
# 管家婆截图同步日：海南润邦电子 16 用户
REGISTRY_VERSION = "gjp-20260728-ops"

# 管家婆「所有权帐号」：仅委外审计不可删除（老板主号）
OWNERSHIP_ACCOUNTS = frozenset({"19315214308"})
OWNERSHIP_NAMES = frozenset({"委外审计"})

# 管家婆角色下拉 → 泽众岗位码
ROLE_POST_OPTIONS: list[dict[str, str]] = [
    {"post": "owner", "label": "老板/CEO"},
    {"post": "ceo", "label": "总经理CEO"},
    {"post": "it", "label": "IT部"},
    {"post": "sales_lead", "label": "销售主管"},
    {"post": "purchase_mgr", "label": "采购经理"},
    {"post": "finance", "label": "财务主管CFO"},
    {"post": "warehouse", "label": "仓库主管"},
    {"post": "purchase_wh", "label": "采购兼仓库"},
    {"post": "admin_ops", "label": "公司大脑（行政部）"},
    {"post": "packaging", "label": "包装部"},
    {"post": "security", "label": "保安室"},
    {"post": "audit", "label": "委外审计"},
]

POST_TO_TITLE: dict[str, str] = {
    "owner": "老板",
    "ceo": "总部总经理",
    "it": "IT部",
    "sales_lead": "销售部主管",
    "purchase_mgr": "采购部经理",
    "finance": "财务部",
    "warehouse": "仓储部",
    "purchase_wh": "采购部经理",
    "admin_ops": "行政主管",
    "packaging": "包装生产主管",
    "security": "行政主管",
    "audit": "委外审计管理员",
}

# 管家婆账号：中文组名 + 数字 / 纯手机 / 英文；允许中间空格
ACCOUNT_RE = re.compile(
    r"^[\w\u4e00-\u9fff][\w\u4e00-\u9fff.\- ]{0,63}$",
    re.UNICODE,
)


def _deep_merge_perms(base: dict[str, Any], patch: dict[str, Any] | None) -> dict[str, Any]:
    """账号权限浅层 + 一层嵌套合并，避免 UI 只改几个开关时冲掉整段默认。"""
    out = dict(base)
    if not isinstance(patch, dict):
        return out
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        else:
            out[k] = v
    return out


def default_account_perms(*, full: bool = True) -> dict[str, Any]:
    """账号权限默认值（对齐管家婆操作员详情页开关）。"""
    on = bool(full)
    return {
        "order_discount_limit": "",
        "cost_view": on,
        "doc_view_start_enabled": False,
        "doc_view_start_date": "",
        "sales_price_view": on,
        "sales_price_edit": {
            "enabled": on,
            "unit_amt": on,
            "discount": on,
            "discount_limit": "0.8",
            "price_type": on,
            "gift": on,
        },
        "purchase_price_edit": {
            "enabled": on,
            "unit_amt": on,
            "discount": on,
            "discount_limit": "0.8",
            "price_type": on,
            "gift": on,
        },
        "warehouse_scope": "all",
        "warehouses": [],
        "other_creator_docs": "view",
        "archive_arap": {
            "enabled": on,
            "customer_ar": on,
            "customer_pre": on,
            "supplier_ap": on,
            "supplier_pre": on,
        },
        "doc_arap": {
            "enabled": on,
            "sales": on,
            "purchase": on,
            "dist": on,
            "transfer": on,
            "other_io": on,
        },
        "customer_credit_edit": on,
        "access_ports": "all",
    }


def _row(
    account: str,
    name: str,
    role_post: str,
    *,
    perms: dict[str, Any],
    mobile: str = "",
    remark: str = "",
    today: str,
) -> dict[str, Any]:
    phone = mobile or ""
    return {
        "account": account,
        "name": name,
        "mobile": mobile,
        "phone": phone,
        "role_post": role_post,
        "default_warehouse": "默认仓",
        "bind_salesperson": name,
        "join_date": today,
        "enabled": True,
        "remark": remark,
        "perms": perms,
    }


def _seed_rows() -> list[dict[str, Any]]:
    """管家婆 iShop 现网名册（海南润邦电子 · 用户 16）。

    另保留：张正博旧号、张永昊试用号，便于本机连续登录。
    """
    full = default_account_perms(full=True)
    limited = default_account_perms(full=False)
    limited["cost_view"] = False
    limited["sales_price_edit"]["discount_limit"] = "0.9"
    today = date.today().isoformat()
    r = _row
    return [
        # —— 老板/CEO ——
        r("19315214308", "委外审计", "owner", perms=full, mobile="19315214308",
          remark="所有权帐号 · 全模块权限（含员工/操作员）· 不可删除", today=today),
        # —— 销售主管 ——
        r("采购1组17817363818", "贺青山", "sales_lead", perms=limited, mobile="17817363818", today=today),
        r("销售3组19890511775", "刘毅", "sales_lead", perms=limited, mobile="19890511775", today=today),
        r("仓库1组18371009701", "王霜琴", "sales_lead", perms=limited, mobile="18371009701", today=today),
        r("包装组 13797673930", "李冬阳", "sales_lead", perms=limited, mobile="13797673930", today=today),
        r("行政部13797673930", "李蓉", "sales_lead", perms=limited, mobile="13797673930",
          remark="管家婆姓名李蓉", today=today),
        r("销售6组", "裴志乾", "sales_lead", perms=limited, today=today),
        # —— 财务主管 CFO ——
        r("财务部18986370617", "裴甜甜", "finance", perms=full, mobile="18986370617", today=today),
        r("仓库3组15918636822", "饶小川", "finance", perms=full, mobile="15918636822", today=today),
        r("13554931621", "马洁", "finance", perms=full, mobile="13554931621", today=today),
        # —— 仓库主管 ——
        r("仓库2组15323410794", "林凤娟", "warehouse", perms=full, mobile="15323410794", today=today),
        # —— 总经理 CEO ——
        r("销售1组18186742621", "李力", "ceo", perms=full, mobile="18186742621",
          remark="端子销售兼总部", today=today),
        r("总经理18827537725", "陈犇", "ceo", perms=full, mobile="18827537725", today=today),
        # —— 采购兼仓库 ——
        r("yunyingbu", "唐冲", "purchase_wh", perms=full, today=today),
        r("19871689646", "裴向静", "purchase_wh", perms=full, mobile="19871689646", today=today),
        r("19171987617", "周加余", "purchase_wh", perms=full, mobile="19171987617", today=today),
        # 本机不再挂「张正博/张永昊」老板别名号：所有权帐号仅保留管家婆主号「委外审计」
    ]


def _normalize_account(raw: str) -> str:
    # 压缩多空格，保留管家婆「包装组 137…」单空格
    return re.sub(r"\s+", " ", str(raw or "").strip())


def is_ownership_operator(row: dict[str, Any] | None) -> bool:
    """所有权帐号（委外审计）：可改密/查看，不可删除。"""
    if not isinstance(row, dict):
        return False
    acc = _normalize_account(str(row.get("account") or ""))
    name = str(row.get("name") or "").strip()
    return acc in OWNERSHIP_ACCOUNTS or name in OWNERSHIP_NAMES


def _validate_account(account: str) -> None:
    if not account:
        raise ValueError("请填写操作员账号（与管家婆一致）")
    if not ACCOUNT_RE.match(account):
        raise ValueError("操作员账号格式不对（可与管家婆相同：中文组名+数字/手机/英文）")


class OperatorsStore:
    def __init__(self, store: ErpStore | None = None, cfg: dict[str, Any] | None = None) -> None:
        self.store = store or ErpStore(cfg)

    def ensure_seeded(self) -> list[dict[str, Any]]:
        ver = str(self.store.get_setting(VERSION_KEY, "") or "")
        rows = self.store.get_setting(SETTING_KEY, None)
        if ver == REGISTRY_VERSION and isinstance(rows, list) and rows:
            return [self._public(r) for r in rows if isinstance(r, dict)]
        seed = _seed_rows()
        self.store.set_setting(SETTING_KEY, seed)
        self.store.set_setting(VERSION_KEY, REGISTRY_VERSION)
        self._sync_appointments(seed)
        return [self._public(r) for r in seed]

    def list_operators(self, *, include_disabled: bool = True) -> list[dict[str, Any]]:
        rows = self.ensure_seeded()
        if include_disabled:
            return rows
        return [r for r in rows if r.get("enabled")]

    def get_by_account(self, account: str) -> dict[str, Any] | None:
        acc = _normalize_account(account)
        for r in self.ensure_seeded():
            if _normalize_account(str(r.get("account") or "")) == acc:
                return r
        return None

    def get_by_name(self, name: str) -> dict[str, Any] | None:
        n = str(name or "").strip()
        for r in self.ensure_seeded():
            if str(r.get("name") or "") == n:
                return r
        return None

    def get_raw_by_name(self, name: str) -> dict[str, Any] | None:
        """按姓名读取原始操作员记录，供 RBAC 引导阶段使用，避免 public 字段递归。"""
        n = str(name or "").strip()
        rows = self.store.get_setting_readonly(SETTING_KEY, None)
        if not isinstance(rows, list):
            self.ensure_seeded()
            rows = self.store.get_setting_readonly(SETTING_KEY, [])
        for r in rows:
            if isinstance(r, dict) and str(r.get("name") or "") == n:
                return dict(r)
        return None

    def resolve_login(self, raw: str) -> dict[str, Any] | None:
        """账号或姓名 → 启用中的操作员。"""
        u = str(raw or "").strip()
        if not u:
            return None
        hit = self.get_by_account(u) or self.get_by_name(u)
        if not hit:
            low = u.lower()
            for r in self.ensure_seeded():
                if str(r.get("account") or "").lower() == low:
                    hit = r
                    break
        if not hit or not hit.get("enabled", True):
            return None
        return hit

    def login_choices(self) -> list[dict[str, str]]:
        out = []
        for r in self.list_operators(include_disabled=False):
            acc = str(r.get("account") or "")
            name = str(r.get("name") or "")
            out.append(
                {
                    "account": acc,
                    "name": name,
                    "label": name,
                    "value": acc,
                }
            )
        # AI· / Local· 账号排最后
        def _sort_key(x: dict) -> tuple[int, str]:
            n = x.get("name") or ""
            is_ai = n.startswith("AI·") or n.startswith("Local·")
            return (1 if is_ai else 0, n)
        out.sort(key=_sort_key)
        return out

    def role_options(self) -> list[dict[str, str]]:
        return list(ROLE_POST_OPTIONS)

    def upsert(self, body: dict[str, Any], *, actor: str = "") -> dict[str, Any]:
        account = _normalize_account(str(body.get("account") or ""))
        _validate_account(account)
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("请填写操作员姓名")
        role_post = str(body.get("role_post") or body.get("post") or "").strip()
        if role_post not in POST_TO_TITLE:
            raise ValueError("请选择所属角色")
        bind = str(body.get("bind_salesperson") or name).strip() or name
        mobile = str(body.get("mobile") or body.get("phone") or "").strip()
        phone = str(body.get("phone") or mobile).strip()

        rows = [dict(r) for r in (self.store.get_setting(SETTING_KEY, None) or []) if isinstance(r, dict)]
        if not rows:
            rows = _seed_rows()

        for r in rows:
            if _normalize_account(str(r.get("account"))) == account:
                continue
            if str(r.get("name") or "") == name:
                raise ValueError(f"姓名「{name}」已有账号 {r.get('account')}，请改名或改原账号")

        perms_in = body.get("perms")
        if not isinstance(perms_in, dict):
            perms_in = None

        base_full = role_post in {
            "owner", "ceo", "it", "finance", "warehouse", "purchase_mgr", "purchase_wh", "audit",
        }
        default_perms = default_account_perms(full=base_full)

        payload = {
            "account": account,
            "name": name,
            "mobile": mobile,
            "phone": phone,
            "role_post": role_post,
            "default_warehouse": str(body.get("default_warehouse") or "默认仓").strip() or "默认仓",
            "bind_salesperson": bind,
            "join_date": str(body.get("join_date") or date.today().isoformat()).strip(),
            "enabled": bool(body.get("enabled", True)),
            "remark": str(body.get("remark") or "")[:100],
            "perms": default_perms,
            "updated_by": actor,
        }

        replaced = False
        for i, r in enumerate(rows):
            if _normalize_account(str(r.get("account"))) == account:
                old_perms = r.get("perms") if isinstance(r.get("perms"), dict) else default_perms
                payload["perms"] = _deep_merge_perms(old_perms, perms_in)
                rows[i] = {**r, **payload}
                replaced = True
                break
        if not replaced:
            payload["perms"] = _deep_merge_perms(default_perms, perms_in)
            rows.append(payload)

        self.store.set_setting(SETTING_KEY, rows)
        self._sync_appointments(rows)
        return self._public(payload)

    def set_enabled(self, account: str, enabled: bool, *, actor: str = "") -> dict[str, Any]:
        rows = [dict(r) for r in (self.store.get_setting(SETTING_KEY, None) or []) if isinstance(r, dict)]
        acc = _normalize_account(account)
        for i, r in enumerate(rows):
            if _normalize_account(str(r.get("account"))) == acc:
                rows[i] = {**r, "enabled": bool(enabled), "updated_by": actor}
                self.store.set_setting(SETTING_KEY, rows)
                return self._public(rows[i])
        raise KeyError(f"操作员不存在: {acc}")

    def delete(self, account: str, *, actor: str = "") -> dict[str, Any]:
        """删除操作员。所有权帐号（委外审计）禁止删除。"""
        rows = [dict(r) for r in (self.store.get_setting(SETTING_KEY, None) or []) if isinstance(r, dict)]
        if not rows:
            rows = list(self.ensure_seeded())
            rows = [dict(r) for r in (self.store.get_setting(SETTING_KEY, None) or []) if isinstance(r, dict)]
        acc = _normalize_account(account)
        kept: list[dict[str, Any]] = []
        removed: dict[str, Any] | None = None
        for r in rows:
            if _normalize_account(str(r.get("account") or "")) == acc:
                if is_ownership_operator(r):
                    raise ValueError("「委外审计」为所有权帐号，不能删除")
                removed = dict(r)
                continue
            kept.append(r)
        if removed is None:
            raise KeyError(f"操作员不存在: {acc}")
        self.store.set_setting(SETTING_KEY, kept)
        self.store.set_setting(VERSION_KEY, REGISTRY_VERSION)
        self._sync_appointments(kept)
        return self._public(removed)

    def _sync_appointments(self, rows: list[dict[str, Any]]) -> None:
        """把角色同步进任职名册，便于 posts_of / 人效。不删已有兼职岗。"""
        from . import roles as roles_mod

        for r in rows:
            name = str(r.get("name") or "").strip()
            post = str(r.get("role_post") or "").strip()
            title = POST_TO_TITLE.get(post)
            if not name or not title:
                continue
            cur = list(roles_mod.APPOINTMENTS.get(name) or [])
            # 老板号兼审计（所有权帐号 = 委外审计）
            if name in OWNERSHIP_NAMES and "委外审计管理员" not in cur:
                cur.append("委外审计管理员")
            if name == "李力" and "端子部销售总监" not in cur:
                cur.append("端子部销售总监")
            if title not in cur:
                cur = [title] + [x for x in cur if x != title]
            else:
                cur = [title] + [x for x in cur if x != title]
            if name in OWNERSHIP_NAMES and "老板" not in cur:
                cur = ["老板"] + [x for x in cur if x != "老板"]
            roles_mod.APPOINTMENTS[name] = cur
            if name not in roles_mod.APPOINTMENT_NOTES and r.get("remark"):
                roles_mod.APPOINTMENT_NOTES[name] = str(r.get("remark") or "")

    def _public(self, r: dict[str, Any]) -> dict[str, Any]:
        from .erp_rbac import POST_LABEL_ZH, has_perm, permissions_of, posts_of
        from .roles import appointments_of

        name = str(r.get("name") or "")
        post = str(r.get("role_post") or "")
        perms = r.get("perms") if isinstance(r.get("perms"), dict) else default_account_perms()
        return {
            "account": r.get("account"),
            "name": name,
            "mobile": r.get("mobile") or "",
            "phone": r.get("phone") or "",
            "role_post": post,
            "role_label": POST_LABEL_ZH.get(post, post),
            "default_warehouse": r.get("default_warehouse") or "默认仓",
            "bind_salesperson": r.get("bind_salesperson") or name,
            "join_date": r.get("join_date") or "",
            "is_ownership": is_ownership_operator(r),
            "can_delete": not is_ownership_operator(r),
            "enabled": bool(r.get("enabled", True)),
            "remark": r.get("remark") or "",
            "perms": perms,
            "erp_posts": posts_of(name),
            "erp_post_labels": [POST_LABEL_ZH.get(p, p) for p in posts_of(name)],
            "perm_count": len(permissions_of(name)),
            "can_operators": has_perm(name, "erp.operators"),
            "titles": appointments_of(name),
        }
