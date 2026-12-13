"""泽众智管 · 手机端 HTTP 服务（本机，华为鸿蒙 WebView / 浏览器可用）。

用法：
  python -m zezong.seal_mobile_server
  adb reverse tcp:8765 tcp:8765   # 数据线时手机访问 127.0.0.1:8765

九宫格按登录人部门/权限过滤；合同盖章写 `_系统/印章/`；工作汇报写资料库「工作汇报/」。
"""
from __future__ import annotations

import base64
import datetime as _dt
import gzip
import json
import mimetypes
import re
import secrets
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse

from .auth_passwords import PasswordChangeError, change_own_password, passwords_enabled, verify_password
from .config import load_config
from .session_store import SessionStore
from .seal_stamp import (
    list_company_seals,
    list_seals,
    list_user_marks,
    normalize_placements,
    output_dir,
    render_doc_preview_png,
    resolve_seal_path,
    save_user_mark,
    stamp_image_file,
    stamp_image_with_placements,
    stamp_pdf_file,
    stamp_pdf_with_placements,
)
from .web_mount import read_web_file, resolve_web_request

HOST = "0.0.0.0"
PORT = 8765

HTML_PATH = Path(__file__).resolve().parent / "static" / "seal_mobile.html"
WEB_HTML_PATH = Path(__file__).resolve().parent / "static" / "gjp_web.html"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def load_index_html() -> str:
    """默认进网页端管家婆同款壳；手机旧壳走 /m。"""
    if WEB_HTML_PATH.exists():
        return WEB_HTML_PATH.read_text(encoding="utf-8")
    if HTML_PATH.exists():
        return HTML_PATH.read_text(encoding="utf-8")
    return "<h1>缺少 static/gjp_web.html</h1>"


def load_mobile_html() -> str:
    if HTML_PATH.exists():
        return HTML_PATH.read_text(encoding="utf-8")
    return "<h1>缺少 static/seal_mobile.html</h1>"


def _cfg() -> dict[str, Any]:
    return load_config()


def _reports_dir(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("reports_dir") or "/Users/admin/ai-hq/泽众人效管理系统/工作汇报")


def _require_module(user: str, module_id: str, cfg: dict[str, Any]) -> str | None:
    """返回错误文案；None 表示通过。"""
    from .access import can_view_module

    if not can_view_module(user, module_id, cfg):
        return "你的岗位暂无此模块权限"
    return None


def content_disposition(disp: str, name: str) -> str:
    """响应头只能 latin-1：中文文件名用 RFC 5987 filename*，另给纯 ASCII 兜底 filename（老 WebView）。"""
    ext = Path(name).suffix
    ascii_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._") or "file"
    ascii_ext = re.sub(r"[^A-Za-z0-9.]", "", ext)
    return f"{disp}; filename=\"{ascii_stem}{ascii_ext}\"; filename*=UTF-8''{quote(name, safe='')}"


def download_path(name: str) -> str:
    """下载链路径：文件名含中文/空格/#/? 时必须编码，否则部分 WebView 不识别。"""
    return f"/api/download/{quote(name, safe='')}"


