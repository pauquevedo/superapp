"""Hoy: the morning brief. Weather and warnings for Berlin, the Autobahn around Berlin, ECB exchange rates, the next holiday in Brandenburg, and headlines from Germany and from Berlin-Brandenburg.

Called by pipeline.run as build(tab, now, root). No AI, no keys. Each block fails on its own: the tab is
"partial" if something did not answer and "error" only if nothing did.

Privacy: the site is public, so the weather is for Berlin (agreed with Pau on 9 Dec 2026), never his town.
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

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
INDICES = (("%5EGDAXI", "DAX"), ("%5EIBEX", "IBEX 35"), ("%5ESTOXX50E", "EURO STOXX 50"), ("%5EGSPC", "S&P 500"))
MAX_ROAD_ITEMS = 4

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


def _num(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


# --- weather (Bright Sky, open data from the DWD) ---

def parse_weather(payload: dict, today: date) -> list[dict]:
    by_day: dict[str, list[dict]] = {}
    for row in payload.get("weather") or []:
        stamp = str(row.get("timestamp", ""))
        by_day.setdefault(stamp[:10], []).append(row)
    days = []
    for offset, label in ((0, "Hoy"), (1, "Mañana")):
        key = (today + timedelta(days=offset)).isoformat()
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
        days.append({"date": key, "label": label, "text": text,
                     "tmin": round(min(temps), 2), "tmax": round(max(temps), 2),
                     "precip_mm": round(sum(_num(r.get("precipitation")) or 0 for r in rows), 1),
                     "rain_prob": int(max(probs)) if probs else None,
                     "gust_max": max(gusts) if gusts else None})
    return days


def parse_alerts(payload: dict) -> list[dict]:
    return [{"headline": str(a.get("headline_de") or a.get("event_de") or "Aviso"), "severity": a.get("severity"),
             "onset": a.get("onset"), "expires": a.get("expires")} for a in payload.get("alerts") or []]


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
    """Last daily close and its change against the close before, from Yahoo Finance's chart data."""
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        raise ValueError(f"Yahoo no trae datos de {name}")
    res = result[0]
    stamps = res.get("timestamp") or []
    closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    days = [(t, c) for t, c in zip(stamps, closes) if isinstance(c, (int, float))]
    if len(days) < 2:
        raise ValueError(f"Yahoo no trae dos cierres de {name}")
    (_, before), (when, last) = days[-2], days[-1]
    tz = ZoneInfo(res.get("meta", {}).get("exchangeTimezoneName") or "Europe/Berlin")
    return {"name": name, "value": round(last, 2), "change_pct": round((last / before - 1) * 100, 2),
            "date": datetime.fromtimestamp(when, tz).date().isoformat()}


# --- holidays (Nager.Date) ---

def next_holiday(holidays: list[dict], today: date, region: str = REGION) -> dict | None:
    for h in sorted(holidays, key=lambda x: str(x.get("date"))):
        day = date.fromisoformat(str(h.get("date")))
        if day < today:
            continue
        if h.get("global") or region in (h.get("counties") or []):
            return {"date": day.isoformat(), "name": h.get("localName") or h.get("name"), "days": (day - today).days}
    return None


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
        f"https://api.brightsky.dev/weather?lat={lat}&lon={lon}&date={today}&last_date={today + timedelta(days=2)}"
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
        f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d"), name) for sym, name in INDICES])
    indices = {"link": LINKS["indices"], "rows": rows} if rows else None
    markets = {"fx": fx, "indices": indices} if fx or indices else None

    holiday = attempt("nager", "Nager.Date", "https://date.nager.at/", lambda: next_holiday(
        get_json(f"https://date.nager.at/api/v3/PublicHolidays/{today.year}/DE")
        + get_json(f"https://date.nager.at/api/v3/PublicHolidays/{today.year + 1}/DE"), today))

    news = []
    for block_id, file in (("alemania", "alemania.yaml"), ("berlin", "berlin.yaml")):
        cfg = load_module_config(root / "modules" / "hoy" / file)
        doc = build_news_doc(cfg, now, fetch)
        sources.extend(doc["sources"])
        news.append({"id": block_id, "title": cfg.title, "items": doc["highlights"] + doc["items"]})

    ok = [s for s in sources if s["status"] == "ok"]
    has_content = any([weather, roads, markets, holiday, any(b["items"] for b in news)])
    status = "ok" if len(ok) == len(sources) else ("partial" if has_content else "error")
    stamp = iso_z(now)
    return {"schema_version": SCHEMA_VERSION, "tab": tab.get("id", "hoy"), "layout": "brief",
            "title": tab.get("title") or "Hoy", "description": "Berlín: el tiempo, la Autobahn, la bolsa y las noticias",
            "generated": stamp, "checked": stamp, "status": status, "sources": sources,
            "weather": weather, "roads": roads, "markets": markets, "holiday": holiday, "news": news, "summary": None}
