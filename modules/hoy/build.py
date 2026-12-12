"""Hoy: the morning brief ("La Gaceta de Quevedo"). Markets with Entravision (EVC) first, each with its day and week change;
weather and warnings for Berlin; the next holiday in Brandenburg and the special days coming up in Germany; the Autobahn
around Berlin; ECB exchange rates; and headlines from Germany, Berlin-Brandenburg, Spain, Madrid and Real Madrid.

Called by pipeline.run as build(tab, now, root). No AI, no keys. Each block fails on its own: the tab is
"partial" if something did not answer and "error" only if nothing did.

Privacy: the site is public, so the weather is for Berlin (agreed with Pau on 9 Dec 2026), never his town.
"""
from __future__ import annotations

import dataclasses
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.feeds import fetch_bytes  # noqa: E402
from pipeline.model import iso_z  # noqa: E402
from pipeline.news import SCHEMA_VERSION, _error_text, build_news_doc, load_module_config  # noqa: E402

BERLIN_TZ = ZoneInfo("Europe/Berlin")
PLACE = {"name": "Berlín", "lat": 52.52, "lon": 13.405}  # city centre: public, says nothing about where Pau lives
ROADS = ("A10", "A100", "A111")  # chosen by Pau on 9 Dec 2026
REGION = "DE-BB"  # Brandenburg, for holidays
FX = ("USD", "GBP", "CHF")
# Entravision first (Pau, 10 Dec 2026): Smadex's parent, and the shares he holds.
INDICES = (("EVC", "Entravision"), ("%5EGDAXI", "DAX"), ("%5EIBEX", "IBEX 35"), ("%5ESTOXX50E", "EURO STOXX 50"), ("%5EGSPC", "S&P 500"))
MAX_ROAD_ITEMS = 4
SPECIAL_WINDOW_DAYS = 45  # how far ahead the "días especiales" list looks
MAX_SPECIAL = 6

LINKS = {
    "weather": "https://www.dwd.de/DE/wetter/wetterundklima_vorort/berlin_brandenburg/berlin_brandenburg_node.html",
    "roads": "https://verkehr.autobahn.de/",
    "indices": "https://finance.yahoo.com/markets/world-indices/",
    "fx": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
}

ICON_TEXT = {"clear-day": "Despejado", "clear-night": "Despejado", "partly-cloudy-day": "Intervalos de sol",
             "partly-cloudy-night": "Intervalos", "cloudy": "Nublado", "fog": "Niebla", "wind": "Viento",
             "rain": "Lluvia", "sleet": "Aguanieve", "snow": "Nieve", "hail": "Granizo", "thunderstorm": "Tormentas"}
# Worst first: the day is named after its worst daytime weather, or its most common sky if it stays dry.
CONDITION_TEXT = (("thunderstorm", "Tormentas"), ("hail", "Granizo"), ("snow", "Nieve"), ("sleet", "Aguanieve"),
                  ("rain", "Lluvia"), ("fog", "Niebla"))
