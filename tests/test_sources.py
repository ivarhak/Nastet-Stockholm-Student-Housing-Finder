"""Source parsing and data-integrity checks, from the live audit on 2026-10-14.

Each case is a real shape seen on the landlord's own pages that day.
"""
from datetime import datetime, timezone, timedelta

import history
import monitor as m


def card(type_, addr, extras="", values="Strix 16 m² 3 622 kr 2026-10-16 268 (5st) 2"):
    return (f"Previous Next {type_} {addr} {extras} Område: Boyta: Hyra: Inflyttning: "
            f"Ködagar: Våning: {values}")


def test_sssb_type_with_entrance_letter_and_multiword_street():
    # Both used to fail: no type at all, or "1 rum & pentry Norra".
    assert m._parse_card_fields(card("Rum i korridor", "Armégatan 32 A / 1213", "10 mån hyra Elström ingår Max 4 år"))[0] == "Rum i korridor"
    assert m._parse_card_fields(card("1 rum & pentry", "Norra Stationsgatan 99 / 1673"))[0] == "1 rum & pentry"
    assert m._parse_card_fields(card("Rum i kollektiv", "Kammakargatan 36 A / 1402"))[0] == "Rum i kollektiv"
    assert m._parse_card_fields(card("1 rum & kök", "Forskarbacken 10 / 1002"))[0] == "1 rum & kök"


def test_sssb_rent_months_and_electricity():
    text = card("Rum i korridor", "Armégatan 32 A / 1213", "10 mån hyra Elström ingår Max 4 år")
    assert m._parse_card_extras(text)["rent_months"] == 10
    assert m._parse_card_extras(card("1 rum & kök", "Forskarbacken 10 / 1002"))["rent_months"] is None
    assert m._parse_el_included("Elström ingår ej") is False
    assert m._parse_el_included("Elström ingår") is True
    assert m._parse_el_included("nothing said") is None


def test_dotnet_dates_are_swedish_dates():
    # SGS stamps 1 January 2027 at local midnight = 23:00 UTC on 31 December.
    assert m._dotnet_date("/Date(1798758000000)/") == "2027-01-01"
    assert m._dotnet_date("/Date(1792015140000)/") == "2026-10-14"   # 23:59 local deadline


def test_sgs_details():
    d = {"application": {"openTo": "/Date(1792015140000)/"},
         "location": {"floorDisplayName": "Våning 1", "officialApartmentNumber": "1103",
                      "address": {"address": "Volrat Thamsgatan 20 "}},
         "included": [{"displayName": "2026 års hyra"}, {"displayName": "Elförbrukning tillkommer"}]}
    out = m._sgs_details(d)
    assert out == {"deadline": "2026-10-14", "floor": 1, "el_included": False,
                   "apartment_id": "Volrat Thamsgatan 20#1103"}
    assert m._sgs_details({"included": [{"displayName": "El ingår"}]})["el_included"] is True


BF_PAGE = """
<span class="apartment-facts__text">Boyta</span> <span class="apartment-facts__heading">25 kvm</span>
<span class="apartment-facts__text">Inflytt</span> <span class="apartment-facts__heading">2026-11-01</span>
<strong>Längsta anmälda kötider på denna bostad:</strong> <ul class="u-list-disc"> <li>2026-09-09</li> <li>2025-09-08</li> </ul>
<strong>Förmedlingshistorik</strong> De senaste tolv månaderna har vi förmedlat 174 studentbost&#xE4;der med 1 rum i
Johanneshov. 25 procent av dem hade en kötid kortare än 1 år.
"""


def test_bf_detail_page():
    out = m._bf_parse_detail(BF_PAGE)
    assert out["move_in"] == "2026-11-01"
    assert out["bf_queue_dates"] == ["2025-09-08", "2026-09-09"]          # earliest first: the leader
    assert out["bf_history"] == {"placed": 174, "pct_under": 25, "years": 1}
    assert m._bf_parse_detail("<html>no applicants</html>")["bf_queue_dates"] == []


