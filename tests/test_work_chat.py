"""沟通（今日汇报 + 同事私信）：权限 / 可见范围 / 图片校验 / 未读 / 落库 / HTTP 鉴权。"""
from __future__ import annotations

import base64
import json
import sqlite3
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from zezong import access, seal_mobile_server as srv, work_chat as wc
from zezong.session_store import SessionStore

# 真实名册里的人：销售部 / 销售部 / 财务部 / 总经理（高管，全可见）
SALES_A = "贺青山"
SALES_B = "刘毅"
FIN = "裴甜甜"
BOSS = "陈犇"
USERS = [SALES_A, SALES_B, FIN, BOSS]

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode()
JPG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"\x00" * 32).decode()


@pytest.fixture(autouse=True)
def roster(monkeypatch):
    choices = [{"name": n, "account": n, "label": n, "value": n} for n in USERS + ["AI·Cursor", "Local·qwen"]]
    monkeypatch.setattr(access, "login_choices", lambda force_refresh=False: choices)
    monkeypatch.setattr(access, "known_users", lambda: sorted(c["name"] for c in choices))


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    return {"data_hub": str(tmp_path)}


def err(fn, *a, **k) -> wc.ChatError:
    with pytest.raises(wc.ChatError) as ei:
        fn(*a, **k)
    return ei.value


# ───────── 今日汇报 ─────────


def test_report_post_and_list_today(cfg):
    out = wc.post_report(cfg, SALES_A, {"text": "今天跟进 3 个客户", "images": [{"data_b64": PNG}]})
    msg = out["message"]
    assert msg["mine"] is True and msg["report_date"] == wc.today_cn() and msg["scope"] == "all"
    assert len(msg["images"]) == 1 and msg["images"][0]["url"].startswith("/api/chat/image/")
    got = wc.list_reports(cfg, SALES_B, {})
    assert [m["text"] for m in got["messages"]] == ["今天跟进 3 个客户"]
    assert got["messages"][0]["mine"] is False and got["reporters"] == 1 and got["mine_posted"] is False


def test_report_requires_text_or_image_and_limits(cfg):
    assert err(wc.post_report, cfg, SALES_A, {"text": "  "}).status == 400
    assert err(wc.post_report, cfg, SALES_A, {"text": "x" * (wc.MAX_TEXT + 1)}).status == 400
    assert err(wc.post_report, cfg, SALES_A, {"text": "a", "scope": "evil"}).status == 400
    assert err(wc.post_report, cfg, SALES_A, {"text": "a", "date": "2999-01-01"}).status == 400
    assert err(wc.post_report, cfg, SALES_A, {"text": "a", "date": "bad"}).status == 400
    too_many = [{"data_b64": PNG}] * (wc.MAX_IMAGES + 1)
    assert err(wc.post_report, cfg, SALES_A, {"text": "a", "images": too_many}).status == 400


def test_report_dept_scope_visibility(cfg):
    wc.post_report(cfg, SALES_A, {"text": "销售内部", "scope": "dept"})
    wc.post_report(cfg, SALES_A, {"text": "全员可见", "scope": "all"})
    texts = lambda u: [m["text"] for m in wc.list_reports(cfg, u, {})["messages"]]  # noqa: E731
    assert texts(SALES_A) == ["销售内部", "全员可见"]  # 本人
    assert texts(SALES_B) == ["销售内部", "全员可见"]  # 同部门
    assert texts(FIN) == ["全员可见"]  # 别的部门看不到
    assert texts(BOSS) == ["销售内部", "全员可见"]  # 高管全可见


def test_report_dept_scope_image_blocked_for_other_dept(cfg):
    m = wc.post_report(cfg, SALES_A, {"text": "x", "scope": "dept", "images": [{"data_b64": PNG}]})["message"]
    iid = m["images"][0]["id"]
    assert wc.load_image(cfg, SALES_B, iid)[1] == "image/png"
    assert err(wc.load_image, cfg, FIN, iid).status == 403


def test_report_by_date_and_after(cfg):
    a = wc.post_report(cfg, SALES_A, {"text": "昨天的", "date": "2026-01-02"})["message"]
    wc.post_report(cfg, SALES_A, {"text": "今天的"})
    assert [m["text"] for m in wc.list_reports(cfg, FIN, {"date": ["2026-01-02"]})["messages"]] == ["昨天的"]
    assert wc.list_reports(cfg, FIN, {"date": ["2026-01-02"], "after": [str(a["id"])]})["messages"] == []
    assert err(wc.list_reports, cfg, FIN, {"date": ["nope"]}).status == 400


# ───────── 私信 ─────────