class SealMobileHandler(BaseHTTPRequestHandler):
    server_version = "ZezongZhiguan/1.0"
    # token -> user：滑动续期（空闲 7 天）+ 落盘，重启不掉线，见 session_store.py
    sessions = SessionStore()

    def log_message(self, fmt: str, *args: Any) -> None:  # quieter
        print("[zezong-mobile]", fmt % args)

    def _json(self, code: int, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        # 大列表（如销售订单 2000 行 ≈2.2MB）压缩后 ≈1/9，慢网（手机 / 隧道）首屏不再卡在「合计 0 张」
        if len(raw) >= 4096 and self._should_gzip():
            raw = gzip.compress(raw, compresslevel=5)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Zezong-Token")
        self.end_headers()
        self.wfile.write(raw)

    def _html(self, html: str, code: int = 200) -> None:
        raw = html.encode("utf-8")
        self.send_response(int(code) or 200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        if self._should_gzip():
            raw = gzip.compress(raw)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def _should_gzip(self) -> bool:
        ae = self.headers.get("Accept-Encoding", "")
        return "gzip" in ae

    def _send_file(self, data: bytes, content_type: str, cache_control: str = "no-cache") -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        if self._should_gzip():
            data = gzip.compress(data)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            return {}

    def _user(self) -> str | None:
        tok = self.headers.get("X-Zezong-Token") or ""
        return self.sessions.get(tok)

    def _user_qs(self, qs: dict[str, list[str]] | None = None) -> str | None:
        """登录用户：请求头，或 ?token=（<a>/<img> 无法带自定义头）。"""
        u = self._user()
        if u:
            return u
        if qs is None:
            return None
        tok = (qs.get("token") or [""])[0] or ""
        return self.sessions.get(tok) if tok else None

    def _stamp_output_path(self, name: str) -> Path | None:
        # 浏览器下载链常带 %E5%B7%B2… 编码，需还原成「已盖章」等真实文件名
        name = Path(unquote(str(name or ""))).name
        if (not name) or name.startswith(".") or ".." in name:
            return None
        path = (output_dir(_cfg()) / name).resolve()
        try:
            path.relative_to(output_dir(_cfg()).resolve())
        except ValueError:
            return None
        return path

    def _serve_web(self, path: str, *, head: bool = False) -> bool:
        """新版网页端 /web/…（web/dist）。没构建产物或不是 /web/ 路径返回 False，走原有逻辑。"""
        res = resolve_web_request(path)
        if res is None:
            return False
        if res.status != 200 or res.file is None:
            self._json(404, {"ok": False, "error": "not found"})
            return True
        try:
            data, gzipped = read_web_file(res.file, compress=bool(res.compressible and self._should_gzip()))
        except OSError:
            self._json(404, {"ok": False, "error": "not found"})
            return True
        self.send_response(200)
        self.send_header("Content-Type", res.content_type)
        if gzipped:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", res.cache_control)
        self.end_headers()
        if not head:
            self.wfile.write(data)
        return True

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Zezong-Token")
        self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        """Uptime / tunnel probes often use HEAD; default BaseHTTP handler returns 501."""
        u = urlparse(self.path)
        path = u.path or "/"
        if self._serve_web(path, head=True):
            return
        if path in {"/", "/index.html", "/web", "/web/", "/ai", "/ai/", "/zh", "/zh/"} or path.startswith(
            "/api/"
        ) or path.startswith("/static/"):
            self.send_response(200)
            if path.startswith("/api/"):
                ctype = "application/json; charset=utf-8"
            elif path.startswith("/static/") and path.endswith(".js"):
                ctype = "application/javascript; charset=utf-8"
            elif path.startswith("/static/") and path.endswith(".css"):
                ctype = "text/css; charset=utf-8"
            else:
                ctype = "text/html; charset=utf-8"
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.end_headers()
            return
        self.send_error(404, "Not Found")

    def _chat_get(self, u: Any) -> None:
        """沟通（今日汇报 + 同事私信）：只读泽众自己的 chat 库。图片 <img> 带不了请求头，允许 ?token=。"""
        from .work_chat import ChatError, handle_chat_get, image_id_from_path, load_image

        q = parse_qs(u.query or "")
        user = self._user_qs(q)
        if not user:
            self._json(401, {"ok": False, "error": "请先登录"})
            return
        try:
            img_id = image_id_from_path(u.path)
            if img_id is not None:
                data, ctype = load_image(_cfg(), user, img_id)
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(data)
                return
            self._json(200, handle_chat_get(u.path, q, _cfg(), user))
        except ChatError as e:
            self._json(e.status, {"ok": False, "error": e.message})
        except Exception as e:  # noqa: BLE001
            self._json(500, {"ok": False, "error": f"沟通接口异常：{e}"})

    def _chat_post(self, u: Any, body: dict[str, Any]) -> None:
        from .work_chat import ChatError, handle_chat_post

        user = self._user()
        if not user:
            self._json(401, {"ok": False, "error": "请先登录"})
            return
        try:
            self._json(200, handle_chat_post(u.path, body if isinstance(body, dict) else {}, _cfg(), user))
        except ChatError as e:
            self._json(e.status, {"ok": False, "error": e.message})
        except Exception as e:  # noqa: BLE001
            self._json(500, {"ok": False, "error": f"沟通接口异常：{e}"})

    def do_GET(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        if self._serve_web(u.path):
            return
        if u.path in {"/", "/index.html", "/web", "/web/", "/ai", "/ai/", "/zh", "/zh/"}:
            self._html(load_index_html())
            return
        # PWA Service Worker：必须挂在站点根，scope=/
        if u.path == "/sw.js":
            path = STATIC_DIR / "sw.js"
            if not path.is_file():
                self._json(404, {"ok": False, "error": "sw missing"})
                return
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            if self._should_gzip():
                data = gzip.compress(data)
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Service-Worker-Allowed", "/")
            self.end_headers()
            self.wfile.write(data)
            return
        # 单据分享只读页（无需登录 · 对齐管家婆 nwx share）
        if u.path.startswith("/share/"):
            token = unquote(u.path[len("/share/") :].strip("/").split("/")[0])
            try:
                from .doc_share import get_share, share_page_html
                from .erp_store import ErpStore

                share = get_share(ErpStore(_cfg()), token)
                if not share:
                    self._html("<h1>分享链接无效或已失效</h1>", code=404)
                    return
                self._html(share_page_html(share))
            except Exception as e:  # noqa: BLE001
                self._html(f"<h1>分享页异常</h1><p>{e}</p>", code=500)
            return
        if u.path.startswith("/api/share/"):
            token = unquote(u.path[len("/api/share/") :].strip("/").split("/")[0])
            try:
                from .doc_share import get_share
                from .erp_store import ErpStore

                share = get_share(ErpStore(_cfg()), token)
                if not share:
                    self._json(404, {"ok": False, "error": "分享链接无效或已失效"})
                    return
                self._json(200, {"ok": True, "share": share})
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": str(e)})
            return
        if u.path in {"/m", "/mobile", "/m/", "/seal", "/seal/"}:
            # /seal = 合同盖章独立 App 入口（同手机壳 + app=seal）
            self._html(load_mobile_html())
            return
        if u.path.startswith("/static/"):
            # 支持子目录：/static/seals/xiangyang_zelian.png（安卓预制章同步位）
            rel = unquote(u.path[len("/static/") :].lstrip("/"))
            if (not rel) or ".." in rel.split("/") or rel.startswith("\\"):
                self._json(404, {"ok": False, "error": "not found"})
                return
            path = (STATIC_DIR / rel).resolve()
            try:
                path.relative_to(STATIC_DIR.resolve())
            except ValueError:
                self._json(404, {"ok": False, "error": "not found"})
                return
            if not path.exists() or not path.is_file():
                self._json(404, {"ok": False, "error": "not found"})
                return
            data = path.read_bytes()
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.name.endswith(".webmanifest"):
                ctype = "application/manifest+json"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            if self._should_gzip():
                data = gzip.compress(data)
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)
            return
        if u.path in {"/api/health", "/health"}:
            self._json(
                200,
                {
                    "ok": True,
                    "service": "zezong-mobile",
                    "port": PORT,
                    "at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                    "accepts_head": True,
                },
            )
            return
        if u.path == "/api/users":
            from .access import login_choices

            choices = login_choices()
            raw = json.dumps(
                {
                    "ok": True,
                    "users": [c.get("name") for c in choices],
                    "choices": choices,
                    "require_password": passwords_enabled(_cfg()),
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Zezong-Token")
            self.send_header("Cache-Control", "public, max-age=300")
            self.end_headers()
            self.wfile.write(raw)
            return
        if u.path == "/api/me":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .access import dept_display, roles_of, visible_modules
            from .erp_rbac import session_rbac

            cfg = _cfg()
            rbac = session_rbac(user)
            self._json(
                200,
                {
                    "ok": True,
                    "user": user,
                    "dept": dept_display(user),
                    "roles": roles_of(user),
                    "modules": sorted(visible_modules(user, cfg)),
                    "password_enabled": passwords_enabled(cfg),
                    **rbac,
                },
            )
            return
        if u.path == "/api/home":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .mobile_modules import dept_sections_for_user

            cfg = _cfg()
            self._json(
                200,
                {
                    "ok": True,
                    "sections": dept_sections_for_user(user, cfg),
                },
            )
            return
        # Agent 稳定只读 API（会话鉴权与 ERP 一致；本轮不写原 ERP）
        if u.path.startswith("/api/agent"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .agent_api import handle_agent_get

            q = parse_qs(u.query or "")
            try:
                self._json(200, handle_agent_get(u.path, q, _cfg(), user))
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"Agent 接口异常：{e}"})
            return
        if u.path.startswith("/api/chat"):
            self._chat_get(u)
            return
        # 管家婆 ERP API
        if u.path.startswith("/api/erp"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .erp_api import handle_erp_get

            q = parse_qs(u.query or "")
            try:
                self._json(200, handle_erp_get(u.path, q, _cfg(), user))
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"进销存接口异常：{e}"})
            return
        # OA：通讯录 / 待办 / 审批详情
        if u.path.startswith("/api/contacts") or u.path.startswith("/api/todo") or u.path.startswith("/api/approve/"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .oa_api import handle_oa_get

            if handle_oa_get(u.path, user=user, cfg=_cfg(), json_out=self._json):
                return
        # 三大模块摘要
        if u.path in {"/api/module/payroll", "/api/module/sales", "/api/module/cash"}:
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            mid = u.path.rsplit("/", 1)[-1]
            err = _require_module(user, mid, cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            from .mobile_summaries import cash_summary, payroll_summary, sales_summary

            try:
                if mid == "payroll":
                    data = payroll_summary(cfg)
                elif mid == "sales":
                    data = sales_summary(cfg)
                else:
                    data = cash_summary(cfg)
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": str(e)})
                return
            if data.get("ok") is False:
                self._json(400, data)
                return
            self._json(200, data)
            return
        if u.path == "/api/seals":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "seal", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            def _pack(s: dict[str, Any]) -> dict[str, Any]:
                return {
                    "id": s.get("id"),
                    "short": s.get("short") or s.get("name"),
                    "name": s.get("name"),
                    "kind": s.get("kind") or "公章",
                    "source": s.get("source") or "company",
                    "mark_kind": s.get("mark_kind") or "seal",
                }

            company = [_pack(s) for s in list_company_seals(cfg)]
            mine = [_pack(s) for s in list_user_marks(cfg)]
            # 兼容旧客户端：seals = 五公司 + 我的
            seals = company + mine
            self._json(
                200,
                {
                    "ok": True,
                    "seals": seals,
                    "company": company,
                    "mine": mine,
                    "company_count": len(company),
                },
            )
            return
        if u.path == "/api/report/mine":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "report", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            root = _reports_dir(cfg)
            files: list[dict[str, Any]] = []
            if root.exists():
                # 本人：姓名工作汇报*.xlsx
                pat = re.compile(re.escape(user) + r"工作汇报")
                paths = [p for p in root.glob("*.xlsx") if pat.search(p.name)]
                paths.sort(key=lambda x: x.stat().st_mtime, reverse=True)
                for fp in paths[:15]:
                    mtime = _dt.datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                    files.append({"name": fp.name, "mtime": mtime})
            self._json(200, {"ok": True, "files": files})
            return
        if u.path == "/api/recent":
            if not self._user():
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            out = output_dir(_cfg())
            files = []
            if out.exists():
                paths = sorted(out.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True)
                for fp in paths[:20]:
                    if not fp.is_file() or fp.name.startswith("."):
                        continue
                    mtime = _dt.datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                    files.append(
                        {
                            "name": fp.name,
                            "mtime": mtime,
                            "download_url": download_path(fp.name),
                            "view_url": download_path(fp.name) + "?inline=1",
                        }
                    )
            self._json(200, {"ok": True, "files": files})
            return
        if u.path == "/api/advisor":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "advisor", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            from .access import redact_brief_for_viewer
            from .ai_advisor import build_advisor_pack

            qs = parse_qs(u.query or "")
            period = (qs.get("period") or [None])[0]
            try:
                pack = build_advisor_pack(cfg, period)
                pack = redact_brief_for_viewer(pack, user, cfg)
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"经营参谋失败：{e}"})
                return
            self._json(200, pack)
            return
        if u.path == "/api/seal-preview":
            # 缩略图：已登录，或 ?token=（<img> 无法带自定义头）
            qs = parse_qs(u.query)
            if not self._user_qs(qs):
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            sid = (qs.get("id") or [""])[0]
            path = resolve_seal_path(_cfg(), sid)
            if not path.exists():
                self._json(404, {"ok": False, "error": "章不存在"})
                return
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if u.path.startswith("/api/download/"):
            qs = parse_qs(u.query)
            if not self._user_qs(qs):
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            name = Path(u.path).name
            path = self._stamp_output_path(name)
            if path is None or not path.exists() or not path.is_file():
                self._json(404, {"ok": False, "error": "文件不存在"})
                return
            name = path.name
            data = path.read_bytes()
            ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
            inline = (qs.get("inline") or ["0"])[0] in {"1", "true", "yes"}
            disp = "inline" if inline else "attachment"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", content_disposition(disp, name))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        body = self._read_json()
        if u.path == "/api/login":
            user = str(body.get("user") or "").strip()
            password = str(body.get("password") or "")
            cfg = _cfg()
            from .access import known_users, resolve_login_user

            user = resolve_login_user(user)
            if user not in known_users():
                self._json(403, {"ok": False, "error": "账号不存在"})
                return
            if passwords_enabled(cfg) and not verify_password(user, password, cfg):
                self._json(403, {"ok": False, "error": "账号或密码不对"})
                return
            tok = secrets.token_hex(16)
            self.sessions[tok] = user
            self._json(200, {"ok": True, "token": tok, "user": user})
            return
        if u.path == "/api/auth/change-password":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            fwd = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            ip = fwd or self.headers.get("X-Real-IP") or (self.client_address[0] if self.client_address else "")
            try:
                change_own_password(
                    user,
                    str(body.get("old_password") or ""),
                    str(body.get("new_password") or ""),
                    _cfg(),
                    client_ip=ip,
                )
            except PasswordChangeError as e:
                self._json(e.status, {"ok": False, "error": e.message, **({"retry_after": e.retry_after} if e.retry_after else {})})
                return
            self._json(200, {"ok": True, "message": "密码已修改，下次登录用新密码"})
            return
        if u.path.startswith("/api/chat"):
            self._chat_post(u, body)
            return
        if u.path.startswith("/api/agent"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .agent_api import AGENT_WRITE_PATHS, handle_agent_post, handle_agent_write_rejected

            p = (u.path or "").rstrip("/")
            if p not in AGENT_WRITE_PATHS:
                self._json(405, handle_agent_write_rejected(u.path))
                return
            try:
                self._json(
                    200,
                    handle_agent_post(
                        u.path,
                        body if isinstance(body, dict) else {},
                        _cfg(),
                        user,
                    ),
                )
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"Agent 写入异常：{e}"})
            return
        if u.path.startswith("/api/erp"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .erp_api import handle_erp_post

            try:
                self._json(200, handle_erp_post(u.path, body if isinstance(body, dict) else {}, _cfg(), user))
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"进销存写入异常：{e}"})
            return
        # OA POST
        if u.path.startswith("/api/todo/") or u.path.startswith("/api/approve/"):
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            from .oa_api import handle_oa_post

            if handle_oa_post(u.path, body, user=user, cfg=_cfg(), json_out=self._json):
                return
        if u.path == "/api/report/submit":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "report", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            items_raw = body.get("items") or []
            if isinstance(items_raw, str):
                items = [ln.strip() for ln in items_raw.splitlines() if ln.strip()]
            else:
                items = [str(x).strip() for x in items_raw if str(x).strip()]
            extra = str(body.get("extra") or "").strip()
            if extra:
                items.append(extra)
            if not items:
                self._json(400, {"ok": False, "error": "请至少写一条工作内容"})
                return
            date_s = str(body.get("date") or "").strip() or _dt.date.today().isoformat()
            try:
                _dt.date.fromisoformat(date_s)
            except ValueError:
                self._json(400, {"ok": False, "error": "日期格式不对"})
                return
            from .access import dept_display, roles_of
            from .report_excel import write_person_report_xlsx, _find_template
            from .wechat_report_parse import PersonReport

            dept = dept_display(user) or ""
            title = "、".join(roles_of(user)[:2])
            report = PersonReport(
                person_name=user,
                report_date=date_s,
                items=items,
                raw="\n".join(items),
            )
            root = _reports_dir(cfg)
            root.mkdir(parents=True, exist_ok=True)
            d = _dt.date.fromisoformat(date_s)
            fname = f"{user}工作汇报{d.year}.{d.month}.{d.day}.xlsx"
            out_path = root / fname
            template = _find_template(root)
            write_person_report_xlsx(
                report,
                out_path,
                template_path=template,
                dept=dept,
                title=title,
            )
            # also day index under 群日报
            day_dir = root / "群日报" / date_s
            day_dir.mkdir(parents=True, exist_ok=True)
            write_person_report_xlsx(
                report,
                day_dir / fname,
                template_path=template,
                dept=dept,
                title=title,
            )
            index = day_dir / "名单.txt"
            lines: list[str] = []
            if index.exists():
                lines = [ln for ln in index.read_text(encoding="utf-8").splitlines() if ln.strip()]
            # replace same person line
            key = user + "\t"
            lines = [ln for ln in lines if not ln.startswith(key)]
            lines.append(f"{user}\t{len(items)}条")
            index.write_text("\n".join(lines) + "\n", encoding="utf-8")

            # raw audit trail
            raw_dir = root / "_原始粘贴"
            raw_dir.mkdir(parents=True, exist_ok=True)
            stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            blob = f"{user}工作汇报{d.year}.{d.month}.{d.day}\n" + "\n".join(
                f"{i+1}、{it}" for i, it in enumerate(items)
            )
            (raw_dir / f"mobile_{user}_{stamp}.txt").write_text(blob, encoding="utf-8")

            self._json(
                200,
                {
                    "ok": True,
                    "file": fname,
                    "path": str(out_path),
                    "items": len(items),
                    "date": date_s,
                },
            )
            return
        if u.path == "/api/mark-matte":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "seal", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            b64 = str(body.get("data_b64") or "")
            kind = str(body.get("kind") or "seal")
            if kind not in {"seal", "signature"}:
                kind = "seal"
            if not b64:
                self._json(400, {"ok": False, "error": "缺少图片"})
                return
            try:
                raw = base64.b64decode(b64)
            except Exception:  # noqa: BLE001
                self._json(400, {"ok": False, "error": "图片解码失败"})
                return
            if len(raw) > 20 * 1024 * 1024:
                self._json(400, {"ok": False, "error": "图片太大（限20MB）"})
                return
            try:
                import io

                from PIL import Image

                from .mark_matte import needs_matting, process_mark_to_png_bytes

                im = Image.open(io.BytesIO(raw)).convert("RGBA")
                needed = needs_matting(im)
                png = process_mark_to_png_bytes(im, kind=kind)  # type: ignore[arg-type]
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"处理失败：{e}"})
                return
            self._json(
                200,
                {
                    "ok": True,
                    "mime": "image/png",
                    "preview_b64": base64.b64encode(png).decode("ascii"),
                    "needs_matting": needed,
                    "kind": kind,
                },
            )
            return
        if u.path == "/api/mark-save":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "seal", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            b64 = str(body.get("data_b64") or "")
            kind = str(body.get("kind") or "seal")
            name = str(body.get("name") or "")
            if not b64:
                self._json(400, {"ok": False, "error": "缺少图片"})
                return
            try:
                raw = base64.b64decode(b64)
            except Exception:  # noqa: BLE001
                self._json(400, {"ok": False, "error": "图片解码失败"})
                return
            if len(raw) > 20 * 1024 * 1024:
                self._json(400, {"ok": False, "error": "图片太大（限20MB）"})
                return
            try:
                saved = save_user_mark(cfg, raw=raw, kind=kind, name=name)
                # 同步到 static 供网页直接显示
                try:
                    from .seal_stamp import sync_static_seals

                    sync_static_seals(cfg)
                except Exception:  # noqa: BLE001
                    pass
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"保存失败：{e}"})
                return
            self._json(200, {"ok": True, "mark": saved})
            return
        if u.path == "/api/doc-preview":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "seal", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            filename = str(body.get("filename") or "contract.bin")
            b64 = str(body.get("data_b64") or "")
            page = str(body.get("page") or "last")
            if not b64:
                self._json(400, {"ok": False, "error": "缺少文件"})
                return
            try:
                raw = base64.b64decode(b64)
            except Exception:  # noqa: BLE001
                self._json(400, {"ok": False, "error": "文件解码失败"})
                return
            if len(raw) > 40 * 1024 * 1024:
                self._json(400, {"ok": False, "error": "文件太大（限40MB）"})
                return
            suffix = Path(filename).suffix.lower() or ".bin"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(raw)
                src = Path(tmp.name)
            try:
                png = render_doc_preview_png(src, page=page)
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"预览失败：{e}"})
                return
            finally:
                try:
                    src.unlink(missing_ok=True)
                except Exception:  # noqa: BLE001
                    pass
            self._json(
                200,
                {
                    "ok": True,
                    "mime": "image/png",
                    "preview_b64": base64.b64encode(png).decode("ascii"),
                },
            )
            return
        if u.path == "/api/advisor/feed":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "advisor", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            from .ai_advisor import save_feed

            text = str(body.get("text") or body.get("content") or "")
            title = str(body.get("title") or "")
            kind = str(body.get("kind") or "wechat")
            try:
                result = save_feed(cfg, text=text, title=title, kind=kind, by=user)
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": str(e)})
                return
            if not result.get("ok"):
                self._json(400, result)
                return
            self._json(200, result)
            return
        if u.path == "/api/stamp-delete":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            err = _require_module(user, "seal", _cfg())
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            name = str(body.get("name") or body.get("filename") or "").strip()
            path = self._stamp_output_path(name)
            if path is None:
                self._json(400, {"ok": False, "error": "文件名无效"})
                return
            if not path.exists() or not path.is_file():
                self._json(404, {"ok": False, "error": "文件不存在"})
                return
            try:
                path.unlink()
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"删除失败：{e}"})
                return
            self._json(200, {"ok": True, "deleted": path.name})
            return
        if u.path == "/api/stamp":
            user = self._user()
            if not user:
                self._json(401, {"ok": False, "error": "请先登录"})
                return
            cfg = _cfg()
            err = _require_module(user, "seal", cfg)
            if err:
                self._json(403, {"ok": False, "error": err})
                return
            seal_id = str(body.get("seal_id") or "")
            filename = str(body.get("filename") or "contract.bin")
            b64 = str(body.get("data_b64") or "")
            pages = str(body.get("pages") or "last")
            placements = normalize_placements(body.get("placements"), default_seal_id=seal_id)
            if (not placements) or not b64:
                self._json(400, {"ok": False, "error": "缺少章或文件（请先预放印章）"})
                return
            try:
                raw = base64.b64decode(b64)
            except Exception:  # noqa: BLE001
                self._json(400, {"ok": False, "error": "文件解码失败"})
                return
            if len(raw) > 40 * 1024 * 1024:
                self._json(400, {"ok": False, "error": "文件太大（限40MB）"})
                return
            suffix = Path(filename).suffix.lower() or ".bin"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(raw)
                src = Path(tmp.name)
            try:
                if suffix == ".pdf":
                    if len(placements) == 1 and not body.get("placements"):
                        out = stamp_pdf_file(
                            src,
                            cfg,
                            seal_path=resolve_seal_path(cfg, placements[0]["seal_id"]),
                            pages=pages,
                            rel_x=float(placements[0]["rel_x"]),
                            rel_y=float(placements[0]["rel_y"]),
                            scale=float(placements[0]["scale"]),
                            rotate_deg=float(placements[0]["rotate_deg"]),
                        )
                    else:
                        out = stamp_pdf_with_placements(
                            src, cfg, placements, pages=pages
                        )
                elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".heic"}:
                    if len(placements) == 1 and not body.get("placements"):
                        out = stamp_image_file(
                            src,
                            cfg,
                            seal_path=resolve_seal_path(cfg, placements[0]["seal_id"]),
                            enhance="scan",
                            rel_x=float(placements[0]["rel_x"]),
                            rel_y=float(placements[0]["rel_y"]),
                            scale=float(placements[0]["scale"]),
                            rotate_deg=float(placements[0]["rotate_deg"]),
                        )
                    else:
                        out = stamp_image_with_placements(
                            src, cfg, placements, enhance="scan"
                        )
                else:
                    self._json(400, {"ok": False, "error": "只支持 PDF / 图片"})
                    return
            except Exception as e:  # noqa: BLE001
                self._json(500, {"ok": False, "error": f"盖章失败：{e}"})
                return
            finally:
                try:
                    src.unlink(missing_ok=True)
                except Exception:  # noqa: BLE001
                    pass
            self._json(
                200,
                {
                    "ok": True,
                    "name": out.name,
                    "path": str(out),
                    "download_url": download_path(out.name),
                    "by": user,
                    "placed": len(placements),
                },
            )
            return
        self._json(404, {"ok": False, "error": "not found"})


def main(port: int = PORT) -> None:
    cfg = _cfg()
    output_dir(cfg).mkdir(parents=True, exist_ok=True)
    _reports_dir(cfg).mkdir(parents=True, exist_ok=True)
    from .seal_stamp import sync_static_seals

    n = len(sync_static_seals(cfg))
    # 预热 login_choices 缓存，避免首个 /api/users 请求慢
    try:
        from .access import login_choices

        pre = login_choices()
        print(f"预热登录名单：{len(pre)} 个账号")
    except Exception:
        pass
    httpd = ThreadingHTTPServer((HOST, port), SealMobileHandler)
    print(f"泽众智管手机服务已启动：http://127.0.0.1:{port}")
    print(f"集团印章已装入 App：{n} 枚")
    print("密码：%s" % ("已开启" if passwords_enabled(cfg) else "已关闭（试用）"))
    print("盖章入口：http://127.0.0.1:%d/seal" % port)
    print("数据线：adb reverse tcp:%d tcp:%d" % (port, port))
    print("同一 WiFi：http://<本机IP>:%d" % port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