def test_bf_details_are_fetched_once_then_reused():
    now = datetime(2026, 10, 14, 8, tzinfo=timezone.utc)

    class R:
        status_code = 200
        text = BF_PAGE
        def raise_for_status(self): pass
    calls = []
    fetch = lambda url: (calls.append(url), R())[1]
    rows = [{"id": "bf-1", "provider": "Bostadsförmedlingen", "url": "u1"}]
    m.bf_enrich_details(rows, [], now=now, fetch=fetch)
    assert calls == ["u1"] and rows[0]["move_in"] == "2026-11-01"
    again = [{"id": "bf-1", "provider": "Bostadsförmedlingen", "url": "u1"}]
    m.bf_enrich_details(again, rows, now=now + timedelta(hours=2), fetch=fetch)
    assert calls == ["u1"] and again[0]["bf_queue_dates"] == ["2025-09-08", "2026-09-09"]
    m.bf_enrich_details(again, rows, now=now + timedelta(hours=7), fetch=fetch)
    assert calls == ["u1", "u1"]


def test_a_provider_answering_nothing_keeps_the_last_open_listings():
    now = datetime(2026, 10, 10, 12, tzinfo=timezone.utc)
    prev = {"generated_at": (now - timedelta(hours=2)).isoformat(),
            "listings": [{"id": f"sgs-{i}", "provider": "SGS", "deadline": "2026-10-14"} for i in range(6)]
                        + [{"id": "sgs-old", "provider": "SGS", "deadline": "2026-10-01"}]}
    rows, notes = m._guard_empty_provider("SGS", [], [], prev, now=now)
    assert len(rows) == 6 and "kept the 6 still open" in notes[0]
    # A real answer is never second-guessed, and an old snapshot isn't reused.
    assert m._guard_empty_provider("SGS", [{"id": "x"}], [], prev, now=now)[0] == [{"id": "x"}]
    stale = {**prev, "generated_at": (now - timedelta(hours=48)).isoformat()}
    assert m._guard_empty_provider("SGS", [], [], stale, now=now)[0] == []
    # Too few before to call it a hiccup.
    few = {**prev, "listings": prev["listings"][:3]}
    assert m._guard_empty_provider("SGS", [], [], few, now=now)[0] == []


def test_af_units_are_the_product_not_the_building():
    a = {"id": "af-14351", "provider": "AF Bostäder", "address": "Kämnärsvägen 63", "size_sqm": 27.0, "floor": 1}
    b = {**a, "id": "af-14352"}
    assert history.unit_key(a) != history.unit_key(b)
    sgs = {"id": "sgs-x", "provider": "SGS", "apartment_id": "Volrat Thamsgatan 20#1103"}
    assert history.unit_key(sgs) == "SGS:apt:Volrat Thamsgatan 20#1103"


def test_history_moves_old_af_records_to_their_own_unit(tmp_path):
    import json
    city = tmp_path / "lund"
    city.mkdir()
    # The state the old key left behind: three flats filed as one unit.
    old = "AF Bostäder:Kämnärsvägen 63:27.0:1"
    t0 = "2026-10-09T20:00:00+00:00"
    (city / "units.json").write_text(json.dumps({old: [
        {"id": "af-14352", "first_seen": t0, "closed_at": "2026-10-11T22:00:00+00:00", "final_days": None},
        {"id": "af-14356", "first_seen": t0, "closed_at": "2026-10-10T01:00:00+00:00", "final_days": None},
        {"id": "af-14351", "first_seen": "2026-10-12T22:00:00+00:00"}]}))
    (city / "open.json").write_text(json.dumps({"af-14351": {
        "provider": "AF Bostäder", "unit": old, "first_seen": "2026-10-12T22:00:00+00:00",
        "last_seen": "2026-10-13T22:00:00+00:00", "obs": []}}))
    listing = {"id": "af-14351", "provider": "AF Bostäder", "address": "Kämnärsvägen 63", "size_sqm": 27.0,
               "floor": 1, "area": "Troja", "rent_sek": 6800}
    history.update_city(tmp_path, "lund", {"listings": [listing]}, now="2026-10-14T06:00:00+00:00")
    summary = history.summarize_city(tmp_path, "lund", today="2026-10-14")
    assert "af-14351" not in summary["relisted"]          # was "back on the market ×2"
    units = json.loads((city / "units.json").read_text())
    assert [o["id"] for o in units["af-14351"]] == ["af-14351"]
    assert sorted(o["id"] for o in units[old]) == ["af-14352", "af-14356"]