DAYTIME = range(7, 21)
FORECAST_DAYS = 8  # today plus the 7 that follow
WEEKDAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _num(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


# --- weather (Bright Sky, open data from the DWD) ---

def parse_weather(payload: dict, today: date, count: int = FORECAST_DAYS) -> list[dict]:
    by_day: dict[str, list[dict]] = {}
    for row in payload.get("weather") or []:
        stamp = str(row.get("timestamp", ""))
        by_day.setdefault(stamp[:10], []).append(row)
    days = []
    for offset in range(count):
        day = today + timedelta(days=offset)
        key = day.isoformat()
        label = {0: "Hoy", 1: "Mañana"}.get(offset, WEEKDAYS_ES[day.weekday()].capitalize())
        rows = by_day.get(key) or []
        temps = [t for t in (_num(r.get("temperature")) for r in rows) if t is not None]
        if not temps:
            continue
        daytime = [r for r in rows if int(str(r.get("timestamp"))[11:13] or 0) in DAYTIME] or rows
        conditions = {r.get("condition") for r in daytime}
        text = next((name for cond, name in CONDITION_TEXT if cond in conditions), None)
        if text is None:
            icons = Counter(r.get("icon") for r in daytime if r.get("icon") in ICON_TEXT)
            text = ICON_TEXT[icons.most_common(1)[0][0]] if icons else "Seco"
        probs = [p for p in (_num(r.get("precipitation_probability")) for r in rows) if p is not None]
        gusts = [g for g in (_num(r.get("wind_gust_speed")) for r in rows) if g is not None]
        entry = {"date": key, "label": label, "text": text,
                 "tmin": round(min(temps), 2), "tmax": round(max(temps), 2),
                 "precip_mm": round(sum(_num(r.get("precipitation")) or 0 for r in rows), 1),
                 "rain_prob": int(max(probs)) if probs else None,
                 "gust_max": max(gusts) if gusts else None}
        if offset == 0:
            entry["hours"] = parse_hours(rows)
        days.append(entry)
    return days


def parse_hours(rows: list[dict]) -> list[dict]:
    """Every hour of the day, in order: the local time, temperature, sky, rain chance and rain."""
    hours = []
    for r in sorted(rows, key=lambda r: str(r.get("timestamp"))):
        temp = _num(r.get("temperature"))
        if temp is None:
            continue
        prob = _num(r.get("precipitation_probability"))
        hours.append({"time": str(r.get("timestamp"))[11:16], "temp": round(temp, 1),
                      "text": ICON_TEXT.get(r.get("icon"), "Seco"), "icon": r.get("icon"),
                      "rain_prob": int(prob) if prob is not None else None,
                      "precip_mm": round(_num(r.get("precipitation")) or 0, 1)})
    return hours


def parse_alerts(payload: dict) -> list[dict]:
    return [{"headline": str(a.get("headline_de") or a.get("event_de") or "Aviso"), "severity": a.get("severity"),
             "onset": a.get("onset"), "expires": a.get("expires")} for a in payload.get("alerts") or []]


# --- palabra del día: castellano (RAE) y alemán (Duden) ---

RAE_URL = "https://dle.rae.es/"
DUDEN_URL = "https://www.duden.de/wort-des-tages"
DUDEN_KINDS = ("Verb", "Substantiv", "Adjektiv", "Adverb", "Pronomen", "Präposition", "Konjunktion", "Interjektion",
               "Partikel", "Artikel", "Numerale")
RAE_DATE = re.compile(r"^[a-záéíóúñ]+, \d{1,2} de [a-záéíóúñ]+ de \d{4}$", re.IGNORECASE)


def _lines(markup: str) -> list[str]:
    """The visible text of a page, one line per block, with soft hyphens removed."""
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", markup, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</(p|div|li|h\d|a|span|blockquote|button)>", "\n", text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xad", "")
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip()]


def parse_rae(markup: str) -> dict:
    """RAE: the line after "Palabra del día" is the date, the one after it the word."""
    lines = _lines(markup)
    for i, line in enumerate(lines[:-2]):
        if line.lower().startswith("palabra del día") and RAE_DATE.match(lines[i + 1]):
            word = lines[i + 2]
            if re.fullmatch(r"[\wáéíóúüñÁÉÍÓÚÜÑ' -]{2,40}(, ?[a-záéíóúñ]+)?", word):
                return {"word": word, "kind": None, "link": f"https://dle.rae.es/{quote(word.split(',')[0])}"}
    raise ValueError("RAE: no encuentro la palabra del día")


def parse_duden(markup: str) -> dict:
    """Duden: "Wort des Tages", then the word, then its word class."""
    lines = _lines(markup)
    for i in range(len(lines) - 2):
        if lines[i] == "Wort des Tages" and any(k in lines[i + 2] for k in DUDEN_KINDS):
            return {"word": lines[i + 1], "kind": lines[i + 2], "link": DUDEN_URL}
    raise ValueError("Duden: no encuentro el Wort des Tages")


# --- significados, foto del día y personas del día (Pau, 12 Dec 2026) ---

MAX_MEANINGS = 3
PERSON_CAPTION = re.compile(r"\(\s*\d{4}\s*[–-]\s*\d{4}\s*\)|retrato|portrait|\bnació\b|\bnacido\b|\bfallec", re.IGNORECASE)
WIKI_UA_LINK = "https://es.wikipedia.org/wiki/"


def _text_of(markup: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).replace("\xad", "").strip()


def parse_rae_meaning(markup: str) -> dict:
    """RAE word page: the first definitions (category + text). Raises if the page has none."""
    defs = []
    category = None
    for item in re.findall(r'<li[^>]*class="j\d*"[^>]*>(.*?)</li>', markup, flags=re.S):
        body = item.split('<div class="c-definitions__item-footer"')[0].split('<div class="e1"')[0]
        match = re.search(r'class="dle24-definition"[^>]*>(.*)', body, flags=re.S)
        text = _text_of(match.group(1)) if match else ""
        text = re.sub(r"\s+([,.;:)])", r"\1", text)
        if not text:
            continue
        if category is None:
            cat = re.search(r'<abbr title="([^"]+)" class="cat"', body)
            category = cat.group(1) if cat else None
        defs.append(text)
        if len(defs) == MAX_MEANINGS:
            break
    if not defs:
        raise ValueError("RAE: no encuentro la definición")
    return {"category": category, "definitions": defs}


def parse_duden_meaning(markup: str) -> str:
    """Duden spelling page: the first "Bedeutung" line, in German."""
    lines = _lines(markup)
    for i, line in enumerate(lines[:-2]):
        if line in ("Bedeutung", "Bedeutungen") and lines[i + 1] == "ⓘ":
            text = lines[i + 2]
            if text not in ("Beispiel", "Beispiele", "Anzeige", "Grammatik") and len(text) > 5:
                return text
    raise ValueError("Duden: no encuentro la Bedeutung")


