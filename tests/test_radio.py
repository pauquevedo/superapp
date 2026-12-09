"""Tests for the Radio tab (modules/radio/build.py): the station list, Radio Browser, stream checks and the JSON."""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("radio_build", ROOT / "modules" / "radio" / "build.py")
radio = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(radio)

NOW = datetime(2026, 12, 14, 4, 37, tzinfo=timezone.utc)


# --- the station list ---

def write_config(tmp_path, stations):
    d = tmp_path / "modules" / "radio"
    d.mkdir(parents=True, exist_ok=True)
    (d / "stations.config.json").write_text(json.dumps({"stations": stations}, ensure_ascii=False), encoding="utf-8")
    return d / "stations.config.json"


def st(name="Fritz", country="DE", city="Potsdam", search=None, url=None, **extra):
    out = {"name": name, "country": country, "city": city, "search": search or name}
    if url:
        out["url"] = url
    out.update(extra)
    return out


def test_repo_station_list_has_fourteen_spanish_and_fourteen_german_stations():
    stations = radio.load_config(ROOT / "modules" / "radio" / "stations.config.json")
    assert sum(s["country"] == "ES" for s in stations) == 14
    assert sum(s["country"] == "DE" for s in stations) == 14
    assert all(s["url"].startswith("https://") for s in stations if s["url"])
    assert len({s["id"] for s in stations}) == len(stations)


def test_repo_station_list_keeps_one_station_per_line_so_pau_can_edit_it():
    lines = (ROOT / "modules" / "radio" / "stations.config.json").read_text(encoding="utf-8").splitlines()
    station_lines = [line for line in lines if '"name"' in line]
    assert len(station_lines) == 28
    for line in station_lines:
        json.loads(line.strip().rstrip(","))


def test_ids_are_stable_ascii_slugs():
    assert radio.slugify("Catalunya Ràdio") == "catalunya-radio"
    assert radio.slugify("rbb 88.8") == "rbb-88-8"
    assert radio.slugify("RNE Radio Nacional") == "rne-radio-nacional"


@pytest.mark.parametrize("bad, message", [
    ({"country": "ES", "city": "Madrid", "search": "x"}, "name"),
    (st(country="Spain"), "país"),
    (st(url="http://insecure.test/stream"), "https"),
    (st(city=""), "city"),
])
def test_config_errors_say_what_is_wrong(tmp_path, bad, message):
    path = write_config(tmp_path, [bad])
    with pytest.raises(radio.ConfigError, match=message):
        radio.load_config(path)


def test_config_rejects_the_same_station_twice(tmp_path):
    path = write_config(tmp_path, [st(), st()])
    with pytest.raises(radio.ConfigError, match="repetida"):
        radio.load_config(path)


def test_config_with_broken_json_explains_where(tmp_path):
    d = tmp_path / "modules" / "radio"
    d.mkdir(parents=True)
    (d / "stations.config.json").write_text('{"stations": [\n {"name": "A"},\n]}', encoding="utf-8")
    with pytest.raises(radio.ConfigError, match="línea"):
        radio.load_config(d / "stations.config.json")


# --- Radio Browser ---

def rb(name, url, *, votes=10, clicks=1, ok=1, hls=0, favicon="", homepage="", uuid=None, cc="DE"):
    return {"name": name, "url_resolved": url, "votes": votes, "clickcount": clicks, "lastcheckok": ok, "hls": hls,
            "favicon": favicon, "homepage": homepage, "stationuuid": uuid or f"uuid-{name}", "countrycode": cc}


def test_ranking_prefers_the_same_stream_then_the_exact_name_then_https():
    results = [rb("Fritz Party", "https://other.test/a", votes=900), rb("Fritz", "http://dispatcher.rndfnk.com/rbb/fritz/live/mp3/mid", votes=500),
               rb("Fritz", "https://dispatcher.rndfnk.com/rbb/fritz/live/mp3/mid", votes=5)]
    ranked = radio.rank(results, search="Fritz", fixed_url=None)
    assert ranked[0]["url_resolved"].startswith("https://dispatcher")
    ranked = radio.rank(results, search="Fritz", fixed_url="https://other.test/a?x=1")
    assert ranked[0]["name"] == "Fritz Party"


