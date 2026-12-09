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


def test_page_only_fetches_from_its_own_site_and_never_calls_an_ai():
    h = html()
    assert "connect-src 'self'" in h
    for needle in ("anthropic", "openai", "generativelanguage", "api_key", "apikey"):
        assert needle not in h.lower()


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
