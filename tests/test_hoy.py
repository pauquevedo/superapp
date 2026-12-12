"""Tests for the Hoy tab (modules/hoy/build.py): weather, Autobahn, markets, holidays and the two news blocks."""
import importlib.util
import json
import pytest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("hoy_build", ROOT / "modules" / "hoy" / "build.py")
hoy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hoy)

NOW = datetime(2026, 12, 10, 4, 37, tzinfo=timezone.utc)  # 05:37 in Berlin
TODAY = date(2026, 12, 10)


def hour(day, h, temp, *, cond="dry", icon="cloudy", precip=0.0, prob=None, gust=10.0):
    return {"timestamp": f"{day}T{h:02d}:00:00+01:00", "temperature": temp, "condition": cond, "icon": icon,
            "precipitation": precip, "precipitation_probability": prob, "wind_gust_speed": gust}


def weather_payload():
    hours = [hour("2026-12-10", h, 2 + h / 4, prob=10) for h in range(24)]
    hours[14] = hour("2026-12-10", 14, 7.5, cond="rain", icon="rain", precip=1.2, prob=70, gust=41.0)
    hours += [hour("2026-12-11", h, -1 + h / 6, icon="clear-day" if 8 <= h <= 15 else "clear-night") for h in range(24)]
    hours += [hour("2026-12-12", 0, 0)]
    return {"weather": hours}


# --- weather ---

def test_weather_gives_today_and_the_days_after_with_min_max_and_rain():
    days = hoy.parse_weather(weather_payload(), TODAY)
    # the payload only has 10, 11 and 12 Dec: the days without data are left out, the rest keep their weekday name
    assert [d["label"] for d in days] == ["Hoy", "Mañana", "Sábado"]
    today = days[0]
    assert today["date"] == "2026-12-10"
    assert (today["tmin"], today["tmax"]) == (2.0, 7.75)
    assert today["precip_mm"] == 1.2
    assert today["rain_prob"] == 70
    assert today["gust_max"] == 41.0


def test_weather_asks_for_eight_days_and_names_them_by_weekday():
    assert hoy.FORECAST_DAYS == 8
    days = hoy.parse_weather({"weather": [hour(f"2026-12-{d:02d}", 12, 5) for d in range(10, 18)]}, TODAY)
    assert [d["date"] for d in days] == [f"2026-12-{d:02d}" for d in range(10, 18)]
    assert [d["label"] for d in days[:3]] == ["Hoy", "Mañana", "Sábado"]  # 12 Dec 2026 is a Saturday
    assert days[2]["label"] == "Sábado" and days[7]["label"] == "Jueves"  # 17 Dec 2026 is a Thursday again


def test_weather_gives_every_hour_of_today_in_order_with_its_sky_and_rain():
    today = hoy.parse_weather(weather_payload(), TODAY)[0]
    hours = today["hours"]
    assert len(hours) == 24 and [h["time"] for h in hours][:3] == ["00:00", "01:00", "02:00"]
    assert hours[14] == {"time": "14:00", "temp": 7.5, "text": "Lluvia", "icon": "rain",
                         "rain_prob": 70, "precip_mm": 1.2}
    assert "hours" not in hoy.parse_weather(weather_payload(), TODAY)[1]


def test_weather_names_the_worst_daytime_condition_in_spanish():
    today, tomorrow = hoy.parse_weather(weather_payload(), TODAY)[:2]
    assert today["text"] == "Lluvia"
    assert tomorrow["text"] == "Despejado"


def test_weather_ignores_hours_without_temperature():
    payload = weather_payload()
    payload["weather"][0]["temperature"] = None
    assert hoy.parse_weather(payload, TODAY)[0]["tmin"] == 2.25


