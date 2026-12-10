import json
from pathlib import Path

from pipeline.news import load_module_config
from pipeline.registry import build_list, load_tabs, main, stale_today, validate

ROOT = Path(__file__).resolve().parents[1]
AGREED_ORDER = ["hoy", "radio", "finanzas", "politica-es", "politica-de", "deporte", "cerca",
                "madrid", "espana", "adtech", "gaming-pro", "sdks", "entravision", "moloco", "applovin", "costes",
                "xataka", "ign", "nintendo", "pc", "playstation", "xbox", "juegos-moviles"]
F1_NEWS_TABS = ["politica-es", "politica-de", "deporte", "cerca", "madrid", "espana", "adtech", "gaming-pro", "sdks", "entravision", "moloco", "applovin",
                "xataka", "ign", "nintendo", "pc", "playstation", "xbox", "juegos-moviles"]
DAILY_TABS = ["hoy"] + F1_NEWS_TABS
ALL_DATA_TABS = ["hoy", "radio"] + F1_NEWS_TABS


def tab(id, kind="soon", order=1, visibility="public", **extra):
    base = {"id": id, "name": id.title(), "icon": "•", "order": order, "visibility": visibility, "kind": kind}
    if kind == "soon":
        base["phase"] = "F1"
    base.update(extra)
    return base


def write_root(tmp_path, tabs, modules=()):
    (tmp_path / "tabs.json").write_text(json.dumps({"schema_version": "1.0", "tabs": tabs}), encoding="utf-8")
    for mod in modules:
        d = tmp_path / "modules" / mod
        d.mkdir(parents=True)
        (d / "sources.yaml").write_text(f"id: {mod}\ntitle: X\nsources:\n  - id: s\n    name: S\n    url: https://s.test/f\n",
                                        encoding="utf-8")
    return tmp_path


def errors_for(tmp_path, tabs, modules=()):
    root = write_root(tmp_path, tabs, modules)
    return validate(load_tabs(root / "tabs.json"), root)


# --- the real registry in this repo ---

def test_repo_registry_is_valid():
    assert validate(load_tabs(ROOT / "tabs.json"), ROOT) == []


def test_repo_registry_has_the_agreed_tabs_in_order():
    assert [t["id"] for t in load_tabs(ROOT / "tabs.json")] == AGREED_ORDER


def test_nearby_is_public_and_there_is_no_calendar():
    # F3 (10 dic 2026): Cerca de mí only has Berlin and Potsdam culture, so Pau made it public; he dropped the Calendar
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    assert tabs["cerca"]["visibility"] == "public" and tabs["cerca"]["kind"] == "news"
    assert "calendario" not in tabs


def test_finance_tab_points_at_the_radar():
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    assert tabs["finanzas"]["kind"] == "external"
    assert "cfo-app-html5" in tabs["finanzas"]["url"]
    assert tabs["finanzas"]["embed_url"] == "https://pauquevedo.github.io/cfo-app-html5/"  # the radar, inside the tab


def test_costs_tab_is_a_private_link_to_cost_monitor():
    # 10 dic 2026: Cost Monitor is a private claude.ai artifact, so the tab only opens it in Pau's session, no iframe
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    c = tabs["costes"]
    assert c["group"] == "finanzas" and c["kind"] == "external" and c["visibility"] == "private"
    assert c["url"].startswith("https://claude.ai/artifact/") and not c.get("embed_url")


def test_every_module_config_in_the_repo_loads():
    paths = sorted((ROOT / "modules").glob("*/sources.yaml"))
    assert paths
    for path in paths:
        cfg = load_module_config(path)
        assert cfg.id == path.parent.name
        assert cfg.sources


# --- rules ---

def test_tabs_are_returned_sorted_by_order(tmp_path):
    root = write_root(tmp_path, [tab("b", order=2), tab("a", order=1)])
    assert [t["id"] for t in load_tabs(root / "tabs.json")] == ["a", "b"]


def test_a_private_tab_can_never_publish_data(tmp_path):
    errs = errors_for(tmp_path, [tab("calendario", kind="news", visibility="private")], modules=["calendario"])
    assert any("privada" in e for e in errs)


def test_a_news_tab_needs_its_sources_file(tmp_path):
    errs = errors_for(tmp_path, [tab("adtech", kind="news")])
    assert any("modules/adtech/sources.yaml" in e for e in errs)


def test_a_data_tab_needs_its_own_script(tmp_path):
    errs = errors_for(tmp_path, [tab("hoy", kind="data")])
    assert any("modules/hoy/build.py" in e for e in errs)


