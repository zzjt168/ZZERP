"""新版网页端（web/ · Vite 构建产物）的只读静态挂载：/web/ 下，带 SPA 回退。

与旧壳互不影响：只处理以 `/web/` 开头的路径；`web/dist/index.html` 不存在时整体不生效，
调用方退回旧行为（`/web/` 仍是旧壳别名）。纯函数，不依赖 HTTP 处理器，便于单测。

  /web/                     → index.html（no-cache）
  /web/assets/xxx-<hash>.js → 长缓存 immutable（文件名带内容 hash）
  /web/orders/12            → 无扩展名的“页面路由” → 回退 index.html（history 路由刷新不 404）
  /web/assets/missing.js    → 404（有扩展名的缺失文件不回退，避免把 HTML 当 JS 返回）
  /web/../x、%2e%2e、反斜杠、NUL、点文件 → 404（路径穿越 / 隐藏文件）
"""
from __future__ import annotations

import gzip
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

WEB_PREFIX = "/web/"
ROOT = Path(__file__).resolve().parent.parent
_COMPRESSIBLE = (".html", ".js", ".mjs", ".css", ".json", ".svg", ".map", ".txt", ".webmanifest")

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("font/woff2", ".woff2")


# 静态包压缩结果缓存：(路径, mtime_ns, 大小) → gzip 字节。原先每个请求都重新 gzip（vendor-element 568KB ≈ 45ms CPU / 请求），
# 冷启动一次要几十个包，占住 GIL 拖慢并发的 API；文件被新部署替换后 mtime 变，自然换新条目。
_GZ_CACHE: dict[tuple[str, int, int], bytes] = {}
_GZ_CACHE_MAX = 400


def read_web_file(path: Path, *, compress: bool) -> tuple[bytes, bool]:
    """读静态文件；compress=True 时返回 (gzip 字节, True)，结果按文件版本缓存。"""
    st = path.stat()
    if not compress:
        return path.read_bytes(), False
    key = (str(path), st.st_mtime_ns, st.st_size)
    hit = _GZ_CACHE.get(key)
    if hit is None:
        hit = gzip.compress(path.read_bytes(), compresslevel=6)
        if len(_GZ_CACHE) >= _GZ_CACHE_MAX:
            _GZ_CACHE.clear()
        _GZ_CACHE[key] = hit
    return hit, True


def web_dist_dir() -> Path:
    """构建产物目录；ZZERP_WEB_DIST 可覆盖（部署目录与仓库布局不同时用）。"""
    env = os.environ.get("ZZERP_WEB_DIST", "").strip()
    return Path(env) if env else ROOT / "web" / "dist"


@dataclass(frozen=True)
class WebResult:
    status: int  # 200 / 404
    file: Path | None = None
    content_type: str = "text/plain; charset=utf-8"
    cache_control: str = "no-store"
    compressible: bool = False


_NOT_FOUND = WebResult(404)


def web_enabled(dist: Path | None = None) -> bool:
    d = dist or web_dist_dir()
    return (d / "index.html").is_file()


def _ctype(path: Path) -> str:
    ct = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if ct.startswith("text/") or ct in {"application/javascript", "application/json", "image/svg+xml"}:
        ct += "; charset=utf-8"
    return ct


def resolve_web_request(url_path: str, dist: Path | None = None) -> WebResult | None:
    """None = 不归新版管（路径不是 /web/…，或没有构建产物），调用方走原有逻辑。"""
    if not url_path.startswith(WEB_PREFIX):
        return None
    root = (dist or web_dist_dir())
    if not (root / "index.html").is_file():
        return None
    root = root.resolve()

    rel = unquote(url_path[len(WEB_PREFIX):])
    if "\x00" in rel or "\\" in rel:
        return _NOT_FOUND
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." or p.startswith(".") for p in parts):
        return _NOT_FOUND

    is_index = not parts
    target = root.joinpath(*parts).resolve() if parts else root / "index.html"
    try:
        target.relative_to(root)  # 挡住 symlink / 编码绕过
    except ValueError:
        return _NOT_FOUND

    if not is_index and target.is_file():
        immutable = parts[0] == "assets"
        return WebResult(
            200,
            target,
            _ctype(target),
            "public, max-age=31536000, immutable" if immutable else "no-cache",
            target.suffix.lower() in _COMPRESSIBLE,
        )
    # 有扩展名 = 想要具体文件，缺了就 404；无扩展名 = 前端路由，回退 index.html
    if not is_index and Path(parts[-1]).suffix:
        return _NOT_FOUND
    index = root / "index.html"
    return WebResult(200, index, "text/html; charset=utf-8", "no-cache", True)
