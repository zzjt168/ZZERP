"""管家婆扩展模块嫁接层（网店/短信/会员/设备/套餐/条码等）。

数据落在 erp_settings JSON，可增删改查；短信发送为本地台账（不接真网关）。
菜单 status=live 后由此驱动页面，避免再落 soon 空壳。
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Any

from .erp_store import ErpStore

# kind → (settings_key, title, columns, defaults_seed)
ADDON_KINDS: dict[str, dict[str, Any]] = {
    "goods_combo": {
        "key": "addon_goods_combo",
        "title": "套餐商品",
        "columns": [
            "code",
            "name",
            "unit",
            "cost",
            "price",
            "trade_price",
            "trade21",
            "trade22",
            "trade23",
            "status",
            "created_at",
            "note",
        ],
        "labels": {
            "code": "套餐编号",
            "name": "套餐名称",
            "unit": "基本单位",
            "cost": "进价(元)",
            "price": "零售价(元)",
            "trade_price": "批发价(元)",
            "trade21": "21+批发价(元)",
            "trade22": "22+批发价(元)",
            "trade23": "23+批发价(元)",
            "status": "状态",
            "created_at": "创建时间",
            "note": "备注",
        },
        "seed": [],
    },
    "barcode_mgr": {
        "key": "addon_barcodes",
        "title": "条码管理",
        "columns": ["barcode", "sku", "name", "unit", "category", "brand", "status", "note"],
        "labels": {
            "barcode": "条码",
            "sku": "货号",
            "name": "品名",
            "unit": "单位",
            "category": "分类",
            "brand": "品牌",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "barcode_map": {
        "key": "addon_barcode_map",
        "title": "条码对照表",
        "columns": ["barcode", "sku", "name", "pack", "unit", "note"],
        "labels": {
            "barcode": "条码",
            "sku": "货号",
            "name": "品名",
            "pack": "包装",
            "unit": "基本单位",
            "note": "备注",
        },
        "seed": [],
    },
    "barcode_plan": {
        "key": "addon_barcode_plan",
        "title": "条码方案",
        "columns": ["name", "rule", "prefix", "note", "status"],
        "labels": {"name": "方案名", "rule": "规则", "prefix": "前缀", "note": "备注", "status": "状态"},
        "seed": [{"name": "默认货号条码", "rule": "sku", "prefix": "", "note": "对齐管家婆", "status": "启用"}],
    },
    "goods_agree": {
        "key": "addon_goods_agree",
        "title": "商品协议价格管理",
        "columns": [
            "partner",
            "name",
            "price",
            "price_start",
            "price_end",
            "brand",
            "spec",
            "model",
            "unit",
            "batch",
            "spec_price",
            "spec_price_start",
            "spec_price_end",
            "discount",
            "note",
        ],
        "labels": {
            "partner": "客户名称",
            "name": "商品名称",
            "price": "统一协议价（元）",
            "price_start": "统一协议价-开始时间",
            "price_end": "统一协议价-结束时间",
            "brand": "品牌",
            "spec": "规格",
            "model": "型号",
            "unit": "所选单位",
            "batch": "批次",
            "spec_price": "特殊规格协议价（元）",
            "spec_price_start": "特殊规格协议价-开始时间",
            "spec_price_end": "特殊规格协议价-结束时间",
            "discount": "折扣",
            "note": "备注",
        },
        "seed": [],
    },
    "goods_unit": {
        "key": "addon_goods_unit",
        "title": "商品单位",
        "columns": ["name", "rate", "note"],
        "labels": {"name": "单位", "rate": "换算率", "note": "备注"},
        "seed": [{"name": "个", "rate": "1", "note": "默认"}, {"name": "箱", "rate": "1", "note": ""}],
    },
    "goods_spec": {
        "key": "addon_goods_spec",
        "title": "商品规格",
        "columns": ["name", "values", "note"],
        "labels": {"name": "规格名", "values": "可选值(逗号)", "note": "备注"},
        "seed": [],
    },
    "price_type": {
        "key": "addon_price_type",
        "title": "价格类型",
        "columns": ["name", "code", "note"],
        "labels": {"name": "类型名", "code": "编码", "note": "备注"},
        "seed": [
            {"name": "零售价", "code": "retail", "note": ""},
            {"name": "批发价", "code": "wholesale", "note": ""},
            {"name": "进价", "code": "cost", "note": ""},
        ],
    },
    "goods_nature": {
        "key": "addon_goods_nature",
        "title": "商品性质档案",
        "columns": ["name", "code", "note"],
        "labels": {"name": "性质", "code": "编码", "note": "备注"},
        "seed": [{"name": "普通商品", "code": "normal", "note": "默认"}],
    },
    "rfid": {
        "key": "addon_rfid_tags",
        "title": "RFID 报表",
        "columns": ["epc", "sku", "warehouse", "qty", "note"],
        "labels": {"epc": "EPC", "sku": "货号", "warehouse": "仓库", "qty": "数量", "note": "备注"},
        "seed": [],
        "report_only": False,
    },
    "r_paytong": {
        "key": "addon_paytong",
        "title": "支付通对账单",
        "columns": ["trade_no", "channel", "amt", "partner", "paid_at", "note"],
        "labels": {
            "trade_no": "流水号",
            "channel": "渠道",
            "amt": "金额",
            "partner": "往来",
            "paid_at": "支付时间",
            "note": "备注",
        },
        "seed": [],
    },
    "r_share_hist": {
        "key": "addon_share_hist",
        "title": "分享历史",
        "columns": ["what", "channel", "by", "shared_at", "note"],
        "labels": {"what": "内容", "channel": "渠道", "by": "分享人", "shared_at": "时间", "note": "备注"},
        "seed": [],
    },
    "r_gift": {
        "key": "addon_gifts",
        "title": "赠品报表",
        "columns": ["sku", "name", "qty", "partner", "doc_no", "note"],
        "labels": {
            "sku": "货号",
            "name": "品名",
            "qty": "数量",
            "partner": "客户",
            "doc_no": "关联单",
            "note": "备注",
        },
        "seed": [],
    },
    "s_device": {
        "key": "addon_devices",
        "title": "设备管理",
        # 「类型」字段原名 kind，与请求体里的模块路由键 kind 重名（保存时会冲掉路由键）→ 改名 device_kind，
        # 旧数据里的 kind 在读取时映射过来（field_alias），不丢数据
        "columns": ["name", "device_kind", "sn", "status", "note"],
        "labels": {"name": "设备名", "device_kind": "类型", "sn": "序列号", "status": "状态", "note": "备注"},
        "field_alias": {"kind": "device_kind"},
        "seed": [{"name": "本机浏览器", "device_kind": "网页端", "sn": "local", "status": "在线", "note": "默认"}],
    },
    "s_migrate": {
        "key": "addon_print_templates",
        "title": "跨账套迁移及打印模板",
        "columns": ["name", "doc_type", "content", "note"],
        "labels": {"name": "模板名", "doc_type": "单据类型", "content": "模板内容", "note": "备注"},
        "seed": [
            {"name": "销售单简版", "doc_type": "outbound", "content": "{{doc_no}} {{partner}} {{total_amt}}", "note": "默认"},
        ],
    },
    "s_fields": {
        "key": "addon_custom_fields",
        "title": "自定义字段",
        "columns": ["entity", "field", "label", "required", "note"],
        "labels": {
            "entity": "对象(商品/客户/单据)",
            "field": "字段名",
            "label": "显示名",
            "required": "必填",
            "note": "备注",
        },
        "seed": [
            {"entity": "商品", "field": "spec", "label": "规格", "required": "否", "note": ""},
            {"entity": "客户", "field": "level", "label": "等级", "required": "否", "note": ""},
        ],
    },
    "svc_buy": {
        "key": "addon_svc_buy",
        "title": "购买/续期/加用户",
        "columns": ["item", "qty", "amt", "expire", "note"],
        "labels": {"item": "项目", "qty": "数量", "amt": "金额", "expire": "到期", "note": "备注"},
        "seed": [{"item": "泽众智管本机账套", "qty": "1", "amt": "0", "expire": "自建", "note": "不依赖官方商城续费"}],
    },
    "svc_mall": {
        "key": "addon_svc_mall",
        "title": "官方商城",
        "columns": ["sku", "name", "price", "note"],
        "labels": {"sku": "货号", "name": "名称", "price": "标价", "note": "备注"},
        "seed": [{"sku": "ZZ-LOCAL", "name": "本机自建无需购买", "price": "0", "note": "占位嫁接"}],
    },
    "member_levels": {
        "key": "addon_member_levels",
        "title": "会员",
        "columns": ["code", "name", "discount", "points_rate", "status", "note"],
        "labels": {
            "code": "等级编号",
            "name": "会员等级",
            "discount": "统一折扣%",
            "points_rate": "积分倍率",
            "status": "状态",
            "note": "备注",
        },
        "seed": [
            {"code": "M01", "name": "普通", "discount": "100", "points_rate": "1", "status": "启用", "note": ""},
            {"code": "M02", "name": "银卡", "discount": "95", "points_rate": "1.2", "status": "启用", "note": ""},
            {"code": "M03", "name": "金卡", "discount": "90", "points_rate": "1.5", "status": "启用", "note": ""},
        ],
    },
    "ws_list": {
        "key": "addon_webshops",
        "title": "网店列表",
        "columns": ["name", "platform", "shop_id", "status", "note"],
        "labels": {
            "name": "店铺名",
            "platform": "平台",
            "shop_id": "店铺ID",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "ws_map": {
        "key": "addon_ws_map",
        "title": "商品下载与对应",
        "columns": ["shop", "remote_sku", "local_sku", "name", "note"],
        "labels": {
            "shop": "网店",
            "remote_sku": "网店货号",
            "local_sku": "本机货号",
            "name": "品名",
            "note": "备注",
        },
        "seed": [],
    },
    "ws_order": {
        "key": "addon_ws_orders",
        "title": "网店订单",
        "columns": ["order_no", "shop", "buyer", "amt", "status", "note"],
        "labels": {
            "order_no": "网店单号",
            "shop": "店铺",
            "buyer": "买家",
            "amt": "金额",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "ws_after": {
        "key": "addon_ws_after",
        "title": "网店售后单",
        "columns": ["after_no", "order_no", "shop", "reason", "status", "note"],
        "labels": {
            "after_no": "售后单号",
            "order_no": "原单号",
            "shop": "店铺",
            "reason": "原因",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "ws_out": {
        "key": "addon_ws_out",
        "title": "网店出库单",
        "columns": ["out_no", "order_no", "sku", "qty", "status", "note"],
        "labels": {
            "out_no": "出库单号",
            "order_no": "网店单号",
            "sku": "货号",
            "qty": "数量",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "ws_in": {
        "key": "addon_ws_in",
        "title": "网店入库单",
        "columns": ["in_no", "order_no", "sku", "qty", "status", "note"],
        "labels": {
            "in_no": "入库单号",
            "order_no": "网店单号",
            "sku": "货号",
            "qty": "数量",
            "status": "状态",
            "note": "备注",
        },
        "seed": [],
    },
    "sms_sign": {
        "key": "addon_sms_signs",
        "title": "签名管理",
        "columns": ["sign", "status", "note"],
        "labels": {"sign": "签名", "status": "状态", "note": "备注"},
        "seed": [{"sign": "润邦电子", "status": "启用", "note": "默认"}],
    },
    "sms_tpl": {
        "key": "addon_sms_tpl",
        "title": "正文模板管理",
        "columns": ["name", "content", "status", "note"],
        "labels": {"name": "模板名", "content": "正文", "status": "状态", "note": "备注"},
        "seed": [
            {
                "name": "发货通知",
                "content": "您好，您的订单{{order_no}}已发货。",
                "status": "启用",
                "note": "",
            }
        ],
    },
    "sms_set": {
        "key": "addon_sms_set",
        "title": "短信设置",
        "columns": ["provider", "api_key_hint", "sign_default", "enabled", "note"],
        "labels": {
            "provider": "通道",
            "api_key_hint": "密钥提示(勿存真密钥)",
            "sign_default": "默认签名",
            "enabled": "启用",
            "note": "备注",
        },
        "seed": [
            {
                "provider": "本地台账(未接真网关)",
                "api_key_hint": "configured_at_env",
                "sign_default": "润邦电子",
                "enabled": "是",
                "note": "发送只记台账不真发",
            }
        ],
        "singleton": True,
    },
    "sms_pkg": {
        "key": "addon_sms_pkg",
        "title": "短信套餐",
        "columns": ["name", "quota", "used", "expire", "note"],
        "labels": {"name": "套餐", "quota": "总量", "used": "已用", "expire": "到期", "note": "备注"},
        "seed": [{"name": "本机台账套餐", "quota": "1000", "used": "0", "expire": "自建", "note": ""}],
    },
    "sms_push": {
        "key": "addon_sms_push_rules",
        "title": "短信推送",
        "columns": ["event", "tpl", "enabled", "note"],
        "labels": {"event": "事件", "tpl": "模板", "enabled": "启用", "note": "备注"},
        "seed": [
            {"event": "销售出库", "tpl": "发货通知", "enabled": "否", "note": "可改启用"},
            {"event": "收款确认", "tpl": "发货通知", "enabled": "否", "note": ""},
        ],
    },
    "sms_mass": {
        "key": "addon_sms_mass",
        "title": "群发短信",
        "columns": ["phones", "sign", "content", "status", "created_at", "note"],
        "labels": {
            "phones": "手机号(逗号)",
            "sign": "签名",
            "content": "正文",
            "status": "状态",
            "created_at": "时间",
            "note": "备注",
        },
        "seed": [],
    },
    "sms_detail": {
        "key": "addon_sms_sends",
        "title": "短信发送明细",
        "columns": ["phone", "sign", "content", "status", "created_at", "note"],
        "labels": {
            "phone": "手机",
            "sign": "签名",
            "content": "正文",
            "status": "状态",
            "created_at": "时间",
            "note": "备注",
        },
        "seed": [],
    },
    "sms_vol": {
        "key": "addon_sms_sends",
        "title": "短信发送量统计",
        "aggregate": "sms_vol",
        "columns": ["day", "cnt", "ok", "fail"],
        "labels": {"day": "日期", "cnt": "条数", "ok": "成功", "fail": "失败"},
        "seed": [],
    },
}

# 菜单 id 别名 → kind
MENU_TO_KIND = {
    "goods_combo": "goods_combo",
    "barcode_mgr": "barcode_mgr",
    "barcode_map": "barcode_map",
    "barcode_plan": "barcode_plan",
    "goods_agree": "goods_agree",
    "goods_unit": "goods_unit",
    "goods_spec": "goods_spec",
    "price_type": "price_type",
    "goods_nature": "goods_nature",
    "rfid": "rfid",
    "r_paytong": "r_paytong",
    "r_share_hist": "r_share_hist",
    "r_gift": "r_gift",
    "s_device": "s_device",
    "s_migrate": "s_migrate",
    "s_fields": "s_fields",
    "svc_buy": "svc_buy",
    "svc_mall": "svc_mall",
    "member_levels": "member_levels",
    "ws_list": "ws_list",
    "ws_map": "ws_map",
    "ws_order": "ws_order",
    "ws_after": "ws_after",
    "ws_out": "ws_out",
    "ws_in": "ws_in",
    "sms_sign": "sms_sign",
    "sms_tpl": "sms_tpl",
    "sms_set": "sms_set",
    "sms_pkg": "sms_pkg",
    "sms_push": "sms_push",
    "sms_mass": "sms_mass",
    "sms_detail": "sms_detail",
    "sms_vol": "sms_vol",
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


class AddonStore:
    def __init__(self, store: ErpStore) -> None:
        self.store = store

    def _meta(self, kind: str) -> dict[str, Any]:
        k = MENU_TO_KIND.get(kind, kind)
        meta = ADDON_KINDS.get(k)
        if not meta:
            raise KeyError(f"未知扩展模块: {kind}")
        return {"kind": k, **meta}

    def _load_rows(self, meta: dict[str, Any]) -> list[dict[str, Any]]:
        key = meta["key"]
        rows = self.store.get_setting(key, None)
        if not isinstance(rows, list) or not rows:
            seed = list(meta.get("seed") or [])
            out = []
            for s in seed:
                row = {"id": _new_id(), "created_at": _now(), **s}
                out.append(row)
            if out:
                self.store.set_setting(key, out)
            return out
        out = [dict(r) for r in rows if isinstance(r, dict)]
        alias = meta.get("field_alias") or {}
        if alias:
            for r in out:
                for old, new in alias.items():
                    if new not in r and old in r:
                        r[new] = r[old]
        return out

    def _save_rows(self, meta: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.store.set_setting(meta["key"], rows)

    def list_kind(self, kind: str) -> dict[str, Any]:
        meta = self._meta(kind)
        rows = self._load_rows(meta)
        if meta.get("aggregate") == "sms_vol":
            buckets: dict[str, dict[str, int]] = {}
            for r in rows:
                day = str(r.get("created_at") or "")[:10] or "未知"
                b = buckets.setdefault(day, {"day": day, "cnt": 0, "ok": 0, "fail": 0})
                b["cnt"] += 1
                st = str(r.get("status") or "")
                if st in {"成功", "已发送", "sent", "ok"}:
                    b["ok"] += 1
                elif st in {"失败", "fail"}:
                    b["fail"] += 1
            agg = sorted(buckets.values(), key=lambda x: x["day"], reverse=True)
            return {
                "ok": True,
                "kind": meta["kind"],
                "title": meta["title"],
                "columns": meta["columns"],
                "labels": meta["labels"],
                "rows": agg,
                "can_add": False,
                "note": "按发送明细汇总；发送走本地台账。",
            }
        # 条码：商品档案里有条码的商品（只读，from_product）+ 手工登记的条码（可增删改）合并显示，
        # 手工行排前面（新增后第一眼就能看到）；原先是「有商品条码就整体覆盖」，手工行存了也看不到
        if meta["kind"] == "barcode_mgr":
            try:
                products = self.store.list_products()[:800]
                seeded = []
                for p in products:
                    bc = str(p.get("barcode") or "").strip()
                    if not bc:
                        continue
                    seeded.append(
                        {
                            "id": f"p{p.get('id')}",
                            "barcode": bc,
                            "sku": p.get("sku") or "",
                            "name": p.get("name") or "",
                            "unit": p.get("unit") or "",
                            "category": p.get("category") or "",
                            "brand": p.get("brand") or "",
                            "status": p.get("status") or "启用",
                            "note": "来自商品档案",
                            "from_product": True,
                            "created_at": _now(),
                        }
                    )
                if seeded:
                    manual = [r for r in rows if not str(r.get("id") or "").startswith("p")]
                    rows = manual + seeded
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "barcode_map" and not rows:
            try:
                products = self.store.list_products()[:800]
                for p in products:
                    bc = str(p.get("barcode") or "").strip()
                    if not bc:
                        continue
                    rows.append(
                        {
                            "id": f"m{p.get('id')}",
                            "barcode": bc,
                            "sku": p.get("sku") or "",
                            "name": p.get("name") or "",
                            "pack": p.get("unit") or "PCS",
                            "unit": p.get("unit") or "",
                            "note": "来自商品档案",
                            "created_at": _now(),
                        }
                    )
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "goods_unit" and len(rows) <= 2:
            try:
                units = set()
                for p in self.store.list_products()[:2000]:
                    u = str(p.get("unit") or "").strip()
                    if u:
                        units.add(u)
                if units:
                    rows = [
                        {"id": f"u{i}", "name": u, "rate": "1", "note": "来自商品档案", "created_at": _now()}
                        for i, u in enumerate(sorted(units), start=1)
                    ]
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "goods_spec":
            try:
                specs: dict[str, set[str]] = {}
                for p in self.store.list_products()[:2000]:
                    for field, label in (
                        ("spec", "规格"),
                        ("specification", "规格"),
                        ("model", "型号"),
                        ("brand", "品牌"),
                    ):
                        sp = str(p.get(field) or "").strip()
                        if sp:
                            specs.setdefault(label, set()).add(sp)
                if specs:
                    rows = [
                        {
                            "id": f"sp{i}",
                            "name": name,
                            "values": "、".join(sorted(vals)[:40]),
                            "note": f"来自商品档案·{len(vals)}种",
                            "created_at": _now(),
                        }
                        for i, (name, vals) in enumerate(sorted(specs.items()), start=1)
                    ]
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "price_type" and (not rows or len(rows) <= 3):
            try:
                names = {"零售价": "retail", "批发价": "wholesale", "进价": "cost"}
                for p in self.store.list_products()[:800]:
                    for k in ("sale_price_name", "price_type", "default_price"):
                        n = str(p.get(k) or "").strip()
                        if n and n not in names:
                            names[n] = "custom"
                rows = [
                    {"id": f"pt{i}", "name": n, "code": c, "note": "来自商品档案/默认", "created_at": _now()}
                    for i, (n, c) in enumerate(names.items(), start=1)
                ]
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "goods_nature":
            try:
                natures: dict[str, int] = {}
                for p in self.store.list_products()[:2000]:
                    n = str(p.get("nature") or p.get("goods_nature") or p.get("product_nature") or "").strip()
                    if not n:
                        n = "普通商品"
                    natures[n] = natures.get(n, 0) + 1
                if natures:
                    rows = [
                        {
                            "id": f"gn{i}",
                            "name": name,
                            "code": f"n{i}",
                            "note": f"商品数 {cnt} · 来自档案",
                            "created_at": _now(),
                        }
                        for i, (name, cnt) in enumerate(sorted(natures.items(), key=lambda x: -x[1]), start=1)
                    ]
            except Exception:  # noqa: BLE001
                pass
        if meta["kind"] == "rfid" and (not rows or len(rows) < 3):
            try:
                with self.store._conn() as con:  # noqa: SLF001
                    stock = [
                        dict(r)
                        for r in con.execute(
                            """
                            SELECT p.sku, p.name, i.warehouse, ROUND(COALESCE(i.qty,0),4) AS qty
                            FROM inventory i JOIN products p ON p.id=i.product_id
                            WHERE ABS(COALESCE(i.qty,0)) > 0.0001
                            ORDER BY ABS(i.qty) DESC LIMIT 300
                            """
                        ).fetchall()
                    ]
                if stock:
                    rows = [
                        {
                            "id": f"rf{i}",
                            "epc": f"ZZ-{(str(r.get('sku') or i).replace(' ', ''))[:18]}",
                            "sku": r.get("sku") or "",
                            "warehouse": r.get("warehouse") or "",
                            "qty": r.get("qty") or 0,
                            "note": (r.get("name") or "库存对照")[:40],
                            "created_at": _now(),
                        }
                        for i, r in enumerate(stock, start=1)
                    ]
            except Exception:  # noqa: BLE001
                pass
        return {
            "ok": True,
            "kind": meta["kind"],
            "title": meta["title"],
            "columns": meta["columns"],
            "labels": meta["labels"],
            "rows": rows,
            "can_add": not meta.get("aggregate"),
            "singleton": bool(meta.get("singleton")),
            "note": "本机嫁接模块：可增删改；短信不接真网关，只记账。",
        }

    def upsert(self, kind: str, body: dict[str, Any], *, user: str = "") -> dict[str, Any]:
        meta = self._meta(kind)
        if meta.get("aggregate"):
            return {"ok": False, "error": "统计页不可手工新增"}
        rows = self._load_rows(meta)
        rid = str(body.get("id") or "").strip()
        cols = list(meta["columns"])
        payload = {c: str(body.get(c) or "").strip() for c in cols}
        if meta["kind"] == "barcode_mgr":
            err = self._check_barcode_mgr(meta, rid, payload)
            if err:
                return {"ok": False, "error": err}
        if meta["kind"] == "sms_mass":
            # 群发：写 mass + 拆明细
            payload.setdefault("status", "已记账")
            payload.setdefault("created_at", _now())
            if not payload.get("content"):
                return {"ok": False, "error": "请填写短信正文"}
            if not payload.get("phones"):
                return {"ok": False, "error": "请填写手机号"}
            row = {"id": rid or _new_id(), "created_at": _now(), "by": user, **payload}
            if rid:
                for i, r in enumerate(rows):
                    if str(r.get("id")) == rid:
                        rows[i] = {**r, **row}
                        break
                else:
                    rows.insert(0, row)
            else:
                rows.insert(0, row)
            self._save_rows(meta, rows)
            # 明细
            detail_meta = self._meta("sms_detail")
            details = self._load_rows(detail_meta)
            for phone in [p.strip() for p in payload["phones"].replace(";", ",").split(",") if p.strip()]:
                details.insert(
                    0,
                    {
                        "id": _new_id(),
                        "phone": phone,
                        "sign": payload.get("sign") or "",
                        "content": payload.get("content") or "",
                        "status": "已记账",
                        "created_at": _now(),
                        "note": f"群发 {row['id']}",
                    },
                )
            self._save_rows(detail_meta, details[:2000])
            # 套餐已用 +1 * n
            try:
                pkg_meta = self._meta("sms_pkg")
                pkgs = self._load_rows(pkg_meta)
                if pkgs:
                    n = len([p for p in payload["phones"].replace(";", ",").split(",") if p.strip()])
                    pkgs[0]["used"] = str(int(float(pkgs[0].get("used") or 0)) + n)
                    self._save_rows(pkg_meta, pkgs)
            except Exception:  # noqa: BLE001
                pass
            return self.list_kind(kind)

        if meta.get("singleton") and rows and not rid:
            rid = str(rows[0].get("id") or "")
        if not any(payload.values()):
            return {"ok": False, "error": "请至少填写一项"}
        if rid:
            hit = False
            for i, r in enumerate(rows):
                if str(r.get("id")) == rid:
                    rows[i] = {**r, **payload, "id": rid, "updated_at": _now(), "updated_by": user}
                    hit = True
                    break
            if not hit:
                rows.insert(0, {"id": rid, "created_at": _now(), "by": user, **payload})
        else:
            rows.insert(0, {"id": _new_id(), "created_at": _now(), "by": user, **payload})
        self._save_rows(meta, rows)
        return self.list_kind(kind)

    def _check_barcode_mgr(self, meta: dict[str, Any], rid: str, payload: dict[str, str]) -> str:
        """条码管理：来自商品档案的行只读；手工条码必填且全表不重复。"""
        if rid.startswith("p"):
            return "这条条码来自商品档案，请到「商品信息」里修改商品的条码"
        bc = payload.get("barcode", "")
        if not bc:
            return "请填写条码"
        for r in self.list_kind(meta["kind"]).get("rows", []):
            if str(r.get("barcode") or "").strip() == bc and str(r.get("id") or "") != rid:
                return f"条码「{bc}」已存在"
        return ""

    def delete(self, kind: str, row_id: str) -> dict[str, Any]:
        meta = self._meta(kind)
        if meta.get("aggregate"):
            return {"ok": False, "error": "统计页不可删"}
        rid = str(row_id or "").strip()
        if meta["kind"] == "barcode_mgr" and rid.startswith("p"):
            return {"ok": False, "error": "这条条码来自商品档案，请到「商品信息」里修改商品的条码"}
        rows = self._load_rows(meta)
        new_rows = [r for r in rows if str(r.get("id")) != rid]
        if len(new_rows) == len(rows):
            return {"ok": False, "error": f"记录不存在: {rid}"}
        self._save_rows(meta, new_rows)
        return self.list_kind(kind)

    def kinds(self) -> list[dict[str, str]]:
        return [{"id": k, "title": v["title"]} for k, v in ADDON_KINDS.items()]