def test_weather_alerts_keep_headline_severity_and_times():
    payload = {"alerts": [{"headline_de": "Amtliche WARNUNG vor GLÄTTE", "event_de": "GLÄTTE", "severity": "minor",
                           "onset": "2026-12-10T03:00:00+00:00", "expires": "2026-12-10T10:00:00+00:00",
                           "description_de": "long text that must not be published"}]}
    assert hoy.parse_alerts(payload) == [{"headline": "Amtliche WARNUNG vor GLÄTTE", "severity": "minor",
                                          "onset": "2026-12-10T03:00:00+00:00", "expires": "2026-12-10T10:00:00+00:00"}]


# --- Autobahn ---

WARNING = {"warning": [
    {"title": "A10 | Ludwigsfelde-Ost - Genshagen", "subtitle": " Dreieck Potsdam -> Schönefelder Kreuz", "future": False,
     "startTimestamp": "2026-12-10T04:10:00Z",
     "description": ["Beginn: 10.12.26 um 05:10 Uhr", "", "Ereignismeldung:", "- Unfall", "- Lkw beteiligt"]},
    {"title": "A10 | Later", "subtitle": " X -> Y", "future": True, "startTimestamp": "2026-12-11T04:10:00Z", "description": []},
]}
CLOSURE = {"closure": [
    {"title": "A10 | Kreuz Oranienburg", "subtitle": " Richtung Hamburg", "future": False, "startTimestamp": None},
    {"title": "A10 | Next week", "subtitle": "", "future": True},
]}


def test_road_lists_current_warnings_with_their_event_and_skips_future_ones():
    road = hoy.parse_road("A10", WARNING, CLOSURE)
    assert road["road"] == "A10"
    assert road["warnings"] == [{"where": "Ludwigsfelde-Ost - Genshagen", "direction": "Dreieck Potsdam -> Schönefelder Kreuz",
                                 "event": "Accidente", "since": "2026-12-10T04:10:00Z"}]


def test_road_counts_current_closures_only():
    road = hoy.parse_road("A10", WARNING, CLOSURE)
    assert road["closures_total"] == 1
    assert road["closures"] == [{"where": "Kreuz Oranienburg", "direction": "Richtung Hamburg"}]


def test_road_without_events_is_quiet():
    assert hoy.parse_road("A111", {"warning": []}, {"closure": []}) == {
        "road": "A111", "warnings": [], "closures": [], "closures_total": 0}


def test_common_traffic_events_are_translated_and_unknown_ones_kept():
    assert hoy.event_es("Im Stillstand") == "Tráfico parado"
    assert hoy.event_es("stockender Verkehr") == "Tráfico lento"
    assert hoy.event_es("Wildwechsel") == "Wildwechsel"


# --- markets and money ---

ECB = b"""<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
<Cube><Cube time="2026-12-09"><Cube currency="USD" rate="1.0880"/><Cube currency="GBP" rate="0.8339"/>
<Cube currency="CHF" rate="0.9303"/><Cube currency="JPY" rate="168.2"/></Cube></Cube></gesmes:Envelope>"""


def test_ecb_rates_for_dollar_pound_and_franc():
    assert hoy.parse_ecb(ECB) == {"date": "2026-12-09", "rows": [
        {"pair": "EUR/USD", "value": 1.088}, {"pair": "EUR/GBP", "value": 0.8339}, {"pair": "EUR/CHF", "value": 0.9303}]}


# --- stock indices (Yahoo Finance chart data, no key) ---

def yahoo(symbol, name, closes, ts=1796835600, tz="Europe/Berlin"):
    return {"chart": {"result": [{"meta": {"symbol": symbol, "shortName": name, "regularMarketPrice": closes[-1],
                                           "regularMarketTime": ts, "exchangeTimezoneName": tz},
                                  "timestamp": [ts - 86400 * (len(closes) - 1 - i) for i in range(len(closes))],
                                  "indicators": {"quote": [{"close": closes}]}}], "error": None}}


