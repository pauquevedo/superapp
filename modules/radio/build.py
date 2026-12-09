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

import base64
import io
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
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.feeds import fetch_bytes  # noqa: E402
from pipeline.model import iso_z  # noqa: E402
from pipeline.news import SCHEMA_VERSION  # noqa: E402

CONFIG_NAME = "stations.config.json"
RB_SERVERS = ("https://de1.api.radio-browser.info", "https://nl1.api.radio-browser.info", "https://at1.api.radio-browser.info")
RB_HOME = "https://www.radio-browser.info/"
LOGO_DIR: Path | None = None  # set by build(): where the list's own logo files are
USER_AGENT = "superapp-radio/1.0 (+https://github.com/pauquevedo/superapp)"
ORIGIN = "https://pauquevedo.github.io"
HEADERS = {"User-Agent": USER_AGENT, "Origin": ORIGIN, "Accept": "*/*"}
COUNTRIES = {"ES": "España", "DE": "Alemania"}
MAX_CANDIDATES = 4      # Radio Browser streams tried per station
READ_BYTES = 16384      # enough to recognise the audio; the stream itself never ends
READ_SECONDS = 8
TIMEOUT = 10            # per connection / per read
ATTEMPTS = 3            # some CDNs fail now and then (TLS handshakes on a bad node): try again before giving up
LOGO_MAX_BYTES = 300_000   # a logo bigger than this is not a logo
LOGO_SIZE = 128            # logos are stored inside radio.json at this size (the card shows ~46 px)
LOGO_SHARP = 64            # an icon at least this big is good enough; smaller ones are a last resort
LOGO_MAX_PIXELS = 4_000_000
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
            local = path.parent / logo
            if not (re.fullmatch(r"logos/[a-z0-9-]+\.(png|jpg|jpeg|webp)", logo) and local.is_file()):
                raise ConfigError(f"{where}: el logo tiene que empezar por https:// o ser un PNG, JPG o WebP "
                                  "de la carpeta modules/radio/logos/ (por ejemplo logos/rne.png)")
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
    try:
        parts = urlsplit(url or "")
        return f"{parts.hostname or ''}{parts.path.rstrip('/')}".lower()
    except ValueError:  # a malformed address from Radio Browser
        return ""


def _host(url: str) -> str:
    try:
        return (urlsplit(url or "").hostname or "").lower()
    except ValueError:
        return ""


def rank(results: list[dict], search: str, fixed_url: str | None) -> list[dict]:
    """Best first: the same stream as the fixed URL, then the exact name, then https, a recent good check and votes."""
    query = norm(search)
    fixed_key, fixed_host = (_url_key(fixed_url), _host(fixed_url)) if fixed_url else (None, None)

    def score(r: dict):
        url, name = r.get("url_resolved") or "", norm(r.get("name"))
        points = 0
        if fixed_key and _url_key(url) and _url_key(url) == fixed_key:
            points += 100
        elif fixed_host and _host(url) and _host(url) == fixed_host:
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
    """search(name, country) over the Radio Browser mirrors: every call tries them all, starting from the last good one."""
    state, lock = {"good": 0}, threading.Lock()

    def search(name: str, country: str) -> list[dict]:
        last = None
        start = state["good"]
        for step in range(len(RB_SERVERS)):
            i = (start + step) % len(RB_SERVERS)
            url = (f"{RB_SERVERS[i]}/json/stations/search?name={quote(name)}&countrycode={country}"
                   "&hidebroken=true&order=votes&reverse=true&limit=20")
            try:
                data = json.loads(fetch(url))
                if not isinstance(data, list):
                    raise ValueError("respuesta inesperada")
            except Exception as exc:  # noqa: BLE001 - any failure means: try the next mirror
                last = exc
                continue
            with lock:
                state["good"] = i
            return data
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


def _cors(resp) -> bool:
    return resp.headers.get("access-control-allow-origin", "").strip() in ("*", ORIGIN)


