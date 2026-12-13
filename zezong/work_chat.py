"""沟通：今日工作汇报频道 + 同事私信（文字 + 图片），消息沉淀进泽众库。

只写泽众自己的 SQLite（资料库 `_系统/zezong_chat.db`，图片落 `_系统/zezong_chat_files/`），不碰管家婆。
刻意不放进 zezong_erp.db：推库三件套（`push_zzerp_db_vps.sh`）只覆盖 zezong_erp.db 等三个文件，聊天库不会被它冲掉。
鉴权沿用登录会话（调用方传入已登录用户名）；本模块不处理密码。
"""
from __future__ import annotations

import base64
import binascii
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

MAX_TEXT = 4000
MAX_IMAGES = 6
MAX_IMAGE_BYTES = 6 * 1024 * 1024
PAGE_LIMIT = 100
UNREAD_SCAN = 500
SCOPES = ("all", "dept")

_CST = timezone(timedelta(hours=8))

SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  sender TEXT NOT NULL,
  receiver TEXT NOT NULL DEFAULT '',
  conv TEXT NOT NULL,
  report_date TEXT NOT NULL DEFAULT '',
  scope TEXT NOT NULL DEFAULT 'all',
  depts TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_conv ON chat_messages(conv, id);
CREATE INDEX IF NOT EXISTS idx_chat_report_date ON chat_messages(kind, report_date, id);

