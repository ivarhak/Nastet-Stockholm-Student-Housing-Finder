"""Draws the corner vine and the small sprig as SVG, in two colourways."""
import urllib.parse, sys

LEAF = "M0 0C3-4.6 9.5-5.2 13.5 0C9.5 5.2 3 4.6 0 0Z"
RIB = "M0.8 0L11.5 0"

def leaves(spots, fills, stroke):
    out = []
    for i, (x, y, a, s) in enumerate(spots):
        f = fills[i % len(fills)]
        out.append(f'<g transform="translate({x} {y}) rotate({a}) scale({s})">'
                   f'<path d="{LEAF}" fill="{f}" stroke="{stroke}" stroke-width="0.85" stroke-linejoin="round"/>'
                   f'<path d="{RIB}" stroke="{stroke}" stroke-width="0.6" fill="none" opacity="0.7"/></g>')
    return "".join(out)

def vine(c):
    stem = "M11 108C8 84 6 58 10 36C14 16 32 8 56 9C84 10 110 6 147 10"
    side = "M10 62C16 58 20 52 19 46"  # a short side shoot
    spots = [(10, 100, 205, 1.1), (9, 86, -20, 0.95), (8, 70, 190, 1.15), (8, 54, -30, 1), (10, 38, 200, 0.9),
             (14, 24, -50, 1.05), (24, 13, -115, 1.15), (36, 9, 70, 1), (48, 8, -105, 1.05), (72, 10, 80, 1.1),
             (84, 10, -100, 1), (116, 8, 85, 1), (126, 8, -95, 1.05), (138, 9, 75, 0.9), (19, 46, -70, 0.8)]
    curls = ('<path d="M17 21c2.5-5 8.5-5.5 9.5-1c.6 3-3.4 4.5-5 2.2" fill="none" stroke="{s}" stroke-width="1" stroke-linecap="round"/>'
             '<path d="M98 9c1-5.5 7-7.5 9.5-3.5c1.6 2.7-1.6 5.3-3.8 3.6" fill="none" stroke="{s}" stroke-width="1" stroke-linecap="round"/>'
             '<path d="M140 10c4 1 6.5 4.5 4.5 7.5c-1.5 2-4.5 1-4-1" fill="none" stroke="{s}" stroke-width="0.9" stroke-linecap="round"/>').format(s=c["stem"])
    berries = (f'<circle cx="61" cy="16" r="2.3" fill="{c["berry"]}" stroke="{c["stroke"]}" stroke-width="0.5"/>'
               f'<circle cx="65.5" cy="14.5" r="2" fill="{c["berry"]}" stroke="{c["stroke"]}" stroke-width="0.5"/>'
               f'<path d="M61 13.8L60 10M65.5 12.6L64.5 10" stroke="{c["stem"]}" stroke-width="0.6"/>')
    body = (f'<path d="{stem}" fill="none" stroke="{c["stem"]}" stroke-width="1.7" stroke-linecap="round"/>'
            f'<path d="{side}" fill="none" stroke="{c["stem"]}" stroke-width="1.1" stroke-linecap="round"/>'
            + curls + leaves(spots, c["fills"], c["stroke"]) + berries)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 166 126" width="166" height="126"><g transform="translate(9 9)">{body}</g></svg>'

def sprig(c):
    stem = "M3 36C14 30 28 20 52 9"
    spots = [(16, 28, -75, 0.85), (27, 21, 60, 0.9), (38, 15, -80, 0.8), (49, 10, -15, 0.75)]
    body = (f'<path d="{stem}" fill="none" stroke="{c["stem"]}" stroke-width="1.4" stroke-linecap="round"/>'
            + leaves(spots, c["fills"], c["stroke"])
            + f'<circle cx="9" cy="30" r="1.9" fill="{c["berry"]}" stroke="{c["stroke"]}" stroke-width="0.5"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 68 50" width="68" height="50"><g transform="translate(4 7)">{body}</g></svg>'

def twig(c):
    """A twig lying flat along a card's top edge: the stem sits on the border,
    leaves alternate above it and hanging just inside, nothing sticks up."""
    stem = "M3 13C22 10.5 44 16 66 12.5S86 11 89 12.5"
    spots = [(15, 12.2, -62, 0.78), (26, 12.6, 58, 0.74), (39, 14.2, -66, 0.82), (52, 14.6, 62, 0.72),
             (64, 12.8, -58, 0.78), (76, 12, 55, 0.7), (88, 12.6, -8, 0.66)]
    body = (f'<path d="{stem}" fill="none" stroke="{c["stem"]}" stroke-width="1.3" stroke-linecap="round"/>'
            + leaves(spots, c["fills"], c["stroke"])
            + f'<circle cx="8" cy="15.6" r="1.8" fill="{c["berry"]}" stroke="{c["stroke"]}" stroke-width="0.5"/>'
            + f'<circle cx="11.4" cy="16.4" r="1.6" fill="{c["berry"]}" stroke="{c["stroke"]}" stroke-width="0.5"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 28" width="96" height="28"><g transform="translate(2 1)">{body}</g></svg>'

LIGHT = dict(stem="#5E7F45", fills=["#7DA35A", "#A6C97A", "#8DB255"], stroke="#3E6B3A", berry="#C2553C")
DARK = dict(stem="#7FA765", fills=["#5E8C4A", "#8FBF7A", "#6E9A58"], stroke="#1F3019", berry="#E07A5F")

def uri(svg):
    return "url(\"data:image/svg+xml," + urllib.parse.quote(svg, safe=" =:/;,'-.") + "\")"

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "css"
    if which == "preview":
        for name, c in (("light", LIGHT), ("dark", DARK)):
            open(f"vine-{name}.svg", "w").write(vine(c)); open(f"sprig-{name}.svg", "w").write(sprig(c))
            open(f"twig-{name}.svg", "w").write(twig(c))
    else:
        print(f"  --vine:{uri(vine(DARK))};\n  --sprig:{uri(sprig(DARK))};\n  --twig:{uri(twig(DARK))};")
        print("LIGHT")
        print(f"  --vine:{uri(vine(LIGHT))};\n  --sprig:{uri(sprig(LIGHT))};\n  --twig:{uri(twig(LIGHT))};")