def translate_de_es(text: str, get_json) -> str | None:
    """Free machine translation (MyMemory) of one short definition. None if it does not answer properly."""
    data = get_json("https://api.mymemory.translated.net/get?langpair=de%7Ces&q=" + quote(text[:400]))
    out = str((data.get("responseData") or {}).get("translatedText") or "").strip()
    if not out or "MYMEMORY" in out.upper() or out.lower() == text.lower() or data.get("responseStatus") not in (200, "200"):
        return None
    return out


def pick_photo(payload: dict) -> dict | None:
    """Wikipedia's picture of the day. People's portraits are skipped: the caption tells."""
    image = (payload or {}).get("image") or {}
    thumb = (image.get("thumbnail") or {}).get("source")
    caption = str((image.get("description") or {}).get("text") or "").strip()
    if not thumb or not str(thumb).startswith("https://") or not caption or PERSON_CAPTION.search(caption):
        return None
    license_ = image.get("license") or {}
    return {"url": thumb, "width": (image.get("thumbnail") or {}).get("width"), "height": (image.get("thumbnail") or {}).get("height"),
            "caption": caption[:400], "credit": str((image.get("artist") or {}).get("text") or "").strip()[:120] or None,
            "license": license_.get("type") or None, "link": image.get("file_page") or None, "source": "Wikipedia"}


def pick_person(entries: list[dict], views: dict | None = None) -> dict | None:
    """The best-known person of a born/died list: most page views in the last 30 days (or the longest summary)."""
    views = views or {}
    best, best_score = None, -1.0
    for entry in entries or []:
        pages = entry.get("pages") or []
        if not pages or not isinstance(entry.get("year"), int):
            continue
        page = pages[0]
        title = str(page.get("normalizedtitle") or page.get("title") or "").replace("_", " ")
        if not title or not page.get("description"):
            continue
        # a name that is known for decades beats one that is only in the news this month
        score = float(views.get(title, 0)) * (0.25 if entry["year"] > 1985 and entry["year"] >= datetime.now().year - 40 else 1) \
            + len(str(page.get("extract") or "")) / 1000
        if score > best_score:
            best, best_score = {"name": title, "year": entry["year"], "description": str(page["description"]).strip(),
                                "link": WIKI_UA_LINK + quote(str(page.get("title") or title).replace(" ", "_"))}, score
    return best


def page_views(titles: list[str], get_json) -> dict:
    """30-day page views for up to ~150 titles, 50 per request. A failed chunk only costs its titles."""
    views: dict[str, int] = {}
    unique = list(dict.fromkeys(titles))
    for i in range(0, len(unique), 50):
        chunk = unique[i:i + 50]
        try:
            data = get_json("https://es.wikipedia.org/w/api.php?action=query&prop=pageviews&pvipdays=30&format=json&titles="
                            + quote("|".join(chunk)))
        except Exception:
            continue
        for page in ((data.get("query") or {}).get("pages") or {}).values():
            views[str(page.get("title"))] = sum(v or 0 for v in (page.get("pageviews") or {}).values())
    return views


def people_of_the_day(births: dict, deaths: dict, get_json) -> dict | None:
    b_list, d_list = (births or {}).get("births") or [], (deaths or {}).get("deaths") or []
    titles = [str((e["pages"][0].get("normalizedtitle") or e["pages"][0].get("title")) or "").replace("_", " ")
              for e in b_list + d_list if e.get("pages")]
    views = page_views(titles, get_json)
    born, died = pick_person(b_list, views), pick_person(d_list, views)
    return {"born": born, "died": died} if (born or died) else None


# --- Autobahn (Autobahn GmbH open data) ---

EVENTS_ES = {"unfall": "Accidente", "stau": "Atasco", "im stillstand": "Tráfico parado", "stockender verkehr": "Tráfico lento",
             "zähfließender verkehr": "Tráfico lento", "zähflüssiger verkehr": "Tráfico lento", "gefahr": "Peligro",
             "pannenfahrzeug": "Vehículo averiado", "gegenstände auf der fahrbahn": "Objetos en la calzada",
             "fahrbahn gesperrt": "Calzada cortada", "fahrstreifen gesperrt": "Carril cortado", "vollsperrung": "Corte total",
             "baustelle": "Obras", "glätte": "Hielo", "glatteis": "Hielo", "nebel": "Niebla", "falschfahrer": "Conductor kamikaze"}


def event_es(text: str | None) -> str | None:
    return EVENTS_ES.get(str(text).strip().lower(), text) if text else text


def _place(text) -> str:
    text = str(text or "").strip()
    return text.split("|", 1)[1].strip() if "|" in text else text


