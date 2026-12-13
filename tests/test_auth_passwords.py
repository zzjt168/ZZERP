from __future__ import annotations

from pathlib import Path

from zezong.auth_passwords import FALLBACK_PLAIN, reset_password_to_default, verify_password


def test_ai_password_reset_is_random(tmp_path: Path) -> None:
    cfg = {"data_hub": str(tmp_path), "access": {"require_password": True}}

    first = reset_password_to_default("AI·Codex", cfg)
    second = reset_password_to_default("AI·Codex", cfg)

    assert first != FALLBACK_PLAIN
    assert second != FALLBACK_PLAIN
    assert first != second
    assert len(second) >= 18
    assert verify_password("AI·Codex", second, cfg)
    assert not verify_password("AI·Codex", first, cfg)


# --- 自助改密：旧密码校验 + 限速（tmp 一次性库，不碰真实密码库）---
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from zezong import auth_passwords as ap
from zezong.auth_passwords import PasswordChangeError, change_own_password, set_password


@pytest.fixture()
def pcfg(tmp_path: Path) -> dict:
    ap.reset_change_limiter()
    cfg = {"data_hub": str(tmp_path), "access": {"require_password": True}}
    set_password("陈犇", "oldpass1", cfg)
    yield cfg
    ap.reset_change_limiter()


def test_change_own_password_ok(pcfg: dict) -> None:
    change_own_password("陈犇", "oldpass1", "newpass2", pcfg, client_ip="1.1.1.1")
    assert verify_password("陈犇", "newpass2", pcfg)
    assert not verify_password("陈犇", "oldpass1", pcfg)


def test_change_own_password_only_touches_self(pcfg: dict) -> None:
    set_password("刘毅", "liuyi123", pcfg)
    change_own_password("陈犇", "oldpass1", "newpass2", pcfg)
    assert verify_password("刘毅", "liuyi123", pcfg)


def test_change_wrong_old_is_403_and_keeps_password(pcfg: dict) -> None:
    with pytest.raises(PasswordChangeError) as ei:
        change_own_password("陈犇", "WRONG", "newpass2", pcfg)
    assert ei.value.status == 403
    assert verify_password("陈犇", "oldpass1", pcfg)


@pytest.mark.parametrize(
    "old,new,msg",
    [
        ("oldpass1", "123", "至少 6 位"),
        ("oldpass1", "x" * 65, "最多 64 位"),
        ("oldpass1", "oldpass1", "不能与旧密码相同"),
    ],
)
def test_change_new_password_rules(pcfg: dict, old: str, new: str, msg: str) -> None:
    with pytest.raises(PasswordChangeError) as ei:
        change_own_password("陈犇", old, new, pcfg)
    assert ei.value.status == 400 and msg in ei.value.message
    assert verify_password("陈犇", "oldpass1", pcfg)


def test_change_rejected_when_passwords_disabled(tmp_path: Path) -> None:
    with pytest.raises(PasswordChangeError) as ei:
        change_own_password("陈犇", "a", "newpass2", {"data_hub": str(tmp_path)})
    assert ei.value.status == 400 and "未启用" in ei.value.message


def test_change_rate_limit_per_user_then_unlock(pcfg: dict) -> None:
    t0 = 1_000_000.0
    for i in range(ap.CHANGE_FAIL_LIMIT):
        with pytest.raises(PasswordChangeError) as ei:
            change_own_password("陈犇", "bad", "newpass2", pcfg, now=t0 + i)
        assert ei.value.status == 403
    with pytest.raises(PasswordChangeError) as ei:  # 第 6 次：即使旧密码正确也被锁
        change_own_password("陈犇", "oldpass1", "newpass2", pcfg, now=t0 + 10)
    assert ei.value.status == 429 and ei.value.retry_after > 0
    assert verify_password("陈犇", "oldpass1", pcfg)
    change_own_password("陈犇", "oldpass1", "newpass2", pcfg, now=t0 + ap.CHANGE_WINDOW_SEC + 5)  # 窗口过后恢复
    assert verify_password("陈犇", "newpass2", pcfg)


def test_change_rate_limit_per_ip(pcfg: dict) -> None:
    for i in range(ap.CHANGE_IP_FAIL_LIMIT):
        with pytest.raises(PasswordChangeError):
            change_own_password(f"user{i}", "bad", "newpass2", pcfg, client_ip="9.9.9.9", now=500.0)
    with pytest.raises(PasswordChangeError) as ei:
        change_own_password("陈犇", "oldpass1", "newpass2", pcfg, client_ip="9.9.9.9", now=501.0)
    assert ei.value.status == 429


def test_save_store_is_atomic_and_private(pcfg: dict) -> None:
    path = ap.passwords_path(pcfg)
    assert json.loads(path.read_text(encoding="utf-8"))["hashes"]["陈犇"]
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    assert not list(path.parent.glob("*.tmp*"))


def _post(base: str, path: str, body: dict, token: str = "") -> tuple[int, dict]:
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **({"X-Zezong-Token": token} if token else {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_http_change_password_end_to_end(pcfg: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from zezong import seal_mobile_server as srv
    from zezong.session_store import SessionStore

    monkeypatch.setattr(srv, "_cfg", lambda: pcfg)
    monkeypatch.setattr(srv.SealMobileHandler, "sessions", SessionStore(path=tmp_path / "sess.local.json"))
    monkeypatch.setattr(srv.SealMobileHandler, "log_message", lambda *a, **k: None)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.SealMobileHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert _post(base, "/api/auth/change-password", {"old_password": "oldpass1", "new_password": "newpass2"})[0] == 401
        code, j = _post(base, "/api/login", {"user": "陈犇", "password": "oldpass1"})
        assert code == 200, j
        tok = j["token"]
        assert _post(base, "/api/auth/change-password", {"old_password": "nope", "new_password": "newpass2"}, tok)[0] == 403
        code, j = _post(base, "/api/auth/change-password", {"old_password": "oldpass1", "new_password": "newpass2"}, tok)
        assert code == 200 and j["ok"] is True
        assert _post(base, "/api/login", {"user": "陈犇", "password": "oldpass1"})[0] == 403
        assert _post(base, "/api/login", {"user": "陈犇", "password": "newpass2"})[0] == 200
        # 改密后当前会话保持有效（不踢线）
        assert _post(base, "/api/auth/change-password", {"old_password": "newpass2", "new_password": "newpass3"}, tok)[0] == 200
    finally:
        httpd.shutdown()
        httpd.server_close()
