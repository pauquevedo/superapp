"""Screenshots of the SA-5000 page for a visual review (local only; needs Playwright and Chrome).

    python3 tools/sa5000_shots.py OUT_DIR [entrada ...]

Serves the repo, opens /sa5000/ at 1440x900 (PC), 884x1104 (Fold open) and 412x915 (Fold folded), in the silver and
the black finish, and writes one full-page PNG per size, finish and destination (default: hoy). It also prints
whether the page scrolls sideways, which it never should.
"""
import functools
import http.server
import shutil
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIZES = {"pc": (1440, 900), "fold-abierto": (884, 1104), "fold-plegado": (412, 915)}


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main(argv):
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    entradas = argv[1:] or ["hoy"]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/sa5000/"
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        for size, (w, h) in SIZES.items():
            for finish in ("plata", "negro"):
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(url, wait_until="networkidle")
                page.wait_for_selector("#app[data-ready='true']")
                if finish == "negro":
                    page.click("button[data-key='noche']")
                for entrada in entradas:
                    page.click(f"[data-knob='entrada'] button[data-value='{entrada}']")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(1100)  # needles and knobs settle
                    wide = page.evaluate("document.documentElement.scrollWidth")
                    path = out / f"{entrada}-{size}-{finish}.png"
                    page.screenshot(path=str(path), full_page=True)
                    print(f"{path.name}: {'OK' if wide <= w else f'SE SALE {wide} > {w}'}")
                ctx.close()
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    main(sys.argv[1:])