def test_repeated_ids_and_orders_are_errors(tmp_path):
    errs = errors_for(tmp_path, [tab("a", order=1), tab("a", order=1)])
    assert any("id repetido" in e for e in errs)
    assert any("order repetido" in e for e in errs)


def test_external_tab_needs_an_https_link(tmp_path):
    errs = errors_for(tmp_path, [tab("finanzas", kind="external", url="http://x.test")])
    assert any("https" in e for e in errs)


def test_unknown_kind_and_missing_fields_are_errors(tmp_path):
    errs = errors_for(tmp_path, [{"id": "x", "order": 1, "kind": "magic", "visibility": "public"}])
    assert any("kind" in e for e in errs)
    assert any("name" in e for e in errs)
    assert any("icon" in e for e in errs)


def test_soon_tab_says_which_phase(tmp_path):
    t = tab("politica")
    del t["phase"]
    assert any("phase" in e for e in errors_for(tmp_path, [t]))


def test_build_list_has_only_public_tabs_with_published_data(tmp_path):
    root = write_root(tmp_path, [tab("adtech", kind="news", order=3), tab("politica", order=1),
                                 tab("finanzas", kind="external", order=2, url="https://x.test")], modules=["adtech"])
    assert build_list(load_tabs(root / "tabs.json")) == ["adtech"]


def test_cli_prints_the_build_list_as_json(capsys):
    assert main(["build-list", "--root", str(ROOT)]) == 0
    assert json.loads(capsys.readouterr().out) == ALL_DATA_TABS


def test_cli_build_list_for_the_daily_run_leaves_out_weekly_tabs(capsys):
    assert main(["build-list", "--for", "daily", "--root", str(ROOT)]) == 0
    assert json.loads(capsys.readouterr().out) == DAILY_TABS


def test_radio_is_a_public_weekly_data_tab_right_after_hoy():
    tabs = load_tabs(ROOT / "tabs.json")
    radio = tabs[1]
    assert (radio["id"], radio["name"], radio["icon"]) == ("radio", "Radio", "📻")
    assert (radio["kind"], radio["visibility"], radio["refresh"]) == ("data", "public", "weekly")


def test_refresh_must_be_daily_or_weekly(tmp_path):
    errs = errors_for(tmp_path, [tab("a", kind="external", url="https://x.test", refresh="monthly")])
    assert any("refresh" in e for e in errs)


def test_weekly_tabs_are_still_published(tmp_path):
    root = write_root(tmp_path, [tab("radio", kind="news", refresh="weekly")], modules=["radio"])
    assert build_list(load_tabs(root / "tabs.json")) == ["radio"]
    assert build_list(load_tabs(root / "tabs.json"), when="daily") == []


def test_f1_news_tabs_are_live():
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    for tid in F1_NEWS_TABS:
        assert tabs[tid]["kind"] == "news", tid
        assert tabs[tid]["visibility"] == "public", tid


def test_every_daily_tab_ships_with_data_so_the_site_is_never_empty_after_a_merge():
    # A push to main publishes but does not fetch feeds, so data/<id>.json has to be in the repo already.
    missing = [tid for tid in build_list(load_tabs(ROOT / "tabs.json")) if not (ROOT / "data" / f"{tid}.json").is_file()]
    assert missing == []


def test_cli_check_fails_on_an_invalid_registry(tmp_path, capsys):
    root = write_root(tmp_path, [tab("a", order=1), tab("a", order=1)])
    assert main(["check", "--root", str(root)]) == 1
    assert "id repetido" in capsys.readouterr().out


def test_hoy_is_a_public_data_tab_with_its_build_script():
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    assert (tabs["hoy"]["kind"], tabs["hoy"]["visibility"]) == ("data", "public")
    assert (ROOT / "modules" / "hoy" / "build.py").is_file()


