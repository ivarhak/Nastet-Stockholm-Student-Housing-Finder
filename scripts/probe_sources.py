"""One-off probe for two candidate sources, run from CI where the real scrape
runs: Bostadsförmedlingen's youth housing (same feed as today, a different
flag) and SBS Student (Studentbostäder i Norden, own queue, WordPress site).
Prints compact lines only, so the tail of the job log is the whole answer.

HomeQ is deliberately absent: its terms of use (2026-09-29) forbid automated
collection without HomeQ's written consent.
"""
import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, ".")
from monitor import USER_AGENT  # noqa: E402

UA = {"User-Agent": USER_AGENT}


def get(label, url, **kw):
    t0 = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=30, **kw)
        print(f"PROBE {label}: HTTP {r.status_code} {r.headers.get('content-type', '')[:30]} "
              f"{len(r.content)}B {time.time() - t0:.1f}s")
        return r
    except Exception as e:  # noqa: BLE001
        print(f"PROBE {label}: {type(e).__name__}: {e}")
        return None


def text_of(html):
    soup = BeautifulSoup(html, "html.parser")
    for x in soup(["script", "style", "nav", "header", "footer"]):
        x.decompose()
    return (soup.find("main") or soup).get_text("\n", strip=True)


# ── Bostadsförmedlingen: youth housing ───────────────────────────────────
r = get("BF feed", "https://bostad.stockholm.se/AllaAnnonser/")
if r is not None and r.ok:
    ads = r.json()
    youth = [a for a in ads if a.get("Ungdom") or a.get("KompisUngdom")]
    kinds = {}
    for a in youth:
        kinds[a.get("Lagenhetstyp")] = kinds.get(a.get("Lagenhetstyp"), 0) + 1
    print(f"BF youth: {len(youth)} of {len(ads)} ads · types {kinds} · "
          f"with coords {sum(1 for a in youth if a.get('KoordinatLatitud'))}")
    if youth:
        a = youth[0]
        p = get("BF youth ad page", "https://bostad.stockholm.se" + a["Url"])
        if p is not None and p.ok:
            t = text_of(p.text)
            lo = re.search(r"Lägsta tillåtna ålder:\s*(\d+)", t)
            hi = re.search(r"Högsta tillåtna ålder:\s*(\d+)", t)
            q = re.search(r"Längsta anmälda kötider på denna bostad:\s*\n(\d{4}-\d\d-\d\d)?", t)
            print(f"BF youth page: age {lo and lo.group(1)}–{hi and hi.group(1)} · "
                  f"leader since {q and q.group(1)} · keeps queue {a.get('BehallerKotid')}")

# ── SBS Student ──────────────────────────────────────────────────────────
rows = []
for page in (1, 2, 3):
    r = get(f"SBS listings p{page}", "https://sbsstudent.se/wp-json/wp/v2/listing",
            params={"per_page": 100, "page": page, "_fields": "id,link,title,class_list,modified"})
    if r is None or not r.ok:
        break
    batch = r.json()
    rows += batch
    if len(batch) < 100:
        break
sthlm = [x for x in rows if "cities-stockholm" in x.get("class_list", [])]
print(f"SBS: {len(rows)} listings · Stockholm {len(sthlm)} · "
      f"campuses {sorted({c for x in sthlm for c in x['class_list'] if c.startswith('areas-')})}")
if sthlm:
    p = get("SBS listing page", sthlm[0]["link"])
    if p is not None and p.ok:
        t = text_of(p.text)
        rent = re.search(r"\n([\d ]+)\s*(?:SEK|kr)/(?:mo|mån)", t)
        sqm = re.search(r"(?:Boyta|Boarea|Living area):\s*\n([\d,.]+)\s*m²", t)
        rooms = re.search(r"(?:Antal rum|Number of rooms):\s*\n([^\n]+)", t)
        addr = re.search(r'data-address="([^"]+)"', p.text)
        print(f"SBS page: rent {rent and rent.group(1).strip()} · {sqm and sqm.group(1)} m² · "
              f"{rooms and rooms.group(1).strip()} · address {addr and addr.group(1)}")
