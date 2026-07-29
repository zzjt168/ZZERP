"""管家婆「基础设置」OS 参数 SSOT。

对齐截图树：
- 基础设置 → 档案设置 / 进销存设置 / 通用设置
- 选择商品参数设置
- 任我行打印设置
- 行业特性 → 通用 / 服装 / 五金建材 / 抖店 / 会员人脸识别
- 公司信息

存 ``erp_settings.os_settings``；缺项用默认值深合并。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

SETTING_KEY = "os_settings"

# 默认值对齐海南润邦管家婆截图（2026-07-29）
DEFAULT_OS_SETTINGS: dict[str, Any] = {
    "basic": {
        "archive": {
            "dup_name": "deny",  # allow | allow_prompt | deny
            "dup_barcode": "deny",
            "repurchase_days": 55,
            "ar_control_default": "off",  # off | on
        },
        "psi": {
            "bought_tag_sales_doc": "show_no_print",  # hide | show_no_print | show_print
            "bought_tag_sales_return": "show_no_print",
            "bought_tag_sales_order": "show_no_print",
            "bought_tag_level": "spu",  # spu | sku
            "allow_unbought_return": "allow",  # allow | allow_prompt | deny
            "allow_below_cost": "allow_prompt",
            "bring_last_price": True,
            "track_mode": "spec_unit",  # spec_unit | product
            "track_calc": "discounted_unit",  # discounted_unit | discount
            "sales_track_scheme": "show_autofill",
            "purchase_track_scheme": "show_autofill",
            "track_flash_sale": False,
            "amortize_order_discount": "none",  # none | to_product
            "show_price_type_on_order": False,
            "allow_cost_recalc_on_error": False,
            "logistics_code": False,
            "allow_downstream_retail_price": False,
            "avail_stock_formula": "realtime",  # 简写；完整公式后续再拆
        },
        "general": {
            "qty_decimals": 2,
            "price_decimals": 4,
            "amount_decimals": 4,
            "discount_decimals": 2,
            "allow_negative_stock": "allow",  # allow | allow_prompt | deny
            "allow_zero_amount": "allow_prompt",
            "zero_amount_prompt_at": ["post"],  # draft | post
            "product_search_fields": [
                "name", "code", "barcode", "mem", "spec", "model", "brand",
                "supplier", "length", "width", "height", "weight",
            ],
            "dup_product_prompt": False,
            "ai_billing": True,
            "doc_status_colors": [],
            "stock_status_colors": [],
            "myi_ai": True,
            "logistics_provider": "kuaidi100",  # kuaidi100 | kuaidiniao | douyin
            "serial_dup_beep": True,
            "same_product_display": "separate",  # merge | separate
            "stock_aging": False,
            "rfid": False,
            "multi_customer_discount": False,
            "print_manager": "default",  # default | online | rwx
        },
    },
    "product_pick": {
        "purchase_bring_supplier": False,
        "locate_selected": False,
        "pick_mode": "product",  # product | detail
        "popup_spec_mode": "combo",  # combo | product
        "popup_multi_unit": "multi",  # multi | single
        "popup_sub_unit": "select",  # select | none
        "dropdown_spec_mode": "pick",  # combo | product | pick
    },
    "print_rwx": {
        "sales": "multi_landscape",
        "purchase": "multi_landscape",
        "stock": "multi_landscape",
        "assembly": "multi_landscape",
        "report": "multi_landscape",
        "sales_show_all_spec": False,
        "purchase_show_all_spec": False,
        "stock_show_all_spec": False,
        "assembly_show_all_spec": False,
        "report_show_all_spec": False,
    },
    "industry": {
        "general": {
            "spec_mgmt": True,
            "report_layout": "detail",  # detail | landscape
            "image_level": "product",  # product | spec
        },
        "apparel": {"size_mgmt": False},
        "hardware": {"sub_unit": False},
        "douyin": {"enabled": True},
        "face": {"enabled": False, "quota": 0},
    },
    "company": {
        "logo": "",
        "name": "海南润邦电子有限公司",
        "address": "",
        "homepage": "",
        "contact": "张正博",
        "phone": "18550127168",
        "postcode": "",
        "account_info": "",
        "remark": "",
    },
}


def _deep_merge(base: dict[str, Any], patch: dict[str, Any] | None) -> dict[str, Any]:
    out = deepcopy(base)
    if not isinstance(patch, dict):
        return out
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_os_settings(store: Any) -> dict[str, Any]:
    raw = store.get_setting(SETTING_KEY, {})
    if not isinstance(raw, dict):
        raw = {}
    return _deep_merge(DEFAULT_OS_SETTINGS, raw)


def save_os_settings(store: Any, body: dict[str, Any] | None, *, actor: str = "") -> dict[str, Any]:
    cur = load_os_settings(store)
    merged = _deep_merge(cur, body if isinstance(body, dict) else {})
    # 公司名称非空
    company = merged.get("company") if isinstance(merged.get("company"), dict) else {}
    name = str(company.get("name") or "").strip()
    if not name:
        company["name"] = DEFAULT_OS_SETTINGS["company"]["name"]
        merged["company"] = company
    # 复购天数钳制
    arch = merged.get("basic", {}).get("archive", {})
    if isinstance(arch, dict):
        try:
            days = int(arch.get("repurchase_days") or 55)
        except (TypeError, ValueError):
            days = 55
        arch["repurchase_days"] = max(1, min(days, 3650))
    store.set_setting(SETTING_KEY, merged)
    if actor:
        try:
            store.set_setting(SETTING_KEY + "_meta", {"updated_by": actor})
        except Exception:  # noqa: BLE001
            pass
    return merged


def bring_last_price_enabled(store: Any) -> bool:
    s = load_os_settings(store)
    try:
        return bool(s["basic"]["psi"]["bring_last_price"])
    except Exception:  # noqa: BLE001
        return True


def allow_negative_stock_mode(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["general"]["allow_negative_stock"] or "allow")
    except Exception:  # noqa: BLE001
        return "allow"


def allow_zero_amount_mode(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["general"]["allow_zero_amount"] or "allow_prompt")
    except Exception:  # noqa: BLE001
        return "allow_prompt"


def zero_amount_prompt_at(store: Any) -> list[str]:
    s = load_os_settings(store)
    try:
        v = s["basic"]["general"]["zero_amount_prompt_at"] or []
        return [str(x) for x in v] if isinstance(v, list) else ["post"]
    except Exception:  # noqa: BLE001
        return ["post"]


def allow_below_cost_mode(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["psi"]["allow_below_cost"] or "allow_prompt")
    except Exception:  # noqa: BLE001
        return "allow_prompt"


def dup_name_mode(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["archive"]["dup_name"] or "deny")
    except Exception:  # noqa: BLE001
        return "deny"


def dup_barcode_mode(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["archive"]["dup_barcode"] or "deny")
    except Exception:  # noqa: BLE001
        return "deny"


def product_search_fields(store: Any) -> list[str]:
    s = load_os_settings(store)
    try:
        v = s["basic"]["general"]["product_search_fields"] or []
        return [str(x) for x in v] if isinstance(v, list) else []
    except Exception:  # noqa: BLE001
        return []


def same_product_display(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["basic"]["general"]["same_product_display"] or "separate")
    except Exception:  # noqa: BLE001
        return "separate"


def repurchase_exception_days(store: Any) -> int:
    s = load_os_settings(store)
    try:
        return max(1, min(int(s["basic"]["archive"]["repurchase_days"] or 55), 3650))
    except Exception:  # noqa: BLE001
        return 55


def company_display_name(store: Any) -> str:
    s = load_os_settings(store)
    try:
        return str(s["company"]["name"] or "").strip() or "公司应用"
    except Exception:  # noqa: BLE001
        return "公司应用"


def parse_need_confirm(exc: BaseException) -> tuple[str, str] | None:
    """ValueError('NEED_CONFIRM:kind:msg') → (kind, msg)。"""
    msg = str(exc or "")
    if not msg.startswith("NEED_CONFIRM:"):
        return None
    rest = msg[len("NEED_CONFIRM:") :]
    kind, _, text = rest.partition(":")
    return (kind or "confirm", text or msg)