def test_an_index_gives_its_last_close_and_the_change_against_the_day_before():
    row = hoy.parse_index(yahoo("^GDAXI", "DAX       P", [25812.68, None, 25758.99, 25975.26]), "DAX")
    assert row == {"name": "DAX", "value": 25975.26, "change_pct": 0.84, "week_pct": None, "date": "2026-12-09"}


def test_an_index_gives_its_change_against_the_close_a_week_before():
    closes = [100.0, 101.0, 102.0, 103.0, 104.0, 105.0, 106.0, 107.0, 110.0]  # one a day: the 8th before last is 7 days back
    row = hoy.parse_index(yahoo("^GDAXI", "DAX", closes), "DAX")
    assert row["change_pct"] == round((110 / 107 - 1) * 100, 2)
    assert row["week_pct"] == round((110 / 101 - 1) * 100, 2)


def test_entravision_comes_first_and_keeps_its_currency():
    assert hoy.INDICES[0] == ("EVC", "Entravision")
    payload = yahoo("EVC", "Entravision", [9.5, 9.6])
    payload["chart"]["result"][0]["meta"]["currency"] = "USD"
    assert hoy.parse_index(payload, "Entravision")["currency"] == "USD"


def test_an_index_without_two_closes_is_refused():
    import pytest
    with pytest.raises(ValueError):
        hoy.parse_index(yahoo("^IBEX", "IBEX 35", [None, 19467.2]), "IBEX 35")


# --- holidays ---

HOLIDAYS = [
    {"date": "2026-12-08", "localName": "Old", "name": "Old", "global": True, "counties": None},
    {"date": "2026-12-20", "localName": "Nur Bayern", "name": "Bavaria only", "global": False, "counties": ["DE-BY"]},
    {"date": "2026-12-25", "localName": "Erster Weihnachtstag", "name": "Christmas Day", "global": True, "counties": None},
]


def test_next_holiday_in_brandenburg_skips_past_and_other_states():
    assert hoy.next_holiday(HOLIDAYS, TODAY) == {"date": "2026-12-25", "name": "Navidad", "name_de": "Erster Weihnachtstag", "days": 15}


def test_next_holiday_counts_a_holiday_today_as_zero_days():
    assert hoy.next_holiday(HOLIDAYS, date(2026, 12, 25))["days"] == 0


def test_easter_and_the_advent_sundays():
    assert hoy.easter(2027) == date(2027, 3, 28) and hoy.easter(2026) == date(2026, 4, 5)
    advent = {d["name_de"]: d["date"] for d in hoy.special_days_of(2026) if "Advent" in d["name_de"]}
    assert advent == {"1. Advent": "2026-11-29", "2. Advent": "2026-12-06", "3. Advent": "2026-12-13", "4. Advent": "2026-12-20"}


def test_clock_changes_fall_on_the_last_sundays_of_march_and_october():
    days = {d["name_de"]: d["date"] for d in hoy.special_days_of(2027)}
    assert days["Sommerzeit"] == "2027-03-28" and days["Winterzeit"] == "2027-10-31"


def test_upcoming_days_mix_special_days_school_and_berlin_holidays_soonest_first():
    holidays = HOLIDAYS + [{"date": "2027-03-08", "localName": "Internationaler Frauentag", "global": False, "counties": ["DE-BE", "DE-MV"]}]
    school = hoy.school_holidays([{"startDate": "2026-12-23", "endDate": "2027-01-02", "name": [{"language": "DE", "text": "Weihnachtsferien"}]}])
    rows = hoy.upcoming_days(holidays, school, TODAY, skip="2026-12-25", limit=10)
    names = [r["name"] for r in rows]
    assert names[:4] == ["3.º domingo de Adviento", "4.º domingo de Adviento", "Vacaciones de Navidad", "Nochebuena"]
    assert "Navidad" not in names and "Nur Bayern" not in names  # the countdown's holiday and other states stay out
    assert rows[2]["kind"] == "cole" and rows[2]["end"] == "2027-01-02" and rows[2]["days"] == 13
    far = hoy.upcoming_days(holidays, [], date(2027, 2, 20), limit=10)
    assert {"name": "Día de la Mujer", "kind": "berlin"}.items() <= next(r for r in far if r["date"] == "2027-03-08").items()


