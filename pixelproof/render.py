"""Rendering helpers: fonts, palettes, themes, axis maths, degradations, pixel masks."""
from __future__ import annotations

import io
import math
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSETS = os.path.join(os.path.dirname(__file__), "assets", "fonts")

# Named colours. Names are what the questions use, so they are deliberately common words.
COLORS = {
    "red": (220, 38, 38),
    "blue": (37, 99, 235),
    "green": (22, 163, 74),
    "orange": (249, 115, 22),
    "purple": (147, 51, 234),
    "yellow": (234, 200, 8),
    "pink": (236, 72, 153),
    "teal": (13, 148, 136),
    "brown": (120, 72, 40),
    "black": (20, 20, 20),
}

THEMES = {
    "light": {"bg": (255, 255, 255), "fg": (40, 40, 40), "grid": (226, 226, 226), "axis": (90, 90, 90)},
    "paper": {"bg": (250, 246, 236), "fg": (50, 45, 40), "grid": (228, 222, 208), "axis": (100, 95, 85)},
    "dark": {"bg": (24, 26, 32), "fg": (232, 232, 232), "grid": (58, 62, 72), "axis": (170, 170, 170)},
}

MIN_COLOR_DIST = 105.0
MASK_TOL = 62.0


def cdist(a, b) -> float:
    return float(math.dist(a, b))


@lru_cache(maxsize=64)
def font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSerif.ttf" if serif else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    return ImageFont.truetype(os.path.join(ASSETS, name), size)


def pick_colors(rng: np.random.Generator, k: int, theme: str, exclude=("black",)) -> list[str]:
    """Pick k colour names that are mutually distinct AND far from background/foreground."""
    t = THEMES[theme]
    names = [n for n in COLORS if n not in exclude]
    names = [n for n in names if cdist(COLORS[n], t["bg"]) >= 120 and cdist(COLORS[n], t["fg"]) >= 90
             and cdist(COLORS[n], t["grid"]) >= 90]
    for _ in range(60):
        chosen: list[str] = []
        for n in rng.permutation(names):
            if all(cdist(COLORS[n], COLORS[m]) >= MIN_COLOR_DIST for m in chosen):
                chosen.append(str(n))
            if len(chosen) == k:
                return chosen
    from .core import Reject
    raise Reject(f"cannot pick {k} distinct colours for theme {theme}")


def nice_axis(max_value: float, target_ticks: int = 5) -> tuple[float, float]:
    """Return (axis_max, step) with 'nice' tick spacing covering max_value."""
    raw = max_value / target_ticks
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if step >= raw:
            break
    axis_max = math.ceil(max_value / step) * step
    if axis_max <= max_value:
        axis_max += step
    return float(axis_max), float(step)


def fmt_num(v: float) -> str:
    return str(int(round(v))) if abs(v - round(v)) < 1e-9 else f"{v:g}"


def text_size(draw: ImageDraw.ImageDraw, text: str, f) -> tuple[int, int]:
    l, t, r, b = draw.textbbox((0, 0), text, font=f)
    return r - l, b - t


def degrade(img: Image.Image, rng: np.random.Generator, difficulty: int) -> tuple[Image.Image, dict]:
    """Realistic capture artefacts for hard tasks (mild enough to keep answers unambiguous)."""
    info = {}
    if difficulty < 3:
        return img, info
    arr = np.asarray(img).astype(np.float32)
    sigma = float(rng.uniform(2.0, 5.0))
    arr += rng.normal(0, sigma, arr.shape)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    info["noise_sigma"] = round(sigma, 2)
    if rng.random() < 0.5:
        r = float(rng.uniform(0.4, 0.8))
        img = img.filter(ImageFilter.GaussianBlur(r))
        info["blur"] = round(r, 2)
    q = int(rng.integers(62, 86))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=q)
    buf.seek(0)
    img = Image.open(buf).convert("RGB")
    info["jpeg_quality"] = q
    return img, info


def color_mask(arr: np.ndarray, rgb, tol: float = MASK_TOL) -> np.ndarray:
    d = np.sqrt(((arr.astype(np.int32) - np.array(rgb, dtype=np.int32)) ** 2).sum(-1))
    return d < tol


def open_mask(mask: np.ndarray, k: int = 3) -> np.ndarray:
    import cv2

    kernel = np.ones((k, k), np.uint8)
    return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, kernel).astype(bool)


def regular_polygon(cx, cy, r, n, rot=0.0):
    return [(cx + r * math.cos(rot + 2 * math.pi * i / n), cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def star_polygon(cx, cy, r, rot=0.0, points=5, inner=0.45):
    pts = []
    for i in range(points * 2):
        rr = r if i % 2 == 0 else r * inner
        a = rot + math.pi * i / points - math.pi / 2
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def supersample(w: int, h: int, bg, scale: int = 2):
    """Create a hi-res canvas for anti-aliased drawing; call finish() to downsample."""
    img = Image.new("RGB", (w * scale, h * scale), bg)
    return img, ImageDraw.Draw(img), scale


def finish(img: Image.Image, w: int, h: int) -> Image.Image:
    return img.resize((w, h), Image.LANCZOS)
