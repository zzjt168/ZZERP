"""合同盖章「最近盖章 → 下载」：中文文件名（…_已盖章_….png）曾因 Content-Disposition 非 latin-1 直接断连，真起 HTTP 服务回归。"""
from __future__ import annotations

import http.client
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

import pytest

from zezong import seal_mobile_server as srv
from zezong.session_store import SessionStore

NAME = "tmppfr59lxk_已盖章_20261213_164630.png"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture()
def server(tmp_path: Path, monkeypatch):
    out = tmp_path / "已盖章"
    out.mkdir()
    (out / NAME).write_bytes(PNG)
    (out / "合同 A#1.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(srv, "output_dir", lambda cfg=None: out)
    monkeypatch.setattr(srv, "_cfg", lambda: {})
    store = SessionStore(path=tmp_path / "s.json")
    store["tok-ok"] = "测试"
    monkeypatch.setattr(srv.SealMobileHandler, "sessions", store)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.SealMobileHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def _get(port: int, path: str, headers: dict | None = None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    body = r.read()
    return r, body


def test_helpers_ascii_safe_and_encoded():
    cd = srv.content_disposition("attachment", NAME)
    cd.encode("latin-1")
    assert cd.startswith("attachment; filename=\"")
    assert "filename*=UTF-8''" + quote(NAME, safe="") in cd
    assert srv.download_path(NAME) == "/api/download/" + quote(NAME, safe="")
    assert "%23" in srv.download_path("合同 A#1.pdf") and "%20" in srv.download_path("合同 A#1.pdf")


def test_recent_returns_encoded_urls(server):
    r, body = _get(server, "/api/recent", {"X-Zezong-Token": "tok-ok"})
    assert r.status == 200
    files = json.loads(body)["files"]
    f = next(x for x in files if x["name"] == NAME)
    assert f["download_url"] == srv.download_path(NAME)
    assert f["view_url"] == srv.download_path(NAME) + "?inline=1"
    assert all(ord(ch) < 128 for ch in f["download_url"])


def test_download_chinese_name_via_token_query_is_attachment_png(server):
    url = srv.download_path(NAME) + "?token=tok-ok"
    r, body = _get(server, url)
    assert r.status == 200
    assert body == PNG
    assert r.getheader("Content-Type") == "image/png"
    cd = r.getheader("Content-Disposition")
    assert cd.startswith("attachment;")
    assert "filename*=UTF-8''" + quote(NAME, safe="") in cd
    assert unquote(cd.split("filename*=UTF-8''")[1]) == NAME
    assert r.getheader("Content-Length") == str(len(PNG))
    assert r.getheader("X-Content-Type-Options") == "nosniff"


def test_download_accepts_raw_chinese_path_and_header_token(server):
    c = http.client.HTTPConnection("127.0.0.1", server, timeout=5)
    c.request("GET", "/api/download/" + quote(NAME) , headers={"X-Zezong-Token": "tok-ok"})
    r = c.getresponse()
    assert r.status == 200 and r.read() == PNG


def test_inline_view_and_pdf_mime(server):
    r, _ = _get(server, srv.download_path(NAME) + "?inline=1&token=tok-ok")
    assert r.status == 200
    assert r.getheader("Content-Disposition").startswith("inline;")
    r, body = _get(server, srv.download_path("合同 A#1.pdf") + "?token=tok-ok")
    assert r.status == 200 and body.startswith(b"%PDF")
    assert r.getheader("Content-Type") == "application/pdf"


def test_download_requires_login_and_blocks_traversal(server):
    r, _ = _get(server, srv.download_path(NAME))
    assert r.status == 401
    r, _ = _get(server, srv.download_path(NAME) + "?token=bad")
    assert r.status == 401
    r, _ = _get(server, "/api/download/missing.png?token=tok-ok")
    assert r.status == 404
    r, _ = _get(server, "/api/download/..%2F..%2Fetc%2Fpasswd?token=tok-ok")
    assert r.status == 404