def test_school_holidays_already_running_show_as_ongoing():
    school = hoy.school_holidays([{"startDate": "2026-12-23", "endDate": "2027-01-02", "name": [{"language": "DE", "text": "Weihnachtsferien"}]}])
    row = next(r for r in hoy.upcoming_days([], school, date(2026, 12, 28)) if r["kind"] == "cole")
    assert row["ongoing"] and row["days"] == 0


# --- the whole tab ---

ON_THIS_DAY = {"events": [
    {"year": 1988, "text": "Estados Unidos detona su bomba atómica Misty Echo en Nevada.", "pages": [{"title": "Bomba_atómica"}]},
    {"year": 1948, "text": "la ONU aprueba en París la Declaración Universal de los Derechos Humanos.",
     "pages": [{"title": "Organización_de_las_Naciones_Unidas"}, {"title": "París"},
               {"title": "Declaración_Universal_de_los_Derechos_Humanos"}]},
    {"year": 2014, "text": "el club River Plate se consagra campeón de la Copa Sudamericana.", "pages": [{"title": "River_Plate"}]},
    {"year": 1710, "text": "las tropas de Felipe V derrotan a los aliados en Brihuega (España).", "pages": [{"title": "España"}]},
]}


RAE_PAGE = ("<div><h2>Palabra del día</h2><p>martes, 1 de diciembre de 2026</p>"
            "<a href='/aliciente'>aliciente</a><p>Diccionario de la lengua española</p></div>")
DUDEN_PAGE = ("<h2>Wort des Tages</h2><p>Jeden Tag präsentiert Duden ein Wort.</p>"
              "<span>Wort des Tages</span><h1>satt&shy;se&shy;hen</h1><div>starkes Verb</div>")


def _person(title, desc, year):
    return {"year": year, "text": title, "pages": [{"title": title.replace(" ", "_"), "normalizedtitle": title, "description": desc,
                                                   "extract": "x" * 200}]}


BIRTHS = {"births": [_person("Frank Sinatra", "cantante y actor estadounidense", 1915), _person("Joven Actor", "actor", 2001)]}
DEATHS = {"deaths": [_person("Vicente Fernández", "cantante mexicano (1940-2021)", 2021)]}
PAGEVIEWS = {"query": {"pages": {"1": {"title": "Frank Sinatra", "pageviews": {"2026-12-01": 500}},
                                 "2": {"title": "Joven Actor", "pageviews": {"2026-12-01": 900}},
                                 "3": {"title": "Vicente Fernández", "pageviews": {"2026-12-01": 800}}}}}
FEATURED = {"image": {"title": "File:X.jpg", "thumbnail": {"source": "https://upload.wikimedia.org/x.jpg", "width": 640, "height": 427},
                      "description": {"text": "Un avión sobre el Atlántico."}, "artist": {"text": "NASA"},
                      "license": {"type": "Public domain"}, "file_page": "https://commons.wikimedia.org/wiki/File:X.jpg"}}
RAE_WORD_PAGE = ('<li id="S1" class="j"><div class="c-definitions__item"><div><abbr title="adjetivo" class="cat">adj.</abbr> '
                 '<span class="dle24-definition"><span>Dicho</span> de un color, <span>verde</span> claro.</span>'
                 '<div class="e1">U. t. c. s. m.</div></div><div class="c-definitions__item-footer">Sinónimos</div></div></li>'
                 '<li id="S2" class="j1"><div class="c-definitions__item"><div><span class="dle24-definition">De color <a>verde</a> (➝ 1a).</span></div>'
                 '<div class="c-definitions__item-footer">x</div></div></li>')


