"""Static checks on index.html: the page only reads JSON from its own site and never builds HTML from feed text."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def html():
    return (ROOT / "index.html").read_text(encoding="utf-8")


def test_page_loads_nothing_from_other_sites():
    h = html()
    assert not re.search(r"<script[^>]+src=[\"']https?:", h)
    assert not re.search(r"<link[^>]+href=[\"']https?:", h)
    assert "@import" not in h
    assert not re.search(r"url\(\s*['\"]?https?:", h)


def csp():
    return re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html()).group(1)


def test_page_only_fetches_its_own_data_and_never_calls_an_ai():
    h = html()
    # tabs.json and data/*.json from this site, plus the private Calendar, read live from Google in the browser
    assert h.count("fetch(") == 2 and "async function getJSON" in h
    assert h.count("const res = await fetch(url, { headers: { Authorization: `Bearer ${cal.token}` }") == 1
    for needle in ("anthropic", "openai", "generativelanguage", "api_key", "apikey"):
        assert needle not in h.lower()


def test_other_sites_are_reached_only_over_https_and_only_for_audio_and_hls_lists():
    policy = {d.split()[0]: d.split()[1:] for d in csp().split(";") if d.strip()}
    # no code from other sites, except Google's sign-in library for the private Calendar tab
    assert policy["script-src"] == ["'self'", "'unsafe-inline'", "https://accounts.google.com/gsi/client"]
    assert policy["default-src"] == ["'self'"]
    assert policy["media-src"] == ["'self'", "https:", "blob:"]   # radio streams; blob: is how hls.js feeds the player
    assert policy["connect-src"] == ["'self'", "https:"]          # HLS playlists for hls.js
    assert policy["img-src"] == ["'self'", "data:"]               # station logos travel inside radio.json
    assert "http:" not in csp()


def test_hls_js_is_served_from_this_site_with_its_licence():
    assert "assets/vendor/hls.light.min.js" in html()
    assert (ROOT / "assets" / "vendor" / "hls.light.min.js").is_file()
    assert "Apache License" in (ROOT / "assets" / "vendor" / "hls.js-LICENSE.txt").read_text(encoding="utf-8")


def test_the_radio_never_starts_by_itself():
    h = html()
    assert "autoplay" not in h
    start = h[h.index("async function start()"):]
    assert "playStation(" not in start[:start.index("start();")]


def test_feed_text_is_never_turned_into_html():
    h = html()
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert risky not in h


def test_page_reads_the_registry_and_the_tab_data():
    h = html()
    assert "tabs.json" in h
    assert "data/" in h


def test_page_is_in_spanish_and_outbound_links_are_safe():
    h = html()
    assert '<html lang="es"' in h
    assert "noopener" in h


def test_local_fonts_referenced_by_the_page_exist():
    refs = re.findall(r"url\(['\"]?([^'\")]+\.woff2)", html())
    assert refs
    for ref in refs:
        assert (ROOT / ref).is_file(), ref


def test_the_app_can_be_installed_with_its_own_icons():
    import json
    manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone" and manifest["start_url"] == "./"
    sizes = {i["sizes"] for i in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes and any(i.get("purpose") == "maskable" for i in manifest["icons"])
    for icon in manifest["icons"]:
        assert (ROOT / icon["src"]).is_file(), icon["src"]
    assert 'rel="manifest" href="manifest.webmanifest"' in html()


def test_the_service_worker_only_handles_this_site_and_registers_from_the_page():
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    assert "self.location.origin" in sw            # audio streams and the radar are never touched
    assert "caches.delete" in sw                   # old versions are cleaned up
    assert 'serviceWorker.register("sw.js")' in html()


def test_google_permission_only_lives_in_memory():
    page = html()
    start = page.index("// --- Calendario")
    end = page.index("// --- Radio: one player")
    calendar = page[start:end]
    assert "calendar.readonly" in calendar                 # read only, never write
    for risky in ("store.set", "localStorage", "sessionStorage", "indexedDB", "document.cookie"):
        assert risky not in calendar, risky                   # the token is never kept in the browser
    assert "Authorization: `Bearer ${cal.token}`" in calendar
    assert "https://www.googleapis.com/calendar/v3" in calendar
