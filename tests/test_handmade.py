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
    assert 'class="mark nest"' in out
    assert "prefers-color-scheme: dark" in out
    assert 'id="hm-cream"' in out and 'id="hm-wobble"' in out and 'id="hm-dusk"' in out
    assert "rastertiles/{style}/" in out and "hmBaseTiles.redraw()" in out
    assert '<meta name="robots" content="noindex">' in out
    style = re.search(r"<style>(.*?)</style>", out, re.S).group(1)
    assert "text-transform:uppercase" not in style
    assert ">Listings<" in out and "'Bostäder'" in out


def test_loosen_keeps_tight_figures_and_grows_small_labels():
    css = bh.loosen(".a{font:400 9px/1 var(--mono);letter-spacing:0.16em;text-transform:uppercase}"
                    ".b{font-size:50px;letter-spacing:-0.03em}.c{font-size:8.5px}")
    assert "font:400 12px/1" in css
    assert "letter-spacing:0;" in css and "letter-spacing:-0.03em" in css
    assert "font-size:50px" in css and "font-size:11.5px" in css
    assert "uppercase" not in css


def test_assets_exist():
    for f in ["handmade/handmade.css", "vendor/fonts/fraunces.woff2", "vendor/fonts/figtree.woff2",
              "vendor/fonts/caveat.woff2", "vendor/fonts/LICENSE-fraunces.txt"]:
        assert (ROOT / f).is_file(), f
    css = (ROOT / "handmade" / "handmade.css").read_text(encoding="utf-8")
    for font in re.findall(r"url\(\.\./(vendor/fonts/[^)]+)\)", css):
        assert (ROOT / font).is_file(), font
