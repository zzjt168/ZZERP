"""客户档案：联系人 / 收货地址只读（必做包 W）。

- 仅客户（``partner_role=customer``）；供应商可在 include_suppliers 时出现
- 手机号一律脱敏（已含 * 原样；明文经 ``mask_phone``）
- 旁路只读；演示数据 ``api_readonly_fixture.json``
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable

from zzgate.services.ar_aging import mask_phone


def _sanitize_contact(raw: dict[str, Any]) -> dict[str, Any]:
    phone = raw.get("phone_masked") or raw.get("phone")
    return {
        "contact_id": raw.get("contact_id"),
        "name": raw.get("name"),
        "title": raw.get("title"),
        "phone_masked": mask_phone(str(phone) if phone is not None else None),
        "is_primary": bool(raw.get("is_primary", False)),
    }


def _sanitize_address(raw: dict[str, Any]) -> dict[str, Any]:
    phone = raw.get("phone_masked") or raw.get("phone")
    return {
        "address_id": raw.get("address_id"),
        "label": raw.get("label"),
        "province": raw.get("province"),
        "city": raw.get("city"),
        "district": raw.get("district"),
        "address_line": raw.get("address_line"),
        "contact_name": raw.get("contact_name"),
        "phone_masked": mask_phone(str(phone) if phone is not None else None),
        "is_default": bool(raw.get("is_default", False)),
    }


def profile_from_partner(partner: dict[str, Any]) -> dict[str, Any]:
    contacts = [_sanitize_contact(c) for c in (partner.get("contacts") or [])]
    addresses = [_sanitize_address(a) for a in (partner.get("ship_addresses") or [])]
    contacts.sort(key=lambda c: (0 if c.get("is_primary") else 1, str(c.get("name") or "")))
    addresses.sort(
        key=lambda a: (0 if a.get("is_default") else 1, str(a.get("label") or ""))
    )
    return {
        "partner_id": partner.get("partner_id"),
        "partner_code": partner.get("partner_code"),
        "name": partner.get("name"),
        "partner_role": partner.get("partner_role"),
        "phone_masked": mask_phone(
            str(partner.get("phone_masked") or partner.get("phone") or "") or None
        ),
        "credit_limit_fen": int(partner.get("credit_limit_fen") or 0),
        "is_active": bool(partner.get("is_active", True)),
        "contacts": contacts,
        "contact_count": len(contacts),
        "ship_addresses": addresses,
        "ship_address_count": len(addresses),
    }


def build_partner_profiles(
    partners: Iterable[dict[str, Any]],
    *,
    partner_code: str | None = None,
    role: str = "customer",
    include_suppliers: bool = False,
    q: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    needle = (q or "").strip().lower() or None
    for partner in partners:
        prow = deepcopy(partner)
        code = str(prow.get("partner_code") or "")
        if partner_code and code != partner_code:
            continue
        prole = str(prow.get("partner_role") or "")
        if not include_suppliers:
            if role and prole not in {role, "both"}:
                continue
        elif role and role != "both" and prole not in {role, "both"}:
            continue
        if needle:
            hay = f"{code} {prow.get('name') or ''}".lower()
            if needle not in hay:
                continue
        rows.append(profile_from_partner(prow))
    rows.sort(key=lambda r: str(r.get("partner_code") or ""))
    clipped = rows[: max(1, min(int(limit), 500))]
    return {
        "filters": {
            "partner_code": partner_code,
            "role": role if not include_suppliers else "both",
            "q": q,
        },
        "items": clipped,
        "count": len(clipped),
        "note": "旁路只读；联系人/收货地址；手机号脱敏；金额单位分",
    }


def build_partner_profile(
    partners: Iterable[dict[str, Any]],
    partner_ref: str,
) -> dict[str, Any] | None:
    needle = str(partner_ref or "").strip()
    if not needle:
        return None
    for partner in partners:
        if str(partner.get("partner_code") or "") == needle:
            return profile_from_partner(partner)
        if str(partner.get("partner_id") or "") == needle:
            return profile_from_partner(partner)
    return None


__all__ = [
    "build_partner_profile",
    "build_partner_profiles",
    "profile_from_partner",
]
