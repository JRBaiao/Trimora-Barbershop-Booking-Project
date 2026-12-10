#!/usr/bin/env python3
"""Generate every Trimora logo asset from the master artwork.

    backend/.venv/bin/python scripts/build_brand_assets.py [path/to/logo.png]

The master (default: brand/trimora-logo.png) is the black-and-gold logo on a
plain light background. The script separates the two inks from the
background, so each can be recoloured, and writes:

  frontend/src/assets/brand/        monogram, wordmark and stacked logo for the
                                    dark website (cream + gold, transparent)
  frontend/public/                  favicon.ico, icon-192.png, apple-touch-icon.png
  backend/apps/core/static/trimora/ monogram for the admin header
  brand/                            stacked logo PNGs for light and dark
                                    backgrounds (print, social, email)

Needs only Pillow, which the backend already installs.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "brand" / "trimora-logo.png"

# Brand palette.
INK = (16, 16, 16)  # #101010
CREAM = (247, 245, 240)  # #F7F5F0
GOLD = (198, 161, 91)  # #C6A15B

# Alpha below LOW is background noise, above HIGH is solid ink.
LOW, HIGH = 0.08, 0.92

Separation = list[tuple[int, float]]  # per pixel: (ink index, coverage 0..1)


def pixels_of(img: Image.Image) -> list[tuple[int, int, int]]:
    # Pillow 12.1+ renamed getdata(); keep older versions working.
    flatten = getattr(img, "get_flattened_data", None) or img.getdata
    return list(flatten())


def mean(pixels: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    return tuple(round(sum(p[c] for p in pixels) / len(pixels)) for c in range(3))  # type: ignore[return-value]


def luminance(p: tuple[int, int, int]) -> float:
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]


def sample_colours(img: Image.Image) -> tuple[tuple[int, int, int], ...]:
    """Background, dark ink and gold ink as they appear in the master."""
    w, h = img.size
    px = img.load()
    border = [px[x, y] for x in range(0, w, 7) for y in (0, 1, h - 2, h - 1)]
    border += [px[x, y] for y in range(0, h, 7) for x in (0, 1, w - 2, w - 1)]
    background = sorted(border, key=luminance)[len(border) // 2]

    pixels = pixels_of(img)
    dark = mean([p for p in pixels if luminance(p) < 50])
    gold = mean([p for p in pixels if p[0] - p[2] > 70 and 90 < luminance(p) < 190])
    return background, dark, gold


def separate(img: Image.Image) -> Separation:
    """Express each pixel as background plus some coverage of one ink."""
    background, *inks = sample_colours(img)
    vectors = [tuple(ink[c] - background[c] for c in range(3)) for ink in inks]
    norms = [sum(v * v for v in vec) for vec in vectors]
    result: Separation = []
    for p in pixels_of(img):
        d = (p[0] - background[0], p[1] - background[1], p[2] - background[2])
        best = (0, 0.0, float("inf"))
        for index, (v, n) in enumerate(zip(vectors, norms)):
            a = min(1.0, max(0.0, (d[0] * v[0] + d[1] * v[1] + d[2] * v[2]) / n))
            residual = (d[0] - a * v[0]) ** 2 + (d[1] - a * v[1]) ** 2 + (d[2] - a * v[2]) ** 2
            if residual < best[2]:
                best = (index, a, residual)
        coverage = min(1.0, max(0.0, (best[1] - LOW) / (HIGH - LOW)))
        result.append((best[0], coverage))
    return result


def render(size: tuple[int, int], separation: Separation, dark: tuple, gold: tuple) -> Image.Image:
    colours = (dark, gold)
    image = Image.new("RGBA", size)
    image.putdata([(*colours[ink], round(a * 255)) for ink, a in separation])
    return image


def resize(image: Image.Image, *, height: int) -> Image.Image:
    width = round(image.width * height / image.height)
    # Resample premultiplied, so transparent pixels don't tint the edges.
    return image.convert("RGBa").resize((width, height), Image.LANCZOS).convert("RGBA")


def pad(image: Image.Image, ratio: float) -> Image.Image:
    margin = round(image.height * ratio)
    canvas = Image.new("RGBA", (image.width + 2 * margin, image.height + 2 * margin))
    canvas.paste(image, (margin, margin))
    return canvas


def split_rows(image: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Split the stacked logo at the widest empty band: monogram above, wordmark below."""
    alpha = image.getchannel("A")
    w, h = image.size
    filled = [alpha.crop((0, y, w, y + 1)).getbbox() is not None for y in range(h)]
    best_start, best_len, start = 0, 0, None
    for y, has_ink in enumerate(filled + [True]):
        if not has_ink and start is None:
            start = y
        elif has_ink and start is not None:
            if y - start > best_len:
                best_start, best_len = start, y - start
            start = None
    cut = best_start + best_len // 2
    top, bottom = image.crop((0, 0, w, cut)), image.crop((0, cut, w, h))
    return top.crop(top.getbbox()), bottom.crop(bottom.getbbox())