def test_gate_shows_the_condition_still_missing(tmp_path):
    summary = history.summarize_city(tmp_path, "nowhere", today="2026-10-14")
    pw = summary["gates"]["projected_wait"]
    assert pw["unit"] in ("closings", "days") and pw["ready"] is False


def test_a_listing_missing_for_one_run_is_not_new_again():
    now = datetime(2026, 10, 11, 12, tzinfo=timezone.utc)
    prev = {"generated_at": (now - timedelta(hours=1)).isoformat(),
            "listings": [{"id": "a", "first_seen": "2026-10-01T00:00:00+00:00"}],
            "recently_gone": {"b": {"first_seen": "2026-10-02T00:00:00+00:00",
                                     "gone_at": (now - timedelta(hours=3)).isoformat()},
                              "old": {"first_seen": "2026-09-01T00:00:00+00:00",
                                      "gone_at": (now - timedelta(days=5)).isoformat()}}}
    gone = m._recently_gone(prev, [{"id": "b"}], now)
    assert set(gone) == {"a"}                       # b is back, old has expired
    assert gone["a"]["first_seen"] == "2026-10-01T00:00:00+00:00"


def test_history_reopens_a_blip_instead_of_counting_a_relisting(tmp_path):
    import json
    l = {"id": "sgs-x", "provider": "SGS", "address": "Mejerigatan 2", "size_sqm": 20, "floor": 5,
         "area": "Mejeriet", "rent_sek": 4000}
    history.update_city(tmp_path, "goteborg", {"listings": [l]}, now="2026-10-09T12:00:00+00:00")
    history.update_city(tmp_path, "goteborg", {"listings": []}, now="2026-10-10T12:00:00+00:00")   # the empty answer
    history.update_city(tmp_path, "goteborg", {"listings": [l]}, now="2026-10-11T00:00:00+00:00")
    s = history.summarize_city(tmp_path, "goteborg", today="2026-10-11")
    assert s["relisted"] == {}
    closed = json.loads((tmp_path / "goteborg" / "closed-2026-10.json").read_text())
    assert "sgs-x" not in closed
    opened = json.loads((tmp_path / "goteborg" / "open.json").read_text())
    assert opened["sgs-x"]["first_seen"] == "2026-10-09T12:00:00+00:00"


def test_room_suffix_is_geocoded_as_its_building(monkeypatch):
    seen = []

    class R:
        def raise_for_status(self): pass
        def json(self): return [{"lat": "57.68", "lon": "12.00"}]
    monkeypatch.setattr(m.requests, "get", lambda url, params=None, **kw: (seen.append(params["q"]), R())[1])
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    monkeypatch.setattr(m, "_save_address_cache", lambda c: None)
    cache = {"Mejerigatan 2 B Rum 533": None}       # the old cached "nothing"
    assert m.geocode_listing_address("Mejerigatan 2 B Rum 533", "Ostkupan", cache,
                                     hint="Mejerigatan 2, 41248, Göteborg, Sweden") == [57.68, 12.0]
    assert seen == ["Mejerigatan 2, 41248, Göteborg, Sweden"] and "Mejerigatan 2 B" in cache


# ── Walking and public transport ─────────────────────────────────────────

def _fresh_route_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "BIKE_ROUTE_CACHE_FILE", tmp_path / "routes.json")
    monkeypatch.setattr(m, "_bike_cache", None)
    monkeypatch.setattr(m, "_bike_failures", 0)
    monkeypatch.setattr(m, "_street_new", 0)
    monkeypatch.setattr(m, "_transit_new", 0)
    monkeypatch.setattr(m, "_transit_failures", 0)
    monkeypatch.setattr(m, "_transit_skipped", 0)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)


def test_transit_time_is_the_median_trip():
    plan = {"itineraries": [{"duration": 17 * 60}, {"duration": 18 * 60}, {"duration": 41 * 60},
                            {"duration": 17 * 60}, {"duration": 0}]}
    assert m.transit_minutes_from(plan) == 18          # not the lucky 17, not the 41
    assert m.transit_minutes_from({"itineraries": []}) is None
    assert m.transit_minutes_from({}) is None


