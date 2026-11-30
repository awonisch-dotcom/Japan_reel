"""Text layers for the reel, rendered once with Pillow as full-frame RGBA images.

Everything stays inside the Instagram Reels safe area: nothing in the top
~250 px, the bottom ~420 px or the right-hand ~130 px of the 1080x1920 frame.
It also stays inside the centre 4:5 crop the home feed shows (y 285-1635).
"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features

W, H = 1080, 1920
FONT_DIR = os.environ.get("REEL_FONTS", os.path.join(os.path.dirname(__file__), "fonts"))


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


LATIN_LIGHT = "CormorantGaramond-300.ttf"
LATIN = "CormorantGaramond-500.ttf"
LATIN_BOLD = "CormorantGaramond-600.ttf"
MINCHO = "ShipporiMincho-500.ttf"
MINCHO_BOLD = "ShipporiMincho-600.ttf"

# Cormorant's default figures are old-style (x-height); next to capitals the
# year must be set in lining figures.
FEATURES = ["lnum"] if features.check("raqm") else None


def advance(draw, c, fnt):
    return draw.textlength(c, font=fnt, features=FEATURES)


def tracked_width(draw, text, fnt, tracking):
    return sum(advance(draw, c, fnt) for c in text) + tracking * (len(text) - 1)


def draw_tracked(draw, xy, text, fnt, tracking, fill, anchor="l", hyphen_rise=0, stroke=0):
    """Horizontal text with letter-spacing. anchor: 'l' left or 'm' centred on x."""
    x, y = xy
    if anchor == "m":
        x -= tracked_width(draw, text, fnt, tracking) / 2
    for c in text:
        dy = -hyphen_rise if c == "-" else 0  # lift the hyphen to the middle of the capitals
        draw.text((x, y + dy), c, font=fnt, fill=fill, features=FEATURES, stroke_width=stroke, stroke_fill=fill)
        x += advance(draw, c, fnt) + tracking


def draw_centred(layer, cx, y, text, fnt, tracking, fill):
    """Tracked line centred on cx by its ink, not by its advance boxes.  Returns the ink box."""
    tmp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw_tracked(ImageDraw.Draw(tmp), (cx, y), text, fnt, tracking, fill, anchor="m")
    x0, y0, x1, y1 = tmp.getbbox()
    dx = round(cx - (x0 + x1) / 2)
    layer.alpha_composite(ImageChops.offset(tmp, dx, 0))
    return x0 + dx, y0, x1 + dx, y1


def with_shadow(layer, blur=16, strength=0.55, offset=(0, 3), spread=5):
    """Dark halo behind the glyphs so white text holds on bright foliage.

    The alpha is thickened before it is blurred: a blurred hairline casts almost
    no shadow, so without this the thin Latin line gets the least help of all.
    """
    alpha = layer.split()[3]
    wide = alpha.filter(ImageFilter.MaxFilter(2 * spread + 1)).filter(ImageFilter.GaussianBlur(blur))
    wide = wide.point(lambda v: min(255, int(v * strength)))
    tight = alpha.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(2.5))
    tight = tight.point(lambda v: min(255, int(v * 0.85)))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for a in (wide, tight):
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sh.putalpha(a)
        shifted = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        shifted.paste(sh, offset)
        out = Image.alpha_composite(out, shifted)
    return Image.alpha_composite(out, layer)


def place_label(kanji, latin, x=92, top=600):
    """Vertical kanji (tategaki) with the romanised name running alongside.

    The Latin line is letter-spaced to end level with the last kanji; a name too
    long for that keeps a minimum spacing and the hairline grows with it.
    """
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    kf = font(MINCHO_BOLD, 84)
    step = 100
    for i, ch in enumerate(kanji):
        d.text((x + 42, top + i * step + 42), ch, font=kf, fill=(255, 255, 255, 255), anchor="mm")
    col_h = (len(kanji) - 1) * step + 84
    lf = font(LATIN_BOLD, 44)
    text = latin.upper()
    natural = tracked_width(d, text, lf, 0)
    tracking = max(6.0, (col_h - 8 - natural) / (len(text) - 1))
    length = natural + tracking * (len(text) - 1)
    rule = max(col_h, length + 8)
    lx = x + 108
    d.line([(lx, top + 2), (lx, top + rule - 2)], fill=(255, 255, 255, 215), width=2)
    strip = Image.new("RGBA", (int(length) + 12, 76), (0, 0, 0, 0))
    draw_tracked(ImageDraw.Draw(strip), (4, 8), text, lf, tracking, (255, 255, 255, 255), hyphen_rise=4, stroke=0.5)
    strip = strip.rotate(-90, expand=True)
    layer.alpha_composite(strip, (lx + 12, top))
    return with_shadow(layer)


def title_card(cy=760, top_line=True):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W // 2
    white = (255, 255, 255, 255)
    if top_line:
        draw_centred(layer, cx, cy - 196, "JAPAN · AUTUMN 2026", font(LATIN_BOLD, 46), 14, white)
    # sized so the wordmark stays left of x=950 even at the end of its drift
    draw_centred(layer, cx, cy - 132, "KYOTO", font(LATIN, 204), 26, white)
    # kanji flanked by hairlines, the same gap on both sides
    ky = cy + 118
    x0, _, x1, _ = draw_centred(layer, cx, ky, "京都", font(MINCHO, 76), 44, white)
    for x_in, sign in ((x0, -1), (x1, 1)):
        xa = x_in + sign * 46
        d.line([(xa, ky + 56), (xa + sign * 150, ky + 56)], fill=(255, 255, 255, 215), width=2)
    return with_shadow(layer, blur=20, strength=0.62, spread=8)


def end_card():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = W // 2, 1010
    white = (255, 255, 255, 255)
    draw_centred(layer, cx, cy - 150, "ありがとう", font(MINCHO, 104), 22, white)
    d.line([(cx - 90, cy + 8), (cx + 90, cy + 8)], fill=(255, 255, 255, 215), width=2)
    draw_centred(layer, cx, cy + 36, "ARIGATŌ, JAPAN", font(LATIN_BOLD, 48), 16, white)
    draw_centred(layer, cx, cy + 112, "NOVEMBER 2026", font(LATIN_BOLD, 38), 12, (255, 255, 255, 240))
    return with_shadow(layer, blur=20, strength=0.7, spread=6)


def bottom_scrim(strength=0.26):
    """Gentle darkening behind the end card so it reads over the moving fields."""
    import numpy as np

    y = np.linspace(0, 1, H)[:, None]
    a = np.exp(-((y - 0.535) ** 2) / (2 * 0.13 ** 2)) * strength
    arr = np.zeros((H, W, 4), np.uint8)
    arr[..., 3] = (np.repeat(a, W, axis=1) * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")
