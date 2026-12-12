"""登录会话：滑动续期 / 绝对上限 / 落盘重载（重启不掉线）。"""
from __future__ import annotations

import json
import os
import stat

from zezong.session_store import SessionStore


class Clock:
    def __init__(self, t: float = 1_000_000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def make(tmp_path, clock, **kw):
    return SessionStore(path=tmp_path / "s.json", idle_sec=kw.get("idle", 100), max_sec=kw.get("max", 1000), clock=clock)


def test_login_then_get(tmp_path):
    c = Clock()
    s = make(tmp_path, c)
    s["tok"] = "陈犇"
    assert s.get("tok") == "陈犇"
    assert "tok" in s
    assert s.get("nope") is None
    assert s.get("") is None


def test_sliding_idle_ttl_is_renewed_by_use(tmp_path):
    c = Clock()
    s = make(tmp_path, c)
    s["tok"] = "u"
    for _ in range(5):  # 每次间隔 80s < idle 100s：一直续期，总时长 400s 也不掉
        c.t += 80
        assert s.get("tok") == "u"
    c.t += 101  # 空闲超过 idle 才失效
    assert s.get("tok") is None


def test_absolute_max_even_if_active(tmp_path):
    c = Clock()
    s = make(tmp_path, c, idle=100, max=300)
    s["tok"] = "u"
    for _ in range(3):
        c.t += 90
        assert s.get("tok") == "u"
    c.t += 90  # 距创建 360s > max 300s
    assert s.get("tok") is None


def test_persist_and_reload_survives_restart(tmp_path):
    c = Clock()
    s = make(tmp_path, c)
    s["tok"] = "陈犇"
    s2 = make(tmp_path, c)  # 模拟进程重启
    assert s2.get("tok") == "陈犇"
    mode = stat.S_IMODE(os.stat(tmp_path / "s.json").st_mode)
    assert mode == 0o600


def test_reload_drops_expired(tmp_path):
    c = Clock()
    s = make(tmp_path, c)
    s["tok"] = "u"
    c.t += 500
    s2 = make(tmp_path, c)
    assert s2.get("tok") is None


def test_corrupt_file_is_ignored(tmp_path):
    (tmp_path / "s.json").write_text("{not json", encoding="utf-8")
    s = make(tmp_path, Clock())
    s["tok"] = "u"
    assert s.get("tok") == "u"


def test_unwritable_dir_falls_back_to_memory(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    s = SessionStore(path=blocker / "sub" / "s.json", idle_sec=100, max_sec=1000, clock=Clock())
    s["tok"] = "u"
    assert s.get("tok") == "u"


def test_pop_removes_and_persists(tmp_path):
    c = Clock()
    s = make(tmp_path, c)
    s["tok"] = "u"
    assert s.pop("tok") == "u"
    assert make(tmp_path, c).get("tok") is None
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8")) == {}
