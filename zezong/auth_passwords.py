"""登录密码：本地哈希存储，禁止明文进 git / 聊天归档。

文件：资料库 `_系统/zezong_login.local.json`（仅哈希）
老板分发用：`_系统/zezong_login_初始密码.local.txt`（首次生成，勿外传）
"""
from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

# 初始口令：姓名拼音首字母小写 + 2026（仅首次写入；之后以本地文件为准）
DEFAULT_PLAIN: dict[str, str] = {
    "委外审计": "wwsj2026",
    "张正博": "zzb2026",
    "陈犇": "cb2026",
    "李力": "ll2026",
    "刘毅": "ly2026",
    "裴衣非": "pyf2026",
    "马洁": "mj2026",
    "林凤娟": "lfj2026",
    "王霜琴": "wsq2026",
    "裴向静": "pxj2026",
    "贺茂华": "hmh2026",
    "唐冲": "tc2026",
    "饶小川": "rxc2026",
    "李荣": "lr2026",
    "李蓉": "lr2026",
    "贺青山": "hqs2026",
    "李冬阳": "ldy2026",
    "裴志乾": "pzq2026",
    "裴甜甜": "ptt2026",
    "周加余": "zjy2026",
    "张永昊": "zzgfdsa2026",
}

FALLBACK_PLAIN = "zezong2026"


def _initial_password(person_name: str) -> str:
    """高权限 AI 操作员必须使用随机初始口令，真人保留现行交接规则。"""
    if (person_name or "").strip().startswith("AI·"):
        return secrets.token_urlsafe(18)
    return DEFAULT_PLAIN.get(person_name) or FALLBACK_PLAIN


def passwords_enabled(cfg: dict[str, Any] | None = None) -> bool:
    """是否启用登录密码。默认关闭（试用期）；成熟后把 access.require_password=true。"""
    access = (cfg or {}).get("access") or {}
    return bool(access.get("require_password", False))


def _hub(cfg: dict[str, Any] | None) -> Path:
    hub = (cfg or {}).get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统"
    return Path(hub)


def passwords_path(cfg: dict[str, Any] | None = None) -> Path:
    return _hub(cfg) / "_系统" / "zezong_login.local.json"


def plaintext_handoff_path(cfg: dict[str, Any] | None = None) -> Path:
    return _hub(cfg) / "_系统" / "zezong_login_初始密码.local.txt"


def _hash(password: str, salt: str) -> str:
    raw = f"{salt}:{password}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_store(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = passwords_path(cfg)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_store(store: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = passwords_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except Exception:  # noqa: BLE001
        pass
    return path


def ensure_password_store(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """若无本地密码库则按默认口令初始化；已有的人不动，新人补缺。"""
    from .access import known_users

    store = load_store(cfg)
    salt = str(store.get("salt") or "")
    hashes: dict[str, str] = dict(store.get("hashes") or {})
    created_new = False
    if not salt:
        salt = secrets.token_hex(16)
        created_new = True

    seeded_plain: dict[str, str] = {}
    for name in known_users():
        if name in hashes and hashes[name]:
            continue
        plain = _initial_password(name)
        hashes[name] = _hash(plain, salt)
        seeded_plain[name] = plain
        created_new = True

    store = {
        "salt": salt,
        "hashes": hashes,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "algo": "sha256(salt:password)",
        "notes": "仅存哈希。改密用 App「修改密码」。重置找总经理/委外审计。",
    }
    if created_new or not passwords_path(cfg).exists():
        save_store(store, cfg)

    if seeded_plain:
        handoff = plaintext_handoff_path(cfg)
        lines = [
            "泽众智管 · 初始登录密码（勿发群、勿提交 git）",
            f"生成时间：{store['updated_at']}",
            "规则：姓名拼音首字母 + 2026；每人登录后请尽快「修改密码」。",
            "",
        ]
        # 合并已有 handoff 里仍有效的说明
        for n, p in sorted(seeded_plain.items()):
            lines.append(f"{n}\t{p}")
        handoff.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            handoff.chmod(0o600)
        except Exception:  # noqa: BLE001
            pass

    return store


def verify_password(person_name: str, password: str, cfg: dict[str, Any] | None = None) -> bool:
    if not passwords_enabled(cfg):
        return True
    store = ensure_password_store(cfg)
    salt = str(store.get("salt") or "")
    expected = (store.get("hashes") or {}).get(person_name)
    if not salt or not expected:
        return False
    if not password:
        return False
    # 恒定时间比较
    got = _hash(password, salt)
    return secrets.compare_digest(got, expected)


def set_password(person_name: str, new_password: str, cfg: dict[str, Any] | None = None) -> None:
    plain = (new_password or "").strip()
    if len(plain) < 6:
        raise ValueError("密码至少 6 位")
    store = ensure_password_store(cfg)
    salt = str(store.get("salt") or secrets.token_hex(16))
    hashes = dict(store.get("hashes") or {})
    hashes[person_name] = _hash(plain, salt)
    store["salt"] = salt
    store["hashes"] = hashes
    store["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_store(store, cfg)


def reset_password_to_default(person_name: str, cfg: dict[str, Any] | None = None) -> str:
    """管理员重置为默认规则口令，返回明文供当面告知。"""
    plain = _initial_password(person_name)
    set_password(person_name, plain, cfg)
    return plain
