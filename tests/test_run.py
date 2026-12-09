import json
from datetime import datetime, timezone

import pytest

import pipeline.run as run_mod
from pipeline.feeds import FetchError
from pipeline.run import run_tab

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)
FEED = (b'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title><item><title>Fresh headline here</title>'
        b'<link>https://s.test/1</link><pubDate>Tue, 08 Dec 2026 21:00:00 GMT</pubDate></item></channel></rss>')


def make_root(tmp_path, tabs):
    (tmp_path / "tabs.json").write_text(json.dumps({"schema_version": "1.0", "tabs": tabs}), encoding="utf-8")
    return tmp_path


def news_root(tmp_path):
    root = make_root(tmp_path, [{"id": "adtech", "name": "AdTech", "icon": "•", "order": 1, "visibility": "public", "kind": "news"},
                                {"id": "calendario", "name": "Calendario", "icon": "•", "order": 2, "visibility": "private",
                                 "kind": "soon", "phase": "F3"}])
    mod = root / "modules" / "adtech"
    mod.mkdir(parents=True)
    (mod / "sources.yaml").write_text("id: adtech\ntitle: AdTech\nsources:\n  - id: s\n    name: S\n    url: https://s.test/feed\n",
                                      encoding="utf-8")
    return root


def ok_fetch(url):
    return FEED


def failing_fetch(url):
    raise FetchError("timeout")


def test_news_tab_is_written_as_json(tmp_path):
    root = news_root(tmp_path)
    path = run_tab("adtech", root=root, out_dir=tmp_path / "out", now=NOW, fetch=ok_fetch)
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "adtech.json"
    assert doc["status"] == "ok"
    assert doc["highlights"][0]["title"] == "Fresh headline here"


def test_previous_data_survives_when_every_source_fails(tmp_path):
    root = news_root(tmp_path)
    (root / "data").mkdir()
    prev = {"schema_version": "1.0", "tab": "adtech", "generated": "2026-12-08T05:00:00Z", "status": "ok",
            "highlights": [{"id": "old"}], "items": [], "sources": [], "summary": None}
    (root / "data" / "adtech.json").write_text(json.dumps(prev), encoding="utf-8")
    doc = json.loads(run_tab("adtech", root=root, out_dir=tmp_path / "out", now=NOW, fetch=failing_fetch).read_text())
    assert doc["status"] == "stale"
    assert doc["highlights"] == [{"id": "old"}]


def test_a_data_tab_runs_its_own_script(tmp_path):
    root = make_root(tmp_path, [{"id": "hoy", "name": "Hoy", "icon": "•", "order": 1, "visibility": "public", "kind": "data"}])
    mod = root / "modules" / "hoy"
    mod.mkdir(parents=True)
    (mod / "build.py").write_text(
        "def build(tab, now, root):\n"
        "    return {'schema_version': '1.0', 'tab': tab['id'], 'generated': now.isoformat(), 'status': 'ok'}\n",
        encoding="utf-8")
    doc = json.loads(run_tab("hoy", root=root, out_dir=tmp_path / "out", now=NOW, fetch=ok_fetch).read_text())
    assert (doc["tab"], doc["status"]) == ("hoy", "ok")


def test_private_tabs_are_never_built(tmp_path):
    with pytest.raises(ValueError, match="privada"):
        run_tab("calendario", root=news_root(tmp_path), out_dir=tmp_path / "out", now=NOW, fetch=ok_fetch)


def test_only_tabs_marked_exactly_public_are_built(tmp_path):
    root = news_root(tmp_path)
    tabs = json.loads((root / "tabs.json").read_text())
    tabs["tabs"][0]["visibility"] = "Private"
    (root / "tabs.json").write_text(json.dumps(tabs), encoding="utf-8")
    with pytest.raises(ValueError, match="pública"):
        run_tab("adtech", root=root, out_dir=tmp_path / "out", now=NOW, fetch=ok_fetch)
    assert not (tmp_path / "out" / "adtech.json").exists()


def test_unknown_tabs_are_refused(tmp_path):
    with pytest.raises(ValueError, match="no existe"):
        run_tab("nope", root=news_root(tmp_path), out_dir=tmp_path / "out", now=NOW, fetch=ok_fetch)


def test_cli_builds_one_tab(tmp_path, monkeypatch, capsys):
    root = news_root(tmp_path)
    monkeypatch.setattr(run_mod, "default_fetch", ok_fetch)
    assert run_mod.main(["--tab", "adtech", "--root", str(root), "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "adtech.json").exists()
    assert "adtech" in capsys.readouterr().out


def test_data_tabs_that_accept_fetch_get_the_runner_download_function(tmp_path):
    root = make_root(tmp_path, [{"id": "hoy", "name": "Hoy", "icon": "•", "order": 1, "visibility": "public", "kind": "data"}])
    mod = root / "modules" / "hoy"
    mod.mkdir(parents=True)
    (mod / "build.py").write_text(
        "def build(tab, now, root, fetch=None):\n"
        "    return {'schema_version': '1.0', 'tab': tab['id'], 'status': 'ok', 'got': fetch('https://x.test').decode()}\n",
        encoding="utf-8")
    doc = json.loads(run_tab("hoy", root=root, out_dir=tmp_path / "out", now=NOW, fetch=lambda url: b"from-runner").read_text())
    assert doc["got"] == "from-runner"


def test_a_broken_tab_config_fails_with_a_plain_message(tmp_path, capsys):
    root = make_root(tmp_path, [{"id": "radio", "name": "Radio", "icon": "•", "order": 1, "visibility": "public", "kind": "data"}])
    mod = root / "modules" / "radio"
    mod.mkdir(parents=True)
    (mod / "build.py").write_text("def build(tab, now, root):\n    raise ValueError('stations.config.json: falta una coma en la línea 7')\n",
                                  encoding="utf-8")
    assert run_mod.main(["--tab", "radio", "--root", str(root), "--out", str(tmp_path / "out")]) == 1
    assert "::error title=radio::stations.config.json: falta una coma en la línea 7" in capsys.readouterr().out
