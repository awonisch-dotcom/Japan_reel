"""Text layers for the reel, rendered once with Pillow as full-frame RGBA images.

Everything stays inside the Instagram Reels safe area: nothing in the top
~250 px, the bottom ~420 px or the right-hand ~130 px of the 1080x1920 frame.
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FONT_DIR = os.environ.get("REEL_FONTS", os.path.join(os.path.dirname(__file__), "fonts"))


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


LATIN_LIGHT = "CormorantGaramond-300.ttf"
LATIN = "CormorantGaramond-500.ttf"
LATIN_BOLD = "CormorantGaramond-600.ttf"
MINCHO = "ShipporiMincho-500.ttf"
MINCHO_BOLD = "ShipporiMincho-600.ttf"


def tracked_width(draw, text, fnt, tracking):
    return sum(draw.textlength(c, font=fnt) for c in text) + tracking * (len(text) - 1)


def draw_tracked(draw, xy, text, fnt, tracking, fill, anchor="l"):
    """Horizontal text with letter-spacing. anchor: 'l' left or 'm' centred on x."""
    x, y = xy
    if anchor == "m":
        x -= tracked_width(draw, text, fnt, tracking) / 2
    for c in text:
        draw.text((x, y), c, font=fnt, fill=fill)
        x += draw.textlength(c, font=fnt) + tracking


def with_shadow(layer, blur=14, strength=0.55, offset=(0, 3)):
    """Soft dark halo behind the glyphs so white text holds on bright foliage."""
    alpha = layer.split()[3]
    shadow_a = alpha.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, int(v * 2.2 * strength)))
    tight_a = alpha.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * 1.2 * strength)))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for a in (shadow_a, tight_a):
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sh.putalpha(a)
        shifted = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        shifted.paste(sh, offset)
        out = Image.alpha_composite(out, shifted)
    return Image.alpha_composite(out, layer)


def place_label(kanji, latin, x=92, top=600):
    """Vertical kanji (tategaki) with the romanised name running alongside."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    kf = font(MINCHO_BOLD, 84)
    step = 96
    for i, ch in enumerate(kanji):
        d.text((x + 42, top + i * step + 42), ch, font=kf, fill=(255, 255, 255, 255), anchor="mm")
    col_h = len(kanji) * step - 12
    # hairline + rotated latin
    lx = x + 108
    d.line([(lx, top + 4), (lx, top + col_h)], fill=(255, 255, 255, 190), width=2)
    lf = font(LATIN_BOLD, 42)
    text = latin.upper()
    tw = int(tracked_width(d, text, lf, 9)) + 8
    strip = Image.new("RGBA", (tw, 68), (0, 0, 0, 0))
    draw_tracked(ImageDraw.Draw(strip), (2, 6), text, lf, 9, (255, 255, 255, 255))
    strip = strip.rotate(-90, expand=True)
    layer.alpha_composite(strip, (lx + 14, top + 2))
    return with_shadow(layer)


def title_card(cy=760):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W // 2
    white = (255, 255, 255, 255)
    draw_tracked(d, (cx + 9, cy - 202), "JAPAN  ·  AUTUMN 2026", font(LATIN_BOLD, 44), 14, white, anchor="m")
    big = font(LATIN, 232)
    draw_tracked(d, (cx + 16, cy - 150), "KYOTO", big, 32, white, anchor="m")
    # kanji flanked by hairlines
    kf = font(MINCHO, 76)
    kw = tracked_width(d, "京都", kf, 44)
    ky = cy + 122
    draw_tracked(d, (cx + 22, ky), "京都", kf, 44, white, anchor="m")
    for sign in (-1, 1):
        x0 = cx + sign * (kw / 2 + 44)
        d.line([(x0, ky + 56), (x0 + sign * 150, ky + 56)], fill=(255, 255, 255, 200), width=2)
    return with_shadow(layer, blur=18, strength=0.6)


def end_card():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = W // 2, 1010
    white = (255, 255, 255, 255)
    draw_tracked(d, (cx + 11, cy - 150), "ありがとう", font(MINCHO, 104), 22, white, anchor="m")
    d.line([(cx - 90, cy + 8), (cx + 90, cy + 8)], fill=(255, 255, 255, 200), width=2)
    draw_tracked(d, (cx + 8, cy + 36), "ARIGATŌ, JAPAN", font(LATIN_BOLD, 46), 16, white, anchor="m")
    draw_tracked(d, (cx + 6, cy + 108), "NOVEMBER 2026", font(LATIN, 32), 12, (255, 255, 255, 235), anchor="m")
    return with_shadow(layer, blur=20, strength=0.7)


def bottom_scrim(strength=0.42):
    """Gentle darkening behind the end card so it reads over the moving fields."""
    import numpy as np

    y = np.linspace(0, 1, H)[:, None]
    a = np.exp(-((y - 0.535) ** 2) / (2 * 0.13 ** 2)) * strength
    arr = np.zeros((H, W, 4), np.uint8)
    arr[..., 3] = (np.repeat(a, W, axis=1) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")
