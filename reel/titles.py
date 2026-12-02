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
SANS = "Inter-700.ttf"          # the plain style: type as someone would set it in the Instagram editor
GOTHIC = "NotoSansJP-500.ttf"
WHITE = (255, 255, 255, 255)
SOFT = (255, 255, 255, 215)
FIRM = (255, 255, 255, 238)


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
    centred(d, cy - 176, "AUTUMN IN", font(LATIN_HEAVY, 52), 21)
    centred(d, cy - 119, "KYOTO", font(LATIN, 176), 35)
    kf = font(MINCHO, 67)
    kw = centred(d, cy + 105, "京都", kf, 40)
    for sign in (-1, 1):
        x0 = cx + sign * (kw / 2 + 38)
        d.line([(x0, cy + 153), (x0 + sign * 130, cy + 153)], fill=(255, 255, 255, 210), width=3)
    centred(d, cy + 219, "FIVE TEMPLES", font(LATIN_HEAVY, 45), 19)
    return with_shadow(layer, blur=18, strength=0.65)


def promise_card(top=1272, count="5", line1="KYOTO TEMPLES", line2="WORTH IT IN AUTUMN", size2=51, tracking2=12,
                 gap2=26):
    """A title that makes a promise, compact enough to sit in the water below a reflection.

    Small kanji between hairlines, then two lines of capitals.  The numeral is set in the
    Mincho face, whose figures are lining, at the height of the Garamond capitals beside it.
    """
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W / 2
    kf = font(MINCHO, 46)
    kw = centred(d, top, "京都", kf, 30)
    for sign in (-1, 1):
        x0 = cx + sign * (kw / 2 + 34)
        d.line([(x0, top + 34), (x0 + sign * 110, top + 34)], fill=(255, 255, 255, 215), width=3)
    caps = font(LATIN_HEAVY, 72)
    cap_height = -caps.getbbox("K", anchor="ls")[1]
    size = 60
    while -font(MINCHO_BOLD, size + 1).getbbox(count, anchor="ls")[1] <= cap_height:
        size += 1
    runs = [(c, font(MINCHO_BOLD, size)) for c in count] + [(c, caps) for c in " " + line1]
    tracking = 10
    width = sum(d.textlength(c, font=f) for c, f in runs) + tracking * (len(runs) - 1)
    x, baseline = cx - width / 2, top + 142
    for c, f in runs:
        d.text((x, baseline), c, font=f, fill=WHITE, anchor="ls")
        x += d.textlength(c, font=f) + tracking
    centred(d, baseline + gap2, line2, font(LATIN_HEAVY, size2), tracking2)
    return with_shadow(layer, blur=18, strength=0.8)


def place_label(number, latin, kanji, total=5, cy=1345):
    """Numbered place card in the lower third: 1 / 5, name, kanji.

    Sized like a caption made in the Instagram editor: the name is about half the frame wide.
    """
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W / 2
    nf = font(MINCHO_BOLD, 40)  # lining figures; the Garamond's old-style ones read too small
    nw = centred(d, cy - 139, f"{number} / {total}", nf, 8)
    for sign in (-1, 1):
        x0 = cx + sign * (nw / 2 + 26)
        d.line([(x0, cy - 110), (x0 + sign * 70, cy - 110)], fill=(255, 255, 255, 225), width=3)
    centred(d, cy - 82, latin.upper(), font(LATIN_HEAVY, 82), 13)
    centred(d, cy + 21, kanji, font(MINCHO_BOLD, 48), 24)
    return with_shadow(layer, blur=16, strength=0.85)


def plain_title(lines=("5 Kyoto temples", "for autumn"), cy=1378, size=100, leading=1.16):
    """The title as plain words: bold sans, sentence case, no kanji, no hairlines.

    Larger than the promise card, so that it reads in the first half second on a phone.
    """
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fnt = font(SANS, size)
    step = size * leading
    # centre the block of lines on cy by its capitals: first baseline to last baseline, plus one cap height
    cap = -fnt.getbbox("K", anchor="ls")[1]
    baseline = cy - (step * (len(lines) - 1) - cap) / 2
    for line in lines:
        d.text((W / 2, baseline), line, font=fnt, fill=WHITE, anchor="ms")
        baseline += step
    return with_shadow(layer, blur=18, strength=0.8)


def plain_label(number, latin, kanji, total=5, cy=1345, size=88):
    """The place card in the plain style: 1 / 5, name, kanji, in the same sans as the title."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((W / 2, cy - 92), f"{number} / {total}", font=font(SANS, 42), fill=FIRM, anchor="ms")
    d.text((W / 2, cy + 4), latin, font=font(SANS, size), fill=WHITE, anchor="ms")
    centred(d, cy + 28, kanji, font(GOTHIC, 44), 10, fill=FIRM)
    return with_shadow(layer, blur=16, strength=0.85)