def _event(description) -> str | None:
    lines = [str(x).strip() for x in description or []]
    if "Ereignismeldung:" in lines:
        for line in lines[lines.index("Ereignismeldung:") + 1:]:
            if line.startswith("- "):
                return line[2:].strip()
    return None


def parse_road(road: str, warnings: dict, closures: dict) -> dict:
    current_w = [w for w in warnings.get("warning") or [] if not w.get("future")]
    current_c = [c for c in closures.get("closure") or [] if not c.get("future")]
    return {"road": road,
            "warnings": [{"where": _place(w.get("title")), "direction": str(w.get("subtitle") or "").strip(),
                          "event": event_es(_event(w.get("description"))), "since": w.get("startTimestamp")}
                         for w in current_w[:MAX_ROAD_ITEMS]],
            "closures": [{"where": _place(c.get("title")), "direction": str(c.get("subtitle") or "").strip()}
                         for c in current_c[:MAX_ROAD_ITEMS]],
            "closures_total": len(current_c)}


# --- money ---

def parse_ecb(content: bytes) -> dict:
    root = ET.fromstring(content)
    day = next((c for c in root.iter() if c.tag.endswith("Cube") and c.get("time")), None)
    if day is None:
        raise ValueError("el BCE no trae fecha")
    rates = {c.get("currency"): float(c.get("rate")) for c in day if c.get("currency")}
    rows = [{"pair": f"EUR/{cur}", "value": rates[cur]} for cur in FX if cur in rates]
    if not rows:
        raise ValueError("el BCE no trae los cambios esperados")
    return {"date": day.get("time"), "rows": rows}


def parse_index(payload: dict, name: str) -> dict:
    """Last daily close, its change against the close before (day) and against the last close at least 7 days
    earlier (week), from Yahoo Finance's chart data."""
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        raise ValueError(f"Yahoo no trae datos de {name}")
    res = result[0]
    meta = res.get("meta") or {}
    stamps = res.get("timestamp") or []
    closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    tz = ZoneInfo(meta.get("exchangeTimezoneName") or "Europe/Berlin")
    days = [(datetime.fromtimestamp(t, tz).date(), c) for t, c in zip(stamps, closes) if isinstance(c, (int, float))]
    if len(days) < 2:
        raise ValueError(f"Yahoo no trae dos cierres de {name}")
    (_, before), (when, last) = days[-2], days[-1]
    week_ago = [c for d, c in days if d <= when - timedelta(days=7)]
    row = {"name": name, "value": round(last, 2), "change_pct": round((last / before - 1) * 100, 2),
           "week_pct": round((last / week_ago[-1] - 1) * 100, 2) if week_ago else None,
           "date": when.isoformat()}
    currency = meta.get("currency")
    if currency and currency != "EUR" and not str(meta.get("symbol", "")).startswith("^"):
        row["currency"] = currency  # shares get their currency; indices are points
    return row


# --- holidays (Nager.Date) and special days ---

HOLIDAY_ES = {"Neujahr": "Año Nuevo", "Karfreitag": "Viernes Santo", "Ostersonntag": "Domingo de Pascua",
              "Ostermontag": "Lunes de Pascua", "Tag der Arbeit": "Día del Trabajo", "Christi Himmelfahrt": "Ascensión",
              "Pfingstsonntag": "Domingo de Pentecostés", "Pfingstmontag": "Lunes de Pentecostés",
              "Tag der Deutschen Einheit": "Día de la Unidad Alemana", "Reformationstag": "Día de la Reforma",
              "Erster Weihnachtstag": "Navidad", "Zweiter Weihnachtstag": "Segundo día de Navidad",
              "Internationaler Frauentag": "Día de la Mujer", "Fronleichnam": "Corpus Christi",
              "Allerheiligen": "Todos los Santos", "Heilige Drei Könige": "Reyes", "Weltkindertag": "Día de la Infancia",
              "Buß- und Bettag": "Día de Penitencia", "Mariä Himmelfahrt": "Asunción"}
HOLIDAY_NOTE = {"Christi Himmelfahrt": "También Día del Padre (Vatertag)"}


def holiday_names(local: str | None) -> dict:
    local = str(local or "").strip()
    return {"name": HOLIDAY_ES.get(local, local), "name_de": local}


def next_holiday(holidays: list[dict], today: date, region: str = REGION) -> dict | None:
    for h in sorted(holidays, key=lambda x: str(x.get("date"))):
        day = date.fromisoformat(str(h.get("date")))
        if day < today:
            continue
        if h.get("global") or region in (h.get("counties") or []):
            return {"date": day.isoformat(), **holiday_names(h.get("localName") or h.get("name")), "days": (day - today).days}
    return None


def easter(year: int) -> date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(year, month, (h + l - 7 * m + 114) % 31 + 1)


