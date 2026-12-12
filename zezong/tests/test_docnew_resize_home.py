"""开单页勿被手机壳 resize 闪退回首页。

根因：soft keyboard / viewport resize → syncPhoneShell → switchMobileTab('home', true)
旧逻辑在 silent 分支无条件把 .panel.on 切回 home，开单明细区一聚焦就闪退。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "zezong" / "static" / "gjp_web.js"
HTML = ROOT / "zezong" / "static" / "gjp_web.html"


def test_switch_mobile_tab_keeps_biz_panel_when_silent():
    js = JS.read_text(encoding="utf-8")
    assert "keepBizPanel" in js
    assert "软键盘" in js or "resize" in js
    # silent 路径不得再无条件 toggle 全部 panel 到 home
    idx = js.index("const keepBizPanel")
    chunk = js[idx : idx + 900]
    assert "else if (!keepBizPanel)" in chunk
    assert "p.dataset.key === 'home'" in chunk


def test_open_new_doc_bumps_enter_gen():
    js = JS.read_text(encoding="utf-8")
    open_idx = js.index("async function openNewDoc")
    chunk = js[open_idx : open_idx + 500]
    assert "_enterGen += 1" in chunk


def test_flyout_add_uses_doc_type():
    js = JS.read_text(encoding="utf-8")
    assert "if (it.is_doc || it.doc_type)" in js


def test_static_cache_bust_docnew():
    html = HTML.read_text(encoding="utf-8")
    assert "gjp_web.js?v=20261212loginfix1" in html
    assert "gjp_web.css?v=20261212docnew1" in html