def test_ranking_ignores_accents_and_case():
    results = [rb("Radio Catalunya", "https://x.test/1", votes=99), rb("catalunya ràdio", "https://x.test/2", votes=1)]
    assert radio.rank(results, search="Catalunya Radio", fixed_url=None)[0]["url_resolved"] == "https://x.test/2"


def test_radio_browser_falls_back_to_the_next_server():
    calls = []

    def fetch(url):
        calls.append(url)
        if url.startswith(radio.RB_SERVERS[0]):
            raise RuntimeError("down")
        return json.dumps([rb("Fritz", "https://f.test/s")]).encode()

    search = radio.radio_browser(fetch)
    assert search("Fritz", "DE")[0]["name"] == "Fritz"
    assert search("Fritz", "DE")
    assert sum(c.startswith(radio.RB_SERVERS[0]) for c in calls) == 1  # the dead server is not asked again
    assert "countrycode=DE" in calls[-1] and "hidebroken=true" in calls[-1]


# --- stream checks ---

class Resp:
    def __init__(self, url, status=200, ctype="audio/mpeg", body=b"\xff\xfb\x90" + b"\0" * 5000, history=(), headers=None):
        self.url, self.status_code, self.history, self._body = url, status, list(history), body
        self.headers = {"content-type": ctype, **(headers or {})}

    def iter_content(self, chunk_size=4096):
        for i in range(0, len(self._body), chunk_size):
            yield self._body[i:i + chunk_size]

    def close(self):
        pass


def fake_get(routes):
    def get(url, **kwargs):
        value = routes[url]
        if isinstance(value, Exception):
            raise value
        return value
    return get


@pytest.mark.parametrize("ctype, head, kind", [
    ("audio/mpeg", b"\xff\xfb", "mp3"), ("audio/aacp", b"\xff\xf1", "aac"), ("audio/aac", b"", "aac"),
    ("application/octet-stream", b"ID3\x04", "mp3"), ("application/ogg", b"OggS", "ogg"),
    ("application/vnd.apple.mpegurl", b"#EXTM3U\n#EXT-X-VERSION:3", "hls"), ("text/html; charset=utf-8", b"<!doctype html>", None),
])
def test_stream_type_comes_from_the_header_or_the_first_bytes(ctype, head, kind):
    assert radio.classify(ctype, head) == kind


def test_a_working_mp3_stream_is_ok():
    url = "https://s.test/live.mp3"
    got = radio.check_stream(url, get=fake_get({url: Resp(url)}), sleep=lambda s: None)
    assert got == {"ok": True, "type": "mp3", "https": True, "error": None}


def test_a_redirect_to_plain_http_is_flagged():
    url = "https://s.test/live.mp3"
    hop = Resp(url, status=302)
    got = radio.check_stream(url, get=fake_get({url: Resp("http://node.test/live.mp3", history=[hop])}), sleep=lambda s: None)
    assert got["ok"] and got["https"] is False


@pytest.mark.parametrize("status, words", [(451, "país"), (403, "denegado"), (404, "no existe")])
def test_http_errors_are_explained(status, words):
    url = "https://s.test/x"
    got = radio.check_stream(url, get=fake_get({url: Resp(url, status=status, ctype="text/html")}), sleep=lambda s: None)
    assert got["ok"] is False and words in got["error"]


def test_a_web_page_is_not_a_stream():
    url = "https://s.test/x"
    got = radio.check_stream(url, get=fake_get({url: Resp(url, ctype="text/html", body=b"<html>hi</html>")}), sleep=lambda s: None)
    assert got["ok"] is False and "página web" in got["error"]


def test_connection_errors_are_retried_before_giving_up():
    url = "https://flaky.test/x"
    attempts = []

    def get(u, **kwargs):
        attempts.append(u)
        if len(attempts) < 3:
            raise requests.exceptions.SSLError("handshake failure")
        return Resp(u)

    got = radio.check_stream(url, get=get, sleep=lambda s: None)
    assert got["ok"] and len(attempts) == 3


