"""Tests for the Radio tab (modules/radio/build.py): the station list, Radio Browser, stream checks and the JSON."""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("radio_build", ROOT / "modules" / "radio" / "build.py")
radio = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(radio)

NOW = datetime(2026, 12, 14, 4, 37, tzinfo=timezone.utc)


def png(size=128, color=(200, 30, 30, 255)):
    buf = __import__("io").BytesIO()
    Image.new("RGBA", (size, size), color).save(buf, "PNG")
    return buf.getvalue()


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


def logos(sizes=None):
    """logo_get fake: every https URL is a PNG (128 px unless sizes says otherwise); http gives nothing."""
    sizes = sizes or {}

    def get(url):
        if not url.startswith("https://"):
            return None
        value = sizes.get(url, 128)
        return value if isinstance(value, bytes) else (png(value) if value else None)
    return get


def build(tmp_path, stations, *, fetch, check, logo_get=None, previous=None):
    write_config(tmp_path, stations)
    if previous is not None:
        (tmp_path / "data").mkdir(exist_ok=True)
        (tmp_path / "data" / "radio.json").write_text(json.dumps(previous), encoding="utf-8")
    return radio.build({"id": "radio", "title": "Radio"}, NOW, tmp_path, fetch=fetch, check=check, logo_get=logo_get or logos())


def test_a_fixed_official_url_is_used_and_radio_browser_gives_logo_and_uuid(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="https://fritz.test/logo.png", uuid="u-1", homepage="https://fritz.test/")]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch(results), check=checks({FRITZ: OK_MP3}))
    s = doc["stations"][0]
    assert (s["id"], s["name"], s["country"], s["city"]) == ("fritz", "Fritz", "DE", "Potsdam")
    assert (s["url"], s["type"], s["https"], s["status"], s["source"]) == (FRITZ, "mp3", True, "ok", "fija")
    assert s["logo"].startswith("data:image/") and s["logo_from"] == "https://fritz.test/logo.png"
    assert (s["stationuuid"], s["checked"], s["reason"]) == ("u-1", "2026-12-14T04:37:00Z", None)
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
    assert (s["https"], s["status"], s["reason"]) == (False, "caida", "http")
    assert "https" in s["error"]
    assert doc["status"] == "error"


def test_a_failing_station_is_kept_as_down_with_its_last_known_stream(tmp_path):
    previous = {"stations": [{"id": "fritz", "url": FRITZ, "type": "mp3", "https": True, "logo": "https://fritz.test/old.png"}]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch({}), check=checks({}), previous=previous)
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["type"]) == (FRITZ, "caida", "mp3")
    assert s["error"] == "no se puede conectar"


OLD_LOGO = "data:image/webp;base64,UklGRg=="


def test_when_radio_browser_is_down_the_previous_stream_and_logo_are_checked_again(tmp_path):
    previous = {"stations": [{"id": "fritz", "url": "https://prev.test/fritz", "type": "mp3", "https": True,
                              "logo": OLD_LOGO, "logo_from": "https://fritz.test/old.png"}]}
    doc = build(tmp_path, [st()], fetch=rb_fetch({}, fail=True), check=checks({"https://prev.test/fritz": OK_MP3}), previous=previous)
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["source"], s["logo_from"]) == ("https://prev.test/fritz", "ok", "anterior", "https://fritz.test/old.png")
    assert s["logo"].startswith("data:image/") and s["logo"] != OLD_LOGO
    assert doc["sources"][0]["status"] == "error"


def test_last_weeks_logo_is_kept_when_no_logo_can_be_downloaded(tmp_path):
    previous = {"stations": [{"id": "fritz", "url": FRITZ, "logo": OLD_LOGO, "logo_from": "https://fritz.test/old.png"}]}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=rb_fetch({}, fail=True), check=checks({FRITZ: OK_MP3}),
                logo_get=lambda url: None, previous=previous)
    assert doc["stations"][0]["logo"] == OLD_LOGO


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
    assert doc["stations"][0]["logo_from"] == "https://www.fritz.de/touch-152.png"
    assert doc["stations"][0]["logo"].startswith("data:image/")
    assert doc["stations"][0]["homepage"] == "https://www.fritz.de/"


def test_the_homepage_in_the_list_must_be_https(tmp_path):
    path = write_config(tmp_path, [st(home="http://www.fritz.de/")])
    with pytest.raises(radio.ConfigError, match="https"):
        radio.load_config(path)