def fake_fetch(url):
    if "brightsky.dev/weather" in url:
        return json.dumps(weather_payload()).encode()
    if "brightsky.dev/alerts" in url:
        return b'{"alerts": []}'
    if "autobahn" in url and url.endswith("/warning"):
        return json.dumps(WARNING).encode()
    if "autobahn" in url and url.endswith("/closure"):
        return json.dumps(CLOSURE).encode()
    if "ecb.europa.eu" in url:
        return ECB
    if "finance.yahoo.com" in url:
        return json.dumps(yahoo("^X", "X", [100.0, 101.0])).encode()
    if "date.nager.at" in url and "/2026/" in url:
        return json.dumps(HOLIDAYS).encode()
    if "date.nager.at" in url and "/2027/" in url:
        raise RuntimeError("blocked")
    if "openholidaysapi.org" in url:
        return b"[]"
    if "es.wikipedia.org" in url and "onthisday/births" in url:
        return json.dumps(BIRTHS).encode()
    if "es.wikipedia.org" in url and "onthisday/deaths" in url:
        return json.dumps(DEATHS).encode()
    if "es.wikipedia.org" in url and "prop=pageviews" in url:
        return json.dumps(PAGEVIEWS).encode()
    if "es.wikipedia.org" in url and "feed/featured" in url:
        return json.dumps(FEATURED).encode()
    if "mymemory" in url:
        return json.dumps({"responseStatus": 200, "responseData": {"translatedText": "Mirar algo hasta saciarse."}}).encode()
    if "es.wikipedia.org" in url and "onthisday" in url:
        return json.dumps(ON_THIS_DAY).encode()
    if "en.wikipedia.org" in url and "onthisday" in url:
        return json.dumps({"selected": [{"year": 1948, "text": "x"}]}).encode()
    if "dle.rae.es" in url:
        return RAE_PAGE.encode()
    if "duden.de/rechtschreibung" in url:
        return b"<div>Bedeutung</div><div>\xe2\x93\x98</div><div>sich etwas so oft ansehen, dass es reicht</div><div>Beispiel</div>"
    if "duden.de" in url:
        return DUDEN_PAGE.encode()
    return (b"<rss><channel><item><title>Titular de prueba</title><link>https://example.org/" + url.encode()[-8:]
            + b"</link><pubDate>Thu, 10 Dec 2026 04:00:00 GMT</pubDate></item></channel></rss>")


def test_whole_tab_builds_every_block_and_marks_a_failing_source_as_partial():
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=fake_fetch)
    assert doc["layout"] == "brief" and doc["tab"] == "hoy"
    assert doc["weather"]["place"] == "Berlín"
    assert [d["label"] for d in doc["weather"]["days"]] == ["Hoy", "Mañana", "Sábado"]
    assert [r["road"] for r in doc["roads"]["list"]] == ["A10", "A100", "A111"]
    assert doc["markets"]["fx"]["rows"][0]["pair"] == "EUR/USD"
    assert [r["name"] for r in doc["markets"]["indices"]["rows"]] == ["Entravision", "DAX", "IBEX 35", "EURO STOXX 50", "S&P 500"]
    assert doc["markets"]["indices"]["rows"][0]["change_pct"] == 1.0
    assert doc["holiday"] is None  # the holiday block needs both years, and next year's request failed
    assert [b["id"] for b in doc["news"]] == ["alemania", "berlin", "espana", "madrid", "realmadrid"]
    assert [b["title"] for b in doc["news"]][2:4] == ["España", "Madrid"]
    assert all(len(b["items"]) <= 5 for b in doc["news"])
    assert all(b["items"] for b in doc["news"])
    assert doc["status"] == "partial"
    assert [s["id"] for s in doc["sources"] if s["status"] == "error"] == ["nager"]