def _last_sunday(year: int, month: int) -> date:
    day = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return day - timedelta(days=(day.weekday() + 1) % 7)


def special_days_of(year: int) -> list[dict]:
    """Days that are not holidays in Brandenburg but matter in everyday German life."""
    e = easter(year)
    fourth_advent = date(year, 12, 24) - timedelta(days=(date(year, 12, 24).weekday() + 1) % 7)
    may1 = date(year, 5, 1)
    mothers = may1 + timedelta(days=(6 - may1.weekday()) % 7 + 7)
    out = [
        (date(year, 2, 14), "San Valentín", "Valentinstag", None),
        (e - timedelta(days=52), "Jueves de Carnaval", "Weiberfastnacht", "Empieza el carnaval en Renania"),
        (e - timedelta(days=48), "Lunes de Carnaval", "Rosenmontag", "Desfiles en Colonia, Düsseldorf y Maguncia"),
        (_last_sunday(year, 3), "Cambio de hora", "Sommerzeit", "Se adelanta el reloj una hora (2 → 3 h)"),
        (mothers, "Día de la Madre", "Muttertag", None),
        (_last_sunday(year, 10), "Cambio de hora", "Winterzeit", "Se atrasa el reloj una hora (3 → 2 h)"),
        (date(year, 10, 31), "Halloween", "Halloween", None),
        (date(year, 11, 11), "San Martín", "Sankt Martin", "Desfiles de farolillos; empieza el carnaval"),
        (date(year, 12, 6), "San Nicolás", "Nikolaus", "Botas en la puerta la noche antes"),
        (date(year, 12, 24), "Nochebuena", "Heiligabend", "Tiendas abiertas solo hasta mediodía"),
        (date(year, 12, 31), "Nochevieja", "Silvester", "Tiendas cierran pronto; petardos por la noche"),
    ]
    for n in range(4):
        out.append((fourth_advent - timedelta(weeks=3 - n), f"{n + 1}.º domingo de Adviento", f"{n + 1}. Advent", None))
    days = [{"date": d.isoformat(), "name": es, "name_de": de, "kind": "especial", "note": note} for d, es, de, note in out]
    return days


def school_holidays(payload: list) -> list[dict]:
    """Brandenburg school holidays from OpenHolidays (start and end dates, German name)."""
    names_es = {"Weihnachtsferien": "Vacaciones de Navidad", "Winterferien": "Vacaciones de invierno",
                "Osterferien": "Vacaciones de Semana Santa", "Sommerferien": "Vacaciones de verano",
                "Herbstferien": "Vacaciones de otoño", "Pfingstferien": "Vacaciones de Pentecostés"}
    out = []
    for h in payload or []:
        name_de = next((n.get("text") for n in h.get("name") or [] if n.get("language") == "DE"), None) or "Ferien"
        if not h.get("startDate") or not h.get("endDate"):
            continue
        out.append({"date": str(h["startDate"])[:10], "end": str(h["endDate"])[:10],
                    "name": names_es.get(name_de, name_de), "name_de": name_de, "kind": "cole",
                    "note": "Sin colegio en Brandemburgo"})
    return out


def upcoming_days(holidays: list[dict], school: list[dict], today: date, skip: str | None = None,
                  window: int = SPECIAL_WINDOW_DAYS, limit: int = MAX_SPECIAL) -> list[dict]:
    """Next special days, Brandenburg and Berlin holidays and school holidays, soonest first, within `window` days.
    `skip` is the date of the holiday already shown on its own (the big countdown)."""
    rows: list[dict] = []
    for h in holidays or []:
        local = h.get("localName") or h.get("name")
        counties = h.get("counties") or []
        if h.get("global") or REGION in counties:
            kind, note = "festivo", HOLIDAY_NOTE.get(local)
        elif "DE-BE" in counties:
            kind, note = "berlin", "Festivo en Berlín, no en Brandemburgo"
        else:
            continue
        rows.append({"date": str(h.get("date")), **holiday_names(local), "kind": kind, "note": note})
    for year in (today.year, today.year + 1):
        rows.extend(special_days_of(year))
    rows.extend(school or [])
    out, seen = [], set()
    horizon = today + timedelta(days=window)
    for r in sorted(rows, key=lambda x: (x["date"], x["kind"] != "festivo")):
        start = date.fromisoformat(r["date"])
        end = date.fromisoformat(r.get("end") or r["date"])
        if end < today or start > horizon or r["date"] == skip or (r["date"], r["name"]) in seen:
            continue
        seen.add((r["date"], r["name"]))
        out.append({**r, "days": max(0, (start - today).days), "ongoing": start < today <= end})
        if len(out) >= limit:
            break
    return out


# --- "Hoy es…": international days (Pau, 10 Dec 2026) ---

WORLD_DAYS_FILE = Path(__file__).resolve().parent / "dias_mundiales.yaml"
WORLD_DAYS_LINK = "https://www.un.org/es/observances/list-days-weeks"


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))


