"""The SA-5000 page in a real browser (headless Chrome through Playwright), with the repo's own data.

Skipped where Playwright or Chrome is missing (the GitHub job does not install them); run locally before each PR."""
import functools
import http.server
import shutil
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHROME = shutil.which("google-chrome") or shutil.which("chromium")
try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None
pytestmark = pytest.mark.skipif(sync_playwright is None or CHROME is None,
                                reason="hacen falta Playwright y Chrome para probar la página en un navegador")

PUBLIC_DATA_TABS = 11  # hoy, radio and the nine news tabs


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def base_url():
    handler = functools.partial(_Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/sa5000/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        yield b
        b.close()


def open_page(browser, base_url, width=1440, height=900, block=()):
    ctx = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    for name in block:
        page.route(f"**/data/{name}.json*", lambda route: route.fulfill(status=404, body="no"))
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#app[data-ready='true']", timeout=10000)
    return page, errors


def test_hoy_draws_meters_and_headlines(browser, base_url):
    page, errors = open_page(browser, base_url)
    assert page.locator("[data-meter]").evaluate_all("els => els.map(e => e.dataset.name)") == ["DAX", "S&P 500"]
    assert page.locator(".ficha article.it a[href^='http']").count() >= 5
    assert errors == []


def test_medidor_switches_the_pair(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("button[data-key='medidor']")
    assert page.locator("[data-meter]").evaluate_all("els => els.map(e => e.dataset.name)") == ["IBEX 35", "EURO STOXX 50"]


def test_titulares_filters_the_headlines_by_zone(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='titulares'] button[data-value='espana']")
    tabs = set(page.locator(".ficha article.it").evaluate_all("els => els.map(e => e.dataset.tab)"))
    assert tabs and tabs <= {"espana", "politica-es", "madrid"}


def test_entrada_changes_the_destination(browser, base_url):
    page, _ = open_page(browser, base_url)
    for value in ("leer", "radio", "radar", "agenda", "hoy"):
        page.click(f"[data-knob='entrada'] button[data-value='{value}']")
        assert page.locator("#app").get_attribute("data-entrada") == value


def test_keyboard_turns_the_knobs(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.focus("[data-knob='entrada'] button[aria-checked='true']")
    page.keyboard.press("ArrowRight")
    assert page.locator("#app").get_attribute("data-entrada") == "leer"
    vol = page.locator("[role='slider'][data-knob='volumen']")
    before = float(vol.get_attribute("aria-valuenow"))
    vol.focus()
    page.keyboard.press("ArrowDown")
    assert float(vol.get_attribute("aria-valuenow")) < before


def test_noche_switches_to_the_black_finish(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("button[data-key='noche']")
    assert page.locator("html").get_attribute("data-acabado") == "negro"
    page.click("button[data-key='noche']")
    assert page.locator("html").get_attribute("data-acabado") == "plata"


def test_estado_lists_every_public_data_tab(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("button[data-key='estado']")
    assert page.locator("dialog#estado[open] [data-row]").count() == PUBLIC_DATA_TABS


def test_a_missing_data_file_still_draws_the_rest(browser, base_url):
    page, errors = open_page(browser, base_url, block=("sdks",))
    assert page.locator("[data-led='estado']").get_attribute("data-level") == "amber"
    page.click("button[data-key='estado']")
    assert page.locator("dialog#estado [data-row='sdks']").get_attribute("data-fresh") == "false"
    assert page.locator(".ficha article.it").count() >= 5
    assert errors == []


def test_the_radio_waits_for_a_press(browser, base_url):
    page, _ = open_page(browser, base_url)
    assert page.locator("[data-led='directo']").get_attribute("data-level") == "off"
    assert page.evaluate("[...document.querySelectorAll('audio')].every(a => a.paused)")


@pytest.mark.parametrize("size", [(412, 915), (884, 1104), (1440, 900)])
def test_no_sideways_scroll(browser, base_url, size):
    page, _ = open_page(browser, base_url, *size)
    for value in ("hoy", "leer", "radio", "radar", "agenda"):
        page.click(f"[data-knob='entrada'] button[data-value='{value}']")
        assert page.evaluate("document.documentElement.scrollWidth") <= size[0], value


def test_on_the_folded_fold_the_volume_sits_with_the_radio(browser, base_url):
    page, _ = open_page(browser, base_url, 412, 915)
    assert page.locator(".tuner [data-knob='volumen']").count() == 1
    page, _ = open_page(browser, base_url, 1440, 900)
    assert page.locator(".previo [data-knob='volumen']").count() == 1


# --- F2: Leer and Radio ---

def test_leer_shows_one_sheet_per_tab_with_at_most_ten_headlines(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='leer']")
    sheets = page.locator(".lectura")
    assert sheets.count() == 11  # Alemania, Berlín, 6 news tabs and 3 work tabs
    counts = sheets.evaluate_all("els => els.map(e => e.querySelectorAll('article.it').length)")
    assert max(counts) <= 10 and sum(counts) >= 60


def test_leer_follows_the_titulares_knob(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='leer']")
    page.click("[data-knob='titulares'] button[data-value='espana']")
    assert page.locator("#app").get_attribute("data-entrada") == "leer"
    assert page.locator(".lectura").evaluate_all("els => els.map(e => e.dataset.tab)") == ["espana", "politica-es", "madrid"]


def test_radio_lists_every_station_on_the_dial_and_in_the_sheet(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='radio']")
    assert page.locator(".emisoras button.station").count() == 28
    assert page.locator(".dialwin .tick").count() == 28
    assert page.locator(".dialwin").is_visible()


def test_turning_sintonia_moves_the_dial_without_playing(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='radio']")
    knob = page.locator("[role='slider'][data-knob='sintonia']")
    knob.focus()
    page.keyboard.press("End")
    last = page.locator(".emisoras button.station").last
    assert last.get_attribute("aria-current") == "true"
    pointer = page.locator(".dialwin .pointer").evaluate("e => parseFloat(e.style.left)")
    assert pointer > 90
    assert page.locator("[data-led='directo']").first.get_attribute("data-level") == "off"


def test_on_the_phone_the_tuner_comes_before_the_station_list(browser, base_url):
    page, _ = open_page(browser, base_url, 412, 915)
    page.click("[data-knob='entrada'] button[data-value='radio']")
    tuner_y = page.locator(".tuner").bounding_box()["y"]
    list_y = page.locator(".emisoras").bounding_box()["y"]
    assert tuner_y < list_y


def test_leer_has_an_index_that_jumps_to_each_sheet(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='leer']")
    entries = page.locator(".indice button")
    assert entries.count() == page.locator(".lectura").count()
    entries.nth(5).click()
    assert page.locator("#app").get_attribute("data-entrada") == "leer"


# --- F3: Radar and Agenda ---

def test_radar_shows_the_radar_page_and_every_market(browser, base_url):
    page, _ = open_page(browser, base_url)
    assert page.locator("iframe").count() == 0  # the radar only loads when you go there
    page.click("[data-knob='entrada'] button[data-value='radar']")
    frame = page.locator(".monitor iframe")
    assert frame.get_attribute("src") == "https://pauquevedo.github.io/cfo-app-html5/"
    assert page.locator(".mercados tbody tr").count() == 4
    assert page.locator("[data-meter]").first.is_visible()


def test_agenda_shows_the_clock_and_keeps_private_tabs_private(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("[data-knob='entrada'] button[data-value='agenda']")
    assert page.locator(".reloj .hora").inner_text().count(":") == 1
    assert page.locator(".agenda .privado").count() == 2
    assert page.locator(".agenda").inner_text().lower().count("mañana") >= 1  # labels are in capitals by CSS


# --- F4 ---

def test_old_data_says_so_on_the_sheet(browser, base_url):
    import json
    hoy = json.loads((ROOT / "data" / "hoy.json").read_text(encoding="utf-8"))
    hoy["generated"] = hoy["checked"] = "2020-01-01T05:00:00Z"
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, service_workers="block")
    page = ctx.new_page()
    page.route("**/data/hoy.json*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(hoy)))
    page.goto(base_url, wait_until="networkidle")
    page.wait_for_selector("#app[data-ready='true']")
    assert page.locator(".ficha .aviso").is_visible()
    assert page.locator("[data-led='datos']").get_attribute("data-level") == "amber"


def test_the_black_finish_is_remembered_without_a_flash(browser, base_url):
    page, _ = open_page(browser, base_url)
    page.click("button[data-key='noche']")
    page.reload(wait_until="domcontentloaded")
    assert page.evaluate("document.documentElement.dataset.acabado") == "negro"