def test_whole_tab_is_ok_when_every_source_answers():
    def all_up(url):
        return json.dumps(HOLIDAYS).encode() if "date.nager.at" in url else fake_fetch(url)
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=all_up)
    assert doc["status"] == "ok"
    assert doc["holiday"]["name_de"] == "Erster Weihnachtstag"
    assert doc["special"] and all(d["date"] != "2026-12-25" for d in doc["special"])


def test_whole_tab_never_publishes_home_coordinates():
    doc = json.dumps(hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=fake_fetch))
    assert "Falkensee" not in doc and "52.53" not in doc and "13.09" not in doc


def test_whole_tab_with_nothing_reachable_is_an_error():
    def down(url):
        raise RuntimeError("offline")
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=down)
    assert doc["status"] == "error"
    assert doc["weather"] is None and doc["roads"] is None and doc["holiday"] is None


# --- "Hoy es…" and "Tal día como hoy" ---

WORLD = {"fijos": {"12-01": ["Día Mundial del Sida"], "12-10": ["Día de los Derechos Humanos"],
                   "03-21": ["Día A", "Día B"]},
         "moviles": [[10, 0, 1, "Día Mundial del Hábitat"]]}


def test_world_days_gives_todays_days_main_first():
    assert hoy.world_days(date(2026, 12, 1), WORLD)["today"] == ["Día Mundial del Sida"]
    assert hoy.world_days(date(2027, 3, 21), WORLD)["today"] == ["Día A", "Día B"]


def test_world_days_on_a_quiet_day_points_to_the_next_one():
    out = hoy.world_days(date(2026, 12, 6), WORLD)
    assert out["today"] == [] and out["next"] == {"date": "2026-12-10", "names": ["Día de los Derechos Humanos"], "days": 4}


def test_movable_world_day_falls_on_the_first_monday_of_october():
    assert hoy.world_days_on(date(2027, 10, 4), WORLD) == ["Día Mundial del Hábitat"]
    assert hoy.world_days_on(date(2027, 10, 11), WORLD) == []


def test_the_real_world_days_file_loads_and_covers_the_big_ones():
    import yaml
    table = yaml.safe_load(hoy.WORLD_DAYS_FILE.read_text(encoding="utf-8"))
    assert hoy.world_days_on(date(2026, 12, 1), table)[0] == "Día Mundial del Sida"
    assert hoy.world_days_on(date(2027, 3, 8), table)[0] == "Día Internacional de la Mujer"
    assert all(isinstance(n, str) and n.startswith("Día") for names in table["fijos"].values() for n in names)


def test_on_this_day_prefers_a_world_event_over_tests_sport_and_local_history():
    e = hoy.pick_event(ON_THIS_DAY, TODAY, ["Día de los Derechos Humanos"])
    assert e["year"] == 1948
    assert e["text"].startswith("La ONU")  # first letter capitalised
    assert e["link"].endswith("Declaración_Universal_de_los_Derechos_Humanos")  # the specific article, not the city


def test_on_this_day_rewards_places_beyond_europe():
    payload = {"events": [{"year": 1520, "text": "En Wittenberg (Alemania) Lutero quema la bula.", "pages": []},
                          {"year": 1947, "text": "Birmania se independiza del Reino Unido.", "pages": [{"title": "Birmania"}]}]}
    assert hoy.pick_event(payload, TODAY)["year"] == 1947


def test_on_this_day_without_events_is_none():
    assert hoy.pick_event({"events": []}, TODAY) is None


def test_whole_tab_carries_the_world_day_and_the_event():
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=fake_fetch)
    assert doc["world_days"]["today"] == ["Día de los Derechos Humanos"]
    assert doc["on_this_day"]["year"] == 1948


# --- palabra del día ---

def test_rae_word_of_the_day_is_read_from_the_line_after_the_date():
    assert hoy.parse_rae(RAE_PAGE) == {"word": "aliciente", "kind": None, "link": "https://dle.rae.es/aliciente"}