def test_transit_departure_is_a_tuesday_morning_in_stockholm():
    # Asked on a Tuesday afternoon: next week's, never today's.
    assert m._transit_departure(datetime(2026, 11, 17, 14, tzinfo=timezone.utc)) == "2026-11-24T06:30:00Z"
    # Summer time: 07:30 in Stockholm is 05:30 UTC.
    assert m._transit_departure(datetime(2026, 6, 5, 9, tzinfo=timezone.utc)) == "2026-06-09T05:30:00Z"


def test_transit_lookups_are_cached_and_capped(monkeypatch, tmp_path):
    _fresh_route_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(m, "TRANSIT_MAX_NEW_PER_RUN", 2)
    asked = []

    class R:
        def raise_for_status(self): pass
        def json(self): return {"itineraries": [{"duration": 1020}, {"duration": 1080}, {"duration": 1080}]}
    monkeypatch.setattr(m.requests, "get", lambda url, params=None, **kw: (asked.append(params), R())[1])
    now = datetime(2026, 11, 14, 8, tzinfo=timezone.utc)
    kth = (59.3467, 18.0716)
    assert m.transit_route((59.36971, 18.04481), kth, now=now)["minutes"] == 18
    # ~10 m away: the same cell, so the same answer and no second request.
    assert m.transit_route((59.36974, 18.04489), kth, now=now)["minutes"] == 18
    assert len(asked) == 1 and asked[0]["time"] == "2026-11-17T06:30:00Z"
    assert m.transit_route((59.40, 17.94), kth, now=now)["minutes"] == 18
    # Third new place this run: over the cap, left for a later run.
    assert m.transit_route((59.30, 18.10), kth, now=now) is None
    assert len(asked) == 2 and m._transit_skipped == 1
    # Weeks later the answer is re-asked.
    monkeypatch.setattr(m, "_transit_new", 0)
    m.transit_route((59.36971, 18.04481), kth, now=now + timedelta(days=m.TRANSIT_CACHE_DAYS + 1))
    assert len(asked) == 3


def test_commute_has_every_mode_and_says_what_is_measured(monkeypatch, tmp_path):
    _fresh_route_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(m, "RESROBOT_API_KEY", None)

    class Street:
        def __init__(self, secs, km): self.secs, self.km = secs, km
        def raise_for_status(self): pass
        def json(self): return {"trip": {"summary": {"time": self.secs, "length": self.km}}}
    monkeypatch.setattr(m.requests, "post", lambda url, json=None, **kw:
                        Street(840, 3.9) if json["costing"] == "bicycle" else Street(2580, 3.37))

    class Plan:
        def raise_for_status(self): pass
        def json(self): return {"itineraries": [{"duration": 1020}]}
    monkeypatch.setattr(m.requests, "get", lambda url, **kw: Plan())
    schools = {"KTH": {"name": "KTH", "coords": (59.3467, 18.0716)}}
    c = m.commute_to_all_schools((59.3697, 18.0448), schools=schools)["KTH"]
    assert (c["bike_min"], c["bike_source"]) == (14, "route")
    assert (c["walk_min"], c["walk_km"], c["walk_source"]) == (43, 3.37, "route")
    assert (c["transit_min"], c["transit_source"]) == (17, "route")

    # Without routing (the per-ad default) every mode is an estimate, and says so.
    _fresh_route_cache(monkeypatch, tmp_path / "b")
    (tmp_path / "b").mkdir()
    monkeypatch.setattr(m, "TRANSIT_MAX_NEW_PER_RUN", 0)
    e = m.commute_to_all_schools((59.3697, 18.0448), with_bike_routes=False, schools=schools)["KTH"]
    assert e["bike_source"] == e["walk_source"] == e["transit_source"] == "estimate"
    assert e["transit_min"] == m.rough_transit_minutes(e["distance_km"]) and e["transit_min"] < e["walk_min"]


def test_transit_is_never_slower_than_walking(monkeypatch, tmp_path):
    _fresh_route_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(m, "RESROBOT_API_KEY", None)

    class Plan:
        def raise_for_status(self): pass
        def json(self): return {"itineraries": [{"duration": 11 * 60}]}    # a bus round the corner
    monkeypatch.setattr(m.requests, "get", lambda url, **kw: Plan())
    schools = {"KTH": {"name": "KTH", "coords": (59.3467, 18.0716)}}
    c = m.commute_to_all_schools((59.3486, 18.0650), with_bike_routes=False, schools=schools)["KTH"]
    assert c["transit_min"] == c["walk_min"] < 11


