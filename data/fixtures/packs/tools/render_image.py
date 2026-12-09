"""Scan and image renderer (NFR9.2): a 150 dpi raster page with a fixed-seed skew and speckle noise.

Drawing is by Pillow. Latin text uses Pillow's bundled scalable font; Devanagari runs use the committed
Noto Sans Devanagari file with Raqm shaping. A stain over one chosen line makes that value unreadable on
purpose (the abstention case, BR3.5). The marker is printed in the pixels and stored as PNG text.
"""

from __future__ import annotations

import io
import random
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo
from render_pdf import split_runs

from fixture_checks.identifiers import MARKER

DPI = 150
PAGE_SIZE = (1240, 1754)  # A4 at 150 dpi
MARGIN = 90
LINE_HEIGHT = 34
FONT_SIZE = 24
SKEW_DEGREES = 0.6
SPECKLES = 2500


def _fonts(font_path: Path) -> tuple[ImageFont.FreeTypeFont, ImageFont.FreeTypeFont]:
    latin = ImageFont.load_default(size=FONT_SIZE)
    devanagari = ImageFont.truetype(str(font_path), FONT_SIZE, layout_engine=ImageFont.Layout.RAQM)
    return latin, devanagari  # type: ignore[return-value]


def render_page(
    lines: Sequence[str], font_path: Path, seed: int, stain_prefix: str | None = None
) -> Image.Image:
    """Draw the lines on a white page, optionally stain the value of the line starting with ``stain_prefix``."""
    latin, devanagari = _fonts(font_path)
    page = Image.new("L", PAGE_SIZE, 255)
    draw = ImageDraw.Draw(page)
    stain_box: tuple[float, float, float, float] | None = None
    for index, line in enumerate(lines):
        baseline = MARGIN + (index + 1) * LINE_HEIGHT
        x = float(MARGIN)
        for is_devanagari, run in split_runs(line):
            font = devanagari if is_devanagari else latin
            draw.text((x, baseline), run, font=font, fill=20, anchor="ls")
            x += draw.textlength(run, font=font)
        if stain_prefix and line.startswith(stain_prefix):
            value_start = MARGIN + draw.textlength(stain_prefix, font=latin)
            stain_box = (value_start + 10, baseline - 25, x + 12, baseline + 7)
    if stain_box is not None:
        left, top, right, bottom = stain_box
        draw.ellipse((left - 8, top - 5, right + 8, bottom + 5), fill=185)  # halo
        draw.ellipse(stain_box, fill=55)  # opaque centre: the value cannot be read
    rng = random.Random(seed)  # noqa: S311 - fixed seed for reproducible speckle, not security
    for _ in range(SPECKLES):
        cx, cy = rng.randrange(PAGE_SIZE[0]), rng.randrange(PAGE_SIZE[1])
        draw.ellipse((cx - 1, cy - 1, cx + 1, cy + 1), fill=rng.randrange(110, 200))
    return page.rotate(SKEW_DEGREES, resample=Image.Resampling.BICUBIC, fillcolor=255)


def render_png(
    lines: Sequence[str], font_path: Path, seed: int, stain_prefix: str | None = None
) -> bytes:
    """A PNG page with the marker in a text chunk."""
    page = render_page(lines, font_path, seed, stain_prefix)
    info = PngInfo()
    info.add_text("Comment", MARKER)
    buffer = io.BytesIO()
    page.save(buffer, "PNG", pnginfo=info, dpi=(DPI, DPI), compress_level=9)
    return buffer.getvalue()
