"""The pure logic of the SA-5000 page (the block between /* <logica> */ and /* </logica> */), run in Node."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "sa5000" / "index.html"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="hace falta Node para probar la lógica de la página")

NOW = 'new Date("2026-12-10T13:30:00Z")'  # Thursday 10 December 2026, 14:30 in Berlin
NBSP, MINUS = " ", "−"


def logic_block():
    found = re.search(r"/\* <logica> \*/(.*?)/\* </logica> \*/", PAGE.read_text(encoding="utf-8"), re.S)
    assert found, "falta el bloque de lógica en sa5000/index.html"
    return found.group(1)


def run(expr, **data):
    """Evaluate a JS expression against L; keyword arguments become JS constants with the same name."""
    consts = "".join(f"const {k} = {json.dumps(v, ensure_ascii=False)};\n" for k, v in data.items())
    code = logic_block() + "\n" + consts + f"process.stdout.write(JSON.stringify({expr}));"
    res = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def item(title, source, published, also=(), url=None):
    return {"id": title, "title": title, "url": url or f"https://n.test/{title}", "source": source,
            "published": published, "also": list(also)}


# --- meters and numbers ---

def test_needle_maps_the_scale():
    assert run("[L.needleAngle(0), L.needleAngle(2), L.needleAngle(-1), L.needleAngle(0.5)]") == [0, 45, -22.5, 11.25]


def test_needle_pins_beyond_the_scale():
    assert run("[L.needleAngle(-3.5), L.needleAngle(9), L.needleAngle(NaN)]") == [-49.5, 49.5, 0]


def test_percent_is_spanish():
    assert run("[L.pct(0.84), L.pct(-0.94), L.pct(0), L.pct(-3.456)]") == [
        f"+0,84{NBSP}%", f"{MINUS}0,94{NBSP}%", f"0,00{NBSP}%", f"{MINUS}3,46{NBSP}%"]


# --- dates and times, always in Berlin ---

def test_today_is_decided_in_berlin():
    assert run('[L.isToday("2026-12-09T23:30:00Z", new Date("2026-12-10T04:37:00Z")),'
               ' L.isToday("2026-12-09T22:30:00Z", new Date("2026-12-10T04:37:00Z")),'
               ' L.isToday("2026-07-09T22:30:00Z", new Date("2026-07-10T03:41:00Z")),'
               ' L.isToday(undefined, new Date("2026-12-10T04:37:00Z"))]') == [True, False, True, False]


def test_when_reads_like_a_person():
    assert run(f'[L.when("2026-12-10T12:42:53Z", {NOW}), L.when("2026-12-09T13:50:00Z", {NOW}),'
               f' L.when("2026-12-07T08:05:00Z", {NOW})]') == ["13:42", "ayer a las 14:50", "lunes 7 a las 09:05"]


def test_long_date_names_the_day():
    assert run(f"L.longDate({NOW})") == "Jueves 10 de diciembre"


def test_sources_line_joins_outlets():
    a = item("A", "El Mundo", "2026-12-09T13:50:00Z", also=["La Vanguardia", "Europa Press"])
    b = item("B", "rbb24", "2026-12-10T08:27:00Z")
    assert run(f"[L.sourcesLine(a, {NOW}), L.sourcesLine(b, {NOW})]", a=a, b=b) == [
        "El Mundo, La Vanguardia y Europa Press, ayer a las 14:50", "rbb24, 09:27"]


def test_a_section_of_the_same_outlet_is_not_a_second_outlet():
    a = item("A", "rbb24", "2026-12-10T13:14:00Z", also=["rbb24 Politik"])
    assert run(f"L.sourcesLine(a, {NOW})", a=a) == "rbb24, 14:14"


# --- headlines for the sheet and the TITULARES knob ---

def test_headlines_spread_across_tabs():
    docs = {"adtech": {"highlights": [], "items": [item(f"A{i}", "AdExchanger", f"2026-12-10T1{i}:00:00Z") for i in range(3)]},
            "gaming-pro": {"highlights": [], "items": [item("G", "Game Developer", "2026-12-10T08:00:00Z")]}}
    got = run(f'L.headlines(docs, "trabajo", {NOW}, 2, 1).map(h => h.tab)', docs=docs)
    assert sorted(got) == ["adtech", "gaming-pro"]


def test_headlines_fill_up_when_one_tab_is_all_there_is():
    docs = {"adtech": {"highlights": [], "items": [item(f"A{i}", "AdExchanger", f"2026-12-10T1{i}:00:00Z") for i in range(3)]}}
    assert run(f'L.headlines(docs, "trabajo", {NOW}, 2, 1).length', docs=docs) == 2


def test_headlines_rank_by_outlets_then_time():
    docs = {"espana": {"highlights": [item("A", "ABC", "2026-12-10T12:00:00Z")],
                       "items": [item("B", "El País", "2026-12-10T08:00:00Z", also=["ABC", "EFE"]),
                                 item("C", "El Mundo", "2026-12-10T09:00:00Z", also=["ABC", "EFE"])]}}
    assert run(f'L.headlines(docs, "espana", {NOW}, 10).map(h => h.title)', docs=docs) == ["C", "B", "A"]


def test_headlines_filter_by_zone_and_dedupe():
    same = item("X", "tagesschau", "2026-12-10T10:00:00Z", url="https://n.test/x")
    docs = {"hoy": {"news": [{"id": "alemania", "items": [same]}, {"id": "berlin", "items": []}]},
            "politica-de": {"highlights": [dict(same, source="Spiegel")], "items": []},
            "espana": {"highlights": [], "items": [item("Y", "El País", "2026-12-10T09:00:00Z")]},
            "adtech": {"highlights": [], "items": [item("Z", "AdExchanger", "2026-12-10T09:30:00Z")]}}
    got = run(f'["alemania", "espana", "todo", "trabajo"].map(z => L.headlines(docs, z, {NOW}, 10).map(h => h.title))',
              docs=docs)
    assert got == [["X"], ["Y"], ["X", "Y"], ["Z"]]


def test_headlines_prefer_the_last_36_hours():
    docs = {"espana": {"highlights": [], "items": [item("old", "ABC", "2026-12-07T10:00:00Z", also=["EFE", "El País"]),
                                                    item("new", "ABC", "2026-12-10T10:00:00Z")]}}
    assert run(f'L.headlines(docs, "espana", {NOW}, 10).map(h => h.title)', docs=docs) == ["new"]


def test_headlines_respect_the_limit():
    docs = {"espana": {"highlights": [], "items": [item(f"N{i}", "ABC", f"2026-12-10T0{i}:00:00Z") for i in range(9)]}}
    assert run(f'L.headlines(docs, "espana", {NOW}, 3).length', docs=docs) == 3


# --- the lights and the summary cells ---

HOY = {
    "weather": {"place": "Berlín", "days": [{"date": "2026-12-10", "text": "Lluvia", "tmin": 6.2, "tmax": 7.7,
                                             "precip_mm": 9.4, "rain_prob": 80, "gust_max": 42.6}], "alerts": []},
    "roads": {"list": [{"road": "A10", "warnings": [], "closures": [], "closures_total": 0},
                       {"road": "A100", "warnings": [{"event": "Stau"}], "closures": [], "closures_total": 10},
                       {"road": "A111", "warnings": [], "closures": [], "closures_total": 1}]},
    "markets": {"fx": {"date": "2026-12-09", "rows": [{"pair": "EUR/USD", "value": 1.088}]},
                "indices": {"rows": [{"name": "DAX", "value": 25769.54, "change_pct": -0.79, "date": "2026-12-10"},
                                     {"name": "IBEX 35", "value": 19375.1, "change_pct": -0.47, "date": "2026-12-10"},
                                     {"name": "EURO STOXX 50", "value": 6168.16, "change_pct": -0.68, "date": "2026-12-10"},
                                     {"name": "S&P 500", "value": 7258.07, "change_pct": 0.01, "date": "2026-12-09"}]}},
    "holiday": {"date": "2026-12-25", "name": "Erster Weihnachtstag", "days": 15},
}


def test_weather_line_and_rain_light():
    assert run("L.weather(hoy)", hoy=HOY) == {"title": "Berlín, 8°, lluvia",
                                             "sub": f"80{NBSP}% de lluvia, rachas de 43{NBSP}km/h", "led": "amber"}
    dry = json.loads(json.dumps(HOY))
    dry["weather"]["days"][0].update(rain_prob=10, precip_mm=0, text="Despejado")
    assert run("L.weather(hoy).led", hoy=dry) == "off"


def test_roads_amber_with_warnings_green_without():
    assert run("L.roads(hoy)", hoy=HOY) == {"title": "Autobahn con incidencias", "sub": "En A100, obras en A100 y A111",
                                           "led": "amber"}
    calm = json.loads(json.dumps(HOY))
    for r in calm["roads"]["list"]:
        r.update(warnings=[], closures_total=0)
    assert run("L.roads(hoy)", hoy=calm) == {"title": "Autobahn despejada", "sub": "Sin obras con cortes", "led": "green"}
    assert run("L.roads({})")["led"] == "off"


def test_weather_alerts_light():
    assert run("L.alerts(hoy).led", hoy=HOY) == "off"
    warned = json.loads(json.dumps(HOY))
    warned["weather"]["alerts"] = [{"event": "Glätte", "headline": "Amtliche WARNUNG vor GLÄTTE"}]
    assert run("L.alerts(hoy)", hoy=warned)["led"] == "amber"


def test_holiday_names_in_spanish():
    assert run("L.holiday(hoy)", hoy=HOY) == {"title": "Navidad en 15 días", "sub": "Euro a 1,0880 $"}
    tomorrow = json.loads(json.dumps(HOY))
    tomorrow["holiday"].update(name="Neujahr", days=1)
    assert run("L.holiday(hoy).title", hoy=tomorrow) == "Año Nuevo, mañana"


def test_markets_pairs():
    got = run("[L.markets(hoy, 0), L.markets(hoy, 1)]", hoy=HOY)
    assert [m["name"] for m in got[0]["meters"]] == ["DAX", "S&P 500"]
    assert [m["name"] for m in got[1]["meters"]] == ["IBEX 35", "EURO STOXX 50"]
    assert got[0]["meters"][0]["pct"] == -0.79
    assert got[0]["other"] == {"title": f"IBEX{NBSP}{MINUS}0,47{NBSP}%, Stoxx{NBSP}{MINUS}0,68{NBSP}%",
                               "sub": "Bolsa del 10 de diciembre"}


# --- the ESTADO key ---

def test_status_marks_missing_and_old_tabs():
    tabs = [{"id": "hoy", "name": "Hoy", "kind": "data", "visibility": "public"},
            {"id": "adtech", "name": "AdTech", "kind": "news", "visibility": "public"},
            {"id": "sdks", "name": "SDKs", "kind": "news", "visibility": "public"},
            {"id": "radio", "name": "Radio", "kind": "data", "visibility": "public", "refresh": "weekly"},
            {"id": "calendario", "name": "Calendario", "kind": "soon", "visibility": "private"}]
    docs = {"hoy": {"generated": "2026-12-10T04:41:00Z", "status": "ok"},
            "adtech": {"generated": "2026-12-09T20:03:00Z", "status": "ok"},
            "radio": {"generated": "2026-12-07T04:41:00Z", "checked": "2026-12-07T04:41:00Z", "status": "ok"}}
    got = run(f"L.status(tabs, docs, {NOW})", tabs=tabs, docs=docs)
    assert [(r["id"], r["fresh"]) for r in got["rows"]] == [("hoy", True), ("adtech", False), ("sdks", False),
                                                           ("radio", True)]
    assert got["allFresh"] is False


def test_presets_are_the_four_favourites():
    assert run("L.PRESETS") == ["rne-radio-nacional", "cadena-ser", "deutschlandfunk", "radioeins"]


# --- F2: Leer and Radio ---

def news_doc(n_high, n_items, prefix):
    return {"generated": "2026-12-10T04:41:00Z", "status": "ok",
            "highlights": [item(f"{prefix}H{i}", "ABC", "2026-12-10T09:00:00Z") for i in range(n_high)],
            "items": [item(f"{prefix}I{i}", "ABC", "2026-12-10T08:00:00Z") for i in range(n_items)]}


TABS = [{"id": "espana", "name": "España", "title": "Noticias de España"},
        {"id": "politica-es", "name": "Política ES", "title": "Política de España"},
        {"id": "madrid", "name": "Madrid", "title": "Noticias de Madrid"},
        {"id": "adtech", "name": "AdTech", "title": "AdTech"}]


def test_reading_list_follows_the_zone_and_caps_at_ten():
    docs = {"espana": news_doc(3, 9, "e"), "politica-es": news_doc(3, 7, "p")}
    got = run('L.readingList(docs, "espana", tabs)', docs=docs, tabs=TABS)
    assert [s["id"] for s in got] == ["espana", "politica-es", "madrid"]
    assert got[0]["title"] == "Noticias de España"
    assert (len(got[0]["highlights"]), len(got[0]["items"])) == (3, 7)
    assert got[2]["missing"] is True and got[2]["items"] == []


def test_reading_list_takes_the_hoy_sections_for_alemania():
    docs = {"hoy": {"generated": "2026-12-10T04:41:00Z",
                    "news": [{"id": "alemania", "title": "Alemania", "items": [item("A", "DW", "2026-12-10T09:00:00Z")]},
                             {"id": "berlin", "title": "Berlín y Brandemburgo", "items": []}]}}
    got = run('L.readingList(docs, "alemania", tabs)', docs=docs, tabs=TABS)
    assert [(s["id"], s["title"]) for s in got][:2] == [("hoy-alemania", "Alemania"), ("hoy-berlin", "Berlín y Brandemburgo")]
    assert [h["title"] for h in got[0]["items"]] == ["A"]


def test_reading_list_for_todo_ends_with_work():
    got = run('L.readingList({}, "todo", tabs).map(s => s.id)', tabs=TABS)
    assert got[-3:] == ["adtech", "gaming-pro", "sdks"] and got[0] == "hoy-alemania"


def test_dial_spreads_each_country_over_its_band():
    stations = [{"id": "a", "name": "A", "country": "ES"}, {"id": "b", "name": "B", "country": "ES"},
                {"id": "c", "name": "C", "country": "DE"}, {"id": "d", "name": "D", "country": "DE"}]
    assert run("L.dial(stations).map(s => [s.id, s.x])", stations=stations) == [
        ["a", 13.5], ["b", 36.5], ["c", 63.5], ["d", 86.5]]


# --- F3: Radar and Agenda ---

def test_market_table_formats_every_index_and_the_euro():
    got = run("L.marketTable(hoy)", hoy=HOY)
    assert got["rows"][0] == {"name": "DAX", "value": "25.769,54", "pct": f"{MINUS}0,79{NBSP}%", "date": "10 de diciembre",
                              "up": False}
    assert [r["name"] for r in got["rows"]] == ["DAX", "IBEX 35", "EURO STOXX 50", "S&P 500"]
    assert got["fx"] == [{"pair": "EUR/USD", "value": "1,0880"}]
    assert got["fxDate"] == "9 de diciembre"


def test_agenda_reads_today_tomorrow_the_holiday_and_the_private_notes():
    hoy = json.loads(json.dumps(HOY))
    hoy["weather"]["days"].append({"date": "2026-12-11", "text": "Aguanieve", "tmin": 1.3, "tmax": 5.1, "precip_mm": 4.1,
                                   "rain_prob": 72, "gust_max": 44.5})
    tabs = [{"id": "calendario", "name": "Calendario", "visibility": "private", "kind": "soon", "note": "Con tu cuenta."},
            {"id": "cerca", "name": "Cerca de mí", "visibility": "private", "kind": "soon", "note": "Ocio."},
            {"id": "adtech", "name": "AdTech", "visibility": "public", "kind": "news"}]
    got = run(f"L.agenda(hoy, tabs, {NOW})", hoy=hoy, tabs=tabs)
    assert [(d["label"], d["date"], d["title"]) for d in got["days"]] == [
        ("Hoy", "Jueves 10 de diciembre", "Lluvia, de 6° a 8°"), ("Mañana", "Viernes 11 de diciembre", "Aguanieve, de 1° a 5°")]
    assert got["days"][1]["sub"] == f"72{NBSP}% de lluvia, rachas de 45{NBSP}km/h"
    assert got["holiday"] == {"title": "Navidad", "sub": "Viernes 25 de diciembre, en 15 días"}
    assert [(p["id"], p["note"]) for p in got["private"]] == [("calendario", "Con tu cuenta."), ("cerca", "Ocio.")]


def test_stage_caption_names_each_date_when_they_differ():
    same = [{"name": "IBEX 35", "date": "2026-12-10"}, {"name": "EURO STOXX 50", "date": "2026-12-10"}]
    mixed = [{"name": "DAX", "date": "2026-12-10"}, {"name": "S&P 500", "date": "2026-12-09"}]
    assert run("[L.stageCaption(same), L.stageCaption(mixed), L.stageCaption([])]", same=same, mixed=mixed) == [
        f"Último dato del 10 de diciembre. Escala de {MINUS}2{NBSP}% a +2{NBSP}%",
        f"DAX, 10 de diciembre; S&P 500, 9 de diciembre. Escala de {MINUS}2{NBSP}% a +2{NBSP}%",
        "Bolsa sin datos"]