def test_a_connection_that_always_fails_says_so():
    url = "https://dead.test/x"
    got = radio.check_stream(url, get=fake_get({url: requests.exceptions.ConnectionError("reset")}), sleep=lambda s: None)
    assert got["ok"] is False and "conectar" in got["error"]


def test_hls_master_playlists_are_followed_to_a_playlist_with_segments():
    master = "https://h.test/live/master.m3u8"
    media = "https://h.test/live/chunks.m3u8"
    routes = {master: Resp(master, ctype="application/vnd.apple.mpegurl", body=b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nchunks.m3u8\n"),
              media: Resp(media, ctype="application/vnd.apple.mpegurl", body=b"#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\na.aac\n")}
    assert radio.check_stream(master, get=fake_get(routes), sleep=lambda s: None)["type"] == "hls"
    routes[media] = Resp(media, ctype="application/vnd.apple.mpegurl", body=b"#EXTM3U\n")
    assert radio.check_stream(master, get=fake_get(routes), sleep=lambda s: None)["ok"] is False


# --- logos ---

def test_logos_must_be_https_images():
    good, page = "https://l.test/logo.png", "https://l.test/page"
    get = fake_get({good: Resp(good, ctype="image/png", body=b"\x89PNG"), page: Resp(page, ctype="text/html", body=b"<html>")})
    assert radio.check_logo(good, get=get)
    assert not radio.check_logo(page, get=get)
    assert not radio.check_logo("http://l.test/logo.png", get=get)


def test_icons_are_read_from_the_station_homepage():
    html = ('<html><head><link rel="icon" href="/favicon-32.png" sizes="32x32">'
            '<link rel="apple-touch-icon" href="https://cdn.test/touch.png"><link rel="stylesheet" href="/a.css"></head></html>')
    assert radio.icon_links(html, "https://station.test/home") == [
        "https://cdn.test/touch.png", "https://station.test/favicon-32.png", "https://station.test/favicon.ico"]


# --- the whole tab ---

FRITZ = "https://dispatcher.rndfnk.com/rbb/fritz/live/mp3/mid"


def rb_fetch(results_by_name, fail=False):
    def fetch(url):
        if fail and "radio-browser" in url:
            raise RuntimeError("radio browser down")
        if "radio-browser" in url:
            for name, results in results_by_name.items():
                if f"name={requests.utils.quote(name)}&" in url:
                    return json.dumps(results).encode()
            return b"[]"
        return b"<html><head></head></html>"  # a homepage without icons
    return fetch


def checks(results):
    def check(url):
        return results.get(url, {"ok": False, "type": None, "https": url.startswith("https://"), "error": "no se puede conectar"})
    return check


OK_MP3 = {"ok": True, "type": "mp3", "https": True, "error": None}


def build(tmp_path, stations, *, fetch, check, logo_check=lambda url: url.startswith("https://"), previous=None):
    write_config(tmp_path, stations)
    if previous is not None:
        (tmp_path / "data").mkdir(exist_ok=True)
        (tmp_path / "data" / "radio.json").write_text(json.dumps(previous), encoding="utf-8")
    return radio.build({"id": "radio", "title": "Radio"}, NOW, tmp_path, fetch=fetch, check=check, logo_check=logo_check)


def test_a_fixed_official_url_is_used_and_radio_browser_gives_logo_and_uuid(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="https://fritz.test/logo.png", uuid="u-1", homepage="https://fritz.test/")]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch(results), check=checks({FRITZ: OK_MP3}))
    s = doc["stations"][0]
    assert (s["id"], s["name"], s["country"], s["city"]) == ("fritz", "Fritz", "DE", "Potsdam")
    assert (s["url"], s["type"], s["https"], s["status"], s["source"]) == (FRITZ, "mp3", True, "ok", "fija")
    assert (s["logo"], s["stationuuid"], s["checked"]) == ("https://fritz.test/logo.png", "u-1", "2026-12-14T04:37:00Z")
    assert doc["layout"] == "radio" and doc["status"] == "ok"
    assert doc["countries"] == [{"code": "DE", "name": "Alemania", "total": 1, "ok": 1}]


