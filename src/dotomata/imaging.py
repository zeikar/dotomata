"""Deterministic PNG/GIF encoding, and the pixel comparison verify uses for PNGs."""

from __future__ import annotations

import hashlib
import io
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def png_bytes(pixels: np.ndarray) -> bytes:
    """RGBA, or RGB for an opaque image (the design reference on magenta)."""
    buf = io.BytesIO()
    # Fixed settings and no text/time chunks: same pixels give the same bytes.
    mode = "RGBA" if pixels.shape[2] == 4 else "RGB"
    Image.fromarray(pixels, mode).save(buf, format="PNG", optimize=False, compress_level=9)
    return buf.getvalue()


def same_png(a: bytes, b: bytes) -> bool:
    """Equal size, mode and pixels. Pillow's zlib-ng compresses differently per CPU
    (macOS arm64 and Linux x86_64 give different bytes for the same pixels), so
    verify compares decoded images rather than file bytes."""
    if a == b:
        return True
    try:
        ia, ib = _checked_png(a), _checked_png(b)
    except (OSError, SyntaxError, ValueError):  # Pillow raises SyntaxError for a bad chunk CRC
        return False
    return ia.mode == ib.mode and ia.size == ib.size and np.array_equal(np.asarray(ia), np.asarray(ib))


def pixels_sha256(data: bytes) -> str:
    """Hash of what same_png compares. A file it would not accept is hashed as it is, so it matches no good one."""
    try:
        im = _checked_png(data)
    except (OSError, SyntaxError, ValueError):
        return hashlib.sha256(data).hexdigest()
    return hashlib.sha256(f"{im.mode} {im.size[0]}x{im.size[1]} ".encode() + np.asarray(im).tobytes()).hexdigest()


def _checked_png(data: bytes) -> Image.Image:
    # verify() reads every chunk and its CRC, so a truncated or damaged file that
    # would still decode is not taken for its pixels.
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG":
            raise ValueError(f"not a PNG: {im.format}")
        im.verify()
    im = Image.open(io.BytesIO(data))
    im.load()
    # Decoding drops what png_bytes never writes: other bit depths (16-bit reads as
    # 8-bit) and extra chunks such as tRNS, which would make a colour transparent.
    if data[24] != 8 or im.info:
        raise ValueError(f"not a plain 8-bit PNG: depth {data[24]}, chunks {sorted(im.info)}")
    return im


def zoom(rgba: np.ndarray, factor: int) -> np.ndarray:
    return np.repeat(np.repeat(rgba, factor, axis=0), factor, axis=1)


def flatten(rgba: np.ndarray, background) -> np.ndarray:
    """Puts transparent pixels on an opaque background for previews."""
    out = np.empty(rgba.shape[:2] + (3,), dtype=np.uint8)
    out[:] = background
    mask = rgba[..., 3] == 255
    out[mask] = rgba[mask, 0:3]
    return out


# A 25x36 grid at the 4x zoom came out 100x144 px, too small to read cell coordinates or a face from.
RULED_MIN_SIDE = 600
RULER_MARGIN = 28


def ruled_zoom(rgba: np.ndarray, factor: int, background) -> np.ndarray:
    """A grid's preview for finding cells by eye: enlarged by `factor`, or more so its longer side
    reaches RULED_MIN_SIDE, on the background, with cell numbers along the top and left edges (as
    often as they fit: every 5, 10, 20... cells), a tick per cell there, and, when cells are at
    least 5 px, a guide line every 10 cells across the picture. Returns RGB."""
    h, w = rgba.shape[:2]
    k = max(factor, math.ceil(RULED_MIN_SIDE / max(h, w, 1)))
    m = RULER_MARGIN
    bg = tuple(int(c) for c in background)
    img = Image.new("RGB", (w * k + m, h * k + m), bg)
    img.paste(Image.fromarray(flatten(zoom(rgba, k), background)), (m, m))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=12)
    # Ink that reads on the background, whatever colour the config gives it; guides halfway between.
    ink = (20, 20, 20) if sum(w_ * c for w_, c in zip((299, 587, 114), bg)) > 128_000 else (235, 235, 235)
    guide = tuple((a + b) // 2 for a, b in zip(ink, bg))
    widest = font.getlength(str(max(w, h)))
    step = next((s for s in (5, 10, 20, 50, 100, 200, 500) if s * k >= max(widest + 8, 14)), 1000)
    for n in range(0, max(w, h) + 1):
        major = n % 5 == 0
        if n <= w:
            x = min(m + n * k, img.width - 1)
            draw.line([(x, m - (8 if major else 4)), (x, m - 1)], fill=ink)
            if k >= 5 and n % 10 == 0 and 0 < n < w:
                draw.line([(x, m), (x, m + h * k - 1)], fill=guide)
            if n % step == 0 and n < w and x + 2 + font.getlength(str(n)) <= img.width:
                draw.text((x + 2, 1), str(n), fill=ink, font=font)
        if n <= h:
            y = min(m + n * k, img.height - 1)
            draw.line([(m - (8 if major else 4), y), (m - 1, y)], fill=ink)
            if k >= 5 and n % 10 == 0 and 0 < n < h:
                draw.line([(m, y), (m + w * k - 1, y)], fill=guide)
            if n % step == 0 and n < h and y + 14 <= img.height:
                draw.text((1, y + 1), str(n), fill=ink, font=font)
    return np.asarray(img)


def gif_bytes(frames: list[np.ndarray], durations_ms: list[int], background) -> bytes:
    """Encodes flattened RGB frames with one shared, explicit palette."""
    def keys(a: np.ndarray) -> np.ndarray:
        a = a.astype(np.int32)
        return (a[..., 0] << 16) | (a[..., 1] << 8) | a[..., 2]

    bg_key = int(keys(np.array(background, dtype=np.uint8)))
    found = np.unique(np.concatenate([keys(f).ravel() for f in frames]))
    # Background first, then the rest in sorted order: a fixed palette layout.
    ordered = np.concatenate([[bg_key], found[found != bg_key]]).astype(np.int32)
    if len(ordered) > 256:
        raise ValueError(f"preview GIF needs {len(ordered)} colors, more than 256")
    order = np.argsort(ordered, kind="stable")
    sorted_keys = ordered[order]
    flat_palette = []
    for k in ordered.tolist():
        flat_palette += [(k >> 16) & 255, (k >> 8) & 255, k & 255]
    flat_palette += [0] * (3 * (256 - len(ordered)))
    images = []
    for frame in frames:
        idx = order[np.searchsorted(sorted_keys, keys(frame))].astype(np.uint8)
        im = Image.fromarray(idx, "P")
        im.putpalette(flat_palette)
        images.append(im)
    buf = io.BytesIO()
    images[0].save(buf, format="GIF", save_all=True, append_images=images[1:], duration=durations_ms,
                   loop=0, disposal=1, optimize=False)
    return buf.getvalue()


def load_rgba(path) -> tuple[np.ndarray, np.ndarray | None]:
    """Returns (rgb uint8, alpha uint8 or None)."""
    with Image.open(path) as im:
        im.load()
        has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        rgba = np.array(im.convert("RGBA"))
    return rgba[..., 0:3].copy(), (rgba[..., 3].copy() if has_alpha else None)