def icon(mark: Image.Image, size: int, fill: float = 0.74) -> Image.Image:
    tile = Image.new("RGBA", (size, size), (*INK, 255))
    scaled = resize(mark, height=round(size * fill))
    if scaled.width > size * 0.9:
        scaled = scaled.resize((round(size * 0.9), round(scaled.height * size * 0.9 / scaled.width)), Image.LANCZOS)
    tile.alpha_composite(scaled, ((size - scaled.width) // 2, (size - scaled.height) // 2))
    return tile


def save_webp(image: Image.Image, path: Path) -> None:
    image.save(path, "WEBP", lossless=True, method=6)
    print(f"  {path.relative_to(ROOT)}  {image.width}x{image.height}  {path.stat().st_size // 1024} KB")


def save_png(image: Image.Image, path: Path) -> None:
    image.save(path, "PNG", optimize=True)
    print(f"  {path.relative_to(ROOT)}  {image.width}x{image.height}  {path.stat().st_size // 1024} KB")


def main() -> None:
    master = Image.open(SOURCE).convert("RGB")
    print(f"Separating inks in {SOURCE.relative_to(ROOT) if SOURCE.is_relative_to(ROOT) else SOURCE} …")
    separation = separate(master)

    light = render(master.size, separation, CREAM, GOLD)  # for dark backgrounds
    dark = render(master.size, separation, INK, GOLD)  # for light backgrounds
    light = light.crop(light.getbbox())
    dark = dark.crop(dark.getbbox())
    monogram, wordmark = split_rows(light)

    web = ROOT / "frontend" / "src" / "assets" / "brand"
    public = ROOT / "frontend" / "public"
    admin = ROOT / "backend" / "apps" / "core" / "static" / "trimora"
    for folder in (web, public, admin):
        folder.mkdir(parents=True, exist_ok=True)

    print("Website:")
    save_webp(resize(monogram, height=192), web / "trimora-monogram-light.webp")
    save_webp(resize(wordmark, height=96), web / "trimora-wordmark-light.webp")
    save_webp(resize(light, height=480), web / "trimora-logo-light.webp")

    print("Icons:")
    icon(monogram, 48).save(public / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print(f"  {(public / 'favicon.ico').relative_to(ROOT)}  16/32/48")
    save_png(icon(monogram, 192), public / "icon-192.png")
    save_png(icon(monogram, 180).convert("RGB"), public / "apple-touch-icon.png")

    print("Admin:")
    save_png(resize(monogram, height=96), admin / "logo-mark-light.png")

    print("Brand kit:")
    save_png(pad(resize(dark, height=1000), 0.12), ROOT / "brand" / "trimora-logo-on-light.png")
    save_png(pad(resize(light, height=1000), 0.12), ROOT / "brand" / "trimora-logo-on-dark.png")


if __name__ == "__main__":
    main()
