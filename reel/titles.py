"""Text layers for the reel, rendered once with Pillow as full-frame RGBA images.

All type is centred, like a reel made in the Instagram editor, and stays inside
the Reels safe area: nothing in the top ~250 px, the bottom ~420 px or the
right-hand ~130 px of the 1080x1920 frame.
"""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FONT_DIR = os.environ.get("REEL_FONTS", os.path.join(os.path.dirname(__file__), "fonts"))

LATIN = "CormorantGaramond-500.ttf"
LATIN_BOLD = "CormorantGaramond-600.ttf"
LATIN_HEAVY = "CormorantGaramond-700.ttf"
MINCHO = "ShipporiMincho-500.ttf"
MINCHO_BOLD = "ShipporiMincho-600.ttf"
WHITE = (255, 255, 255, 255)
SOFT = (255, 255, 255, 215)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def tracked_width(draw, text, fnt, tracking):
    return sum(draw.textlength(c, font=fnt) for c in text) + tracking * (len(text) - 1)


def centred(draw, y, text, fnt, tracking, fill=WHITE, cx=W / 2):
    """Letter-spaced text centred on cx; returns its width."""
    width = tracked_width(draw, text, fnt, tracking)
    x = cx - width / 2
    for c in text:
        draw.text((x, y), c, font=fnt, fill=fill)
        x += draw.textlength(c, font=fnt) + tracking
    return width


def with_shadow(layer, blur=16, strength=0.6, offset=(0, 3)):
    """Soft dark halo behind the glyphs so white type holds on bright foliage."""
    alpha = layer.split()[3]
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for radius, gain in ((blur, 2.2), (4, 1.3)):
        a = alpha.filter(ImageFilter.GaussianBlur(radius)).point(lambda v, g=gain: min(255, int(v * g * strength)))
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sh.putalpha(a)
        shifted = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        shifted.paste(sh, offset)
        out = Image.alpha_composite(out, shifted)
    return Image.alpha_composite(out, layer)


def title_card(cy=1180):
    """AUTUMN IN / KYOTO / 京都 / FIVE TEMPLES."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W / 2
    centred(d, cy - 204, "AUTUMN IN", font(LATIN_HEAVY, 60), 24)
    centred(d, cy - 138, "KYOTO", font(LATIN, 204), 40)
    kf = font(MINCHO, 78)
    kw = centred(d, cy + 122, "京都", kf, 46)
    for sign in (-1, 1):
        x0 = cx + sign * (kw / 2 + 44)
        d.line([(x0, cy + 178), (x0 + sign * 150, cy + 178)], fill=(255, 255, 255, 210), width=3)
    centred(d, cy + 254, "FIVE TEMPLES", font(LATIN_HEAVY, 52), 22)
    return with_shadow(layer, blur=20, strength=0.65)


def place_label(number, latin, kanji, total=5, cy=1345):
    """Numbered place card in the lower third: 1 / 5, name, kanji."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W / 2
    nf = font(MINCHO_BOLD, 54)  # lining figures; the Garamond's old-style ones read too small
    nw = centred(d, cy - 186, f"{number} / {total}", nf, 10)
    for sign in (-1, 1):
        x0 = cx + sign * (nw / 2 + 32)
        d.line([(x0, cy - 147), (x0 + sign * 92, cy - 147)], fill=(255, 255, 255, 225), width=4)
    centred(d, cy - 108, latin.upper(), font(LATIN_HEAVY, 108), 17)
    centred(d, cy + 28, kanji, font(MINCHO_BOLD, 64), 32)
    return with_shadow(layer, blur=20, strength=0.85)
