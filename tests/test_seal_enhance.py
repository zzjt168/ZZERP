"""盖章前文档增强：暗角/阴影不得被压成纯黑。"""
from __future__ import annotations

from PIL import Image, ImageDraw

from zezong.seal_stamp import enhance_document_image


def _shadow_photo() -> Image.Image:
    im = Image.new("RGB", (400, 400), (235, 235, 230))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 280, 140, 400), fill=(70, 70, 75))
    d.text((200, 100), "TEXT", fill=(20, 20, 20))
    return im


def test_scan_keeps_shadow_grey():
    out = enhance_document_image(_shadow_photo(), mode="scan").convert("L")
    patch = out.crop((10, 290, 130, 390))
    px = list(patch.getdata())
    assert sum(px) / len(px) > 55
    assert sum(1 for v in px if v < 20) / len(px) < 0.02


def test_scan_whitens_paper():
    out = enhance_document_image(_shadow_photo(), mode="scan").convert("L")
    assert out.getpixel((300, 300)) >= 235


def test_bw_shadow_not_solid_black():
    out = enhance_document_image(_shadow_photo(), mode="bw").convert("L")
    patch = out.crop((10, 290, 130, 390))
    px = list(patch.getdata())
    assert sum(1 for v in px if v < 20) / len(px) < 0.5
