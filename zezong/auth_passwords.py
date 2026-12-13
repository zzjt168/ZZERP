"""登录密码：本地哈希存储，禁止明文进 git / 聊天归档。

文件：资料库 `_系统/zezong_login.local.json`（仅哈希）
老板分发用：`_系统/zezong_login_初始密码.local.txt`（首次生成，勿外传）
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

# 初始口令：
#   AI 账号：AI123456
#   真人帐号：名字前2个汉字拼音首字母小写 + 123456（XX123456）
#   仅首次写入；之后以本地文件为准

# 拼音首字母映射（用于自动推算初始密码）
_PINYIN_INITIALS: dict[str, str] = {
    "委": "w", "外": "w", "审": "s", "计": "j",
    "贺": "h", "青": "q", "山": "s",
    "刘": "l", "毅": "y",
    "王": "w", "霜": "s", "琴": "q",
    "李": "l", "冬": "d", "阳": "y", "蓉": "r", "力": "l",
    "裴": "p", "志": "z", "乾": "q", "向": "x", "静": "j", "甜": "t",
    "饶": "r", "小": "x", "川": "c",
    "马": "m", "洁": "j",
    "林": "l", "凤": "f", "娟": "j",
    "陈": "c", "犇": "b",
    "唐": "t", "冲": "c",
    "周": "z", "加": "j", "余": "y",
}

AI_PASSWORD = "zzb12580-A666"
FALLBACK_PLAIN = "zezong2026"


def _person_initial_password(person_name: str) -> str:
    """真人初始密码：名字前 2 个汉字拼音首字母小写 + 123456。
    匹配不到的用兜底口令。"""
    chars = list(person_name)
    initials = ""
    for ch in chars:
        p = _PINYIN_INITIALS.get(ch, "")
        if p:
            initials += p
        if len(initials) >= 2:
            break
    if len(initials) >= 2:
        return initials[:2].lower() + "123456"
    return FALLBACK_PLAIN


def _initial_password(person_name: str) -> str:
    """AI 账号统一 zzb12580-A666；委外审计同；真人按拼音首字母规则。"""
    name = (person_name or "").strip()
    if name.startswith("AI·") or name.startswith("Local·"):
        return AI_PASSWORD
    if name == "委外审计":
        return AI_PASSWORD
    return _person_initial_password(name)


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
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        tmp.chmod(0o600)
    except Exception:  # noqa: BLE001
        pass
    os.replace(tmp, path)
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


# --- 自助改密（登录用户改自己的密码）---
MAX_PASSWORD_LEN = 64
CHANGE_FAIL_LIMIT = 5  # 窗口内旧密码错误次数上限（按账号）
CHANGE_IP_FAIL_LIMIT = 20  # 同一来源 IP 的上限
CHANGE_WINDOW_SEC = 600  # 统计窗口；达到上限后锁定同样时长
_change_lock = threading.Lock()
_change_fails: dict[str, list[float]] = {}


class PasswordChangeError(Exception):
    def __init__(self, status: int, message: str, retry_after: int = 0) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.retry_after = retry_after


def _recent_fails(key: str, now: float) -> list[float]:
    stamps = [t for t in _change_fails.get(key, []) if now - t < CHANGE_WINDOW_SEC]
    if stamps:
        _change_fails[key] = stamps
    else:
        _change_fails.pop(key, None)
    return stamps


def reset_change_limiter() -> None:
    with _change_lock:
        _change_fails.clear()


def change_own_password(
    person_name: str,
    old_password: str,
    new_password: str,
    cfg: dict[str, Any] | None = None,
    *,
    client_ip: str = "",
    now: float | None = None,
) -> None:
    """校验旧密码后改自己的密码；旧密码连错会被限速（账号 5 次 / IP 20 次 / 10 分钟，429）。"""
    if not passwords_enabled(cfg):
        raise PasswordChangeError(400, "当前未启用登录密码，无需修改")
    new_plain = (new_password or "").strip()
    if len(new_plain) < 6:
        raise PasswordChangeError(400, "新密码至少 6 位")
    if len(new_plain) > MAX_PASSWORD_LEN:
        raise PasswordChangeError(400, f"新密码最多 {MAX_PASSWORD_LEN} 位")
    if new_plain == (old_password or "").strip():
        raise PasswordChangeError(400, "新密码不能与旧密码相同")
    t = time.time() if now is None else now
    user_key = f"u:{person_name}"
    ip_key = f"ip:{client_ip}" if client_ip else ""
    with _change_lock:
        for key, limit in ((user_key, CHANGE_FAIL_LIMIT), (ip_key, CHANGE_IP_FAIL_LIMIT)):
            if not key:
                continue
            stamps = _recent_fails(key, t)
            if len(stamps) >= limit:
                wait = int(CHANGE_WINDOW_SEC - (t - stamps[0])) + 1
                raise PasswordChangeError(429, f"尝试次数过多，请 {max(1, wait // 60 + (1 if wait % 60 else 0))} 分钟后再试", wait)
        if not verify_password(person_name, old_password or "", cfg):
            for key in (user_key, ip_key):
                if key:
                    _change_fails.setdefault(key, []).append(t)
            raise PasswordChangeError(403, "旧密码不对")
        _change_fails.pop(user_key, None)
        set_password(person_name, new_plain, cfg)
