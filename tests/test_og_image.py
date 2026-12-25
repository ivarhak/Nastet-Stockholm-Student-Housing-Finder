"""The link-preview card: right size, and only cities with something listed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import og_image  # noqa: E402

CITIES = {
    "stockholm": {"name": "Stockholm", "providers": ["SSSB", "Bostadsförmedlingen"], "listings": 200},
    "goteborg": {"name": "Göteborg", "providers": ["SGS"], "listings": 0},
    "lund": {"name": "Lund", "providers": ["AF Bostäder"], "listings": 40},
}


def test_card_is_link_preview_size():
    assert og_image.draw(CITIES).size == (1200, 630)


def test_empty_city_left_out(monkeypatch):
    drawn = []
    real = og_image.ImageDraw.ImageDraw.text

    def spy(self, xy, text, *a, **k):
        drawn.append(text)
        return real(self, xy, text, *a, **k)

    monkeypatch.setattr(og_image.ImageDraw.ImageDraw, "text", spy)
    og_image.draw(CITIES)
    joined = " | ".join(drawn)
    assert "240" in joined and "Stockholm & Lund" in joined
    assert "Göteborg" not in joined and "SGS" not in joined
