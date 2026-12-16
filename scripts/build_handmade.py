"""Builds new.html, the handmade look, from index.html.

The new look is a layer over the same page rather than a fork of it, so every
feature added to index.html shows up in both without being written twice:

  * the page's own stylesheet is loosened as it is copied: uppercase labels
    become sentence case, the wide letter spacing goes, and the tiny label
    sizes grow (they were only readable because they were spaced-out capitals);
  * handmade/handmade.css goes in after it, with the palettes (Äng, light, and
    Granskog, dark), the typefaces and the reshaped pieces;
  * the logo becomes the hand-drawn nest, and the theme follows daylight
    where the map is until you pick one (handmade/theme.js).

Usage: python scripts/build_handmade.py [index.html] [new.html]
The publish workflow runs it; run it locally to preview /new.html.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "index.html"
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "new.html"

# Label sizes that only worked as spaced-out capitals, and what they become.
SIZES = {7: 10.5, 7.5: 11, 8: 11, 8.5: 11.5, 9: 12, 9.5: 12, 10: 12.5, 10.5: 13, 11: 13, 11.5: 13.5}

NEST = """<svg class="mark nest" width="44" height="44" viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <filter id="nestWobble" x="-10%" y="-10%" width="120%" height="120%">
          <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="7"/>
          <feDisplacementMap in="SourceGraphic" scale="1.6"/>
        </filter>
      </defs>
      <g filter="url(#nestWobble)" stroke-linecap="round" stroke-linejoin="round">
        <!-- three eggs, drawn first so the rim twigs cross in front of them -->
        <ellipse cx="23.5" cy="27.5" rx="6.2" ry="7.6" fill="#F1E8CF" stroke="#6E5236" stroke-width="1.5"/>
        <ellipse cx="33.5" cy="25" rx="6.4" ry="8.2" fill="#D8E6C4" stroke="#6E5236" stroke-width="1.5"/>
        <ellipse cx="43" cy="28" rx="5.6" ry="7.2" fill="#F1E8CF" stroke="#6E5236" stroke-width="1.5"/>
        <g fill="none" stroke="#7A5A3A">
          <path d="M6 30C8.5 43.5 19.5 52 32 52S55.5 43.5 58 30" stroke-width="3.2"/>
          <path d="M5 30.5C19 35 45 35.5 59 29" stroke-width="2.6"/>
          <path d="M8.5 34C15 41.5 25 46 41 45.5" stroke-width="2.1"/>
          <path d="M56 33C49.5 41 39 46.5 23 46" stroke-width="2.1"/>
          <path d="M11 39C21 42.5 43 42.5 53.5 38" stroke-width="1.7"/>
          <path d="M58.5 29.5L63 26.5M6 31L1.5 28.5M31 52L29 57.5M40 50.5L43 55" stroke-width="1.6"/>
        </g>
        <!-- a sprig of birch leaves on the rim -->
        <path d="M49 27c3-7 9-9.5 13.5-8.5c-1.5 6-7 9.5-13.5 8.5z" fill="#6E9A4E" stroke="#3E6B3A" stroke-width="1.2"/>
        <path d="M50 27c4-3.5 7.5-5.5 11-7" fill="none" stroke="#3E6B3A" stroke-width="1"/>
      </g>
    </svg>"""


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

TILES = {
    "L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`, {\n    maxZoom: 18,":
        "window.hmBaseTiles = L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/{style}/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`, {\n"
        "    maxZoom: 18,\n"
        "    style: () => document.documentElement.getAttribute('data-theme') === 'light' ? 'voyager' : 'dark_all',",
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

# Multiplies the map tiles by the cream of the page, so white paper turns
# cream while water stays blue and parks stay green (a CSS filter can't do
# that: sepia yellows everything). Used by handmade.css in light mode.
FILTERS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <filter id="hm-cream" color-interpolation-filters="sRGB">
    <feColorMatrix type="matrix" values="0.968 0 0 0 0  0 0.948 0 0 0  0 0 0.9 0 0  0 0 0 1 0"/>
  </filter>
  <!-- CARTO's dark tiles at dusk: near-black land to spruce green, slate water
       to dark lake teal, labels and roads left nearly neutral -->
  <filter id="hm-dusk" color-interpolation-filters="sRGB">
    <feComponentTransfer>
      <feFuncR type="linear" slope="0.9" intercept="0.035"/>
      <feFuncG type="linear" slope="0.9" intercept="0.059"/>
      <feFuncB type="linear" slope="1.05" intercept="0.008"/>
    </feComponentTransfer>
  </filter>
  <!-- a slight tremble, so the metro lines look drawn by hand -->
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


def build(src: str) -> str:
    style = re.search(r"<style>(.*?)</style>", src, re.S)
    if not style:
        raise SystemExit("index.html has no <style> block")
    out = src[:style.start()] + "<style>" + loosen(style.group(1)) + "</style>\n" \
        + '<link rel="stylesheet" href="handmade/handmade.css">\n' \
        + '<script src="handmade/theme.js"></script>' + src[style.end():]

    out, n = re.subn(r'<svg class="mark"[^>]*>.*?</svg>', NEST, out, count=1, flags=re.S)
    if not n:
        raise SystemExit("index.html has no logo (<svg class=\"mark\">) to replace")

    # The map: CARTO's own dark tiles in dark mode (tinted green in
    # handmade.css) rather than inverted light ones, whose edges show as a grid.
    # Leaflet fills {style} from the function on every tile. Then the theme.
    for old, new in [*TILES.items(), *THEME.items()]:
        if out.count(old) != 1:
            raise SystemExit(f"index.html changed where the map tiles or the theme are set up: {old[:60]}…")
        out = out.replace(old, new, 1)

    for old, new in RECASE.items():
        out = out.replace(old, new)
    out = out.replace("</body>", FILTERS + "</body>", 1)

    # A preview: kept out of search results until it replaces the main page.
    out = out.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
    return out


if __name__ == "__main__":
    OUT.write_text(build(SRC.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"built {OUT} from {SRC}")