def test_new_street_routes_are_capped_per_run(monkeypatch, tmp_path):
    _fresh_route_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(m, "STREET_MAX_NEW_PER_RUN", 2)
    calls = []

    class R:
        def raise_for_status(self): pass
        def json(self): return {"trip": {"summary": {"time": 600, "length": 2.0}}}
    monkeypatch.setattr(m.requests, "post", lambda url, json=None, **kw: (calls.append(json["costing"]), R())[1])
    a, b, c = (59.35, 18.05), (59.36, 18.06), (59.37, 18.07)
    assert m.bike_route(a, b) == {"minutes": 10, "distance_km": 2.0}
    assert m.walk_route(a, b)["minutes"] == 10
    assert m.bike_route(a, c) is None                  # third new route: next run's
    assert m.bike_route(a, b)["minutes"] == 10         # cached ones still answer
    assert calls == ["bicycle", "pedestrian"]


# ── Bostadsförmedlingen youth housing ────────────────────────────────────

def _bf_ad(**kw):
    base = {"AnnonsId": 1, "LagenhetId": 9, "Gatuadress": "Värtavägen 55", "Stadsdel": "Ladugårdsgärdet",
            "Kommun": "Stockholm", "Hyra": 5481, "Yta": 24, "AntalRum": 1, "Vaning": 3,
            "KoordinatLatitud": 59.34, "KoordinatLongitud": 18.1, "AnnonseradTill": "2026-12-13",
            "AnnonseradFran": "2026-12-04", "Url": "/bostad/1/", "Student": False, "Ungdom": False,
            "KompisUngdom": False, "BehallerKotid": True, "Lagenhetstyp": "Studentlägenhet"}
    base.update(kw)
    return base


def test_bf_keeps_student_and_youth_ads_and_says_which(monkeypatch):
    ads = [_bf_ad(AnnonsId=1, Student=True),
           _bf_ad(AnnonsId=2, Ungdom=True, Lagenhetstyp="UngdomKorttid", BehallerKotid=True),
           _bf_ad(AnnonsId=3, Ungdom=True, Lagenhetstyp="Ungdomslägenhet", BehallerKotid=False),
           _bf_ad(AnnonsId=4, KompisUngdom=True, Lagenhetstyp="KompisUngdom"),
           _bf_ad(AnnonsId=5, Lagenhetstyp="Vanlig")]          # the general queue: not ours

    class R:
        def raise_for_status(self): pass
        def json(self): return ads
    monkeypatch.setattr(m.requests, "get", lambda *a, **k: R())
    rows = {l["id"]: l for l in m.fetch_bostadsformedlingen()}
    assert sorted(rows) == ["bf-1", "bf-2", "bf-3", "bf-4"]
    assert rows["bf-1"]["audience"] == "student" and rows["bf-1"]["youth_kind"] is None
    assert (rows["bf-2"]["audience"], rows["bf-2"]["youth_kind"], rows["bf-2"]["keeps_queue"]) == ("youth", "short", True)
    assert (rows["bf-3"]["youth_kind"], rows["bf-3"]["keeps_queue"], rows["bf-3"]["type"]) == ("permanent", False, "Ungdomslägenhet")
    assert rows["bf-4"]["youth_kind"] == "shared"


BF_YOUTH_PAGE = """
<p>Det här är en <strong>ungdomsbostad</strong>.  Den kan sökas av dig som är mellan <strong>18</strong> och <strong>25 år</strong>.</p>
<p><strong>Boendetid:</strong><br /> <strong>Från:</strong> 2027-01-01<br /> <strong>Till:</strong> Max 4 år<br /></p>
<ul class="villkor-list"> <li>L&#xE4;gsta till&#xE5;tna &#xE5;lder: 18 &#xE5;r</li> <li>H&#xF6;gsta till&#xE5;tna &#xE5;lder: 25 &#xE5;r</li>
<li>Folkbokf&#xF6;rd kommun: Solna</li> <li>Max antal hushållsmedlemmar: 3</li> </ul>
"""
BF_PERMANENT_PAGE = """
<p>Denna lägenhet hyrs ut tillsvidare vilket innebär att <strong>din kötid nollställs</strong> om du tecknar kontrakt.</p>
<ul class="villkor-list"> <li>Lägsta tillåtna ålder: 20 år</li> <li>Högsta tillåtna ålder: 20 år</li> </ul>
"""


