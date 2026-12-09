"""Radio: live stations from Spain and Germany. Builds data/radio.json from modules/radio/stations.config.json.

Called by pipeline.run as build(tab, now, root, fetch=...). No AI, no keys. For each station in the list:
  1. look it up in Radio Browser (free, no key) to get its logo, its stationuuid and, if the list gives no fixed
     URL, the stream (url_resolved);
  2. use the fixed URL from the list if there is one (the official stream), otherwise the best Radio Browser
     candidates, https first;
  3. check that the stream really answers with audio (mp3/aac/ogg or HLS) over https, reading only a few KB.
A station that fails is kept and marked "caida" with its last known stream, so the list never loses a station
and a bad week never breaks the web. The browser only reads data/radio.json and the audio itself.
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import requests

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.feeds import fetch_bytes  # noqa: E402
from pipeline.model import iso_z  # noqa: E402
from pipeline.news import SCHEMA_VERSION  # noqa: E402

CONFIG_NAME = "stations.config.json"
RB_SERVERS = ("https://de1.api.radio-browser.info", "https://nl1.api.radio-browser.info", "https://at1.api.radio-browser.info")
RB_HOME = "https://www.radio-browser.info/"
USER_AGENT = "superapp-radio/1.0 (+https://github.com/pauquevedo/superapp)"
ORIGIN = "https://pauquevedo.github.io"
HEADERS = {"User-Agent": USER_AGENT, "Origin": ORIGIN, "Accept": "*/*"}
COUNTRIES = {"ES": "España", "DE": "Alemania"}
MAX_CANDIDATES = 4      # Radio Browser streams tried per station
READ_BYTES = 16384      # enough to recognise the audio; the stream itself never ends
READ_SECONDS = 8
TIMEOUT = 10            # per connection / per read
ATTEMPTS = 3            # some CDNs fail now and then (TLS handshakes on a bad node): try again before giving up
LOGO_BYTES = 65536
WORKERS = 8
NOT_HTTPS = "solo emite sin https: no suena en la web"


class ConfigError(ValueError):
    """The station list cannot be used; the message says which station and what to fix."""


# --- the station list ---

def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def load_config(path: Path) -> list[dict]:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path.name}: el JSON no es válido en la línea {exc.lineno}, columna {exc.colno} ({exc.msg}). "
                          "Revisa las comas: cada línea de emisora acaba en coma menos la última.") from exc
    stations = raw.get("stations") if isinstance(raw, dict) else None
    if not isinstance(stations, list) or not stations:
        raise ConfigError(f'{path.name}: falta la lista "stations" o está vacía')
    out, seen = [], set()
    for number, entry in enumerate(stations, 1):
        where = f"{path.name}, emisora {number}"
        if not isinstance(entry, dict):
            raise ConfigError(f"{where}: cada emisora va entre llaves {{ }}")
        for field in ("name", "country", "city", "search"):
            if not str(entry.get(field) or "").strip():
                raise ConfigError(f"{where}: falta '{field}'")
        name = str(entry["name"]).strip()
        where = f"{where} ({name})"
        country = str(entry["country"]).strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", country):
            raise ConfigError(f"{where}: el país tiene que ser un código de dos letras, como ES o DE")
        url = str(entry.get("url") or "").strip()
        if url and not url.startswith("https://"):
            raise ConfigError(f"{where}: la URL fija tiene que empezar por https:// (una http no suena en la web)")
        logo = str(entry.get("logo") or "").strip()
        if logo and not logo.startswith("https://"):
            raise ConfigError(f"{where}: el logo tiene que empezar por https://")
        home = str(entry.get("home") or "").strip()
        if home and not home.startswith("https://"):
            raise ConfigError(f"{where}: la web (home) tiene que empezar por https://")
        sid = slugify(name)
        if not sid:
            raise ConfigError(f"{where}: el nombre necesita letras o números")
        if sid in seen:
            raise ConfigError(f"{where}: la emisora está repetida")
        seen.add(sid)
        out.append({"id": sid, "name": name, "country": country, "city": str(entry["city"]).strip(),
                    "search": str(entry["search"]).strip(), "url": url or None, "logo": logo or None,
                    "home": home or None})
    return out


# --- Radio Browser ---

def norm(text: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFKD", str(text or "")) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", plain.casefold()).strip()


def _url_key(url: str) -> str:
    parts = urlsplit(url or "")
    return f"{parts.hostname or ''}{parts.path.rstrip('/')}".lower()


def _host(url: str) -> str:
    return (urlsplit(url or "").hostname or "").lower()


def rank(results: list[dict], search: str, fixed_url: str | None) -> list[dict]:
    """Best first: the same stream as the fixed URL, then the exact name, then https, a recent good check and votes."""
    query = norm(search)
    fixed_key, fixed_host = (_url_key(fixed_url), _host(fixed_url)) if fixed_url else (None, None)

    def score(r: dict):
        url, name = r.get("url_resolved") or "", norm(r.get("name"))
        points = 0
        if fixed_key and _url_key(url) == fixed_key:
            points += 100
        elif fixed_host and _host(url) == fixed_host:
            points += 20
        if name == query:
            points += 50
        elif name.startswith(query):
            points += 30
        elif query in name:
            points += 10
        points += 5 if url.startswith("https://") else 0
        points += 5 if r.get("lastcheckok") == 1 else 0
        points += 2 if not r.get("hls") else 0
        return points, int(r.get("votes") or 0), int(r.get("clickcount") or 0)

    return sorted((r for r in results if r.get("url_resolved")), key=score, reverse=True)


def radio_browser(fetch):
    """search(name, country) over the Radio Browser mirrors; a mirror that fails is skipped from then on."""
    state, lock = {"next": 0}, threading.Lock()

    def search(name: str, country: str) -> list[dict]:
        last = None
        for i in range(state["next"], len(RB_SERVERS)):
            url = (f"{RB_SERVERS[i]}/json/stations/search?name={quote(name)}&countrycode={country}"
                   "&hidebroken=true&order=votes&reverse=true&limit=20")
            try:
                data = json.loads(fetch(url))
                if not isinstance(data, list):
                    raise ValueError("respuesta inesperada")
                return data
            except Exception as exc:  # noqa: BLE001 - any failure means: try the next mirror
                last = exc
                with lock:
                    state["next"] = max(state["next"], i + 1)
        raise RuntimeError(f"Radio Browser no responde ({type(last).__name__ if last else 'sin servidores'})")

    return search


# --- stream checks ---

def classify(content_type: str, head: bytes) -> str | None:
    ctype = (content_type or "").split(";")[0].strip().lower()
    start = head.lstrip()[:16]
    if start.startswith(b"#EXTM3U") or "mpegurl" in ctype:
        return "hls" if b"#EXT-X-" in head else "m3u"
    if start.lower().startswith(b"[playlist]") or ctype in ("audio/x-scpls", "application/pls+xml"):
        return "pls"
    if ctype in ("audio/mpeg", "audio/mp3", "audio/mpeg3") or head.startswith(b"ID3"):
        return "mp3"
    if ctype in ("audio/aac", "audio/aacp", "audio/x-aac", "audio/mp4", "audio/x-m4a", "audio/mp4a-latm"):
        return "aac"
    if ctype in ("application/ogg", "audio/ogg", "audio/opus") or head.startswith(b"OggS"):
        return "ogg"
    if len(head) >= 2 and head[0] == 0xFF and head[1] & 0xF6 == 0xF0:
        return "aac"   # ADTS frame
    if len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0:
        return "mp3"   # MPEG audio frame
    if ctype.startswith("audio/"):
        return "audio"
    return None


def _read(resp, limit: int, seconds: float = READ_SECONDS) -> bytes:
    start, data = time.monotonic(), b""
    for chunk in resp.iter_content(4096):
        data += chunk
        if len(data) >= limit or time.monotonic() - start > seconds:
            break
    return data[:limit]


def _http_error(status: int) -> str:
    return {451: "HTTP 451: bloqueada desde aquí por país", 403: "HTTP 403: acceso denegado (a menudo por país)",
            404: "HTTP 404: esa dirección ya no existe", 410: "HTTP 410: esa dirección ya no existe"}.get(status, f"HTTP {status}")


def _all_https(url: str, resp) -> bool:
    return all(u.startswith("https://") for u in [url, *[h.url for h in resp.history], resp.url])


def _fail(url: str, error: str, *, https: bool | None = None, kind: str | None = None) -> dict:
    return {"ok": False, "type": kind, "https": url.startswith("https://") if https is None else https, "error": error}


def _check_hls(url: str, resp, head: bytes, get) -> dict:
    secure = _all_https(url, resp)
    text = head.decode("utf-8", "replace")
    if "#EXT-X-STREAM-INF" in text:
        lines = [line.strip() for line in text.splitlines()]
        first = next(i for i, line in enumerate(lines) if line.startswith("#EXT-X-STREAM-INF"))
        variant = next((line for line in lines[first + 1:] if line and not line.startswith("#")), None)
        if not variant:
            return _fail(url, "lista HLS sin variantes", https=secure, kind="hls")
        media_url = urljoin(resp.url, variant)
        try:
            media = get(media_url, headers=HEADERS, stream=True, timeout=TIMEOUT, allow_redirects=True)
        except requests.exceptions.RequestException:
            return _fail(url, "la lista HLS no se puede abrir", https=secure, kind="hls")
        try:
            secure = secure and _all_https(media_url, media)
            text = _read(media, READ_BYTES).decode("utf-8", "replace") if media.status_code == 200 else ""
        finally:
            media.close()
    if "#EXTINF" not in text:
        return _fail(url, "lista HLS sin audio", https=secure, kind="hls")
    return {"ok": True, "type": "hls", "https": secure, "error": None}


def check_stream(url: str, get=requests.get, sleep=time.sleep) -> dict:
    """{"ok", "type", "https", "error"}: does this URL answer with live audio, and over https all the way?"""
    error = "no se puede conectar"
    for attempt in range(ATTEMPTS):
        try:
            resp = get(url, headers=HEADERS, stream=True, timeout=TIMEOUT, allow_redirects=True)
        except requests.exceptions.SSLError:
            error = "error de conexión segura (https)"
        except requests.exceptions.Timeout:
            error = "no responde a tiempo"
        except requests.exceptions.RequestException:
            error = "no se puede conectar"
        else:
            try:
                if resp.status_code >= 500 and attempt < ATTEMPTS - 1:
                    error = _http_error(resp.status_code)
                else:
                    return _inspect(url, resp, get)
            finally:
                resp.close()
        if attempt < ATTEMPTS - 1:
            sleep(1.5)
    return _fail(url, error)


def _inspect(url: str, resp, get) -> dict:
    if resp.status_code not in (200, 206):
        return _fail(url, _http_error(resp.status_code))
    head = _read(resp, READ_BYTES)
    ctype = resp.headers.get("content-type", "")
    kind = classify(ctype, head)
    if kind == "hls":
        return _check_hls(url, resp, head, get)
    if kind in ("m3u", "pls"):
        return _fail(url, "es una lista de reproducción, no el stream: usa la dirección que hay dentro")
    if kind is None:
        looks_html = "html" in ctype.lower() or head.lstrip()[:1] == b"<"
        return _fail(url, "devuelve una página web, no audio" if looks_html else f"no parece audio ({ctype or 'sin tipo'})")
    if not head:
        return _fail(url, "no envía audio", kind=kind)
    return {"ok": True, "type": kind, "https": _all_https(url, resp), "error": None}


# --- logos ---

def check_logo(url: str, get=requests.get) -> bool:
    if not url or not url.startswith("https://"):
        return False
    try:
        resp = get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=TIMEOUT, allow_redirects=True)
    except requests.exceptions.RequestException:
        return False
    try:
        ctype = resp.headers.get("content-type", "").lower()
        image = ctype.startswith("image/") or (ctype.startswith("application/octet-stream")
                                               and urlsplit(url).path.lower().endswith((".ico", ".png", ".jpg", ".svg")))
        return resp.status_code == 200 and image and _all_https(url, resp) and bool(_read(resp, LOGO_BYTES, 5))
    finally:
        resp.close()


class _Icons(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found: list[tuple[int, int, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        rel, href = a.get("rel", "").lower().split(), a.get("href", "").strip()
        if not href:
            return
        size = max((int(n) for n in re.findall(r"(\d+)x\d+", a.get("sizes", ""))), default=0)
        if "apple-touch-icon" in rel or "apple-touch-icon-precomposed" in rel:
            self.found.append((0, -size, href))
        elif "icon" in rel:
            self.found.append((1, -size, href))


def icon_links(html_text: str, base: str) -> list[str]:
    """Icons a homepage declares (apple-touch-icon first, then the largest icon), plus /favicon.ico. https only."""
    base = "https://" + base[len("http://"):] if base.startswith("http://") else base
    parser = _Icons()
    try:
        parser.feed(html_text)
    except Exception:  # noqa: BLE001 - a broken page just has no icons
        pass
    urls = [urljoin(base, href) for _, _, href in sorted(parser.found, key=lambda x: (x[0], x[1]))] + [urljoin(base, "/favicon.ico")]
    out = []
    for u in urls:
        if u.startswith("https://") and u not in out:
            out.append(u)
    return out


def _pick_logo(cfg: dict, best: dict | None, prev: dict, fetch, logo_check) -> str | None:
    """First logo that answers as an https image: the list's logo, the icons of the list's official website,
    Radio Browser's favicon, last week's logo, and the icons of the website Radio Browser knows."""
    tried = set()

    def ok(url):
        if not url or url in tried:
            return False
        tried.add(url)
        return logo_check(url)

    def from_homepage(homepage):
        if not homepage:
            return None
        try:
            page = fetch(homepage).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - no homepage, no icon
            return None
        return next((u for u in icon_links(page, homepage)[:3] if ok(u)), None)

    if ok(cfg.get("logo")):
        return cfg["logo"]
    found = from_homepage(cfg.get("home"))
    if found:
        return found
    for url in ((best or {}).get("favicon"), prev.get("logo")):
        if ok(url):
            return url
    return from_homepage((best or {}).get("homepage") or prev.get("homepage"))


# --- the whole tab ---

def _previous(path: Path) -> dict:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return {s["id"]: s for s in doc.get("stations", []) if isinstance(s, dict) and s.get("id")}
    except (OSError, ValueError, AttributeError):
        return {}


def _station(cfg: dict, now, search, check, logo_check, fetch, previous: dict, rb_errors: list) -> dict:
    prev = previous.get(cfg["id"], {})
    try:
        results = search(cfg["search"], cfg["country"])
    except Exception as exc:  # noqa: BLE001 - Radio Browser down: fixed and previous streams still get checked
        results = []
        rb_errors.append(str(exc))
    ranked = rank(results, cfg["search"], cfg["url"])
    best = ranked[0] if ranked else None

    if cfg["url"]:
        candidates = [(cfg["url"], "fija")]
    else:
        candidates = [(r["url_resolved"], "radio-browser") for r in ranked][:MAX_CANDIDATES]
        if not candidates and prev.get("url"):
            candidates = [(prev["url"], "anterior")]
    candidates.sort(key=lambda c: not c[0].startswith("https://"))  # https first, order kept otherwise

    chosen = http_only = first_fail = None
    for url, source in candidates:
        result = check(url)
        if result["ok"] and result["https"]:
            chosen = (url, source, result)
            break
        if result["ok"] and http_only is None:
            http_only = (url, source, result)
        if first_fail is None:
            first_fail = (url, source, result)

    if chosen:
        url, source, result = chosen
        status, error = "ok", None
    elif http_only:
        url, source, result = http_only
        status, error = "caida", NOT_HTTPS
    else:
        if cfg["url"]:
            url, source = cfg["url"], "fija"
        elif prev.get("url"):
            url, source = prev["url"], "anterior"
        elif first_fail:
            url, source = first_fail[0], first_fail[1]
        else:
            url, source = None, "radio-browser"
        result = first_fail[2] if first_fail else {"type": None, "https": bool(url and url.startswith("https://"))}
        status = "caida"
        error = result.get("error") if first_fail else ("Radio Browser no la encuentra" if not rb_errors else "Radio Browser no responde")

    kind = result.get("type")
    if status == "caida" and not kind and url and url == prev.get("url"):
        kind = prev.get("type")
    homepage = cfg.get("home") or (best or {}).get("homepage") or prev.get("homepage") or None
    return {"id": cfg["id"], "name": cfg["name"], "country": cfg["country"], "city": cfg["city"],
            "url": url, "type": kind, "https": bool(url and url.startswith("https://") and result.get("https", True)),
            "status": status, "checked": iso_z(now), "error": error,
            "logo": _pick_logo(cfg, best, prev, fetch, logo_check), "homepage": homepage,
            "stationuuid": (best or {}).get("stationuuid") or prev.get("stationuuid"), "source": source}


def build(tab: dict, now, root: Path, fetch=fetch_bytes, check=check_stream, logo_check=check_logo) -> dict:
    root = Path(root)
    stations = load_config(root / "modules" / "radio" / CONFIG_NAME)
    previous = _previous(root / "data" / "radio.json")
    search, rb_errors = radio_browser(fetch), []

    with ThreadPoolExecutor(max_workers=min(WORKERS, len(stations))) as pool:
        out = list(pool.map(lambda cfg: _station(cfg, now, search, check, logo_check, fetch, previous, rb_errors), stations))

    countries = []
    for code in dict.fromkeys(s["country"] for s in out):
        group = [s for s in out if s["country"] == code]
        countries.append({"code": code, "name": COUNTRIES.get(code, code), "total": len(group),
                          "ok": sum(s["status"] == "ok" for s in group)})
    playable = sum(s["status"] == "ok" for s in out)
    status = "ok" if playable == len(out) else ("partial" if playable else "error")
    rb_status = "ok" if not rb_errors else ("error" if len(rb_errors) == len(out) else "partial")
    stamp = iso_z(now)
    return {"schema_version": SCHEMA_VERSION, "tab": tab.get("id", "radio"), "layout": "radio",
            "title": tab.get("title") or "Radio", "description": "En directo de España y Alemania",
            "generated": stamp, "checked": stamp, "status": status,
            "sources": [{"id": "radio-browser", "name": "Radio Browser", "home": RB_HOME, "status": rb_status,
                         "error": rb_errors[0][:200] if rb_errors else None, "newest": None}],
            "countries": countries, "stations": out, "summary": None}