def _check_hls(url: str, resp, head: bytes, get) -> dict:
    """A master playlist is followed to its first variant, which must list audio segments. Also records CORS:
    browsers that need hls.js (Firefox) can only play an HLS stream whose server lets other sites read it."""
    secure, cors = _all_https(url, resp), _cors(resp)
    text = head.decode("utf-8", "replace")
    lines = [line.strip() for line in text.splitlines()]
    first = next((i for i, line in enumerate(lines) if line.startswith("#EXT-X-STREAM-INF")), None)
    if first is not None:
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
            cors = cors and _cors(media)
            text = _read(media, READ_BYTES).decode("utf-8", "replace") if media.status_code == 200 else ""
        except requests.exceptions.RequestException:
            return _fail(url, "la lista HLS se corta al leerla", https=secure, kind="hls")
        finally:
            media.close()
    elif "#EXT-X-STREAM-INF" in text:
        return _fail(url, "lista HLS sin variantes", https=secure, kind="hls")
    if "#EXTINF" not in text:
        return _fail(url, "lista HLS sin audio", https=secure, kind="hls")
    return {"ok": True, "type": "hls", "https": secure, "error": None, "cors": cors}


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
            except requests.exceptions.Timeout:
                error = "no responde a tiempo"
            except requests.exceptions.RequestException:
                error = "la conexión se corta al leer el audio"
            except Exception as exc:  # noqa: BLE001 - whatever a broken server sends, it is a failed check
                error = f"respuesta rara ({type(exc).__name__})"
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

def download_logo(url: str, get=requests.get) -> bytes | None:
    """The bytes of an https image of at most LOGO_MAX_BYTES, or None."""
    if not url or not url.startswith("https://"):
        return None
    try:
        resp = get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=TIMEOUT, allow_redirects=True)
    except requests.exceptions.RequestException:
        return None
    try:
        if resp.status_code != 200 or not _all_https(url, resp):
            return None
        data = _read(resp, LOGO_MAX_BYTES + 1, 8)
        return data if data and len(data) <= LOGO_MAX_BYTES else None
    except Exception:  # noqa: BLE001 - a logo that cannot be read is just no logo
        return None
    finally:
        resp.close()


_RASTER = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"\x00\x00\x01\x00")  # PNG, JPEG, GIF, ICO (and WebP, below)


