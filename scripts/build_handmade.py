"""Builds the handmade look, the site's front page, from index.html.

The new look is a layer over the same page rather than a fork of it, so every
feature added to index.html shows up in both without being written twice:

  * the page's own stylesheet is loosened as it is copied: uppercase labels
    become sentence case, the wide letter spacing goes, and the tiny label
    sizes grow (they were only readable because they were spaced-out capitals);
  * handmade/handmade.css goes in after it, with the palettes (Äng, light, and
    Granskog, dark), the typefaces and the reshaped pieces;
  * the logo gets a few leaves in its nest, and the theme follows daylight
    where the visitor is until they pick one (handmade/theme.js).

The handmade look is the site's front page. The publish workflow runs:

  python scripts/build_handmade.py --front index.html _site/index.html   the front page
  python scripts/build_handmade.py index.html _site/new.html             the same, at its old preview address
  python scripts/build_handmade.py --old index.html _site/old.html       the previous look, kept as a fallback

Every page but the front one is kept out of search results. With no
arguments it writes new.html beside index.html, to preview locally.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOINDEX = '<meta name="robots" content="noindex">'

# Label sizes that only worked as spaced-out capitals, and what they become.
SIZES = {7: 10.5, 7.5: 11, 8: 11, 8.5: 11.5, 9: 12, 9.5: 12, 10: 12.5, 10.5: 13, 11: 13, 11.5: 13.5}

# The original logo, the bird in its nest, with three leaves tucked in: one
# out of each end of the rim and one peeking out at the front. They go in just
# before the front strands, so the twigs cross over them and they sit *in* it.
LEAF = "M0 0C3-4.6 9.5-5.2 13.5 0C9.5 5.2 3 4.6 0 0Z"
NEST_LEAVES = "".join(
    f'<g transform="translate({x} {y}) rotate({a}) scale({k})">'
    f'<path d="{LEAF}" fill="{fill}" stroke="#3E6B3A" stroke-width="0.9" stroke-linejoin="round"/>'
    f'<path d="M1 0L11.5 0" stroke="#3E6B3A" stroke-width="0.6" opacity="0.75"/></g>'
    for x, y, a, k, fill in [(11.5, 31.5, 215, 0.92, "#7DA35A"),    # out of the left of the rim
                             (52.5, 31.5, -35, 0.92, "#A6C97A"),    # out of the right
                             (19, 42, 160, 0.7, "#8DB255")])      # peeking out at the front
FRONT_STRANDS = '<g fill="none" stroke="#96694A" stroke-linecap="round">\n        <path d="M8 32.5'


# Labels typed in capitals in the page itself; the rest were capitals by CSS.
RECASE = {
    ">LISTINGS<": ">Listings<", ">QUEUES TO JOIN<": ">Queues to join<", ">MARKET<": ">Market<",
    "tab_listings: 'BOSTÄDER'": "tab_listings: 'Bostäder'",
    "tab_queues: 'KÖER ATT GÅ MED I'": "tab_queues: 'Köer att gå med i'",
    "tab_market: 'MARKNAD'": "tab_market: 'Marknad'",
    "t('new_badge', 'NEW')": "t('new_badge', 'new!')",
    "new_badge: 'NY',": "new_badge: 'ny!',",
    "t('fp_btn', '▦ Floor plan')": "t('fp_btn', 'Floor plan')",
    "fp_btn: '▦ Planritning'": "fp_btn: 'Planritning'",
}

# The map: CARTO's own dark tiles in dark mode, rather than inverted light
# ones. Their place names are faint grey and sat under the metro lines, so in
# dark the base comes without names and the names come as a layer of their own,
# above the lines and below the pins, and out of the dusk tint. Light keeps
# Voyager with its names, which read fine. The base layer is named (hm-base) so
# handmade.css can tint it; Leaflet fills {style} from the function per tile.
TILES = {
    "L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`, {\n    maxZoom: 18,":
        "const hmDark = () => document.documentElement.getAttribute('data-theme') !== 'light';\n"
        "  leafletMap.createPane('hmLabels');\n"
        "  const hmLabels = L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/dark_only_labels/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`, {\n"
        "    maxZoom: 18, pane: 'hmLabels',\n"
        "  });\n"
        "  const hmSyncLabels = () => {\n"
        "    if (hmDark() !== leafletMap.hasLayer(hmLabels)) hmDark() ? hmLabels.addTo(leafletMap) : leafletMap.removeLayer(hmLabels);\n"
        "  };\n"
        "  hmSyncLabels();\n"
        "  new MutationObserver(hmSyncLabels).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });\n"
        "  window.hmBaseTiles = L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/{style}/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`, {\n"
        "    maxZoom: 18,\n"
        "    className: 'hm-base',\n"
        "    style: () => hmDark() ? 'dark_nolabels' : 'voyager',",
}

# The theme: by daylight unless you pick one (handmade/theme.js), and a theme
# switch also redraws the map tiles, which differ between light and dark.
THEME = {
    "  document.getElementById('themeToggleLabel').textContent = light ? t('light', 'Light') : t('dark', 'Dark');\n"
    "  restyleGroceries();\n}":
        "  document.getElementById('themeToggleLabel').textContent = light ? t('light', 'Light') : t('dark', 'Dark');\n"
        "  if (window.hmTheme) hmTheme.decorate(btn, light);\n"
        "  restyleGroceries();\n"
        "  if (window.hmBaseTiles) window.hmBaseTiles.redraw();\n}",
    "let currentTheme = 'dark';\ntry {\n  const saved = localStorage.getItem('nastet-theme');\n"
    "  if (saved === 'light' || saved === 'dark') currentTheme = saved;\n"
    "} catch (e) { /* sandboxed preview — stay on the default */ }\napplyTheme(currentTheme);":
        "// The saved choice, or daylight where the map is (handmade/theme.js).\n"
        "let currentTheme = hmTheme.resolve();\napplyTheme(currentTheme);\n"
        "hmTheme.watch(theme => { currentTheme = theme; applyTheme(theme); });",
    "  currentTheme = currentTheme === 'dark' ? 'light' : 'dark';\n  applyTheme(currentTheme);\n"
    "  try { localStorage.setItem('nastet-theme', currentTheme); } catch (e) {}\n":
        "  currentTheme = hmTheme.cycle(currentTheme);\n  applyTheme(currentTheme);\n",
}

# The old look preloads its own typefaces; this one uses Fraunces and Figtree
# (Caveat only for small notes, left to load as it's needed). The old look
# keeps its preloads at /old.html, which is built from index.html as it is.
PRELOADS = {
    '<link rel="preload" href="vendor/fonts/familjen-grotesk.woff2" as="font" type="font/woff2" crossorigin>':
        '<link rel="preload" href="vendor/fonts/fraunces.woff2" as="font" type="font/woff2" crossorigin>',
    '<link rel="preload" href="vendor/fonts/jetbrains-mono.woff2" as="font" type="font/woff2" crossorigin>':
        '<link rel="preload" href="vendor/fonts/figtree.woff2" as="font" type="font/woff2" crossorigin>',
}

# The phone's browser bar in the page's colour; theme.js keeps it in step.
VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1" />'
THEME_COLOR = '<meta name="theme-color" content="#F4EFE3" />'

# A slight tremble, so the metro lines look drawn by hand (handmade.css). The
# tiles' tints are plain blend layers now, in handmade.css: an SVG filter over
# the whole tile pane halved the frame rate of every pan and zoom.
FILTERS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <filter id="hm-wobble" x="-5%" y="-5%" width="110%" height="110%">
    <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="3"/>
    <feDisplacementMap in="SourceGraphic" scale="3.2"/>
  </filter>
</svg>
"""