CREATE TABLE IF NOT EXISTS chat_images (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  rel_path TEXT NOT NULL,
  mime TEXT NOT NULL,
  size INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_chat_images_msg ON chat_images(message_id);

CREATE TABLE IF NOT EXISTS chat_reads (
  user TEXT NOT NULL,
  conv TEXT NOT NULL,
  last_id INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user, conv)
);
"""

REPORT_CONV = "report"


class ChatError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def today_cn() -> str:
    return datetime.now(_CST).date().isoformat()


def _now_s() -> str:
    return datetime.now(_CST).strftime("%Y-%m-%d %H:%M:%S")


def sys_dir(cfg: dict[str, Any] | None) -> Path:
    hub = Path((cfg or {}).get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    d = hub / "_系统"
    d.mkdir(parents=True, exist_ok=True)
    return d


def chat_db_path(cfg: dict[str, Any] | None) -> Path:
    return sys_dir(cfg) / "zezong_chat.db"


def files_dir(cfg: dict[str, Any] | None) -> Path:
    d = sys_dir(cfg) / "zezong_chat_files"
    d.mkdir(parents=True, exist_ok=True)
    return d


_READY: set[str] = set()


@contextmanager
def _conn(cfg: dict[str, Any] | None) -> Iterator[sqlite3.Connection]:
    path = chat_db_path(cfg)
    con = sqlite3.connect(str(path), timeout=15)
    con.row_factory = sqlite3.Row
    try:
        key = str(path)
        if key not in _READY:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(SCHEMA)
            con.commit()
            _READY.add(key)
        yield con
        con.commit()
    finally:
        con.close()


def conv_key(a: str, b: str) -> str:
    x, y = sorted([a, b])
    return f"dm:{x}|{y}"


def _depts(user: str) -> list[str]:
    from .access import depts_of

    return depts_of(user)


def _is_all_seeing(user: str) -> bool:
    from .access import is_audit_admin, is_exec

    return bool(is_exec(user) or is_audit_admin(user))


def _can_see_report(row: sqlite3.Row | dict[str, Any], viewer: str, viewer_depts: set[str], all_seeing: bool) -> bool:
    if row["sender"] == viewer or row["scope"] == "all" or all_seeing:
        return True
    owner = {d for d in str(row["depts"] or "").split("|") if d}
    return bool(owner & viewer_depts)


def _clean_text(v: Any) -> str:
    s = str(v or "").replace("\r\n", "\n").strip()
    if len(s) > MAX_TEXT:
        raise ChatError(400, f"内容太长（最多 {MAX_TEXT} 字）")
    return s


_SIGS: list[tuple[bytes, str, str]] = [
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
]


def sniff_image(raw: bytes) -> tuple[str, str] | None:
    """按文件头判断图片类型（不信任前端声明的 mime）。"""
    for sig, mime, ext in _SIGS:
        if raw.startswith(sig):
            return mime, ext
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


def _decode_images(items: Any) -> list[tuple[bytes, str, str]]:
    if items in (None, "", []):
        return []
    if not isinstance(items, list):
        raise ChatError(400, "图片格式不对")
    if len(items) > MAX_IMAGES:
        raise ChatError(400, f"一次最多 {MAX_IMAGES} 张图")
    out: list[tuple[bytes, str, str]] = []
    for it in items:
        b64 = it.get("data_b64") if isinstance(it, dict) else it
        b64 = str(b64 or "")
        if "," in b64[:80] and b64.lstrip().startswith("data:"):
            b64 = b64.split(",", 1)[1]
        try:
            raw = base64.b64decode(b64, validate=False)
        except (binascii.Error, ValueError):
            raise ChatError(400, "图片解码失败") from None
        if not raw:
            raise ChatError(400, "图片为空")
        if len(raw) > MAX_IMAGE_BYTES:
            raise ChatError(400, f"单张图片太大（限 {MAX_IMAGE_BYTES // 1024 // 1024}MB）")
        kind = sniff_image(raw)
        if not kind:
            raise ChatError(400, "只支持 JPG / PNG / GIF / WebP 图片")
        out.append((raw, kind[0], kind[1]))
    return out


def _store_images(cfg: dict[str, Any] | None, con: sqlite3.Connection, message_id: int, images: list[tuple[bytes, str, str]]) -> None:
    if not images:
        return
    sub = datetime.now(_CST).strftime("%Y%m")
    folder = files_dir(cfg) / sub
    folder.mkdir(parents=True, exist_ok=True)
    for raw, mime, ext in images:
        name = f"{uuid.uuid4().hex}.{ext}"
        (folder / name).write_bytes(raw)
        con.execute(
            "INSERT INTO chat_images(message_id, rel_path, mime, size) VALUES(?,?,?,?)",
            (message_id, f"{sub}/{name}", mime, len(raw)),
        )


def _images_of(con: sqlite3.Connection, ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = {}
    if not ids:
        return out
    marks = ",".join("?" * len(ids))
    for r in con.execute(f"SELECT id, message_id, mime, size FROM chat_images WHERE message_id IN ({marks}) ORDER BY id", ids):
        out.setdefault(int(r["message_id"]), []).append(
            {"id": int(r["id"]), "mime": r["mime"], "size": int(r["size"]), "url": f"/api/chat/image/{int(r['id'])}"}
        )
    return out


def _pack(con: sqlite3.Connection, rows: list[sqlite3.Row], viewer: str) -> list[dict[str, Any]]:
    imgs = _images_of(con, [int(r["id"]) for r in rows])
    return [
        {
            "id": int(r["id"]),
            "kind": r["kind"],
            "sender": r["sender"],
            "receiver": r["receiver"],
            "mine": r["sender"] == viewer,
            "report_date": r["report_date"],
            "scope": r["scope"],
            "text": r["body"],
            "images": imgs.get(int(r["id"]), []),
            "at": r["created_at"],
        }
        for r in rows
    ]


def _mark_read(con: sqlite3.Connection, user: str, conv: str, last_id: int) -> None:
    con.execute(
        "INSERT INTO chat_reads(user, conv, last_id) VALUES(?,?,?) "
        "ON CONFLICT(user, conv) DO UPDATE SET last_id=MAX(last_id, excluded.last_id)",
        (user, conv, int(last_id)),
    )


def _last_read(con: sqlite3.Connection, user: str, conv: str) -> int:
    r = con.execute("SELECT last_id FROM chat_reads WHERE user=? AND conv=?", (user, conv)).fetchone()
    return int(r["last_id"]) if r else 0


def _check_date(s: str) -> str:
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise ChatError(400, "日期格式不对") from None


def _valid_peer(user: str, peer: str) -> str:
    from .access import known_users

    peer = str(peer or "").strip()
    if not peer:
        raise ChatError(400, "请选择同事")
    if peer == user:
        raise ChatError(400, "不能给自己发消息")
    if peer not in known_users():
        raise ChatError(404, "找不到这位同事")
    return peer


# ───────────────────────── 今日汇报频道 ─────────────────────────


def post_report(cfg: dict[str, Any] | None, user: str, body: dict[str, Any]) -> dict[str, Any]:
    text = _clean_text(body.get("text"))
    images = _decode_images(body.get("images"))
    if not text and not images:
        raise ChatError(400, "请写点内容或附一张图")
    scope = str(body.get("scope") or "all")
    if scope not in SCOPES:
        raise ChatError(400, "可见范围不对")
    day = _check_date(str(body.get("date") or "").strip()) if body.get("date") else today_cn()
    if day > today_cn():
        raise ChatError(400, "不能提前汇报未来的日期")
    depts = "|" + "|".join(_depts(user)) + "|" if _depts(user) else ""
    with _conn(cfg) as con:
        cur = con.execute(
            "INSERT INTO chat_messages(kind, sender, conv, report_date, scope, depts, body, created_at) VALUES('report',?,?,?,?,?,?,?)",
            (user, REPORT_CONV, day, scope, depts, text, _now_s()),
        )
        mid = int(cur.lastrowid)
        _store_images(cfg, con, mid, images)
        _mark_read(con, user, REPORT_CONV, mid)
        row = con.execute("SELECT * FROM chat_messages WHERE id=?", (mid,)).fetchone()
        return {"ok": True, "message": _pack(con, [row], user)[0]}


def list_reports(cfg: dict[str, Any] | None, user: str, q: dict[str, list[str]]) -> dict[str, Any]:
    day = _check_date((q.get("date") or [""])[0]) if (q.get("date") or [""])[0] else today_cn()
    after = _int((q.get("after") or ["0"])[0])
    viewer_depts = set(_depts(user))
    seeing = _is_all_seeing(user)
    with _conn(cfg) as con:
        rows = con.execute(
            "SELECT * FROM chat_messages WHERE kind='report' AND report_date=? ORDER BY id", (day,)
        ).fetchall()
        visible = [r for r in rows if _can_see_report(r, user, viewer_depts, seeing)]
        reporters = len({r["sender"] for r in visible})
        mine = any(r["sender"] == user for r in visible)
        new = [r for r in visible if int(r["id"]) > after][-PAGE_LIMIT * 3 :]
        if new and day == today_cn():
            _mark_read(con, user, REPORT_CONV, int(new[-1]["id"]))
        return {
            "ok": True,
            "date": day,
            "today": today_cn(),
            "messages": _pack(con, new, user),
            "reporters": reporters,
            "mine_posted": mine,
            "user": user,
        }


def _report_unread(con: sqlite3.Connection, user: str) -> int:
    last = _last_read(con, user, REPORT_CONV)
    viewer_depts = set(_depts(user))
    seeing = _is_all_seeing(user)
    cutoff = (datetime.now(_CST).date() - timedelta(days=7)).isoformat()
    rows = con.execute(
        "SELECT * FROM chat_messages WHERE kind='report' AND id>? AND sender<>? AND report_date>=? ORDER BY id DESC LIMIT ?",
        (last, user, cutoff, UNREAD_SCAN),
    ).fetchall()
    return sum(1 for r in rows if _can_see_report(r, user, viewer_depts, seeing))


# ───────────────────────── 同事私信 ─────────────────────────


def send_dm(cfg: dict[str, Any] | None, user: str, body: dict[str, Any]) -> dict[str, Any]:
    peer = _valid_peer(user, str(body.get("to") or ""))
    text = _clean_text(body.get("text"))
    images = _decode_images(body.get("images"))
    if not text and not images:
        raise ChatError(400, "请写点内容或附一张图")
    conv = conv_key(user, peer)
    with _conn(cfg) as con:
        cur = con.execute(
            "INSERT INTO chat_messages(kind, sender, receiver, conv, body, created_at) VALUES('dm',?,?,?,?,?)",
            (user, peer, conv, text, _now_s()),
        )
        mid = int(cur.lastrowid)
        _store_images(cfg, con, mid, images)
        _mark_read(con, user, conv, mid)
        row = con.execute("SELECT * FROM chat_messages WHERE id=?", (mid,)).fetchone()
        return {"ok": True, "message": _pack(con, [row], user)[0]}


def list_dm(cfg: dict[str, Any] | None, user: str, q: dict[str, list[str]]) -> dict[str, Any]:
    peer = _valid_peer(user, (q.get("peer") or [""])[0])
    after = _int((q.get("after") or ["0"])[0])
    before = _int((q.get("before") or ["0"])[0])
    limit = max(1, min(_int((q.get("limit") or [str(PAGE_LIMIT)])[0]) or PAGE_LIMIT, 200))
    conv = conv_key(user, peer)
    with _conn(cfg) as con:
        if after:
            rows = con.execute("SELECT * FROM chat_messages WHERE conv=? AND id>? ORDER BY id LIMIT ?", (conv, after, limit)).fetchall()
        elif before:
            rows = con.execute(
                "SELECT * FROM (SELECT * FROM chat_messages WHERE conv=? AND id<? ORDER BY id DESC LIMIT ?) ORDER BY id",
                (conv, before, limit),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM (SELECT * FROM chat_messages WHERE conv=? ORDER BY id DESC LIMIT ?) ORDER BY id", (conv, limit)
            ).fetchall()
        if rows and not before:
            _mark_read(con, user, conv, int(rows[-1]["id"]))
        return {"ok": True, "peer": peer, "messages": _pack(con, rows, user), "has_more": len(rows) >= limit and not after, "user": user}


def list_contacts(cfg: dict[str, Any] | None, user: str) -> dict[str, Any]:
    """同事列表（登录名册，不含自己与 AI / Local 服务账号）+ 每人未读与最后一条消息预览。"""
    from .access import dept_display, login_choices

    names: list[str] = []
    for c in login_choices():
        n = str(c.get("name") or "").strip()
        if n and n != user and not n.startswith(("AI·", "Local·")) and n not in names:
            names.append(n)
    with _conn(cfg) as con:
        last_by_conv: dict[str, sqlite3.Row] = {}
        for r in con.execute(
            "SELECT m.* FROM chat_messages m JOIN (SELECT conv, MAX(id) mid FROM chat_messages WHERE kind='dm' AND (sender=? OR receiver=?) GROUP BY conv) x ON m.id=x.mid",
            (user, user),
        ):
            last_by_conv[r["conv"]] = r
        unread: dict[str, int] = {}
        for r in con.execute(
            "SELECT m.sender, COUNT(*) n FROM chat_messages m "
            "LEFT JOIN chat_reads rd ON rd.user=? AND rd.conv=m.conv "
            "WHERE m.kind='dm' AND m.receiver=? AND m.id>COALESCE(rd.last_id,0) GROUP BY m.sender",
            (user, user),
        ):
            unread[r["sender"]] = int(r["n"])
        out = []
        img_ids = [int(r["id"]) for r in last_by_conv.values()]
        has_img = set(_images_of(con, img_ids).keys())
        for n in names:
            last = last_by_conv.get(conv_key(user, n))
            preview = ""
            if last is not None:
                preview = (last["body"] or "").replace("\n", " ")[:40] or ("[图片]" if int(last["id"]) in has_img else "")
            out.append(
                {
                    "name": n,
                    "dept": dept_display(n),
                    "unread": unread.get(n, 0),
                    "last_text": preview,
                    "last_at": last["created_at"] if last is not None else "",
                    "last_mine": bool(last is not None and last["sender"] == user),
                }
            )
        out.sort(key=lambda x: x["name"])
        out.sort(key=lambda x: x["last_at"], reverse=True)
        rep = con.execute(
            "SELECT * FROM chat_messages WHERE kind='report' AND report_date=? ORDER BY id DESC", (today_cn(),)
        ).fetchall()
        viewer_depts = set(_depts(user))
        seeing = _is_all_seeing(user)
        vis = [r for r in rep if _can_see_report(r, user, viewer_depts, seeing)]
        report = {
            "unread": _report_unread(con, user),
            "reporters": len({r["sender"] for r in vis}),
            "last_text": (vis[0]["body"] or "[图片]").replace("\n", " ")[:40] if vis else "",
            "last_sender": vis[0]["sender"] if vis else "",
            "last_at": vis[0]["created_at"] if vis else "",
        }
    return {"ok": True, "user": user, "contacts": out, "report": report}


def unread_summary(cfg: dict[str, Any] | None, user: str) -> dict[str, Any]:
    with _conn(cfg) as con:
        dm = con.execute(
            "SELECT COUNT(*) n FROM chat_messages m LEFT JOIN chat_reads rd ON rd.user=? AND rd.conv=m.conv "
            "WHERE m.kind='dm' AND m.receiver=? AND m.id>COALESCE(rd.last_id,0)",
            (user, user),
        ).fetchone()["n"]
        rep = _report_unread(con, user)
    return {"ok": True, "report": rep, "dm": int(dm), "total": rep + int(dm)}


# ───────────────────────── 图片读取 ─────────────────────────


def load_image(cfg: dict[str, Any] | None, user: str, image_id: int) -> tuple[bytes, str]:
    with _conn(cfg) as con:
        im = con.execute("SELECT * FROM chat_images WHERE id=?", (int(image_id),)).fetchone()
        if im is None:
            raise ChatError(404, "图片不存在")
        msg = con.execute("SELECT * FROM chat_messages WHERE id=?", (int(im["message_id"]),)).fetchone()
        if msg is None:
            raise ChatError(404, "图片不存在")
        if msg["kind"] == "dm":
            if user not in (msg["sender"], msg["receiver"]):
                raise ChatError(403, "无权查看")
        elif not _can_see_report(msg, user, set(_depts(user)), _is_all_seeing(user)):
            raise ChatError(403, "无权查看")
        base = files_dir(cfg).resolve()
        path = (base / str(im["rel_path"])).resolve()
        try:
            path.relative_to(base)
        except ValueError:
            raise ChatError(404, "图片不存在") from None
        if not path.is_file():
            raise ChatError(404, "图片不存在")
        return path.read_bytes(), str(im["mime"])


# ───────────────────────── 路由入口 ─────────────────────────


def _int(v: Any) -> int:
    try:
        return max(0, int(str(v).strip() or 0))
    except ValueError:
        return 0


_IMG_PATH = re.compile(r"^/api/chat/image/(\d+)$")


def image_id_from_path(path: str) -> int | None:
    m = _IMG_PATH.match(path or "")
    return int(m.group(1)) if m else None


def handle_chat_get(path: str, q: dict[str, list[str]], cfg: dict[str, Any] | None, user: str) -> dict[str, Any]:
    p = (path or "").rstrip("/")
    if p == "/api/chat/contacts":
        return list_contacts(cfg, user)
    if p == "/api/chat/unread":
        return unread_summary(cfg, user)
    if p == "/api/chat/reports":
        return list_reports(cfg, user, q)
    if p == "/api/chat/dm":
        return list_dm(cfg, user, q)
    raise ChatError(404, "未知接口")


def handle_chat_post(path: str, body: dict[str, Any], cfg: dict[str, Any] | None, user: str) -> dict[str, Any]:
    p = (path or "").rstrip("/")
    if p == "/api/chat/report":
        return post_report(cfg, user, body)
    if p == "/api/chat/dm":
        return send_dm(cfg, user, body)
    raise ChatError(404, "未知接口")
