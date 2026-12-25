"""The handmade look is built from index.html at publish time; these catch a
change to the main page that would break that build before the deploy does."""
import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_handmade", ROOT / "scripts" / "build_handmade.py")
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)


def test_builds_from_the_real_page():
    out = bh.build((ROOT / "index.html").read_text(encoding="utf-8"))
    assert '<link rel="stylesheet" href="handmade/handmade.css">' in out
    assert 'class="mark leafy"' in out and 'class="nest-leaves"' in out
    assert 'fill="#5C8AB8"' in out          # still the bird in the nest
    assert '<script src="handmade/theme.js"></script>' in out
    assert "let currentTheme = hmTheme.resolve();" in out and "hmTheme.cycle(currentTheme)" in out
    assert "hmTheme.decorate(btn, light)" in out
    assert "localStorage.setItem('nastet-theme', currentTheme)" not in out   # theme.js saves the mode
    assert 'id="hm-wobble"' in out and 'id="hm-cream"' not in out   # the tiles' tints are blend layers now
    assert "rastertiles/{style}/" in out and "dark_only_labels" in out and "hmBaseTiles.redraw()" in out
    assert '<meta name="robots" content="noindex">' in out
    style = re.search(r"<style>(.*?)</style>", out, re.S).group(1)
    assert "text-transform:uppercase" not in style
    assert ">Listings<" in out and "'Bostäder'" in out
    # Its own typefaces preloaded, not the old look's; and the browser bar tinted.
    assert 'href="vendor/fonts/fraunces.woff2" as="font"' in out and 'href="vendor/fonts/figtree.woff2" as="font"' in out
    assert 'jetbrains-mono.woff2" as="font"' not in out and 'familjen-grotesk.woff2" as="font"' not in out
    assert out.count('<meta name="theme-color"') == 1


def test_loosen_keeps_tight_figures_and_grows_small_labels():
    css = bh.loosen(".a{font:400 9px/1 var(--mono);letter-spacing:0.16em;text-transform:uppercase}"
                    ".b{font-size:50px;letter-spacing:-0.03em}.c{font-size:8.5px}")
    assert "font:400 12px/1" in css
    assert "letter-spacing:0;" in css and "letter-spacing:-0.03em" in css
    assert "font-size:50px" in css and "font-size:11.5px" in css
    assert "uppercase" not in css
    soft = bh.loosen(".x{border-radius:0;outline:2px solid var(--ochre)}.y{box-shadow:4px 4px 0 color-mix(in srgb, var(--bg) 70%, transparent)}")
    assert "border-radius:var(--wobbly-sm)" in soft and "solid var(--leaf)" in soft and "var(--shadow)" in soft


def test_assets_exist():
    for f in ["handmade/handmade.css", "vendor/fonts/fraunces.woff2", "vendor/fonts/figtree.woff2",
              "vendor/fonts/caveat.woff2", "vendor/fonts/LICENSE-fraunces.txt"]:
        assert (ROOT / f).is_file(), f
    css = (ROOT / "handmade" / "handmade.css").read_text(encoding="utf-8")
    for font in re.findall(r"url\(\.\./(vendor/fonts/[^)]+)\)", css):
        assert (ROOT / font).is_file(), font


def test_front_page_and_old_page():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    front = bh.build(page, front=True)
    assert "noindex" not in front and "handmade/handmade.css" in front      # the front page is for search engines
    assert bh.NOINDEX in bh.build(page)                                       # /new.html is not
    old = bh.noindex(page)
    assert bh.NOINDEX in old and "handmade/handmade.css" not in old           # /old.html: the previous look, unchanged
    assert 'jetbrains-mono.woff2" as="font"' in old                          # and still preloads its own fonts
    assert old.replace(bh.NOINDEX + "\n", "", 1) == page