def bigger(match: re.Match) -> str:
    size = float(match.group(2))
    new = SIZES.get(size)
    return f"{match.group(1)}{new:g}px" if new else match.group(0)


# Leftovers of the old look, made consistent wherever they are: square corners
# become slightly uneven ones, hard offset shadows soft ones, and the yellow
# hover and focus rings green.
SOFTEN = [
    (r"border-radius:0(?=[;}\s])", "border-radius:var(--wobbly-sm)"),
    (r"box-shadow:\s*\d+px \d+px 0 color-mix\(in srgb, var\(--bg\) \d+%, transparent\)",
     "box-shadow:0 1px 1px var(--shadow), 2px 8px 18px -8px var(--shadow)"),
    (r"outline:(\d+(?:\.\d+)?px) solid var\(--ochre\)", r"outline:\1 solid var(--leaf)"),
    (r"outline-color:var\(--ochre\)", "outline-color:var(--leaf)"),
    (r"border-color:var\(--ochre\)", "border-color:var(--leaf)"),
    (r"inset 2px 0 0 var\(--ochre\)", "inset 2px 0 0 var(--leaf)"),
    (r"border-bottom-color:var\(--ochre\)", "border-bottom-color:var(--leaf)"),
    (r"border:1px solid var\(--ochre\)", "border:1px solid var(--leaf)"),
    # The ring on a pin with something new pops in green, as it then stays.
    (r"0 0 0 2px var\(--ochre\)", "0 0 0 2px var(--spring)"),
    (r"color-mix\(in srgb, var\(--ochre\) 60%, transparent\)", "color-mix(in srgb, var(--spring) 60%, transparent)"),
]