def test_dm_roundtrip_and_privacy(cfg):
    wc.send_dm(cfg, SALES_A, {"to": SALES_B, "text": "你好"})
    wc.send_dm(cfg, SALES_B, {"to": SALES_A, "text": "收到", "images": [{"data_b64": JPG}]})
    got = wc.list_dm(cfg, SALES_A, {"peer": [SALES_B]})
    assert [(m["text"], m["mine"]) for m in got["messages"]] == [("你好", True), ("收到", False)]
    assert got["messages"][1]["images"][0]["mime"] == "image/jpeg"
    # 第三人（连高管）也看不到别人的私信
    assert wc.list_dm(cfg, FIN, {"peer": [SALES_A]})["messages"] == []
    assert wc.list_dm(cfg, BOSS, {"peer": [SALES_A]})["messages"] == []
    iid = got["messages"][1]["images"][0]["id"]
    assert wc.load_image(cfg, SALES_A, iid)[1] == "image/jpeg"
    assert err(wc.load_image, cfg, FIN, iid).status == 403
    assert err(wc.load_image, cfg, BOSS, iid).status == 403


def test_dm_validation(cfg):
    assert err(wc.send_dm, cfg, SALES_A, {"to": SALES_A, "text": "自言自语"}).status == 400
    assert err(wc.send_dm, cfg, SALES_A, {"to": "不存在的人", "text": "hi"}).status == 404
    assert err(wc.send_dm, cfg, SALES_A, {"to": "", "text": "hi"}).status == 400
    assert err(wc.send_dm, cfg, SALES_A, {"to": SALES_B, "text": ""}).status == 400
    assert err(wc.list_dm, cfg, SALES_A, {"peer": ["不存在的人"]}).status == 404


def test_dm_after_and_paging(cfg):
    ids = [wc.send_dm(cfg, SALES_A, {"to": SALES_B, "text": f"m{i}"})["message"]["id"] for i in range(5)]
    assert [m["text"] for m in wc.list_dm(cfg, SALES_B, {"peer": [SALES_A], "after": [str(ids[2])]})["messages"]] == ["m3", "m4"]
    last2 = wc.list_dm(cfg, SALES_B, {"peer": [SALES_A], "limit": ["2"]})
    assert [m["text"] for m in last2["messages"]] == ["m3", "m4"] and last2["has_more"] is True
    older = wc.list_dm(cfg, SALES_B, {"peer": [SALES_A], "before": [str(ids[3])], "limit": ["2"]})
    assert [m["text"] for m in older["messages"]] == ["m1", "m2"]


# ───────── 图片校验 ─────────