# --- review round: robustness ---

class BrokenRead(Resp):
    def __init__(self, url, exc, **kw):
        super().__init__(url, **kw)
        self.exc = exc

    def iter_content(self, chunk_size=4096):
        raise self.exc


@pytest.mark.parametrize("exc", [requests.exceptions.ConnectionError("reset"), requests.exceptions.ChunkedEncodingError("cut"),
                                 requests.exceptions.ReadTimeout("slow")])
def test_a_network_failure_while_reading_is_a_failed_check_not_a_crash(exc):
    url = "https://s.test/live.mp3"
    got = radio.check_stream(url, get=fake_get({url: BrokenRead(url, exc)}), sleep=lambda s: None)
    assert got["ok"] is False and got["error"]


def test_a_broken_hls_master_does_not_crash():
    url = "https://h.test/master.m3u8"
    body = b"#EXTM3U\n#EXT-X-VERSION:3\n# a comment that mentions #EXT-X-STREAM-INF but no variant\n"
    got = radio.check_stream(url, get=fake_get({url: Resp(url, ctype="application/vnd.apple.mpegurl", body=body)}), sleep=lambda s: None)
    assert got["ok"] is False


def test_hls_records_whether_other_sites_may_read_it():
    url = "https://h.test/media.m3u8"
    body = b"#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\na.aac\n"
    with_cors = Resp(url, ctype="application/vnd.apple.mpegurl", body=body, headers={"access-control-allow-origin": "*"})
    without = Resp(url, ctype="application/vnd.apple.mpegurl", body=body)
    assert radio.check_stream(url, get=fake_get({url: with_cors}), sleep=lambda s: None)["cors"] is True
    assert radio.check_stream(url, get=fake_get({url: without}), sleep=lambda s: None)["cors"] is False


def test_ranking_survives_a_malformed_address():
    results = [rb("Fritz", "http://[::1"), rb("Fritz", "https://ok.test/fritz")]
    assert radio.rank(results, search="Fritz", fixed_url="https://ok.test/fritz")[0]["url_resolved"] == "https://ok.test/fritz"


def test_a_crash_in_one_station_keeps_it_as_down_and_the_others_build(tmp_path):
    def check(url):
        if "ser" in url:
            raise RuntimeError("boom")
        return OK_MP3
    previous = {"stations": [{"id": "cadena-ser", "url": "https://ser.test/s", "type": "mp3", "https": True}]}
    doc = build(tmp_path, [st("Cadena SER", "ES", "Madrid", url="https://ser.test/s"), st(url=FRITZ)],
                fetch=rb_fetch({}), check=check, previous=previous)
    ser, fritz = doc["stations"]
    assert (ser["status"], ser["url"], ser["type"]) == ("caida", "https://ser.test/s", "mp3")
    assert "interno" in ser["error"]
    assert fritz["status"] == "ok"


def test_radio_browser_tries_every_mirror_starting_from_the_last_good_one():
    calls = []
    down = {radio.RB_SERVERS[0]}

    def fetch(url):
        calls.append(url)
        if any(url.startswith(s) for s in down):
            raise RuntimeError("down")
        return json.dumps([rb("Fritz", "https://f.test/s")]).encode()

    search = radio.radio_browser(fetch)
    assert search("Fritz", "DE")
    down.clear()
    down.update({radio.RB_SERVERS[1], radio.RB_SERVERS[2]})  # now the mirror that worked goes down
    assert search("Fritz", "DE")
    assert calls[-1].startswith(radio.RB_SERVERS[0])


def test_without_a_fixed_url_last_weeks_stream_is_tried_when_radio_browser_candidates_fail(tmp_path):
    results = {"Fritz": [rb("Fritz", "https://dead.test/fritz")]}
    previous = {"stations": [{"id": "fritz", "url": "https://prev.test/fritz", "type": "aac", "https": True}]}
    doc = build(tmp_path, [st()], fetch=rb_fetch(results), check=checks({"https://prev.test/fritz": OK_MP3}), previous=previous)
    s = doc["stations"][0]
    assert (s["url"], s["status"], s["source"]) == ("https://prev.test/fritz", "ok", "anterior")