def test_bf_youth_page_conditions():
    out = m._bf_parse_detail(BF_YOUTH_PAGE)
    assert (out["age_min"], out["age_max"], out["residency"], out["max_years"]) == (18, 25, "Solna", 4)
    assert "queue_resets" not in out
    perm = m._bf_parse_detail(BF_PERMANENT_PAGE)
    assert (perm["age_min"], perm["age_max"], perm["queue_resets"]) == (20, 20, True)
    # A student ad states none of it.
    assert not {"age_min", "age_max", "residency", "queue_resets"} & set(m._bf_parse_detail(BF_PAGE))


def test_youth_conditions_survive_a_reused_page():
    now = datetime(2026, 12, 6, 8, tzinfo=timezone.utc)

    class R:
        status_code = 200
        text = BF_YOUTH_PAGE
        def raise_for_status(self): pass
    calls = []
    rows = [{"id": "bf-2", "provider": "Bostadsförmedlingen", "url": "u2", "audience": "youth"}]
    m.bf_enrich_details(rows, [], now=now, fetch=lambda u: (calls.append(u), R())[1])
    again = [{"id": "bf-2", "provider": "Bostadsförmedlingen", "url": "u2", "audience": "youth"}]
    m.bf_enrich_details(again, rows, now=now + timedelta(hours=1), fetch=lambda u: (calls.append(u), R())[1])
    assert calls == ["u2"] and (again[0]["age_min"], again[0]["age_max"], again[0]["residency"]) == (18, 25, "Solna")


# ── SBS Student ──────────────────────────────────────────────────────────

SBS_PAGE = """<html><body><main>
<div class="listing__labels" role="list"> <span class="listing__city is-style-tag">Stockholm</span>
 <span class="listing__tag is-style-tag">Student &amp; Ungdom</span>
 <span class="listing__additional-tag is-style-tag reservera">Reservera</span>
 <span class="listing__additional-tag is-style-tag kampanj">Kampanj</span> </div>
<h1 class="wp-block-post-title">Nekvägen 35-41</h1>
<div role="list" class="listing__dates"> <span class="listing__date listing__date-vacancy">Inflyttning: 1 jan. 2027</span> </div>
<div class="entry-content"><p>På Campus Star erbjuder vi nyproducerade lägenheter.</p>
<ul><li>Avgift om 182 kr/mån tillkommer utöver månadshyran för sängmadrass.</li></ul></div>
<p class="listing__monthy-rent">6 949 kr/mån</p>
<div class="listing__features features__included"> <span>Värme</span> <span>Bredband</span> </div>
<div class="listing__features features__excluded"> <span>Router</span> <span>El</span> </div>
<a href="https://lettingdocuments.blob.core.windows.net/public/x/plan.jpg">Planritning</a>
<ul class="details">
 <li><div class="detail__content"><span class="detail__label">Antal rum:</span> <span class="detail__value">1 rum och kök</span></div></li>
 <li><div class="detail__content"><span class="detail__label">Boyta:</span> <span class="detail__value">16 m²</span></div></li>
 <li><div class="detail__content"><span class="detail__label">Våning:</span> <span class="detail__value">4</span></div></li>
</ul></main></body></html>"""


def test_sbs_listing_page():
    out = m._sbs_parse_detail(SBS_PAGE, "Nekvägen 35-41")
    assert (out["rent_sek"], out["size_sqm"], out["rooms"], out["type"], out["floor"]) == (6949, 16.0, 1, "1 rum och kök", 4)
    assert out["move_in"] == "2027-01-01" and out["move_in_note"] is None
    assert out["el_included"] is False and not out["furnished"]
    assert out["reservable"] and out["campaign"] and out["also_youth"]
    assert out["floorplan_src"].endswith("plan.jpg")
    by_agreement = m._sbs_parse_detail(SBS_PAGE.replace("1 jan. 2027", "Enligt överenskommelse"))
    assert (by_agreement["move_in"], by_agreement["move_in_note"]) == (None, "by agreement")


