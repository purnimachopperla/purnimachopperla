#!/usr/bin/env python3
"""
Convert a cutout portrait photo into a clean, monochrome ASCII-art SVG
(purnima-ascii.svg) consumed by scripts/render_readme_cards.py.

Uses PIL + NumPy (no OpenCV/rembg needed since the source portrait already has
an alpha cutout). Applies gentle tone stretching and difference-of-Gaussians
ridge darkening so eyes, brows, smile, hair, and collar read sharply at ASCII
resolution.
"""
import html
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "source-photo.webp")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "purnima-ascii.svg")

COLS = int(os.environ.get("COLS", 180))
ART_W_TARGET = 800
CELL_W = ART_W_TARGET / COLS
CELL_H = CELL_W * 15 / 8
ROWS = round(COLS * 8 / 15)  # 96 rows
RAMP = " .`:-=+*cs#%@"

GAMMA = 1.08
WHITE_FLOOR = 0.86
LINE_WEIGHT = 0.92

PAD = 20
TITLEBAR_H = 30
STATUS_H = 30
ART_W = COLS * CELL_W
ART_H = ROWS * CELL_H
CANVAS_W = ART_W + PAD * 2
CANVAS_H = TITLEBAR_H + ART_H + STATUS_H + PAD

BG = "#14110f"
BG2 = "#1e1a17"
FRAME = "#322b26"
TITLE_TEXT = "#b3a89d"
INK = "#1c1917"
DARK_INK = "#f5efe7"


def build_ascii_rows(src_path):
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    # Frame head + upper shoulders tightly (top 78% of height, centered square)
    crop_h = int(h * 0.78)
    side = min(w, crop_h)
    left = max(0, (w - side) // 2)
    top = 0
    im = im.crop((left, top, left + side, top + side))

    rgba = np.array(im)
    alpha = rgba[:, :, 3].astype(np.float32) / 255.0
    rgb = rgba[:, :, :3].astype(np.float32)
    # Luminance (Rec. 601)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    # Stretch luminance over the subject only so skin lands bright & hair/shirt rich
    fg_mask = alpha > 0.5
    lo, hi = np.percentile(gray[fg_mask], [4, 94])
    tone = np.clip((gray - lo) / max(hi - lo, 1.0), 0.0, 1.0)

    # Difference-of-Gaussians ridge darkening for crisp facial features
    gray_img = Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8), mode="L")
    fine = np.array(gray_img.filter(ImageFilter.GaussianBlur(radius=1.5)), dtype=np.float32)
    coarse = np.array(gray_img.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32)
    ridges = np.clip((coarse - fine) / 38.0, 0.0, 1.0)

    # Slight skin smoothing on tone, preserving edges via ridge subtraction
    tone_img = Image.fromarray(np.clip(tone * 255.0, 0, 255).astype(np.uint8), mode="L")
    tone_smooth = np.array(tone_img.filter(ImageFilter.GaussianBlur(radius=1.8)), dtype=np.float32) / 255.0
    out = np.clip(tone_smooth - LINE_WEIGHT * ridges, 0.0, 1.0)

    # Composite subject onto pure white outside alpha mask
    out = out * alpha + 1.0 * (1.0 - alpha)

    # Downsample to COLS x ROWS
    final_img = Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), mode="L")
    final_img = final_img.resize((COLS, ROWS), Image.Resampling.LANCZOS)
    px = np.array(final_img, dtype=np.float32) / 255.0

    # Also downsample alpha so background cells are guaranteed blank
    alpha_small = np.array(
        Image.fromarray((alpha * 255).astype(np.uint8), mode="L").resize((COLS, ROWS), Image.Resampling.LANCZOS),
        dtype=np.float32,
    ) / 255.0

    rows_txt = []
    for y in range(ROWS):
        chars = []
        for x in range(COLS):
            if alpha_small[y, x] < 0.25:
                chars.append(" ")
                continue
            lum = pow(float(px[y, x]), GAMMA)
            if lum >= WHITE_FLOOR:
                chars.append(" ")
                continue
            idx = int((1.0 - lum) * (len(RAMP) - 1) + 0.5)
            idx = max(0, min(len(RAMP) - 1, idx))
            chars.append(RAMP[idx])
        rows_txt.append("".join(chars))
    return rows_txt


def write_svg(rows_txt, out_path):
    art_top = TITLEBAR_H + PAD * 0.35
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient></defs>',
        f'<rect width="{CANVAS_W}" height="{CANVAS_H}" rx="12" fill="url(#bg)"/>',
        f'<rect x="0.5" y="0.5" width="{CANVAS_W - 1}" height="{CANVAS_H - 1}" rx="12" fill="none" stroke="{FRAME}"/>',
    ]
    for i, row in enumerate(rows_txt):
        y = art_top + i * CELL_H + CELL_H * 0.75
        parts.append(
            f'<text xml:space="preserve" x="{PAD}" y="{y:.1f}" fill="{DARK_INK}" '
            f'font-size="7.2" textLength="{ART_W:.1f}" lengthAdjust="spacing">{html.escape(row)}</text>'
        )
    parts.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    print(f"wrote {out_path} ({ROWS} rows x {COLS} cols)")


if __name__ == "__main__":
    rows = build_ascii_rows(SRC)
    write_svg(rows, OUT)
