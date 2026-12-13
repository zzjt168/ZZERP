"""提速缓存：erp_settings 读缓存（写入立刻可见 / 他进程直写也可见 / 返回值不污染缓存）与静态包 gzip 缓存。"""
from __future__ import annotations

import gzip
import sqlite3
import time
from pathlib import Path

from zezong import erp_store
from zezong.erp_store import ErpStore
from zezong.web_mount import read_web_file


def _store(tmp_path: Path) -> ErpStore:
    return ErpStore({"data_hub": str(tmp_path)})


def _settle() -> None:
    # 缓存只收「已稳定」的库（mtime 距今 > 50ms），测试里等一下才能验证命中路径
    time.sleep(erp_store._SETTING_CACHE_SETTLE_NS / 1e9 + 0.02)


def test_setting_write_is_visible_immediately(tmp_path: Path):
    s = _store(tmp_path)
    s.set_setting("k_speed", {"a": 1})
    _settle()
    assert s.get_setting("k_speed") == {"a": 1}
    assert s.get_setting("k_speed") == {"a": 1}  # 第二次走缓存
    s.set_setting("k_speed", {"a": 2})
    assert s.get_setting("k_speed") == {"a": 2}
    s.set_setting("k_speed", {"a": 3})
    assert s.get_setting("k_speed") == {"a": 3}


def test_setting_default_and_missing(tmp_path: Path):
    s = _store(tmp_path)
    _settle()
    assert s.get_setting("nope_speed", "dflt") == "dflt"
    assert s.get_setting("nope_speed", "dflt") == "dflt"
    s.set_setting("nope_speed", [1])
    assert s.get_setting("nope_speed", "dflt") == [1]


def test_setting_other_connection_write_invalidates(tmp_path: Path):
    s = _store(tmp_path)
    s.set_setting("k_other", {"v": 1})
    _settle()
    assert s.get_setting("k_other") == {"v": 1}
    assert s.get_setting("k_other") == {"v": 1}
    # 模拟别的进程（同步脚本 / 备份还原）直接写库
    con = sqlite3.connect(str(s.path))
    con.execute("UPDATE erp_settings SET value=? WHERE key=?", ('{"v": 2}', "k_other"))
    con.commit()
    con.close()
    assert s.get_setting("k_other") == {"v": 2}


def test_setting_returned_object_does_not_pollute_cache(tmp_path: Path):
    s = _store(tmp_path)
    s.set_setting("k_mut", {"list": [1, 2]})
    _settle()
    a = s.get_setting("k_mut")
    a["list"].append(99)
    assert s.get_setting("k_mut") == {"list": [1, 2]}


def test_setting_readonly_shares_parsed_object_and_refreshes(tmp_path: Path):
    s = _store(tmp_path)
    s.set_setting("k_ro", [{"name": "x"}])
    _settle()
    first = s.get_setting_readonly("k_ro")
    assert first == [{"name": "x"}]
    assert s.get_setting_readonly("k_ro") is first
    s.set_setting("k_ro", [{"name": "y"}])
    assert s.get_setting_readonly("k_ro") == [{"name": "y"}]


def test_read_web_file_caches_gzip_and_refreshes_on_change(tmp_path: Path):
    f = tmp_path / "a.js"
    f.write_text("console.log(1)", encoding="utf-8")
    data, gz = read_web_file(f, compress=True)
    assert gz and gzip.decompress(data) == b"console.log(1)"
    again, _ = read_web_file(f, compress=True)
    assert again is data
    raw, gz2 = read_web_file(f, compress=False)
    assert raw == b"console.log(1)" and not gz2
    f.write_text("console.log(22222)", encoding="utf-8")
    new, _ = read_web_file(f, compress=True)
    assert gzip.decompress(new) == b"console.log(22222)"