def test_a_country_block_is_reported_as_such(tmp_path):
    blocked = {"ok": False, "type": None, "https": True, "error": "HTTP 451: bloqueada desde aquí por país"}
    doc = build(tmp_path, [st("Europa FM", "ES", "Madrid", url="https://efm.test/m.m3u8")], fetch=rb_fetch({}),
                check=checks({"https://efm.test/m.m3u8": blocked}))
    assert (doc["stations"][0]["status"], doc["stations"][0]["reason"]) == ("caida", "geo")


# --- logos: copied into radio.json, so the page never calls the stations' websites ---

def test_logos_are_reencoded_small_images_and_svg_is_refused():
    made = radio.make_logo(png(512))
    assert made and made[0].startswith(("data:image/webp;base64,", "data:image/png;base64,")) and made[1] == 512
    assert len(made[0]) < 20_000
    assert radio.make_logo(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>') is None
    assert radio.make_logo(b"<html>not an image</html>") is None


def test_huge_images_are_refused_without_decoding_them():
    buf = __import__("io").BytesIO()
    Image.new("1", (5000, 5000)).save(buf, "PNG")
    assert radio.make_logo(buf.getvalue()) is None


def test_a_sharp_logo_is_preferred_over_a_tiny_favicon(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="https://fritz.test/favicon-16.png", homepage="https://fritz.test/")]}

    def fetch(url):
        if url == "https://fritz.test/":
            return b'<link rel="apple-touch-icon" href="/touch.png">'
        return rb_fetch(results)(url)

    sizes = {"https://fritz.test/favicon-16.png": 16, "https://fritz.test/touch.png": 180}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=fetch, check=checks({FRITZ: OK_MP3}), logo_get=logos(sizes))
    assert doc["stations"][0]["logo_from"] == "https://fritz.test/touch.png"


def test_when_every_logo_is_small_the_largest_one_wins(tmp_path):
    results = {"Fritz": [rb("Fritz", FRITZ, favicon="https://fritz.test/favicon-16.png", homepage="https://fritz.test/")]}

    def fetch(url):
        if url == "https://fritz.test/":
            return b'<link rel="icon" href="/favicon-32.png">'
        return rb_fetch(results)(url)

    sizes = {"https://fritz.test/favicon-16.png": 16, "https://fritz.test/favicon-32.png": 32, "https://fritz.test/favicon.ico": 0}
    doc = build(tmp_path, [st(url=FRITZ)], fetch=fetch, check=checks({FRITZ: OK_MP3}), logo_get=logos(sizes))
    assert doc["stations"][0]["logo_from"] == "https://fritz.test/favicon-32.png"


def test_download_logo_refuses_http_pages_and_oversized_files():
    good, page, big = "https://l.test/logo.png", "https://l.test/page", "https://l.test/big.png"
    get = fake_get({good: Resp(good, ctype="image/png", body=png(64)), page: Resp(page, ctype="text/html", body=b"<html>"),
                    big: Resp(big, ctype="image/png", body=b"\x89PNG" + b"\0" * 400_000)})
    assert radio.download_logo(good, get=get).startswith(b"\x89PNG")
    assert radio.download_logo("http://l.test/logo.png", get=get) is None
    assert radio.download_logo(big, get=get) is None


# --- logos kept in the repo (sites that rate-limit downloads, like Wikimedia) ---

def test_a_logo_file_in_the_repo_is_used_without_downloading_anything(tmp_path):
    (tmp_path / "modules" / "radio" / "logos").mkdir(parents=True)
    (tmp_path / "modules" / "radio" / "logos" / "fritz.png").write_bytes(png(256))
    asked = []

    def logo_get(url):
        asked.append(url)
        return png(32)

    doc = build(tmp_path, [st(url=FRITZ, logo="logos/fritz.png")], fetch=rb_fetch({}), check=checks({FRITZ: OK_MP3}),
                logo_get=logo_get)
    assert doc["stations"][0]["logo_from"] == "logos/fritz.png"
    assert doc["stations"][0]["logo"].startswith("data:image/")
    assert asked == []


@pytest.mark.parametrize("logo", ["logos/missing.png", "../secret.png", "/etc/passwd.png", "logos/x.svg"])
def test_a_repo_logo_must_be_an_existing_picture_in_the_logos_folder(tmp_path, logo):
    (tmp_path / "modules" / "radio" / "logos").mkdir(parents=True)
    path = write_config(tmp_path, [st(logo=logo)])
    with pytest.raises(radio.ConfigError, match="logo"):
        radio.load_config(path)
