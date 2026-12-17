#!/usr/bin/env python3
"""管家婆「主账号登录」换会话（只读复制用）。

流程对齐网页 #/accountLogin → POST gateway identitysvc /token/login：
  - 密码：MD5(MD5(plain).upper()).upper()
  - type=PC；userCode=操作员编码（委外审计=手机号）
  - 成功后业务 API 基址为 https://v9756api.graspishop.com

凭证只读本机 ignore 文件：
  data_hub/_系统/gjp_main_account.local.json  （权限 600，禁提交）
或环境变量 GJP_MAIN_PHONE / GJP_MAIN_PASSWORD / GJP_MAIN_ROLE。

用法：
  PYTHONPATH=. .venv/bin/python -m zezong.gjp_main_account_login
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import string
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .gjp_web_client import DEFAULT_DATA_HUB, save_session

IDENTITY_BASE = "https://gateway.graspishop.com/identitysvc"
API_BASE_BUSINESS = "https://v9756api.graspishop.com"


def credentials_path(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path((cfg or load_config()).get("data_hub") or DEFAULT_DATA_HUB)
    return hub / "_系统" / "gjp_main_account.local.json"


def _md5_upper_chain(password: str) -> str:
    first = hashlib.md5(password.encode("utf-8")).hexdigest().upper()
    return hashlib.md5(first.encode("utf-8")).hexdigest().upper()


def _rand_esn(n: int = 16) -> str:
    alphabet = "qwertyuiopasdfghjklzxcvbnm123456789QWERTYUIOPLKJHGFDSAZXCVBNM"
    body = "".join(random.choice(alphabet) for _ in range(n))
    return f"random{body}{int(time.time() * 1000)}"


def _http_json(
    method: str,
    url: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    hdrs = {
        "Content-Type": "application/json",
        "client-src": "pcweb",
        "Accept": "application/json",
        "X-Locale": "zh-CN",
        "User-Agent": "ZezongSync/1.0",
    }
    if headers:
        hdrs.update(headers)
    for k, v in hdrs.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {url}: {e.read()[:300]!r}") from e
    return json.loads(raw) if raw else {}


def load_main_account_credentials(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    phone = (os.environ.get("GJP_MAIN_PHONE") or "").strip()
    password = (os.environ.get("GJP_MAIN_PASSWORD") or "").strip()
    role = (os.environ.get("GJP_MAIN_ROLE") or "").strip()
    path = credentials_path(cfg)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            phone = phone or str(raw.get("phone") or raw.get("mobile") or "").strip()
            password = password or str(raw.get("password") or "").strip()
            role = role or str(raw.get("role") or raw.get("user_name") or "").strip()
        except Exception:  # noqa: BLE001
            pass
    return {"phone": phone, "password": password, "role": role or "委外审计"}


def save_main_account_credentials(
    phone: str,
    password: str,
    role: str = "委外审计",
    cfg: dict[str, Any] | None = None,
) -> Path:
    path = credentials_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "phone": phone,
        "role": role,
        "password": password,
        "login_method": "main_account",
        "notes": "本机专用；禁止提交 git；定时复制同步换会话",
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return path


def login_main_account(
    cfg: dict[str, Any] | None = None,
    *,
    phone: str | None = None,
    password: str | None = None,
    role: str | None = None,
    persist_session: bool = True,
) -> dict[str, Any]:
    """主账号登录 → 写入 gjp_web_session.local.json。"""
    cfg = cfg or load_config()
    cred = load_main_account_credentials(cfg)
    phone = (phone or cred["phone"]).strip()
    password = (password or cred["password"]).strip()
    role = (role or cred["role"] or "委外审计").strip()
    if not phone or not password:
        return {
            "ok": False,
            "error": f"缺少主账号凭证：请写 {credentials_path(cfg)} 或设 GJP_MAIN_PHONE/GJP_MAIN_PASSWORD",
        }

    # 租户/操作员（可选；失败仍用手机号当 userCode）
    user_code = phone
    try:
        tenants = _http_json("GET", f"{IDENTITY_BASE}/login/getUserList?mobile={phone}")
        if tenants.get("RetCode") in (0, "0"):
            arr = tenants.get("RetObject") or []
            if isinstance(arr, list) and arr:
                # prefer matching role name
                hit = next((t for t in arr if str(t.get("userName") or "") == role), arr[0])
                user_code = str(hit.get("userCode") or phone)
        users = _http_json("POST", f"{IDENTITY_BASE}/userInfo/userList", body={"mobile": phone})
        if users.get("RetCode") in (0, "0"):
            ops = ((users.get("RetObject") or {}) if isinstance(users.get("RetObject"), dict) else {}).get("users") or []
            for u in ops:
                if str(u.get("UserName") or "") == role:
                    user_code = str(u.get("UserCode") or user_code)
                    break
    except Exception:  # noqa: BLE001
        pass

    esn = _rand_esn()
    unique_id = f"{phone}_1440_900_{int(time.time() * 1000)}"
    body = {
        "esn": esn,
        "mobile": phone,
        "userCode": user_code,
        "password": _md5_upper_chain(password),
        "type": "PC",
        "uniqueId": unique_id,
    }
    try:
        login = _http_json("POST", f"{IDENTITY_BASE}/token/login", body=body)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"登录请求失败: {e}"}

    if login.get("RetCode") not in (0, "0"):
        return {
            "ok": False,
            "error": str(login.get("RetMessage") or "登录失败"),
            "code": login.get("RetCode"),
        }
    obj = login.get("RetObject") or {}
    if not isinstance(obj, dict):
        return {"ok": False, "error": "登录返回异常"}
    token = str(obj.get("JWTModelToken") or "").strip()
    esn_out = str(obj.get("ESN") or esn).strip()
    if not token:
        return {"ok": False, "error": "登录成功但无 JWTModelToken"}

    if persist_session:
        save_session(
            token,
            esn_out,
            cfg,
            source="main_account_login",
            api_base=API_BASE_BUSINESS,
            phone=phone,
            role=role,
            user_code=user_code,
            tid=obj.get("TID"),
            user_id=obj.get("UserID"),
        )

    return {
        "ok": True,
        "phone": phone,
        "role": role,
        "user_code": user_code,
        "esn": esn_out,
        "api_base": API_BASE_BUSINESS,
        "tid": obj.get("TID"),
        "token": token,  # 新增：返回 token
        "token_len": len(token),
        "pc_url": obj.get("PCUrl"),
    }


def ensure_session_via_main_account(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """定时任务用：有凭证就刷新会话。"""
    cfg = cfg or load_config()
    cred = load_main_account_credentials(cfg)
    if not cred.get("phone") or not cred.get("password"):
        return {"ok": False, "skipped": True, "error": "无主账号凭证"}
    return login_main_account(cfg, persist_session=True)


def main() -> int:
    result = login_main_account()
    # 不打印密码；只打结果摘要
    safe = {k: v for k, v in result.items() if k != "password"}
    print(json.dumps(safe, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
