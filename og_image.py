"""The picture a pasted link unfurls into (og:image), drawn at build time.

    python og_image.py --cities _site/cities.json --out _site/og.png

Drawn rather than a static file so the headline figure is the real count at the
moment the site was assembled, like the page description next to it. It wears
the front page's look: the meadow palette (Äng), Fraunces, Figtree and Caveat,
the leafy nest and a vine. Pillow can't read woff2 or SVG, so fontTools unpacks
the self-hosted fonts in memory and pins their axes, and the nest and vine are
small PNGs in handmade/ rendered once from the page's own drawings.
"""
import argparse
import io
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
W, H = 1200, 630

# Äng, the front page's light theme, so a link and the site it opens look alike.
PAPER, INK, DIM = "#F4EFE3", "#22301F", "#5C6352"
LEAF, RULE = "#3E6B3A", "#A9B79A"


def font(name, size, **axes):
    """A vendored variable woff2 at fixed axes, or Pillow's default if that fails.

    A missing font must never stop a deploy: a plainer card beats no card.
    """
    try:
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        tt = TTFont(ROOT / "vendor" / "fonts" / name)
        tt.flavor = None
        if "fvar" in tt:
            have = {a.axisTag for a in tt["fvar"].axes}
            tt = instancer.instantiateVariableFont(
                tt, {k: v for k, v in axes.items() if k in have})
        buf = io.BytesIO()
        tt.save(buf)
        buf.seek(0)
        return ImageFont.truetype(buf, size)
    except Exception as e:   # noqa: BLE001 — any failure falls back the same way
        print(f"og_image: {name} unavailable ({e}); using the default font")
        return ImageFont.load_default(size)


def picture(name, width):
    """A PNG from handmade/ scaled to `width`, or None if it's missing."""
    try:
        im = Image.open(ROOT / "handmade" / name).convert("RGBA")
    except OSError:
        return None
    return im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


def scribble(d, x0, x1, y, colour, width=3):
    """The page's hand-drawn rule: a line that wanders a pixel or two."""
    pts = [(x, y + 1.6 * math.sin(x / 37) + 0.9 * math.sin(x / 11 + 1.3)) for x in range(x0, x1 + 1, 4)]
    d.line(pts, fill=colour, width=width, joint="curve")


def tilted(img, xy, text, fnt, fill, angle):
    """Text at a slight angle, like the page's handwritten notes."""
    box = fnt.getbbox(text)
    layer = Image.new("RGBA", (box[2] + 20, box[3] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((10, 10), text, font=fnt, fill=fill)
    layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(layer, xy, layer)


def draw(cities):
    # Only cities with something to show: Göteborg can be empty for weeks.
    live = {k: c for k, c in cities.items() if c.get("listings")}
    shown = live or cities
    total = sum(c.get("listings") or 0 for c in shown.values())
    names = [c["name"] for c in shown.values()]
    providers = sorted({p for c in shown.values() for p in c.get("providers") or []})

    img = Image.new("RGBA", (W, H), PAPER)
    # A little paper grain, as on the page.
    grain = Image.effect_noise((W, H), 22).convert("L")
    img = Image.composite(Image.new("RGBA", (W, H), "#E6DDC8"), img,
                          grain.point(lambda v: max(0, v - 150) // 3))
    d = ImageDraw.Draw(img)

    vine = picture("og-vine.png", 300)
    if vine:
        img.paste(ImageOps.mirror(vine), (W - 300 - 34, 30), ImageOps.mirror(vine))
    nest = picture("og-nest.png", 150)
    if nest:
        img.paste(nest, (84, 78), nest)

    title = font("fraunces.woff2", 100, wght=650, opsz=72, SOFT=100, WONK=1)
    figure = font("fraunces.woff2", 172, wght=700, opsz=144, SOFT=100, WONK=1)
    body = font("figtree.woff2", 40, wght=500)
    small = font("figtree.woff2", 27, wght=500)
    site = font("figtree.woff2", 29, wght=650)
    hand = font("caveat.woff2", 44, wght=650)

    d.text((252, 92), "Nästet", font=title, fill=INK)
    tilted(img, (252, 180), "student housing on one map", hand, LEAF, 2.5)

    fig = str(total)
    d.text((92, 262), fig, font=figure, fill=LEAF)
    fx = 92 + d.textlength(fig, font=figure) + 34
    where = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} & {names[-1]}"
    d.text((fx, 330), "homes available now", font=body, fill=INK)
    d.text((fx, 382), f"in {where}", font=body, fill=DIM)

    scribble(d, 92, W - 92, 500, RULE)
    d.text((92, 528), "nästet.se", font=site, fill=LEAF)
    line = " · ".join(providers)
    d.text((W - 92 - d.textlength(line, font=small), 530), line, font=small, fill=DIM)
    # A palette PNG: the card is a handful of colours, so this is a third the bytes.
    return img.convert("RGB").quantize(colors=160, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cities", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cities = json.loads(Path(a.cities).read_text(encoding="utf-8"))["cities"]
    draw(cities).save(a.out, optimize=True)
    print(f"og image: {a.out} ({Path(a.out).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