def world_days_on(day: date, table: dict) -> list[str]:
    names = list((table.get("fijos") or {}).get(day.strftime("%m-%d")) or [])
    for month, weekday, nth, name in table.get("moviles") or []:
        if month == day.month and _nth_weekday(day.year, month, weekday, nth) == day:
            names.append(name)
    return [str(n) for n in names]


def world_days(today: date, table: dict, look_ahead: int = 30) -> dict:
    """Today's international days; if there is none, the next one (so the box is never empty)."""
    names = world_days_on(today, table)
    out = {"today": names, "next": None, "link": WORLD_DAYS_LINK}
    if not names:
        for i in range(1, look_ahead + 1):
            nxt = world_days_on(today + timedelta(days=i), table)
            if nxt:
                out["next"] = {"date": (today + timedelta(days=i)).isoformat(), "names": nxt, "days": i}
                break
    return out


# --- "Tal día como hoy": one event from Spanish Wikipedia, important and not Eurocentric (Pau, 10 Dec 2026) ---
# Free rules, no AI: reward events of world reach and places outside Europe and the US; play down Europe- or US-only
# events, nuclear tests, sport, routine inaugurations and very recent years.

GLOBAL_WORDS = ("luna", "espacial", "vacuna", "penicilina", "onu", "naciones unidas", "unesco", "declaración universal", "premio nobel", "independiza", "independencia",
                "abolición", "abole", "esclav", "derechos", "apartheid", "tratado", "se funda", "fundación", "constitución",
                "revolución", "sufragio", "voto a las mujeres", "descubre", "liberado", "liberada", "sale de la cárcel", "genocidio", "terremoto", "primer ", "primera ", "pandemia", "erradica")
WORLD_ORGS = ("onu", "naciones unidas", "unesco", "premio nobel", "cruz roja", "oms")
BEYOND_EUROPE = (
    "china", "japón", "hiroshima", "nagasaki", "india", "corea", "vietnam", "tailandia", "siam", "birmania", "camboya", "laos",
    "indonesia", "filipinas", "malasia", "singapur", "pakistán", "bangladés", "sri lanka", "nepal", "tíbet", "mongolia",
    "irán", "persia", "irak", "afganistán", "siria", "líbano", "jordania", "arabia", "yemen", "omán", "israel", "palestin",
    "turquía", "otomano", "egipto", "etiopía", "sudáfrica", "nigeria", "kenia", "ghana", "congo", "marruecos", "argelia",
    "túnez", "libia", "senegal", "mali", "ruanda", "tanzania", "uganda", "mozambique", "angola", "zimbabue", "namibia",
    "sudán", "somalia", "madagascar", "camerún", "costa de marfil", "áfrica", "africano", "asia", "asiático", "árabe",
    "méxico", "mexicano", "brasil", "argentina", "chile", "perú", "colombia", "venezuela", "cuba", "bolivia", "ecuador",
    "haití", "guatemala", "nicaragua", "el salvador", "honduras", "panamá", "uruguay", "paraguay", "puerto rico",
    "república dominicana", "costa rica", "jamaica", "latinoamérica", "américa latina", "inca", "azteca", "maya", "indígena",
    "australia", "nueva zelanda", "aborigen", "maorí")
EUROPE_US = ("españa", "francia", "parís", "reino unido", "inglaterra", "londres", "alemania", "berlín", "italia", "roma",
             "austria", "viena", "rusia", "moscú", "estados unidos", "washington", "nueva york", "vaticano", "papa ",
             "aragón", "castilla", "portugal", "países bajos", "bélgica", "suecia", "polonia", "grecia", "bizancio")
DULL = (("detona", -8), ("bomba atómica", -4), ("asume la presidencia", -4), ("asume nuevamente", -4),
        ("club", -3), ("campeón", -3), ("copa ", -2), ("torneo", -3), ("asteroide", -4), ("cometa", -4),
        ("pirata", -2), ("pesos pesados", -4), ("combate por el título", -4), ("partido de fútbol", -3), ("olímpic", -1), ("se integra a la unión", -3), ("decreto", -1))
WIKI_LINK = "https://es.wikipedia.org/wiki/"


def _clean(text: str) -> str:
    text = " ".join(str(text or "").split()).strip()
    return text[:1].upper() + text[1:] if text else text


SELECTED_BONUS = 6  # the year is in English Wikipedia's editor-picked "selected" list for the day: a sign it matters