def test_sbs_dates():
    assert m._sbs_date("8 dec. 2026") == "2026-12-08"
    assert m._sbs_date("Inflyttning: 1 maj 2027") == "2027-05-01"
    assert m._sbs_date("7 Dec. 2026") == "2026-12-07"
    assert m._sbs_date("Enligt överenskommelse") is None


def test_sbs_fetch_keeps_one_city_and_rereads_only_edited_pages(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "ADDRESS_CACHE_FILE", tmp_path / "addr.json")
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    monkeypatch.setattr(m, "geocode_listing_address", lambda street, area, cache, **kw: [59.377, 17.91])
    api = [{"id": 27039, "link": "https://sbsstudent.se/lediga-bostader/nekvagen-35-41-3/",
            "title": {"rendered": "Nekvägen 35-41"}, "date": "2026-11-18T10:00:00", "modified": "2026-12-06T04:05:51",
            "class_list": ["listing", "cities-stockholm", "areas-campus-star"]},
           {"id": 27088, "link": "https://sbsstudent.se/lediga-bostader/nekvagen-1-lgh-1003/",
            "title": {"rendered": "Nekvägen 1 lgh 1003"}, "date": "2026-11-01T10:00:00", "modified": "2026-12-06T04:05:52",
            "class_list": ["listing", "cities-stockholm", "areas-campus-stella"]},
           {"id": 1, "link": "https://sbsstudent.se/lediga-bostader/panelgatan/", "title": {"rendered": "Panelgatan 3"},
            "class_list": ["listing", "cities-malmo"], "modified": "x"}]
    pages = []

    class R:
        def __init__(self, body, status=200): self.body, self.status_code = body, status
        def raise_for_status(self): pass
        def json(self): return self.body
        @property
        def text(self): return self.body

    def get(url, **kw):
        if url == m.SBS_API:
            return R(api)
        pages.append(url)
        return R(SBS_PAGE)
    now = datetime(2026, 12, 6, 9, tzinfo=timezone.utc)
    rows, notes = m.fetch_sbs("stockholm", [], now=now, get=get)
    assert notes == [] and [l["id"] for l in rows] == ["sbs-27039", "sbs-27088"] and len(pages) == 2
    a, b = rows
    assert (a["area"], a["address"], a["apartment_id"], a["provider"]) == ("Campus Star", "Nekvägen 35-41", "wp27039", "SBS Student")
    assert (b["address"], b["apartment_id"]) == ("Nekvägen 1", "Nekvägen 1 lgh 1003")
    assert a["rent_sek"] == 6949 and a["coords"] == [59.377, 17.91] and a["queue_days"] is None
    # Next hour: nothing edited, nothing re-read.
    again, _ = m.fetch_sbs("stockholm", rows, now=now + timedelta(hours=1), get=get)
    assert len(pages) == 2 and again[0]["rent_sek"] == 6949
    # SBS edits one listing: only that one is read again.
    api[1]["modified"] = "2026-12-06T12:00:00"
    m.fetch_sbs("stockholm", again, now=now + timedelta(hours=2), get=get)
    assert pages[2:] == ["https://sbsstudent.se/lediga-bostader/nekvagen-1-lgh-1003/"]


def test_youth_and_new_sources_stay_out_of_the_market_verdict(tmp_path):
    import json
    import history
    city = tmp_path / "stockholm"
    city.mkdir()
    daily = {}
    for i in range(40):
        d = (datetime(2026, 10, 1) + timedelta(days=i)).date().isoformat()
        daily[d] = {"SSSB": {"available": 30, "median_rent_sqm": 280}}
        if i >= 35:      # youth and a new landlord arrive in the last week
            daily[d]["Bostadsförmedlingen (ungdom)"] = {"available": 37, "median_rent_sqm": 300}
            daily[d]["SBS Student"] = {"available": 12, "median_rent_sqm": 330}
    ms = history.market_summary(daily, {}, "2026-11-09")
    assert ms["now"]["available"] == 30 and ms["components"]["availability"] == 0
    assert history.stat_provider({"provider": "Bostadsförmedlingen", "audience": "youth"}) == "Bostadsförmedlingen (ungdom)"
    assert history.stat_provider({"provider": "Bostadsförmedlingen", "audience": "student"}) == "Bostadsförmedlingen"