def test_rae_word_with_a_gender_keeps_it_and_links_the_bare_word():
    page = "<p>Palabra del día</p><p>domingo, 5 de julio de 2026</p><p>heteróclito, ta</p>"
    word = hoy.parse_rae(page)
    assert word["word"] == "heteróclito, ta" and word["link"] == "https://dle.rae.es/heter%C3%B3clito"


def test_duden_word_of_the_day_is_read_with_its_word_class_and_no_soft_hyphens():
    assert hoy.parse_duden(DUDEN_PAGE) == {"word": "sattsehen", "kind": "starkes Verb",
                                           "link": "https://www.duden.de/wort-des-tages"}


def test_a_page_without_the_word_fails_alone():
    with pytest.raises(ValueError):
        hoy.parse_rae("<p>Nada aquí</p>")
    with pytest.raises(ValueError):
        hoy.parse_duden("<p>Nada aquí</p>")


def test_whole_tab_has_both_words_and_a_failed_one_is_only_marked():
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=fake_fetch)
    assert doc["words"]["es"]["word"] == "aliciente" and doc["words"]["de"]["word"] == "sattsehen"
    failing = lambda url, **kw: (_ for _ in ()).throw(RuntimeError("caído")) if "dle.rae.es" in url else fake_fetch(url, **kw)
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=failing)
    assert doc["words"]["es"] is None and doc["words"]["de"]["word"] == "sattsehen"


def test_rae_meaning_keeps_category_and_cuts_notes_and_footers():
    m = hoy.parse_rae_meaning(RAE_WORD_PAGE)
    assert m == {"category": "adjetivo", "definitions": ["Dicho de un color, verde claro.", "De color verde (➝ 1a)."]}
    with pytest.raises(ValueError):
        hoy.parse_rae_meaning("<p>nada</p>")


def test_duden_meaning_is_the_line_after_bedeutung():
    page = "<div>Bedeutung</div><div>ⓘ</div><div>sich etwas so oft ansehen, dass es reicht</div><div>Beispiel</div><div>x</div>"
    assert hoy.parse_duden_meaning(page) == "sich etwas so oft ansehen, dass es reicht"
    with pytest.raises(ValueError):
        hoy.parse_duden_meaning("<p>nada</p>")


def test_translation_rejects_quota_warnings_and_echoes():
    ok = lambda u: {"responseStatus": 200, "responseData": {"translatedText": "Mirar algo."}}
    assert hoy.translate_de_es("etwas ansehen", ok) == "Mirar algo."
    warn = lambda u: {"responseStatus": 200, "responseData": {"translatedText": "MYMEMORY WARNING: YOU USED ALL"}}
    assert hoy.translate_de_es("etwas ansehen", warn) is None


def test_photo_of_the_day_skips_portraits():
    assert hoy.pick_photo(FEATURED)["caption"].startswith("Un avión")
    portrait = json.loads(json.dumps(FEATURED))
    portrait["image"]["description"]["text"] = "Retrato de Ana (1850–1920), pintora."
    assert hoy.pick_photo(portrait) is None
    assert hoy.pick_photo({}) is None


def test_people_of_the_day_prefers_long_known_names_over_news_of_the_month():
    p = hoy.people_of_the_day(BIRTHS, DEATHS, lambda u: PAGEVIEWS)
    assert p["born"]["name"] == "Frank Sinatra" and p["born"]["year"] == 1915
    assert p["died"]["name"] == "Vicente Fernández"
    assert hoy.people_of_the_day({}, {}, lambda u: {}) is None


def test_whole_tab_has_photo_people_and_meanings():
    doc = hoy.build({"id": "hoy", "title": "Hoy"}, NOW, ROOT, fetch=fake_fetch)
    assert doc["photo"]["credit"] == "NASA" and doc["people"]["born"]["name"] == "Frank Sinatra"
    assert doc["words"]["de"]["meaning"]["es"] == "Mirar algo hasta saciarse."
