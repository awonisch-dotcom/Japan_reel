"""Text layers for the reel, rendered once with Pillow as full-frame RGBA images.

All lettering sits in one place, centred in the lower part of the picture:
below the subject, above Instagram's caption area (nothing below y = 1500 of
the 1080x1920 frame), clear of the right-hand buttons, and inside the centre
4:5 crop the home feed shows (y 285-1635).
"""
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features

W, H = 1080, 1920
FONT_DIR = os.environ.get("REEL_FONTS", os.path.join(os.path.dirname(__file__), "fonts"))

TITLE_CY = 1272   # centre of the main title block (over the pond)
LABEL_CY = 1300   # centre of the "n / 5" temple titles
END_CY = 1402     # centre of the thank-you card

WHITE = (255, 255, 255, 255)
RULE = (255, 255, 255, 215)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


LATIN = "CormorantGaramond-500.ttf"
LATIN_BOLD = "CormorantGaramond-600.ttf"
MINCHO = "ShipporiMincho-500.ttf"
MINCHO_BOLD = "ShipporiMincho-600.ttf"

# Cormorant's default figures are old-style (x-height); next to capitals the
# numbers must be set in lining figures, which needs Pillow built with libraqm.
FEATURES = ["lnum"] if features.check("raqm") else None


def advance(draw, c, fnt):
    return draw.textlength(c, font=fnt, features=FEATURES)


def draw_tracked(draw, xy, text, fnt, tracking, fill, hyphen_rise=0):
    """Horizontal text with letter-spacing, centred on x."""
    x, y = xy
    x -= (sum(advance(draw, c, fnt) for c in text) + tracking * (len(text) - 1)) / 2
    for c in text:
        dy = -hyphen_rise if c == "-" else 0  # lift the hyphen to the middle of the capitals
        draw.text((x, y + dy), c, font=fnt, fill=fill, features=FEATURES)
        x += advance(draw, c, fnt) + tracking


def ink_rows(sample, fnt):
    """First and last ink row of `sample` when it is drawn at y = 0."""
    tmp = Image.new("L", (600, 600), 0)
    ImageDraw.Draw(tmp).text((40, 0), sample, font=fnt, fill=255, features=FEATURES)
    box = tmp.getbbox()
    return box[1], box[3]


def put_line(layer, top, text, fnt, tracking, fill=WHITE, sample="H", hyphen_rise=0):
    """Draw a tracked line centred on the frame by its ink, with the top of `sample`
    (a capital for Latin, a full-height character for Japanese) on row `top`.
    Lines are placed by the capitals, not by accents or descenders, so every
    temple title sits on the same rows.  Returns (ink box, row below the sample)."""
    first, last = ink_rows(sample, fnt)
    tmp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw_tracked(ImageDraw.Draw(tmp), (W / 2, top - first), text, fnt, tracking, fill, hyphen_rise)
    x0, y0, x1, y1 = tmp.getbbox()
    dx = round(W / 2 - (x0 + x1) / 2)
    layer.alpha_composite(ImageChops.offset(tmp, dx, 0))
    return (x0 + dx, y0, x1 + dx, y1), top + last - first


def hairlines(layer, box, y, length=120, gap=40):
    """A short rule on either side of the ink box, at row y."""
    d = ImageDraw.Draw(layer)
    for edge, sign in ((box[0], -1), (box[2], 1)):
        xa = edge + sign * gap
        d.line([(xa, y), (xa + sign * length, y)], fill=RULE, width=2)


def with_shadow(layer, blur=16, strength=0.55, offset=(0, 3), spread=5):
    """Dark halo behind the glyphs so white text holds on bright foliage.

    The alpha is thickened before it is blurred: a blurred hairline casts almost
    no shadow, so without this the thin strokes get the least help of all.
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


def scrim(cy, spread, strength):
    """Soft shade centred behind a block of lettering, as (H, W, 1) darkening
    factors in 0..strength.  It is only applied while the lettering is up."""
    y = (np.arange(H, dtype=np.float32)[:, None] - cy) / spread
    x = (np.arange(W, dtype=np.float32)[None, :] - W / 2) / 470.0
    return (strength * np.exp(-0.5 * y * y) * np.exp(-0.5 * x ** 4))[..., None].astype(np.float32)


def title_card(cy=TITLE_CY, top_line=True, bottom_line=True):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    small = font(LATIN_BOLD, 46)
    y = cy - 201
    if top_line:
        _, below = put_line(layer, y, "AUTUMN 2026", small, 15)
        y = below + 44
    else:
        y += 73
    # the wordmark stays left of x = 950 (the right-hand buttons)
    _, below = put_line(layer, y, "KYOTO", font(LATIN, 190), 26)
    box, below = put_line(layer, below + 56, "京都", font(MINCHO, 76), 44, sample="都")
    hairlines(layer, box, (box[1] + box[3]) // 2, length=150, gap=46)
    if bottom_line:
        put_line(layer, below + 52, "FIVE TEMPLES", small, 15)
    return with_shadow(layer, blur=20, strength=0.75, spread=8)


def counter_label(number, total, kanji, latin, cy=LABEL_CY):
    """"n / 5", the temple's name and its kanji, stacked and centred."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y = cy - 106
    box, below = put_line(layer, y, f"{number} / {total}", font(LATIN_BOLD, 72), 6, sample="5")
    hairlines(layer, box, (y + below) // 2, length=96, gap=30)
    # the gap leaves room for the macron of RURIKŌ-IN under the figures
    _, below = put_line(layer, below + 32, latin.upper(), font(LATIN_BOLD, 90), 11, hyphen_rise=8)
    put_line(layer, below + 24, kanji, font(MINCHO_BOLD, 54), 20, sample="寺")
    return with_shadow(layer, blur=18, strength=0.88, spread=7)


def end_card(cy=END_CY):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    y = cy - 86
    _, below = put_line(layer, y, "ありがとう", font(MINCHO, 84), 20, sample="あ")
    ImageDraw.Draw(layer).line([(W // 2 - 90, below + 30), (W // 2 + 90, below + 30)], fill=RULE, width=2)
    put_line(layer, below + 60, "ARIGATŌ, JAPAN", font(LATIN_BOLD, 54), 17)
    return with_shadow(layer, blur=20, strength=0.8, spread=6)
