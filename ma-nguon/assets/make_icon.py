# -*- coding: utf-8 -*-
"""Generate crisp multi-size Windows .ico for [K2D CHECK]."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def generate_icon(output_ico: Path) -> Path:
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer rounded dark navy badge
    margin = 24
    radius = 112
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=(14, 22, 46, 255),
        outline=(56, 189, 248, 255),
        width=16,
    )

    # Inner subtle ring
    draw.rounded_rectangle(
        [margin + 24, margin + 24, size - margin - 24, size - margin - 24],
        radius=radius - 20,
        fill=(19, 28, 56, 255),
        outline=(36, 52, 92, 255),
        width=6,
    )

    # Emerald checkmark emblem (top-center)
    check_pts = [
        (162, 210),
        (232, 280),
        (366, 146),
    ]
    draw.line(check_pts, fill=(34, 197, 94, 255), width=40, joint="curve")
    # Rounded end caps
    for x, y in check_pts:
        r = 20
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(34, 197, 94, 255))

    # Crisp "K2D" text underneath
    font = None
    for font_candidate in (
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(font_candidate).exists():
            font = ImageFont.truetype(font_candidate, 112)
            break
    if font is None:
        font = ImageFont.load_default()

    text = "K2D"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    tx = (size - tw) // 2
    ty = 316
    draw.text((tx, ty), text, font=font, fill=(248, 250, 252, 255))

    output_ico.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        output_ico,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    return output_ico


if __name__ == "__main__":
    ico = Path(__file__).resolve().parent / "k2d_check.ico"
    generate_icon(ico)
    print(f"Generated icon: {ico}")
