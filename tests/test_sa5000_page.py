"""Static checks on sa5000/index.html, the SA-5000 page published at /superapp/sa5000/.

The same rules as the current page: it only reads JSON from its own site, never calls an AI, never builds HTML from
feed text, loads nothing from other sites and never starts the radio by itself."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "sa5000" / "index.html"
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
       "img-src 'self' data:; media-src 'self' https: blob:; connect-src 'self' https:; frame-src https:; "
       "base-uri 'none'; form-action 'none'; object-src 'none'")


def html():
    return PAGE.read_text(encoding="utf-8")


def test_page_has_the_same_security_policy_as_the_current_app():
    found = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html())
    assert found and found.group(1) == CSP


def test_page_loads_nothing_from_other_sites():
    h = html()
    assert not re.search(r"<script[^>]+src=[\"']https?:", h)
    assert not re.search(r"<link[^>]+href=[\"']https?:", h)
    assert "@import" not in h
    assert not re.search(r"url\(\s*['\"]?https?:", h)


def test_page_only_fetches_its_own_json_and_never_calls_an_ai():
    h = html()
    assert h.count("fetch(") == 1 and "async function getJSON" in h
    for needle in ("anthropic", "openai", "generativelanguage", "api_key", "apikey"):
        assert needle not in h.lower()


def test_feed_text_is_never_turned_into_html():
    h = html()
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert risky not in h


def test_the_radio_never_starts_by_itself():
    assert "autoplay" not in html()


def test_page_is_in_spanish():
    assert '<html lang="es"' in html()


def test_archivo_is_served_from_this_site_with_its_licence():
    refs = re.findall(r"url\(['\"]?([^'\")]+\.woff2)", html())
    assert refs and all("archivo" in r for r in refs)
    for ref in refs:
        assert (PAGE.parent / ref).resolve().is_file(), ref
    assert "SIL Open Font License" in (ROOT / "assets" / "fonts" / "OFL-Archivo.txt").read_text(encoding="utf-8")