def _radio_root(tmp_path, checked=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    root = write_root(tmp_path, [tab("radio", kind="news", refresh="weekly")], modules=["radio"])
    if checked:
        (root / "data").mkdir(exist_ok=True)
        (root / "data" / "radio.json").write_text(json.dumps({"checked": checked}), encoding="utf-8")
    return root


def test_a_weekly_tab_joins_the_daily_run_when_its_last_check_is_over_six_days_old(tmp_path):
    from datetime import datetime, timezone
    now = datetime(2026, 12, 17, 4, 37, tzinfo=timezone.utc)
    stale = _radio_root(tmp_path / "a", checked="2026-12-10T04:37:00Z")
    fresh = _radio_root(tmp_path / "b", checked="2026-12-15T04:37:00Z")
    missing = _radio_root(tmp_path / "c")
    assert build_list(load_tabs(stale / "tabs.json"), when="daily", root=stale, now=now) == ["radio"]
    assert build_list(load_tabs(fresh / "tabs.json"), when="daily", root=fresh, now=now) == []
    assert build_list(load_tabs(missing / "tabs.json"), when="daily", root=missing, now=now) == ["radio"]


AGREED_GROUPS = {"hoy": ["hoy"], "radio": ["radio"], "finanzas": ["finanzas", "costes"],
                 "noticias": ["politica-es", "politica-de", "espana", "madrid", "deporte"],
                 "juegos": ["xataka", "ign", "nintendo", "pc", "playstation", "xbox", "juegos-moviles"],
                 "trabajo": ["adtech", "gaming-pro", "sdks", "entravision", "moloco", "applovin"], "personal": ["cerca"]}


def test_every_tab_sits_in_one_of_the_agreed_sections():
    from pipeline.registry import load_groups
    groups = load_groups(ROOT / "tabs.json")
    assert [g["id"] for g in groups] == list(AGREED_GROUPS)
    tabs = load_tabs(ROOT / "tabs.json")
    got = {g["id"]: [t["id"] for t in tabs if t["group"] == g["id"]] for g in groups}
    assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in AGREED_GROUPS.items()}


def test_a_tab_in_an_unknown_section_is_an_error(tmp_path):
    (tmp_path / "tabs.json").write_text(json.dumps({"schema_version": "1.0", "groups": [{"id": "hoy", "name": "Hoy", "color": "#2F6FA8"}],
                                                     "tabs": [tab("a", group="nope")]}), encoding="utf-8")
    assert any("group" in e for e in validate(load_tabs(tmp_path / "tabs.json"), tmp_path))


# --- GitHub sometimes skips a scheduled run: the morning has several tries and only the first one builds ---

def _data(root, tab_id, checked):
    d = Path(root) / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{tab_id}.json").write_text(json.dumps({"tab": tab_id, "generated": checked, "checked": checked}),
                                      encoding="utf-8")


def test_stale_today_keeps_only_the_tabs_not_built_today_in_berlin(tmp_path):
    from datetime import datetime, timezone
    _data(tmp_path, "hoy", "2026-12-10T03:44:00Z")
    _data(tmp_path, "adtech", "2026-12-09T20:03:25Z")
    now = datetime(2026, 12, 10, 4, 37, tzinfo=timezone.utc)
    assert stale_today(["hoy", "adtech"], tmp_path, now) == ["adtech"]


def test_berlin_midnight_decides_what_counts_as_today(tmp_path):
    from datetime import datetime, timezone
    now = datetime(2026, 12, 10, 4, 37, tzinfo=timezone.utc)
    _data(tmp_path, "hoy", "2026-12-09T23:30:00Z")  # 00:30 on 10 Dec in Berlin
    assert stale_today(["hoy"], tmp_path, now) == []
    _data(tmp_path, "hoy", "2026-12-09T22:30:00Z")  # 23:30 on 9 Dec in Berlin
    assert stale_today(["hoy"], tmp_path, now) == ["hoy"]


def test_summer_time_moves_berlin_midnight(tmp_path):
    from datetime import datetime, timezone
    now = datetime(2026, 7, 10, 3, 41, tzinfo=timezone.utc)  # 05:41 in Berlin (UTC+2)
    _data(tmp_path, "hoy", "2026-07-09T22:30:00Z")  # 00:30 on 10 July in Berlin
    assert stale_today(["hoy"], tmp_path, now) == []


def test_missing_or_unreadable_data_counts_as_not_built(tmp_path):
    from datetime import datetime, timezone
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "hoy.json").write_text("{", encoding="utf-8")
    now = datetime(2026, 12, 10, 4, 37, tzinfo=timezone.utc)
    assert stale_today(["hoy", "adtech"], tmp_path, now) == ["hoy", "adtech"]


def test_cli_only_stale_leaves_out_tabs_already_built_today(tmp_path, capsys):
    from datetime import datetime, timezone
    root = write_root(tmp_path, [tab("adtech", kind="news", order=1), tab("sdks", kind="news", order=2)],
                      modules=["adtech", "sdks"])
    _data(root, "adtech", datetime.now(timezone.utc).isoformat())
    _data(root, "sdks", "2020-01-01T05:00:00Z")
    assert main(["build-list", "--for", "daily", "--only-stale", "--root", str(root)]) == 0
    assert json.loads(capsys.readouterr().out) == ["sdks"]