def make_logo(data: bytes) -> tuple[str, int] | None:
    """(data URI, original size in px) for a real raster image, re-encoded as a small WebP (PNG if WebP is
    missing). SVG and anything else are refused: only pixels end up in radio.json."""
    if not data or not (data.startswith(_RASTER) or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
        return None
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > LOGO_MAX_PIXELS:
                return None
            size = min(img.size)
            img = img.convert("RGBA")
            img.thumbnail((LOGO_SIZE, LOGO_SIZE))
            buf, mime = io.BytesIO(), "image/webp"
            try:
                img.save(buf, "WEBP", quality=85, method=6)
            except (OSError, KeyError, ValueError):
                buf, mime = io.BytesIO(), "image/png"
                img.save(buf, "PNG", optimize=True)
    except Exception:  # noqa: BLE001 - not an image Pillow can read
        return None
    return f"data:{mime};base64,{base64.b64encode(buf.getvalue()).decode('ascii')}", size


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


def _pick_logo(cfg: dict, best: dict | None, prev: dict, fetch, logo_get) -> tuple[str | None, str | None]:
    """(data URI, where it came from). Candidates in order: the list's logo, the icons of the list's official
    website, Radio Browser's favicon, the icons of the website Radio Browser knows, last week's source. The first
    one at least LOGO_SHARP px wins; if all are small, the largest; if none can be downloaded, last week's logo."""
    tried, found = set(), []

    def consider(url) -> bool:
        if not url or url in tried or not (str(url).startswith("https://") or str(url).startswith("logos/")):
            return False
        tried.add(url)
        local = LOGO_DIR / url if LOGO_DIR and str(url).startswith("logos/") else None
        made = make_logo(local.read_bytes() if local and local.is_file() else (logo_get(url) or b""))
        if made:
            found.append((made[1], made[0], url))
        return bool(made and made[1] >= LOGO_SHARP)

    def homepage_icons(homepage):
        if not homepage:
            return []
        try:
            page = fetch(homepage).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - no homepage, no icons
            return []
        return icon_links(page, homepage)[:3]

    sources = (lambda: [cfg.get("logo")], lambda: homepage_icons(cfg.get("home")), lambda: [(best or {}).get("favicon")],
               lambda: homepage_icons((best or {}).get("homepage")), lambda: [prev.get("logo_from")])
    for candidates in sources:
        for url in candidates():
            if consider(url):
                return found[-1][1], found[-1][2]
    if found:
        _, uri, url = max(found, key=lambda f: f[0])
        return uri, url
    old = str(prev.get("logo") or "")
    return (old, prev.get("logo_from")) if old.startswith("data:image/") else (None, None)


# --- the whole tab ---

def _previous(path: Path) -> dict:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return {s["id"]: s for s in doc.get("stations", []) if isinstance(s, dict) and s.get("id")}
    except (OSError, ValueError, AttributeError):
        return {}


def _station(cfg: dict, now, search, check, logo_get, fetch, previous: dict, rb_errors: list) -> dict:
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
        if prev.get("url") and prev["url"] not in [c[0] for c in candidates]:
            candidates.append((prev["url"], "anterior"))  # last week's stream, checked again
    candidates.sort(key=lambda c: not c[0].startswith("https://"))  # https first, order kept otherwise

    chosen = http_only = first_fail = None
    check_cache = {}
    for url, source in candidates:
        result = check(url)
        check_cache[url] = result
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
        # report what happened to the stream we keep (or to the first one tried, if we keep an untried one)
        result = check_cache.get(url) or (first_fail[2] if first_fail else {"type": None, "https": bool(url and url.startswith("https://"))})
        status = "caida"
        error = result.get("error") if first_fail else ("Radio Browser no la encuentra" if not rb_errors else "Radio Browser no responde")

    kind = result.get("type")
    if status == "caida" and not kind and url and url == prev.get("url"):
        kind = prev.get("type")
    https = bool(url and url.startswith("https://") and result.get("https", True))
    if status == "ok":
        reason = None
    elif url and not https:
        reason = "http"
    elif str(error or "").startswith("HTTP 451"):
        reason = "geo"
    else:
        reason = "down"
    homepage = cfg.get("home") or (best or {}).get("homepage") or prev.get("homepage") or None
    logo, logo_from = _pick_logo(cfg, best, prev, fetch, logo_get)
    return {"id": cfg["id"], "name": cfg["name"], "country": cfg["country"], "city": cfg["city"],
            "url": url, "type": kind, "https": https, "cors": result.get("cors") if kind == "hls" else None,
            "status": status, "reason": reason, "checked": iso_z(now), "error": error,
            "logo": logo, "logo_from": logo_from, "homepage": homepage,
            "stationuuid": (best or {}).get("stationuuid") or prev.get("stationuuid"), "source": source}


def _safe_station(cfg: dict, now, search, check, logo_get, fetch, previous: dict, rb_errors: list) -> dict:
    """A bug or a strange answer while checking one station must never stop the others: keep it as down."""
    try:
        return _station(cfg, now, search, check, logo_get, fetch, previous, rb_errors)
    except Exception as exc:  # noqa: BLE001
        prev = previous.get(cfg["id"], {})
        url = cfg["url"] or prev.get("url")
        return {"id": cfg["id"], "name": cfg["name"], "country": cfg["country"], "city": cfg["city"],
                "url": url, "type": prev.get("type"), "https": bool(url and url.startswith("https://")),
                "cors": prev.get("cors"), "status": "caida", "reason": "down", "checked": iso_z(now),
                "error": f"error interno al comprobarla ({type(exc).__name__})", "logo": prev.get("logo"),
                "logo_from": prev.get("logo_from"), "homepage": cfg.get("home") or prev.get("homepage"),
                "stationuuid": prev.get("stationuuid"), "source": "fija" if cfg["url"] else "anterior"}


def build(tab: dict, now, root: Path, fetch=fetch_bytes, check=check_stream, logo_get=download_logo) -> dict:
    global LOGO_DIR
    root = Path(root)
    LOGO_DIR = root / "modules" / "radio"  # "logos/x.png" in the list lives here
    stations = load_config(root / "modules" / "radio" / CONFIG_NAME)
    previous = _previous(root / "data" / "radio.json")
    search, rb_errors = radio_browser(fetch), []

    with ThreadPoolExecutor(max_workers=min(WORKERS, len(stations))) as pool:
        out = list(pool.map(lambda cfg: _safe_station(cfg, now, search, check, logo_get, fetch, previous, rb_errors), stations))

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