def score_event(event: dict, today: date, world_day_names: list[str] = (), selected_years: set = frozenset()) -> float:
    pages = event.get("pages") or []
    hay = (str(event.get("text") or "") + " " + " ".join(str(p.get("title") or "").replace("_", " ") for p in pages)).lower()
    score = sum(4 for w in GLOBAL_WORDS if w in hay)
    world_org = any(w in hay for w in WORLD_ORGS)
    if any(w in hay for w in BEYOND_EUROPE):
        score += 5
    elif not world_org and any(w in hay for w in EUROPE_US):
        score -= 4
    score += sum(points for word, points in DULL if word in hay)
    year = event.get("year")
    if year in selected_years:
        score += SELECTED_BONUS
    if isinstance(year, int) and year >= today.year - 10:
        score -= 4
    # an event that matches today's international day (10 Dec: human rights) goes up
    for name in world_day_names:
        key = re.sub(r"^día\s+(internacional|mundial)?\s*(de|del|para|contra|en)?\s*(la|las|los|el)?\s*", "", name.lower())
        if len(key) > 4 and key in hay:
            score += 3
    return score + min(len(pages), 6) * 0.5


def selected_years(payload: dict | None) -> set:
    return {e.get("year") for e in (payload or {}).get("selected") or [] if isinstance(e.get("year"), int)}


def pick_event(payload: dict, today: date, world_day_names: list[str] = (), selected: set = frozenset()) -> dict | None:
    events = [e for e in (payload or {}).get("events") or [] if e.get("text") and isinstance(e.get("year"), int)]
    if not events:
        return None
    best = max(events, key=lambda e: (round(score_event(e, today, world_day_names, selected)), -e["year"]))
    pages = best.get("pages") or []
    # link the most specific article: skip pages that are just a country or a city when there is something better
    places = BEYOND_EUROPE + EUROPE_US
    specific = [p for p in pages if str(p.get("title") or "").replace("_", " ").lower() not in places]
    page = max(specific, key=lambda p: len(str(p.get("title") or ""))) if specific else (pages or [None])[0]
    title = str(page.get("title")) if page else None
    return {"year": best["year"], "text": _clean(best["text"]),
            "link": WIKI_LINK + title if title else f"https://es.wikipedia.org/wiki/{today.day}_de_{MONTHS_ES[today.month - 1]}",
            "source": "Wikipedia"}


MONTHS_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
             "noviembre", "diciembre")


# --- the whole tab ---

