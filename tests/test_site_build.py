from pathlib import Path
import json

from pipeline.site import build_site


def make_root(tmp_path):
    tabs = [{"id": "adtech", "name": "AdTech", "icon": "•", "order": 1, "visibility": "public", "kind": "news"},
            {"id": "calendario", "name": "Calendario", "icon": "•", "order": 2, "visibility": "private", "kind": "soon", "phase": "F3"},
            {"id": "politica", "name": "Política", "icon": "•", "order": 3, "visibility": "public", "kind": "soon", "phase": "F1"}]
    (tmp_path / "tabs.json").write_text(json.dumps({"schema_version": "1.0", "tabs": tabs}), encoding="utf-8")
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (tmp_path / "assets" / "fonts").mkdir(parents=True)
    (tmp_path / "assets" / "fonts" / "f.woff2").write_bytes(b"font")
    mod = tmp_path / "modules" / "adtech"
    mod.mkdir(parents=True)
    (mod / "sources.yaml").write_text("id: adtech\ntitle: AdTech\nsources:\n  - id: s\n    name: S\n    url: https://s.test/f\n",
                                      encoding="utf-8")
    (tmp_path / "data").mkdir()
    for name in ("adtech", "calendario", "politica", "old-tab"):
        (tmp_path / "data" / f"{name}.json").write_text("{}", encoding="utf-8")
    return tmp_path


def test_site_has_the_page_the_registry_and_the_fonts(tmp_path):
    out = build_site(make_root(tmp_path), tmp_path / "_site")
    assert (out / "index.html").is_file()
    assert (out / "tabs.json").is_file()
    assert (out / "assets" / "fonts" / "f.woff2").is_file()


def test_site_only_publishes_data_of_public_tabs_that_build_data(tmp_path):
    out = build_site(make_root(tmp_path), tmp_path / "_site")
    assert sorted(p.name for p in (out / "data").iterdir()) == ["adtech.json"]


def test_site_never_contains_pipeline_code_or_module_settings(tmp_path):
    out = build_site(make_root(tmp_path), tmp_path / "_site")
    assert not (out / "modules").exists()
    assert not (out / "pipeline").exists()


def test_the_site_ships_the_manifest_and_the_service_worker(tmp_path):
    from pipeline.site import build_site
    root = Path(__file__).resolve().parents[1]
    out = build_site(root, tmp_path / "_site")
    assert (out / "manifest.webmanifest").is_file() and (out / "sw.js").is_file()
    assert (out / "assets" / "icons" / "icon-192.png").is_file()


def test_site_ships_the_sa5000_page(tmp_path):
    root = make_root(tmp_path)
    (root / "sa5000").mkdir()
    (root / "sa5000" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    out = build_site(root, tmp_path / "_site")
    assert (out / "sa5000" / "index.html").is_file()


def test_the_real_sa5000_page_is_in_the_repo():
    assert (Path(__file__).resolve().parents[1] / "sa5000" / "index.html").is_file()


def test_the_old_sa5000_address_opens_the_main_app():
    # Pau retired the SA-5000 on 10 Dec 2026: its old address only sends him to the main app.
    page = (Path(__file__).resolve().parents[1] / "sa5000" / "index.html").read_text(encoding="utf-8")
    assert 'http-equiv="refresh" content="0; url=../"' in page
    assert 'location.replace("../")' in page
    assert "data-meter" not in page and "<style" not in page
