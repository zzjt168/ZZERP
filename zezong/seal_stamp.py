"""合同章盖章：PDF 合同 / 客户图片加盖公司公章。

章库存放（勿放桌面）：
  资料库 `_系统/印章/集团印章/` · 名录 `印章名录.json`
盖完输出：
  资料库 `_系统/印章/已盖章/`
原稿备份：
  资料库 `_系统/印章/原稿扫描/`
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore[assignment]


COMPANY_CN = "深圳市泽众芯诚电子有限公司"
SEAL_TITLE = "合同专用章"


def hub_seal_dir(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    d = hub / "_系统" / "印章"
    d.mkdir(parents=True, exist_ok=True)
    return d


def seals_registry_path(cfg: dict[str, Any] | None = None) -> Path:
    return hub_seal_dir(cfg) / "印章名录.json"


def load_seals_registry(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = seals_registry_path(cfg)
    if not path.exists():
        return {"version": 1, "default_id": "", "seals": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"version": 1, "default_id": "", "seals": []}


def list_company_seals(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """内置五家公司章（名录正本，不含散落扫描件）。"""
    reg = load_seals_registry(cfg)
    out: list[dict[str, Any]] = []
    for s in reg.get("seals") or []:
        item = dict(s)
        item["source"] = "company"
        item["kind"] = item.get("kind") or "公章"
        p = Path(item.get("path") or (hub_seal_dir(cfg) / str(item.get("file") or "")))
        item["path"] = str(p)
        out.append(item)
    return out


def list_seals(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    seals = list_company_seals(cfg)
    # 也把集团印章目录里散落的 PNG 扫进来（未入名录的）
    hub = hub_seal_dir(cfg)
    folder = hub / "集团印章"
    known = {str(s.get("path") or "") for s in seals}
    known |= {str(hub / str(s.get("file") or "")) for s in seals}
    known_ids = {str(s.get("id") or "") for s in seals}
    if folder.exists():
        for p in sorted(folder.glob("*.png")):
            if str(p) in known:
                continue
            seals.append(
                {
                    "id": p.stem,
                    "name": p.stem,
                    "short": p.stem[:12],
                    "kind": "公章",
                    "file": f"集团印章/{p.name}",
                    "path": str(p),
                    "source": "hub",
                }
            )
            known.add(str(p))
            known_ids.add(p.stem)
    # 根目录合同专用章等散落 PNG（不进「内置五公司」条，仍可供解析）
    for p in sorted(hub.glob("*.png")):
        if str(p) in known:
            continue
        sid = "hetong_zhuanyong" if "合同专用" in p.stem else p.stem
        if sid in known_ids:
            continue
        seals.append(
            {
                "id": sid,
                "name": p.stem,
                "short": (p.stem[:12] if len(p.stem) > 12 else p.stem),
                "kind": "合同专用章" if "合同专用" in p.stem else "公章",
                "file": p.name,
                "path": str(p),
                "source": "hub",
            }
        )
        known.add(str(p))
        known_ids.add(sid)
    # 我的印章 / 签名
    for u in list_user_marks(cfg):
        if u["id"] in known_ids:
            continue
        seals.append(u)
        known_ids.add(u["id"])
    return seals


def _user_marks_dir(cfg: dict[str, Any] | None, kind: str) -> Path:
    name = "我的签名" if kind == "signature" else "我的印章"
    d = hub_seal_dir(cfg) / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def list_user_marks(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for kind, label in (("seal", "我的印章"), ("signature", "我的签名")):
        folder = _user_marks_dir(cfg, kind)
        for p in sorted(folder.glob("*.png")):
            sid = f"user_{kind}_{p.stem}"
            out.append(
                {
                    "id": sid,
                    "name": p.stem,
                    "short": p.stem[:12],
                    "kind": "签名" if kind == "signature" else "印章",
                    "mark_kind": kind,
                    "file": f"{label}/{p.name}",
                    "path": str(p),
                    "source": "user",
                }
            )
    return out


def save_user_mark(
    cfg: dict[str, Any] | None,
    *,
    raw: bytes,
    kind: str = "seal",
    name: str = "",
) -> dict[str, Any]:
    """拍照/导入 → 去底去噪 → 透明 PNG，写入我的印章/签名。"""
    import io
    import re
    from datetime import datetime

    from .mark_matte import make_transparent

    kind = "signature" if kind == "signature" else "seal"
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    matted = make_transparent(im, kind=kind)  # type: ignore[arg-type]
    stem = re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", (name or "").strip())[:40]
    if not stem:
        stem = ("签名" if kind == "signature" else "印章") + datetime.now().strftime("%m%d_%H%M%S")
    dest = _user_marks_dir(cfg, kind) / f"{stem}.png"
    n = 1
    while dest.exists():
        dest = _user_marks_dir(cfg, kind) / f"{stem}_{n}.png"
        n += 1
    matted.save(dest, "PNG")
    sid = f"user_{kind}_{dest.stem}"
    return {
        "id": sid,
        "name": dest.stem,
        "short": dest.stem[:12],
        "kind": "签名" if kind == "signature" else "印章",
        "mark_kind": kind,
        "path": str(dest),
        "source": "user",
        "preview_url": f"/api/seal-preview?id={sid}",
    }


def sync_static_seals(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """把集团章 PNG 同步到 static/seals/，供手机 App 直接显示（不依赖登录头）。"""
    import shutil

    static_dir = Path(__file__).resolve().parent / "static" / "seals"
    static_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []
    for s in list_seals(cfg):
        sid = str(s.get("id") or "").strip()
        if not sid:
            continue
        src = resolve_seal_path(cfg, sid)
        if not src.exists():
            continue
        dest = static_dir / f"{sid}.png"
        try:
            if not dest.exists() or dest.stat().st_mtime < src.stat().st_mtime:
                shutil.copy2(src, dest)
        except Exception:  # noqa: BLE001
            continue
        manifest.append(
            {
                "id": sid,
                "short": s.get("short") or s.get("name"),
                "name": s.get("name"),
                "kind": s.get("kind") or "公章",
                "file": dest.name,
            }
        )
    (static_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def resolve_seal_path(cfg: dict[str, Any] | None = None, seal_id: str | None = None) -> Path:
    seals = list_seals(cfg)
    if seal_id:
        for s in seals:
            if s.get("id") == seal_id or s.get("name") == seal_id or s.get("short") == seal_id:
                p = Path(s.get("path") or (hub_seal_dir(cfg) / str(s.get("file") or "")))
                if p.exists():
                    return p
    reg = load_seals_registry(cfg)
    def_id = str(reg.get("default_id") or "")
    if def_id:
        for s in seals:
            if s.get("id") == def_id:
                p = Path(s.get("path") or "")
                if p.exists():
                    return p
    return ensure_seal_png(cfg)


def default_seal_path(cfg: dict[str, Any] | None = None) -> Path:
    return hub_seal_dir(cfg) / "合同专用章.png"


def output_dir(cfg: dict[str, Any] | None = None) -> Path:
    d = hub_seal_dir(cfg) / "已盖章"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _try_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def generate_placeholder_seal(
    out: Path,
    *,
    company: str = COMPANY_CN,
    title: str = SEAL_TITLE,
    size: int = 900,
) -> Path:
    """生成红色圆形合同专用章占位图（透明底）。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    red = (200, 16, 46, 255)
    cx = cy = size // 2
    r_outer = int(size * 0.46)
    r_inner = int(size * 0.40)
    # 外环 / 内环
    draw.ellipse(
        (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer),
        outline=red,
        width=max(8, size // 70),
    )
    draw.ellipse(
        (cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner),
        outline=red,
        width=max(3, size // 180),
    )
    # 五角星
    star_r = int(size * 0.12)
    pts = []
    for i in range(5):
        ang = math.radians(-90 + i * 144)
        pts.append((cx + star_r * math.cos(ang), cy + star_r * math.sin(ang)))
    draw.polygon(pts, fill=red)

    # 中心「合同专用章」
    font_mid = _try_font(max(28, size // 16))
    bbox = draw.textbbox((0, 0), title, font=font_mid)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2, cy + star_r + 8), title, font=font_mid, fill=red)

    # 环绕公司名
    font_arc = _try_font(max(22, size // 22))
    chars = list(company)
    n = len(chars)
    if n:
        start = math.radians(-200)
        end = math.radians(20)
        for i, ch in enumerate(chars):
            t = i / max(n - 1, 1)
            ang = start + (end - start) * t
            rr = r_inner - size * 0.06
            x = cx + rr * math.cos(ang)
            y = cy + rr * math.sin(ang)
            # 逐字旋转贴上
            glyph = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glyph)
            gb = gd.textbbox((0, 0), ch, font=font_arc)
            gw, gh = gb[2] - gb[0], gb[3] - gb[1]
            gd.text(((80 - gw) / 2, (80 - gh) / 2), ch, font=font_arc, fill=red)
            rot = glyph.rotate(-math.degrees(ang) - 90, expand=True, resample=Image.Resampling.BICUBIC)
            img.alpha_composite(rot, (int(x - rot.width / 2), int(y - rot.height / 2)))

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    readme = out.parent / "放真章说明.txt"
    if not readme.exists():
        readme.write_text(
            "请把公司真实「合同专用章」透明底 PNG 覆盖为：合同专用章.png\n"
            "建议：白底扫描后抠透明，直径约 900～1200 像素。\n"
            "当前文件若为程序生成的占位章，仅供流程试用，正式合同请换真章。\n",
            encoding="utf-8",
        )
    return out


def ensure_seal_png(cfg: dict[str, Any] | None = None) -> Path:
    path = default_seal_path(cfg)
    if path.exists() and path.stat().st_size > 1000:
        return path
    return generate_placeholder_seal(path)


def load_seal_rgba(cfg: dict[str, Any] | None = None, seal_path: Path | None = None) -> Image.Image:
    from .mark_matte import make_transparent, needs_matting

    path = seal_path or ensure_seal_png(cfg)
    im = Image.open(path).convert("RGBA")
    # 已透明的章直接用；白纸扫描件走 iOS 同款抠图
    if needs_matting(im):
        kind = "signature" if "签名" in path.name else "seal"
        return make_transparent(im, kind=kind)  # type: ignore[arg-type]
    datas = im.getdata()
    new = []
    for r, g, b, a in datas:
        if r > 245 and g > 245 and b > 245:
            new.append((r, g, b, 0))
        else:
            new.append((r, g, b, a))
    im.putdata(new)
    return im


def enhance_document_image(im: Image.Image, *, mode: str = "scan") -> Image.Image:
    """扫描全能王风格轻度增强：提亮对比、锐化、去灰雾。"""
    rgb = im.convert("RGB")
    if mode == "off":
        return rgb
    rgb = _soft_levels(rgb)
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.4)
    rgb = ImageEnhance.Color(rgb).enhance(0.85)
    if mode == "bw":
        return _adaptive_bw(rgb)
    return rgb.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))