def test_image_validation(cfg):
    bad_type = base64.b64encode(b"<html>not an image</html>").decode()
    assert err(wc.send_dm, cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": bad_type}]}).status == 400
    assert err(wc.send_dm, cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": "!!!"}]}).status == 400
    big = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * wc.MAX_IMAGE_BYTES).decode()
    assert err(wc.send_dm, cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": big}]}).status == 400
    ok = wc.send_dm(cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": "data:image/png;base64," + PNG}]})
    assert ok["message"]["text"] == "" and len(ok["message"]["images"]) == 1
    assert err(wc.load_image, cfg, SALES_A, 99999).status == 404


def test_image_path_cannot_escape(cfg):
    m = wc.send_dm(cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": PNG}]})["message"]
    with sqlite3.connect(str(wc.chat_db_path(cfg))) as con:
        con.execute("UPDATE chat_images SET rel_path='../../zezong_chat.db' WHERE id=?", (m["images"][0]["id"],))
    assert err(wc.load_image, cfg, SALES_A, m["images"][0]["id"]).status == 404


# ───────── 未读 / 联系人 ─────────


def test_unread_and_contacts(cfg):
    wc.send_dm(cfg, SALES_A, {"to": SALES_B, "text": "一"})
    wc.send_dm(cfg, SALES_A, {"to": SALES_B, "text": "二"})
    wc.post_report(cfg, SALES_A, {"text": "汇报"})
    assert wc.unread_summary(cfg, SALES_B) == {"ok": True, "report": 1, "dm": 2, "total": 3}
    assert wc.unread_summary(cfg, SALES_A)["total"] == 0  # 自己发的不算未读
    c = wc.list_contacts(cfg, SALES_B)
    names = [x["name"] for x in c["contacts"]]
    assert SALES_B not in names and "AI·Cursor" not in names and "Local·qwen" not in names
    a = next(x for x in c["contacts"] if x["name"] == SALES_A)
    assert a["unread"] == 2 and a["last_text"] == "二" and a["last_mine"] is False
    assert names[0] == SALES_A  # 有会话的排最前
    assert c["report"]["unread"] == 1 and c["report"]["reporters"] == 1
    wc.list_dm(cfg, SALES_B, {"peer": [SALES_A]})  # 打开会话 = 已读
    wc.list_reports(cfg, SALES_B, {})
    assert wc.unread_summary(cfg, SALES_B)["total"] == 0


def test_unread_dept_scope_not_counted_for_other_dept(cfg):
    wc.post_report(cfg, SALES_A, {"text": "内部", "scope": "dept"})
    assert wc.unread_summary(cfg, FIN)["report"] == 0
    assert wc.unread_summary(cfg, SALES_B)["report"] == 1


def test_image_only_preview(cfg):
    wc.send_dm(cfg, SALES_A, {"to": SALES_B, "images": [{"data_b64": PNG}]})
    a = next(x for x in wc.list_contacts(cfg, SALES_B)["contacts"] if x["name"] == SALES_A)
    assert a["last_text"] == "[图片]"


# ───────── 落库：chat 库独立文件、重开仍在 ─────────


def test_persisted_in_separate_sqlite(cfg):
    wc.send_dm(cfg, SALES_A, {"to": SALES_B, "text": "沉淀"})
    p = wc.chat_db_path(cfg)
    assert p.name == "zezong_chat.db" and p.parent.name == "_系统"
    wc._READY.clear()  # noqa: SLF001  模拟进程重启
    assert [m["text"] for m in wc.list_dm(cfg, SALES_B, {"peer": [SALES_A]})["messages"]] == ["沉淀"]
    assert not (p.parent / "zezong_erp.db").exists()  # 没有碰 ERP 库


# ───────── HTTP：鉴权 / 状态码 ─────────


@pytest.fixture()
def server(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(srv, "_cfg", lambda: cfg)
    monkeypatch.setattr(srv.SealMobileHandler, "sessions", SessionStore(path=tmp_path / "s.json"))
    srv.SealMobileHandler.sessions["tok-a"] = SALES_A
    srv.SealMobileHandler.sessions["tok-b"] = SALES_B
    srv.SealMobileHandler.sessions["tok-f"] = FIN
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.SealMobileHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def call(base: str, method: str, path: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    if token:
        req.add_header("X-Zezong-Token", token)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def jcall(*a, **k):
    st, _, raw = call(*a, **k)
    return st, json.loads(raw)


def test_http_requires_login(server):
    for m, p in [("GET", "/api/chat/contacts"), ("GET", "/api/chat/unread"), ("GET", "/api/chat/reports"), ("GET", "/api/chat/dm?peer=x"), ("GET", "/api/chat/image/1")]:
        assert jcall(server, m, p)[0] == 401, p
    assert jcall(server, "POST", "/api/chat/dm", body={"to": SALES_B, "text": "x"})[0] == 401
    assert jcall(server, "POST", "/api/chat/report", body={"text": "x"})[0] == 401
    assert jcall(server, "GET", "/api/chat/unread", token="bad")[0] == 401


def test_http_roundtrip_and_image_with_query_token(server):
    st, j = jcall(server, "POST", "/api/chat/dm", "tok-a", {"to": SALES_B, "text": "http 你好", "images": [{"data_b64": PNG}]})
    assert st == 200 and j["ok"] and j["message"]["text"] == "http 你好"
    st, j = jcall(server, "GET", "/api/chat/dm?peer=" + urllib.request.quote(SALES_A), "tok-b")
    assert st == 200 and [m["text"] for m in j["messages"]] == ["http 你好"]
    url = j["messages"][0]["images"][0]["url"]
    st, headers, raw = call(server, "GET", url + "?token=tok-b")
    assert st == 200 and headers["Content-Type"] == "image/png" and raw.startswith(b"\x89PNG")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert call(server, "GET", url)[0] == 401
    assert call(server, "GET", url + "?token=tok-f")[0] == 403  # 第三人
    assert jcall(server, "POST", "/api/chat/dm", "tok-a", {"to": SALES_A, "text": "x"})[0] == 400
    assert jcall(server, "POST", "/api/chat/nope", "tok-a", {})[0] == 404
    assert jcall(server, "GET", "/api/chat/nope", "tok-a")[0] == 404


def test_http_report_and_unread_badge(server):
    st, j = jcall(server, "POST", "/api/chat/report", "tok-a", {"text": "汇报一条", "scope": "dept"})
    assert st == 200
    assert jcall(server, "GET", "/api/chat/unread", "tok-b")[1]["report"] == 1
    assert jcall(server, "GET", "/api/chat/unread", "tok-f")[1]["report"] == 0
    st, j = jcall(server, "GET", "/api/chat/reports", "tok-b")
    assert st == 200 and j["date"] == wc.today_cn() and len(j["messages"]) == 1
    assert jcall(server, "GET", "/api/chat/unread", "tok-b")[1]["report"] == 0