def build(tab: dict, now: datetime, root: Path, fetch=fetch_bytes) -> dict:
    root = Path(root)
    today = now.astimezone(BERLIN_TZ).date()
    sources: list[dict] = []

    def attempt(sid: str, name: str, home: str, work):
        try:
            value = work()
            sources.append({"id": sid, "name": name, "home": home, "status": "ok", "error": None, "newest": None})
            return value
        except Exception as exc:  # each block fails alone
            sources.append({"id": sid, "name": name, "home": home, "status": "error", "error": _error_text(exc), "newest": None})
            return None

    def get_json(url):
        return json.loads(fetch(url))

    lat, lon = PLACE["lat"], PLACE["lon"]
    days = attempt("brightsky", "Bright Sky (DWD)", "https://brightsky.dev/", lambda: parse_weather(get_json(
        f"https://api.brightsky.dev/weather?lat={lat}&lon={lon}&date={today}&last_date={today + timedelta(days=FORECAST_DAYS - 1)}"
        f"&tz=Europe/Berlin"), today) or None)
    alerts = attempt("dwd-alerts", "Avisos del DWD", "https://www.dwd.de/",
                     lambda: parse_alerts(get_json(f"https://api.brightsky.dev/alerts?lat={lat}&lon={lon}")))
    weather = {"place": PLACE["name"], "link": LINKS["weather"], "days": days, "alerts": alerts or []} if days else None

    def roads_work():
        base = "https://verkehr.autobahn.de/o/autobahn"
        return [parse_road(r, get_json(f"{base}/{r}/services/warning"), get_json(f"{base}/{r}/services/closure"))
                for r in ROADS]
    road_list = attempt("autobahn", "Autobahn GmbH", LINKS["roads"], roads_work)
    roads = {"link": LINKS["roads"], "checked": iso_z(now), "list": road_list} if road_list else None

    fx = attempt("ecb", "BCE", LINKS["fx"], lambda: parse_ecb(fetch("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml")))
    rows = attempt("yahoo", "Yahoo Finance", LINKS["indices"], lambda: [parse_index(get_json(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1mo&interval=1d"), name) for sym, name in INDICES])
    indices = {"link": LINKS["indices"], "rows": rows} if rows else None
    markets = {"fx": fx, "indices": indices} if fx or indices else None

    holidays = attempt("nager", "Nager.Date", "https://date.nager.at/", lambda: get_json(
        f"https://date.nager.at/api/v3/PublicHolidays/{today.year}/DE")
        + get_json(f"https://date.nager.at/api/v3/PublicHolidays/{today.year + 1}/DE"))
    holiday = next_holiday(holidays, today) if holidays else None
    school = attempt("openholidays", "OpenHolidays (vacaciones escolares)", "https://www.openholidaysapi.org/",
                     lambda: school_holidays(get_json(
                         "https://openholidaysapi.org/SchoolHolidays?countryIsoCode=DE&subdivisionCode=DE-BB"
                         f"&validFrom={today - timedelta(days=30)}&validTo={today + timedelta(days=SPECIAL_WINDOW_DAYS)}"
                         "&languageIsoCode=DE")))
    special = upcoming_days(holidays or [], school or [], today, skip=holiday and holiday["date"])

    words = {
        "es": attempt("rae", "RAE (palabra del día)", "https://dle.rae.es/", lambda: parse_rae(
            fetch(RAE_URL).decode("utf-8", "replace"))),
        "de": attempt("duden", "Duden (Wort des Tages)", "https://www.duden.de/", lambda: parse_duden(
            fetch(DUDEN_URL).decode("utf-8", "replace"))),
    }
    # El significado de cada palabra (Pau, 12 Dec 2026): si falla, la tarjeta sigue con la palabra y el enlace.
    if words["es"]:
        try:
            words["es"]["meaning"] = parse_rae_meaning(fetch(words["es"]["link"]).decode("utf-8", "replace"))
        except Exception:
            pass
    if words["de"]:
        try:
            de_text = parse_duden_meaning(fetch("https://www.duden.de/rechtschreibung/" + quote(words["de"]["word"].replace("\xad", ""))
                                                ).decode("utf-8", "replace"))
            words["de"]["meaning"] = {"de": de_text, "es": None}
            try:
                words["de"]["meaning"]["es"] = translate_de_es(de_text, get_json)
            except Exception:
                pass
        except Exception:
            pass

    days_table = yaml.safe_load(WORLD_DAYS_FILE.read_text(encoding="utf-8")) or {}
    world = world_days(today, days_table)
    md = f"{today.month:02d}/{today.day:02d}"
    try:  # only a hint for importance: if it fails, the Spanish list is still enough
        picked = selected_years(get_json(f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{md}"))
    except Exception:
        picked = set()
    on_this_day = attempt("wikipedia", "Wikipedia (efemérides)", "https://es.wikipedia.org/", lambda: pick_event(get_json(
        f"https://es.wikipedia.org/api/rest_v1/feed/onthisday/events/{md}"), today, world["today"], picked))

    photo = attempt("wikipedia-foto", "Wikipedia (imagen del día)", "https://es.wikipedia.org/", lambda: pick_photo(get_json(
        f"https://es.wikipedia.org/api/rest_v1/feed/featured/{today.year}/{md.replace('/', '/')}")))
    people = attempt("wikipedia-personas", "Wikipedia (nacimientos y muertes)", "https://es.wikipedia.org/", lambda: people_of_the_day(
        get_json(f"https://es.wikipedia.org/api/rest_v1/feed/onthisday/births/{md}"),
        get_json(f"https://es.wikipedia.org/api/rest_v1/feed/onthisday/deaths/{md}"), get_json))

    # Front page order (Pau, 10 Dec 2026): Alemania | Berlín-Brandemburgo, then España | Madrid, then Real Madrid.
    # España and Madrid reuse their tabs' sources, cut down to five headlines with no lead stories.
    blocks = (("alemania", root / "modules" / "hoy" / "alemania.yaml", None),
              ("berlin", root / "modules" / "hoy" / "berlin.yaml", None),
              ("espana", root / "modules" / "espana" / "sources.yaml", "España"),
              ("madrid", root / "modules" / "madrid" / "sources.yaml", "Madrid"),
              ("realmadrid", root / "modules" / "hoy" / "realmadrid.yaml", None))
    news = []
    for block_id, path, title in blocks:
        cfg = load_module_config(path)
        if title:
            cfg = dataclasses.replace(cfg, id=f"hoy-{block_id}", title=title, max_items=5, highlights=0)
        doc = build_news_doc(cfg, now, fetch)
        sources.extend(doc["sources"])
        news.append({"id": block_id, "title": cfg.title, "items": doc["highlights"] + doc["items"]})

    ok = [s for s in sources if s["status"] == "ok"]
    has_content = any([weather, roads, markets, holiday, on_this_day, any(b["items"] for b in news)])
    status = "ok" if len(ok) == len(sources) else ("partial" if has_content else "error")
    stamp = iso_z(now)
    return {"schema_version": SCHEMA_VERSION, "tab": tab.get("id", "hoy"), "layout": "brief",
            "title": tab.get("title") or "Hoy", "description": "La bolsa, el tiempo, el calendario, la Autobahn y las noticias",
            "generated": stamp, "checked": stamp, "status": status, "sources": sources,
            "weather": weather, "roads": roads, "markets": markets, "holiday": holiday, "special": special,
            "words": words, "photo": photo, "people": people, "world_days": world, "on_this_day": on_this_day, "news": news, "summary": None}