def loosen(css: str) -> str:
    for pattern, new in SOFTEN:
        css = re.sub(pattern, new, css)
    css = re.sub(r"text-transform:\s*uppercase", "text-transform:none", css)
    # Positive tracking only: the slight negative tightening on big figures stays.
    css = re.sub(r"letter-spacing:\s*(?!-)\d*\.?\d+em", "letter-spacing:0", css)
    css = re.sub(r"(font-size:\s*)(\d+(?:\.\d+)?)px", bigger, css)
    css = re.sub(r"(font:\s*(?:\d{3}\s+|italic\s+)*)(\d+(?:\.\d+)?)px", bigger, css)
    return css


def noindex(src: str) -> str:
    """The page as it is, kept out of search results."""
    if "<head>" not in src:
        raise SystemExit("index.html has no <head> to mark noindex")
    return src.replace("<head>", "<head>\n" + NOINDEX, 1)


def build(src: str, front: bool = False) -> str:
    style = re.search(r"<style>(.*?)</style>", src, re.S)
    if not style:
        raise SystemExit("index.html has no <style> block")
    out = src[:style.start()] + "<style>" + loosen(style.group(1)) + "</style>\n" \
        + '<link rel="stylesheet" href="handmade/handmade.css">\n' \
        + '<script src="handmade/theme.js"></script>' + src[style.end():]

    logo = re.search(r'<svg class="mark"[^>]*>.*?</svg>', out, re.S)
    if not logo or logo.group(0).count(FRONT_STRANDS) != 1:
        raise SystemExit("index.html's logo changed: can't find the nest's front strands to tuck the leaves under")
    leafy = (logo.group(0)
             .replace('<svg class="mark"', '<svg class="mark leafy"', 1)
             .replace('width="36" height="36"', 'width="40" height="40"', 1)
             .replace(FRONT_STRANDS, f'<g class="nest-leaves">{NEST_LEAVES}</g>\n      ' + FRONT_STRANDS, 1))
    out = out[:logo.start()] + leafy + out[logo.end():]

    # The map's tiles (see TILES), then the theme.
    for old, new in [*TILES.items(), *THEME.items()]:
        if out.count(old) != 1:
            raise SystemExit(f"index.html changed where the map tiles or the theme are set up: {old[:60]}…")
        out = out.replace(old, new, 1)

    for old, new in [*PRELOADS.items(), (VIEWPORT, VIEWPORT + "\n" + THEME_COLOR)]:
        if out.count(old) != 1:
            raise SystemExit(f"index.html changed where the fonts are preloaded or the viewport is set: {old[:60]}…")
        out = out.replace(old, new, 1)

    for old, new in RECASE.items():
        out = out.replace(old, new)
    out = out.replace("</body>", FILTERS + "</body>", 1)

    # Only the front page is for search engines; copies elsewhere stay out.
    return out if front else noindex(out)


if __name__ == "__main__":
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    paths = [a for a in sys.argv[1:] if not a.startswith("--")]
    if flags - {"--front", "--old"} or flags == {"--front", "--old"}:
        raise SystemExit("usage: build_handmade.py [--front | --old] [index.html] [out.html]")
    src = pathlib.Path(paths[0]) if paths else ROOT / "index.html"
    out = pathlib.Path(paths[1]) if len(paths) > 1 else ROOT / "new.html"
    page = src.read_text(encoding="utf-8")
    out.write_text(noindex(page) if "--old" in flags else build(page, front="--front" in flags), encoding="utf-8")
    print(f"built {out} from {src}" + (" (the previous look)" if "--old" in flags else " (front page)" if "--front" in flags else ""))
