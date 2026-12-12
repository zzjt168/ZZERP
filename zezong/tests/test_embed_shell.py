"""新版壳内嵌旧版面板（/?embed=1#open=<菜单项 id>）：旧版端的约定不能被改丢。

新版侧栏（web/src/config/menu.js）把没重写的功能用 iframe 开到这个入口；
iframe 里不能出现旧版顶栏/侧栏/手机壳，也不能请求全屏（会盖住新版壳）。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "zezong" / "static" / "gjp_web.js"
CSS = ROOT / "zezong" / "static" / "gjp_web.css"
HTML = ROOT / "zezong" / "static" / "gjp_web.html"


def test_embed_class_set_before_first_paint():
    html = HTML.read_text(encoding="utf-8")
    head = html[: html.index("</head>")]
    assert "embed=1" in head and "zz-embed" in head


def test_embed_hides_legacy_chrome():
    css = CSS.read_text(encoding="utf-8")
    block = css[css.index("html.zz-embed .topbar") :]
    for sel in (".side", ".tabs", ".flyout", "#mobileTabbar", ".mobile-shell-panel"):
        assert f"html.zz-embed {sel}" in block
    assert "html.zz-embed:not(.zz-embed-ready) .content" in css


def test_embed_open_request_and_new_variant():
    js = JS.read_text(encoding="utf-8")
    assert "const IS_EMBED = /[?&]embed=1" in js
    assert "h.get('open')" in js and "h.get('new') === '1'" in js
    assert "openEmbedReq(embedOpen)" in js
    # +新增 与飞出层共用同一个入口，开单 / 新建客户 / 新建商品的行为不能分叉
    assert "openItemNew(it);" in js
    assert js.count("function openItemNew") == 1


def test_embed_never_requests_fullscreen_or_phone_shell():
    js = JS.read_text(encoding="utf-8")
    for fn in ("function tryPreferLandscapeOnLoad() {", "function applyOrientLockNative(mode) {"):
        i = js.index(fn)
        assert "if (IS_EMBED) return;" in js[i : i + 400], fn
    i = js.index("function isPhoneShell() {")
    assert "if (IS_EMBED) return false;" in js[i : i + 400]