def test_without_a_fixed_url_the_best_https_candidate_that_answers_wins(tmp_path):
    results = {"Fritz": [rb("Fritz", "http://plain.test/fritz", votes=999), rb("Fritz", "https://dead.test/fritz", votes=50),
                         rb("Fritz", "https://good.test/fritz", votes=10)]}
    doc = build(tmp_path, [st()], fetch=rb_fetch(results), check=checks({"https://good.test/fritz": OK_MP3}))
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["source"]) == ("https://good.test/fritz", "ok", "radio-browser")


def test_a_station_that_only_works_over_http_is_flagged_and_not_playable(tmp_path):
    results = {"Fritz": [rb("Fritz", "http://plain.test/fritz")]}
    http_ok = {"ok": True, "type": "mp3", "https": False, "error": None}
    doc = build(tmp_path, [st()], fetch=rb_fetch(results), check=checks({"http://plain.test/fritz": http_ok}))
    s = doc["stations"][0]
    assert (s["https"], s["status"]) == (False, "caida")
    assert "https" in s["error"]
    assert doc["status"] == "error"


def test_a_failing_station_is_kept_as_down_with_its_last_known_stream(tmp_path):
    previous = {"stations": [{"id": "fritz", "url": FRITZ, "type": "mp3", "https": True, "logo": "https://fritz.test/old.png"}]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch({}), check=checks({}), previous=previous)
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["type"]) == (FRITZ, "caida", "mp3")
    assert s["error"] == "no se puede conectar"


def test_when_radio_browser_is_down_the_previous_stream_is_checked_again(tmp_path):
    previous = {"stations": [{"id": "fritz", "url": "https://prev.test/fritz", "type": "mp3", "https": True,
                              "logo": "https://fritz.test/old.png"}]}
    doc = build(tmp_path, [st()], fetch=rb_fetch({}, fail=True), check=checks({"https://prev.test/fritz": OK_MP3}), previous=previous)
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["source"], s["logo"]) == ("https://prev.test/fritz", "ok", "anterior", "https://fritz.test/old.png")
    assert doc["sources"][0]["status"] == "error"


def test_one_down_station_makes_the_tab_partial_and_order_follows_the_list(tmp_path):
    stations = [st("Cadena SER", "ES", "Madrid", url="https://ser.test/s"), st(url=FRITZ)]
    doc = build(tmp_path, stations, fetch=rb_fetch({}), check=checks({FRITZ: OK_MP3}))
    assert [s["id"] for s in doc["stations"]] == ["cadena-ser", "fritz"]
    assert doc["status"] == "partial"
    assert doc["countries"] == [{"code": "ES", "name": "España", "total": 1, "ok": 0}, {"code": "DE", "name": "Alemania", "total": 1, "ok": 1}]


def test_a_broken_logo_falls_back_to_none(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="http://fritz.test/logo.png")]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch(results), check=checks({FRITZ: OK_MP3}))
    assert doc["stations"][0]["logo"] is None


def test_the_official_homepage_in_the_list_gives_the_logo_before_radio_browser(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="https://directory.test/fritz.png")]}

    def fetch(url):
        if url == "https://www.fritz.de/":
            return b'<link rel="apple-touch-icon" sizes="152x152" href="/touch-152.png">'
        return rb_fetch(results)(url)

    doc = build(tmp_path, [st(url=FRITZ, home="https://www.fritz.de/")], fetch=fetch, check=checks({FRITZ: OK_MP3}))
    assert doc["stations"][0]["logo"] == "https://www.fritz.de/touch-152.png"
    assert doc["stations"][0]["homepage"] == "https://www.fritz.de/"


def test_the_homepage_in_the_list_must_be_https(tmp_path):
    path = write_config(tmp_path, [st(home="http://www.fritz.de/")])
    with pytest.raises(radio.ConfigError, match="https"):
        radio.load_config(path)
