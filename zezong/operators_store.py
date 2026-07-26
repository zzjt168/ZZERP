"""操作员账号 SSOT —— 对齐管家婆 iShop「操作员信息 / 账号权限」。

唯一登录键 = ``account``（英文或数字，如手机号 ``18071566168``、试用号 ``zzgfdsa``）。
会话真名 = ``name``（单据 created_by、任职 APPOINTMENTS 仍用真名）。

字段口径见 docs/OPERATORS_SSOT.md。
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from .erp_store import ErpStore

SETTING_KEY = "operators_registry"

# 管家婆角色下拉 → 泽众岗位码
ROLE_POST_OPTIONS: list[dict[str, str]] = [
    {"post": "owner", "label": "老板/CEO"},
    {"post": "ceo", "label": "总经理CEO"},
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

ACCOUNT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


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
        "order_discount_limit": "",  # 整单优惠上限金额，空=不限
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
        "warehouse_scope": "all",  # all | specified | none
        "warehouses": [],
        "other_creator_docs": "view",  # none | view | edit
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
        "access_ports": "all",  # all | specified
    }


def _seed_rows() -> list[dict[str, Any]]:
    """首次种子：账号唯一；张正博用手机号；张永昊用 zzgfdsa。"""
    full = default_account_perms(full=True)
    limited = default_account_perms(full=False)
    limited["cost_view"] = False
    limited["sales_price_edit"]["discount_limit"] = "0.9"
    today = date.today().isoformat()
    return [
        {
            "account": "18071566168",
            "name": "张正博",
            "mobile": "18071566168",
            "phone": "18071566168",
            "role_post": "owner",
            "default_warehouse": "默认仓",
            "bind_salesperson": "张正博",
            "join_date": today,
            "enabled": True,
            "remark": "实际老板兼委外审计；操作员分权可管",
            "perms": full,
        },
        {
            "account": "zzgfdsa",
            "name": "张永昊",
            "mobile": "",
            "phone": "",
            "role_post": "owner",
            "default_warehouse": "默认仓",
            "bind_salesperson": "张永昊",
            "join_date": today,
            "enabled": True,
            "remark": "试用管理员；帐号保留",
            "perms": full,
        },
        {
            "account": "chenben001",
            "name": "陈犇",
            "mobile": "",
            "phone": "",
            "role_post": "ceo",
            "default_warehouse": "默认仓",
            "bind_salesperson": "陈犇",
            "join_date": today,
            "enabled": True,
            "remark": "聘请总部总经理/CEO",
            "perms": full,
        },
        {
            "account": "lili001",
            "name": "李力",
            "mobile": "",
            "phone": "",
            "role_post": "ceo",
            "default_warehouse": "默认仓",
            "bind_salesperson": "李力",
            "join_date": today,
            "enabled": True,
            "remark": "端子销售总监兼总部副总",
            "perms": full,
        },
        {
            "account": "liuyi001",
            "name": "刘毅",
            "mobile": "",
            "phone": "",
            "role_post": "finance",
            "default_warehouse": "默认仓",
            "bind_salesperson": "刘毅",
            "join_date": today,
            "enabled": True,
            "remark": "财务兼法人",
            "perms": full,
        },
        {
            "account": "peiyifei001",
            "name": "裴衣非",
            "mobile": "",
            "phone": "",
            "role_post": "finance",
            "default_warehouse": "默认仓",
            "bind_salesperson": "裴衣非",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": full,
        },
        {
            "account": "majie001",
            "name": "马洁",
            "mobile": "",
            "phone": "",
            "role_post": "finance",
            "default_warehouse": "默认仓",
            "bind_salesperson": "马洁",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": full,
        },
        {
            "account": "linfengjuan001",
            "name": "林凤娟",
            "mobile": "",
            "phone": "",
            "role_post": "warehouse",
            "default_warehouse": "默认仓",
            "bind_salesperson": "林凤娟",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": full,
        },
        {
            "account": "peixiangjing001",
            "name": "裴向静",
            "mobile": "",
            "phone": "",
            "role_post": "warehouse",
            "default_warehouse": "默认仓",
            "bind_salesperson": "裴向静",
            "join_date": today,
            "enabled": True,
            "remark": "仓储兼绣花销售",
            "perms": full,
        },
        {
            "account": "wangshuangqin001",
            "name": "王霜琴",
            "mobile": "",
            "phone": "",
            "role_post": "sales_lead",
            "default_warehouse": "默认仓",
            "bind_salesperson": "王霜琴",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": limited,
        },
        {
            "account": "lirong001",
            "name": "李荣",
            "mobile": "",
            "phone": "",
            "role_post": "sales_lead",
            "default_warehouse": "默认仓",
            "bind_salesperson": "李荣",
            "join_date": today,
            "enabled": True,
            "remark": "运营部经理",
            "perms": limited,
        },
        {
            "account": "hemaohua001",
            "name": "贺茂华",
            "mobile": "",
            "phone": "",
            "role_post": "admin_ops",
            "default_warehouse": "默认仓",
            "bind_salesperson": "贺茂华",
            "join_date": today,
            "enabled": True,
            "remark": "行政总监兼包装销售",
            "perms": limited,
        },
        {
            "account": "tangchong001",
            "name": "唐冲",
            "mobile": "",
            "phone": "",
            "role_post": "admin_ops",
            "default_warehouse": "默认仓",
            "bind_salesperson": "唐冲",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": limited,
        },
        {
            "account": "raoxiaochuan001",
            "name": "饶小川",
            "mobile": "",
            "phone": "",
            "role_post": "purchase_mgr",
            "default_warehouse": "默认仓",
            "bind_salesperson": "饶小川",
            "join_date": today,
            "enabled": True,
            "remark": "",
            "perms": full,
        },
    ]


def _normalize_account(raw: str) -> str:
    return str(raw or "").strip()


def _validate_account(account: str) -> None:
    if not account:
        raise ValueError("请填写操作员账号（英文或数字）")
    if not ACCOUNT_RE.match(account):
        raise ValueError("操作员账号须为英文或数字（可含 . _ -），勿用中文")


class OperatorsStore:
    def __init__(self, store: ErpStore | None = None, cfg: dict[str, Any] | None = None) -> None:
        self.store = store or ErpStore(cfg)

    def ensure_seeded(self) -> list[dict[str, Any]]:
        rows = self.store.get_setting(SETTING_KEY, None)
        if isinstance(rows, list) and rows:
            return [self._public(r) for r in rows if isinstance(r, dict)]
        seed = _seed_rows()
        self.store.set_setting(SETTING_KEY, seed)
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
            if str(r.get("account") or "") == acc:
                return r
        return None

    def get_by_name(self, name: str) -> dict[str, Any] | None:
        n = str(name or "").strip()
        for r in self.ensure_seeded():
            if str(r.get("name") or "") == n:
                return r
        return None

    def resolve_login(self, raw: str) -> dict[str, Any] | None:
        """账号或姓名 → 启用中的操作员。"""
        u = str(raw or "").strip()
        if not u:
            return None
        hit = self.get_by_account(u) or self.get_by_name(u)
        if not hit:
            # 大小写不敏感账号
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
                    "label": f"{name}（{acc}）" if acc and name else (acc or name),
                    "value": acc,  # 登录下拉 value=账号
                }
            )
        out.sort(key=lambda x: x.get("name") or "")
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

        # 账号唯一；姓名也尽量唯一（一人一号）
        for r in rows:
            if str(r.get("account")) == account:
                continue
            if str(r.get("name") or "") == name:
                raise ValueError(f"姓名「{name}」已有账号 {r.get('account')}，请改名或改原账号")

        perms_in = body.get("perms")
        if not isinstance(perms_in, dict):
            perms_in = None

        base_full = role_post in {
            "owner", "ceo", "finance", "warehouse", "purchase_mgr", "purchase_wh", "audit",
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
            if str(r.get("account")) == account:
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
            if str(r.get("account")) == acc:
                rows[i] = {**r, "enabled": bool(enabled), "updated_by": actor}
                self.store.set_setting(SETTING_KEY, rows)
                return self._public(rows[i])
        raise KeyError(f"操作员不存在: {acc}")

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
            # owner 常兼审计：张正博保留委外审计
            if name == "张正博" and "委外审计管理员" not in cur:
                cur.append("委外审计管理员")
            if title not in cur:
                # 主角色放首位
                cur = [title] + [x for x in cur if x != title]
            else:
                cur = [title] + [x for x in cur if x != title]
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
            "enabled": bool(r.get("enabled", True)),
            "remark": r.get("remark") or "",
            "perms": perms,
            "erp_posts": posts_of(name),
            "erp_post_labels": [POST_LABEL_ZH.get(p, p) for p in posts_of(name)],
            "perm_count": len(permissions_of(name)),
            "can_operators": has_perm(name, "erp.operators"),
            "titles": appointments_of(name),
        }
