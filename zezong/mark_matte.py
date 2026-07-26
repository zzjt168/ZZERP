"""印章/签名抠透明：对齐 iOS MarkMatte（去纸底、噪点、软边 → 可用 PNG）。

办公内网用，无水印、无付费墙。
"""
from __future__ import annotations

import math
from typing import Literal

from PIL import Image

MarkKind = Literal["seal", "signature"]


def needs_matting(im: Image.Image) -> bool:
    """四角像不透明白纸时需要抠图。"""
    rgba = _normalized_rgba(im, max_side=256)
    w, h, px = rgba
    samples = _corner_samples(px, w, h)
    if not samples:
        return False
    opaque_light = 0
    for r, g, b, a in samples:
        lum = (r + g + b) // 3
        if a > 230 and lum > 200:
            opaque_light += 1
    return opaque_light >= max(3, len(samples) // 2)


def make_transparent(im: Image.Image, kind: MarkKind = "seal") -> Image.Image:
    """软抠：估背景 → 油墨分数 → 去噪 → 裁切 → 解预乘。"""
    w, h, px = _normalized_rgba(im, max_side=1400)
    count = w * h
    if count <= 0:
        return im.convert("RGBA")

    bg = _estimate_background(px, w, h)
    alpha = bytearray(count)
    for i in range(count):
        o = i * 4
        r, g, b, a_in = px[o], px[o + 1], px[o + 2], px[o + 3]
        if a_in < 8:
            alpha[i] = 0
            continue
        score = _ink_score(r, g, b, bg, kind)
        if kind == "seal":
            soft = _smoothstep(28.0, 78.0, score)
        else:
            soft = _smoothstep(22.0, 70.0, score)
        alpha[i] = max(0, min(255, int(soft * a_in)))

    _despeckle(alpha, w, h, min_neighbors=2)

    min_x, min_y, max_x, max_y = w, h, 0, 0
    any_ink = False
    for y in range(h):
        row = y * w
        for x in range(w):
            if alpha[row + x] < 12:
                continue
            any_ink = True
            if x < min_x:
                min_x = x
            if y < min_y:
                min_y = y
            if x > max_x:
                max_x = x
            if y > max_y:
                max_y = y
    if not any_ink:
        return im.convert("RGBA")

    pad = max(2, min(w, h) // 80)
    min_x = max(0, min_x - pad)
    min_y = max(0, min_y - pad)
    max_x = min(w - 1, max_x + pad)
    max_y = min(h - 1, max_y + pad)
    cw = max_x - min_x + 1
    ch = max_y - min_y + 1

    bg_r, bg_g, bg_b = float(bg[0]), float(bg[1]), float(bg[2])
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        for x in range(cw):
            sx = min_x + x
            sy = min_y + y
            si = sy * w + sx
            so = (y * cw + x) * 4
            a = alpha[si]
            o = si * 4
            if a < 8:
                out[so : so + 4] = b"\x00\x00\x00\x00"
                continue
            r = float(px[o])
            g = float(px[o + 1])
            b = float(px[o + 2])
            af = a / 255.0
            if 0.02 < af < 0.98:
                r = min(255.0, max(0.0, (r - bg_r * (1 - af)) / af))
                g = min(255.0, max(0.0, (g - bg_g * (1 - af)) / af))
                b = min(255.0, max(0.0, (b - bg_b * (1 - af)) / af))
            out[so] = int(r)
            out[so + 1] = int(g)
            out[so + 2] = int(b)
            out[so + 3] = a

    return Image.frombytes("RGBA", (cw, ch), bytes(out))


def process_mark_to_png_bytes(im: Image.Image, kind: MarkKind = "seal") -> bytes:
    import io

    out = make_transparent(im, kind=kind)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _normalized_rgba(im: Image.Image, max_side: int) -> tuple[int, int, bytearray]:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    long_side = max(w, h)
    if long_side > max_side:
        ratio = max_side / long_side
        w = max(1, int(w * ratio))
        h = max(1, int(h * ratio))
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
    px = bytearray(rgba.tobytes())
    # 解预乘（半透明像素）
    for i in range(w * h):
        o = i * 4
        a = px[o + 3]
        if a == 0 or a == 255:
            continue
        px[o] = min(255, px[o] * 255 // a)
        px[o + 1] = min(255, px[o + 1] * 255 // a)
        px[o + 2] = min(255, px[o + 2] * 255 // a)
    return w, h, px


def _corner_samples(px: bytearray, width: int, height: int) -> list[tuple[int, int, int, int]]:
    step = max(1, min(width, height) // 40)
    regions = [
        (0, 0),
        (width - 1, 0),
        (0, height - 1),
        (width - 1, height - 1),
        (width // 2, 0),
        (width // 2, height - 1),
        (0, height // 2),
        (width - 1, height // 2),
    ]
    out: list[tuple[int, int, int, int]] = []
    for cx, cy in regions:
        r_sum = g_sum = b_sum = a_sum = n = 0
        for dy in range(-step, step + 1):
            for dx in range(-step, step + 1):
                x = min(width - 1, max(0, cx + dx))
                y = min(height - 1, max(0, cy + dy))
                o = (y * width + x) * 4
                r_sum += px[o]
                g_sum += px[o + 1]
                b_sum += px[o + 2]
                a_sum += px[o + 3]
                n += 1
        if n:
            out.append((r_sum // n, g_sum // n, b_sum // n, a_sum // n))
    return out


def _estimate_background(px: bytearray, width: int, height: int) -> tuple[int, int, int]:
    samples = _corner_samples(px, width, height)
    if not samples:
        return (245, 245, 245)
    mid = len(samples) // 2
    rs = sorted(s[0] for s in samples)
    gs = sorted(s[1] for s in samples)
    bs = sorted(s[2] for s in samples)
    return (rs[mid], gs[mid], bs[mid])


def _ink_score(r: int, g: int, b: int, bg: tuple[int, int, int], kind: MarkKind) -> float:
    dr = float(r - bg[0])
    dg = float(g - bg[1])
    db = float(b - bg[2])
    dist = math.sqrt(dr * dr + dg * dg + db * db)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    bg_lum = 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]
    dark = max(0.0, bg_lum - lum)
    if kind == "seal":
        red_dom = float(r) - float(max(g, b))
        red_boost = max(0.0, red_dom) * 1.35
        return dist * 0.55 + dark * 0.9 + red_boost
    blue_dom = float(b) - float((r + g) / 2)
    blue_boost = max(0.0, blue_dom) * 0.45
    return dist * 0.35 + dark * 1.35 + blue_boost


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - edge0) / max(0.001, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _despeckle(alpha: bytearray, width: int, height: int, min_neighbors: int) -> None:
    nxt = bytearray(alpha)
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            i = y * width + x
            if alpha[i] < 40:
                continue
            n = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    if alpha[(y + dy) * width + (x + dx)] > 40:
                        n += 1
            if n < min_neighbors:
                nxt[i] = 0
    alpha[:] = nxt