def _soft_levels(rgb: Image.Image) -> Image.Image:
    """只拉白点（纸变白），黑点不裁剪；整体对比度提升走温和曲线并保护暗部。

    旧实现 autocontrast(cutoff=1)+Contrast(1.25) 会把照片暗角（桌面/纸张阴影）压成纯黑。
    """
    hist = ImageOps.grayscale(rgb).histogram()
    total = sum(hist) or 1
    acc = 0
    white = 255
    for v in range(255, -1, -1):
        acc += hist[v]
        if acc / total >= 0.005:
            white = v
            break
    white = max(white, 180)
    lut = []
    for x in range(256):
        t = min(1.0, x / white)
        smooth = t * t * (3 - 2 * t)
        y = (t + 0.18 * (smooth - t)) * 255.0
        y = max(y, x * 0.92)
        lut.append(max(0, min(255, int(round(y)))))
    return rgb.point(lut * 3)


def _adaptive_bw(rgb: Image.Image) -> Image.Image:
    """黑白模式：除以模糊背景再阈值，阴影区不会整块变黑。"""
    gray = ImageOps.grayscale(rgb)
    w, h = gray.size
    small = gray.resize((max(1, w // 8), max(1, h // 8)), Image.Resampling.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(3))
    bg = small.resize((w, h), Image.Resampling.BILINEAR)
    thresh = bg.point(lambda v: int(v * 0.8))
    diff = ImageChops.subtract(gray, thresh)
    return diff.point(lambda v: 255 if v > 0 else 0).convert("RGB")


def _stamp_on_rgba(
    base: Image.Image,
    seal: Image.Image,
    *,
    rel_x: float = 0.72,
    rel_y: float = 0.72,
    scale: float = 0.22,
    opacity: float = 0.92,
    rotate_deg: float = -12.0,
) -> Image.Image:
    """rel_x/rel_y 为章中心相对画布比例（0~1）。"""
    canvas = base.convert("RGBA")
    w, h = canvas.size
    target_w = max(40, int(min(w, h) * scale))
    ratio = target_w / max(seal.width, 1)
    seal_r = seal.resize(
        (max(1, int(seal.width * ratio)), max(1, int(seal.height * ratio))),
        Image.Resampling.LANCZOS,
    )
    if abs(rotate_deg) > 0.1:
        seal_r = seal_r.rotate(rotate_deg, expand=True, resample=Image.Resampling.BICUBIC)
    if opacity < 0.999:
        r, g, b, a = seal_r.split()
        a = a.point(lambda v: int(v * opacity))
        seal_r = Image.merge("RGBA", (r, g, b, a))
    cx = int(w * rel_x)
    cy = int(h * rel_y)
    x = cx - seal_r.width // 2
    y = cy - seal_r.height // 2
    canvas.alpha_composite(seal_r, (x, y))
    return canvas


def stamp_image_file(
    src: Path,
    cfg: dict[str, Any] | None = None,
    *,
    enhance: str = "scan",
    rel_x: float = 0.72,
    rel_y: float = 0.72,
    scale: float = 0.22,
    opacity: float = 0.92,
    rotate_deg: float = -12.0,
    seal_path: Path | None = None,
    out_path: Path | None = None,
) -> Path:
    seal = load_seal_rgba(cfg, seal_path)
    im = Image.open(src)
    enhanced = enhance_document_image(im, mode=enhance)
    stamped = _stamp_on_rgba(
        enhanced,
        seal,
        rel_x=rel_x,
        rel_y=rel_y,
        scale=scale,
        opacity=opacity,
        rotate_deg=rotate_deg,
    )
    if out_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = output_dir(cfg) / f"{src.stem}_已盖章_{ts}.png"
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in {".jpg", ".jpeg"}:
        stamped.convert("RGB").save(out_path, quality=92)
    else:
        stamped.save(out_path)
    return out_path


def stamp_pdf_file(
    src: Path,
    cfg: dict[str, Any] | None = None,
    *,
    pages: str = "all",
    rel_x: float = 0.78,
    rel_y: float = 0.82,
    scale: float = 0.18,
    opacity: float = 0.90,
    rotate_deg: float = -10.0,
    seal_path: Path | None = None,
    out_path: Path | None = None,
) -> Path:
    if fitz is None:
        raise RuntimeError("缺少 PyMuPDF，请在环境执行：pip install pymupdf")
    seal = load_seal_rgba(cfg, seal_path)
    # 临时 PNG
    tmp_seal = hub_seal_dir(cfg) / "_tmp_seal_overlay.png"
    # 先按目标页宽估算：打开 PDF 取首页宽度
    doc = fitz.open(str(src))
    try:
        if doc.page_count < 1:
            raise ValueError("PDF 没有页面")
        page0 = doc[0]
        pw, ph = page0.rect.width, page0.rect.height
        seal_w = max(40.0, min(pw, ph) * scale)
        ratio = seal_w / max(seal.width, 1)
        seal_img = seal.resize(
            (max(1, int(seal.width * ratio)), max(1, int(seal.height * ratio))),
            Image.Resampling.LANCZOS,
        )
        if abs(rotate_deg) > 0.1:
            seal_img = seal_img.rotate(rotate_deg, expand=True, resample=Image.Resampling.BICUBIC)
        if opacity < 0.999:
            r, g, b, a = seal_img.split()
            a = a.point(lambda v: int(v * opacity))
            seal_img = Image.merge("RGBA", (r, g, b, a))
        seal_img.save(tmp_seal, "PNG")

        if pages.strip().lower() == "all":
            page_indexes = list(range(doc.page_count))
        elif pages.strip().lower() in {"last", "末页", "最后一页"}:
            page_indexes = [doc.page_count - 1]
        else:
            page_indexes = []
            for part in pages.replace("，", ",").split(","):
                part = part.strip()
                if not part:
                    continue
                if "-" in part:
                    a, b = part.split("-", 1)
                    page_indexes.extend(range(int(a) - 1, int(b)))
                else:
                    page_indexes.append(int(part) - 1)
            page_indexes = [i for i in page_indexes if 0 <= i < doc.page_count]
            if not page_indexes:
                page_indexes = [doc.page_count - 1]

        for i in page_indexes:
            page = doc[i]
            rect = page.rect
            sw = seal_img.width * (rect.width / pw)
            sh = seal_img.height * (rect.height / ph)
            # 用首页估算的像素尺寸映射到点
            sw = seal_w
            sh = seal_w * (seal_img.height / max(seal_img.width, 1))
            cx = rect.x0 + rect.width * rel_x
            cy = rect.y0 + rect.height * rel_y
            box = fitz.Rect(cx - sw / 2, cy - sh / 2, cx + sw / 2, cy + sh / 2)
            page.insert_image(box, filename=str(tmp_seal), keep_proportion=True, overlay=True)

        if out_path is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = output_dir(cfg) / f"{src.stem}_已盖章_{ts}.pdf"
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        return out_path
    finally:
        doc.close()
        if tmp_seal.exists():
            try:
                tmp_seal.unlink()
            except Exception:  # noqa: BLE001
                pass


PRESETS: dict[str, dict[str, float]] = {
    "右下签名处": {"rel_x": 0.78, "rel_y": 0.82, "scale": 0.18, "rotate_deg": -10},
    "右下角": {"rel_x": 0.85, "rel_y": 0.88, "scale": 0.16, "rotate_deg": -8},
    "居中骑缝感": {"rel_x": 0.50, "rel_y": 0.55, "scale": 0.22, "rotate_deg": -15},
    "左下角": {"rel_x": 0.18, "rel_y": 0.85, "scale": 0.16, "rotate_deg": 8},
}


def _clamp01(v: float, lo: float = 0.05, hi: float = 0.95) -> float:
    return max(lo, min(hi, float(v)))


def normalize_placements(
    raw: Any,
    *,
    default_seal_id: str = "",
) -> list[dict[str, Any]]:
    """解析客户端预放：[{seal_id, rel_x, rel_y, scale, rotate_deg}]。"""
    out: list[dict[str, Any]] = []
    items = raw if isinstance(raw, list) else []
    if not items and default_seal_id:
        items = [
            {
                "seal_id": default_seal_id,
                "rel_x": 0.78,
                "rel_y": 0.82,
                "scale": 0.18,
                "rotate_deg": -10.0,
            }
        ]
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        sid = str(item.get("seal_id") or default_seal_id or "").strip()
        if not sid:
            continue
        scale = float(item.get("scale") or item.get("sizeRatio") or 0.18)
        scale = max(0.08, min(0.55, scale))
        out.append(
            {
                "id": str(item.get("id") or f"p{i}_{sid}"),
                "seal_id": sid,
                "rel_x": _clamp01(item.get("rel_x", item.get("centerX", 0.78))),
                "rel_y": _clamp01(item.get("rel_y", item.get("centerY", 0.82))),
                "scale": scale,
                "rotate_deg": float(item.get("rotate_deg") or item.get("rotate") or -10.0),
                "opacity": float(item.get("opacity") or 0.92),
            }
        )
    return out


def render_doc_preview_png(
    src: Path,
    *,
    page: str = "last",
    max_side: int = 1400,
) -> bytes:
    """合同预览图（图片直接缩；PDF 取首页/末页）。"""
    import io

    suffix = src.suffix.lower()
    if suffix == ".pdf":
        if fitz is None:
            raise RuntimeError("缺少 PyMuPDF，请安装 pymupdf")
        doc = fitz.open(str(src))
        try:
            if doc.page_count < 1:
                raise ValueError("PDF 没有页面")
            idx = 0 if str(page).lower() in {"first", "首页", "0"} else doc.page_count - 1
            pix = doc[idx].get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        finally:
            doc.close()
    else:
        im = Image.open(src).convert("RGB")
    w, h = im.size
    long_side = max(w, h)
    if long_side > max_side:
        ratio = max_side / long_side
        im = im.resize((max(1, int(w * ratio)), max(1, int(h * ratio))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def stamp_image_with_placements(
    src: Path,
    cfg: dict[str, Any] | None,
    placements: list[dict[str, Any]],
    *,
    enhance: str = "scan",
    out_path: Path | None = None,
) -> Path:
    if not placements:
        raise ValueError("请先预放至少一枚印章")
    im = Image.open(src)
    canvas = enhance_document_image(im, mode=enhance).convert("RGBA")
    for p in placements:
        seal = load_seal_rgba(cfg, resolve_seal_path(cfg, str(p["seal_id"])))
        canvas = _stamp_on_rgba(
            canvas,
            seal,
            rel_x=float(p["rel_x"]),
            rel_y=float(p["rel_y"]),
            scale=float(p["scale"]),
            opacity=float(p.get("opacity") or 0.92),
            rotate_deg=float(p.get("rotate_deg") or 0.0),
        )
    if out_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = output_dir(cfg) / f"{src.stem}_已盖章_{ts}.png"
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in {".jpg", ".jpeg"}:
        canvas.convert("RGB").save(out_path, quality=92)
    else:
        canvas.save(out_path)
    return out_path


def stamp_pdf_with_placements(
    src: Path,
    cfg: dict[str, Any] | None,
    placements: list[dict[str, Any]],
    *,
    pages: str = "last",
    out_path: Path | None = None,
) -> Path:
    if fitz is None:
        raise RuntimeError("缺少 PyMuPDF，请在环境执行：pip install pymupdf")
    if not placements:
        raise ValueError("请先预放至少一枚印章")
    doc = fitz.open(str(src))
    tmp_files: list[Path] = []
    try:
        if doc.page_count < 1:
            raise ValueError("PDF 没有页面")
        if pages.strip().lower() == "all":
            page_indexes = list(range(doc.page_count))
        elif pages.strip().lower() in {"last", "末页", "最后一页"}:
            page_indexes = [doc.page_count - 1]
        elif pages.strip().lower() in {"first", "首页"}:
            page_indexes = [0]
        else:
            page_indexes = []
            for part in pages.replace("，", ",").split(","):
                part = part.strip()
                if not part:
                    continue
                if "-" in part:
                    a, b = part.split("-", 1)
                    page_indexes.extend(range(int(a) - 1, int(b)))
                else:
                    page_indexes.append(int(part) - 1)
            page_indexes = [i for i in page_indexes if 0 <= i < doc.page_count]
            if not page_indexes:
                page_indexes = [doc.page_count - 1]

        for i in page_indexes:
            page = doc[i]
            rect = page.rect
            short = min(rect.width, rect.height)
            for pi, p in enumerate(placements):
                seal = load_seal_rgba(cfg, resolve_seal_path(cfg, str(p["seal_id"])))
                scale = float(p["scale"])
                rotate_deg = float(p.get("rotate_deg") or 0.0)
                opacity = float(p.get("opacity") or 0.90)
                seal_w = max(40.0, short * scale)
                ratio = seal_w / max(seal.width, 1)
                seal_img = seal.resize(
                    (max(1, int(seal.width * ratio)), max(1, int(seal.height * ratio))),
                    Image.Resampling.LANCZOS,
                )
                if abs(rotate_deg) > 0.1:
                    seal_img = seal_img.rotate(
                        rotate_deg, expand=True, resample=Image.Resampling.BICUBIC
                    )
                if opacity < 0.999:
                    r, g, b, a = seal_img.split()
                    a = a.point(lambda v, op=opacity: int(v * op))
                    seal_img = Image.merge("RGBA", (r, g, b, a))
                tmp = hub_seal_dir(cfg) / f"_tmp_seal_overlay_{i}_{pi}.png"
                seal_img.save(tmp, "PNG")
                tmp_files.append(tmp)
                sw = float(seal_img.width) * (rect.width / max(rect.width, 1))
                # 用点尺寸：宽 = seal_w，高按比例
                sw = seal_w
                sh = seal_w * (seal_img.height / max(seal_img.width, 1))
                cx = rect.x0 + rect.width * float(p["rel_x"])
                cy = rect.y0 + rect.height * float(p["rel_y"])
                box = fitz.Rect(cx - sw / 2, cy - sh / 2, cx + sw / 2, cy + sh / 2)
                page.insert_image(box, filename=str(tmp), keep_proportion=True, overlay=True)

        if out_path is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = output_dir(cfg) / f"{src.stem}_已盖章_{ts}.pdf"
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        return out_path
    finally:
        doc.close()
        for tmp in tmp_files:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:  # noqa: BLE001
                pass
