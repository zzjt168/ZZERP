#!/usr/bin/env python3
"""把公司统一 logo 同步到各端 App / 网页图标。"""
from __future__ import annotations

from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MASTER = Path(__file__).resolve().parent / "zezong-logo-master-1024.png"
SOURCE = Path(__file__).resolve().parent / "zezong-logo-source-256.png"


def make_icon(src: Image.Image, size: int) -> Image.Image:
    canvas = Image.new("RGB", (size, size), (255, 255, 255))
    pad = int(size * 0.06)
    target = size - pad * 2
    logo = src.convert("RGBA")
    base = Image.new("RGBA", logo.size, (255, 255, 255, 255))
    logo = Image.alpha_composite(base, logo).convert("RGB")
    logo = logo.resize((target, target), Image.Resampling.LANCZOS)
    canvas.paste(logo, (pad, pad))
    return canvas


def main() -> None:
    if not MASTER.exists() and SOURCE.exists():
        make_icon(Image.open(SOURCE), 1024).save(MASTER, "PNG", optimize=True)
    img = Image.open(MASTER)
    pairs = [
        (ROOT / "mobile/ios-seal/ZezongSeal/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png", 1024),
        (ROOT / "mobile/ios-zezong/ZezongZhiguan/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png", 1024),
        (ROOT / "zezong/static/icon-512.png", 512),
        (ROOT / "zezong/static/icon-192.png", 192),
        (ROOT / "mobile/harmony-seal/app/src/main/res/drawable/ic_launcher.png", 512),
    ]
    for path, size in pairs:
        path.parent.mkdir(parents=True, exist_ok=True)
        make_icon(img, size).save(path, "PNG", optimize=True)
        print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
