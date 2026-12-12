"""新版网页端 /web/ 静态挂载：路径解析（纯函数）+ 真起一个 HTTP 服务验证不影响旧路由。"""
from __future__ import annotations

import gzip
import http.client
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from zezong import seal_mobile_server as srv
from zezong.web_mount import resolve_web_request, web_enabled


@pytest.fixture()
def dist(tmp_path: Path) -> Path:
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><title>新版</title><script src=/web/assets/app-abc123.js></script>", encoding="utf-8")
    (d / "assets" / "app-abc123.js").write_text("console.log('hi')", encoding="utf-8")
    (d / "assets" / "app-abc123.css").write_text("body{margin:0}", encoding="utf-8")
    (d / "assets" / "logo-1.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    (d / "favicon.ico").write_bytes(b"ico")
    (d / ".secret").write_text("nope", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("OUTSIDE", encoding="utf-8")
    return d


# ───────── 纯函数 ─────────

def test_not_web_path_or_no_dist_is_none(dist: Path, tmp_path: Path):
    assert resolve_web_request("/", dist) is None
    assert resolve_web_request("/static/x.js", dist) is None
    assert resolve_web_request("/webx/a", dist) is None
    assert resolve_web_request("/web", dist) is None  # 无斜杠仍归旧壳别名
    assert resolve_web_request("/web/", tmp_path / "empty") is None
    assert web_enabled(dist) and not web_enabled(tmp_path / "empty")


def test_index_and_spa_fallback_no_cache(dist: Path):
    for p in ("/web/", "/web/sales/orders", "/web/sales/orders/12", "/web/login", "/web/assets"):
        r = resolve_web_request(p, dist)
        assert r.status == 200 and r.file == dist / "index.html", p
        assert r.cache_control == "no-cache"
        assert r.content_type.startswith("text/html")


def test_assets_long_cache_and_types(dist: Path):
    js = resolve_web_request("/web/assets/app-abc123.js", dist)
    assert js.status == 200 and js.cache_control == "public, max-age=31536000, immutable"
    assert js.content_type.startswith("application/javascript") and js.compressible
    css = resolve_web_request("/web/assets/app-abc123.css", dist)
    assert css.content_type.startswith("text/css")
    png = resolve_web_request("/web/assets/logo-1.png", dist)
    assert png.content_type == "image/png" and not png.compressible
    ico = resolve_web_request("/web/favicon.ico", dist)  # assets 之外的文件不给长缓存
    assert ico.status == 200 and ico.cache_control == "no-cache"


def test_missing_file_with_extension_is_404_not_html(dist: Path):
    assert resolve_web_request("/web/assets/missing.js", dist).status == 404
    assert resolve_web_request("/web/nope.png", dist).status == 404


@pytest.mark.parametrize(
    "p",
    [
        "/web/../outside.txt",
        "/web/assets/../../outside.txt",
        "/web/%2e%2e/outside.txt",
        "/web/%2E%2E%2Foutside.txt",
        "/web/assets/%2e%2e/%2e%2e/outside.txt",
        "/web/..%5coutside.txt",
        "/web/assets\\..\\..\\outside.txt",
        "/web/%00",
        "/web/.secret",
        "/web/assets/.hidden/x",
        "/web//etc/passwd",
    ],
)
def test_traversal_and_hidden_never_leak(dist: Path, p: str):
    r = resolve_web_request(p, dist)
    assert r is not None
    # 要么 404，要么只会回退到 index.html（绝不是 outside.txt / .secret / 系统文件）
    assert r.status == 404 or r.file == dist / "index.html"
    if r.file is not None:
        assert r.file.read_text(encoding="utf-8").startswith("<!doctype")


def test_symlink_escape_blocked(dist: Path, tmp_path: Path):
    (dist / "assets" / "link.txt").symlink_to(tmp_path / "outside.txt")
    assert resolve_web_request("/web/assets/link.txt", dist).status == 404


# ───────── 真起服务：旧路由不受影响 ─────────

@pytest.fixture()
def server(dist: Path, monkeypatch):
    monkeypatch.setenv("ZZERP_WEB_DIST", str(dist))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.SealMobileHandler)
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    yield httpd.server_address[1]
    httpd.shutdown()


def _get(port: int, path: str, method: str = "GET", headers: dict | None = None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, headers=headers or {})  # http.client 不改写路径，可原样发 ..
    r = c.getresponse()
    body = r.read()
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, body)
    c.close()
    return out


def test_http_web_routes(server: int):
    st, h, body = _get(server, "/web/")
    assert st == 200 and h["cache-control"] == "no-cache" and "新版".encode() in body
    st, h, body = _get(server, "/web/sales/orders/12")
    assert st == 200 and "新版".encode() in body
    st, h, body = _get(server, "/web/assets/app-abc123.js")
    assert st == 200 and "immutable" in h["cache-control"] and h["content-type"].startswith("application/javascript")
    assert body == b"console.log('hi')"
    st, h, body = _get(server, "/web/assets/app-abc123.js", headers={"Accept-Encoding": "gzip"})
    assert h.get("content-encoding") == "gzip" and gzip.decompress(body) == b"console.log('hi')"
    assert _get(server, "/web/assets/none.js")[0] == 404
    st, h, body = _get(server, "/web/assets/app-abc123.js", "HEAD")
    assert st == 200 and body == b"" and int(h["content-length"]) > 0
    st, h, body = _get(server, "/web/", "HEAD")
    assert st == 200 and body == b""


def test_http_traversal_over_the_wire(server: int):
    for p in ("/web/../outside.txt", "/web/%2e%2e/outside.txt", "/web/assets/../../outside.txt", "/web/..%5coutside.txt"):
        st, _h, body = _get(server, p)
        assert b"OUTSIDE" not in body, p
        assert st in (200, 404)
        if st == 200:
            assert "新版".encode() in body  # 只会回退到 index.html
    assert _get(server, "/web/.secret")[0] == 404


def test_http_legacy_routes_unchanged(server: int):
    st, h, body = _get(server, "/")
    assert st == 200 and "新版".encode() not in body and b"gjp_web" in body
    st, h, body = _get(server, "/web")  # 无斜杠仍是旧壳别名
    assert st == 200 and b"gjp_web" in body
    st, h, body = _get(server, "/static/tokens.css")
    assert st == 200 and b"--zz-primary" in body and h["content-type"].startswith("text/css")
    st, h, body = _get(server, "/api/health")
    assert st == 200 and b'"ok": true' in body
    assert _get(server, "/static/../seal_mobile_server.py")[0] == 404
    assert _get(server, "/nope")[0] in (404, 200)  # 原有兜底行为不变（不因新增挂载而 500）


def test_without_dist_web_slash_falls_back_to_legacy(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ZZERP_WEB_DIST", str(tmp_path / "missing"))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.SealMobileHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        st, _h, body = _get(httpd.server_address[1], "/web/")
        assert st == 200 and b"gjp_web" in body  # 与改动前一致：旧壳别名
    finally:
        httpd.shutdown()
