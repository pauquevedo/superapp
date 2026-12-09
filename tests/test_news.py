import re
from datetime import datetime, timezone

import pytest

from pipeline.feeds import FetchError
from pipeline.model import ModuleConfig, Source
from pipeline.news import build_news_doc, load_module_config, merge_with_previous

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)
SRC_A = Source(id="a", name="A", url="https://a.test/feed", home="https://a.test/")
SRC_B = Source(id="b", name="B", url="https://b.test/feed", home="https://b.test/")
CFG = ModuleConfig(id="adtech", title="AdTech", sources=(SRC_A, SRC_B))


def rss(*entries):
    body = "".join(f"<item><title>{t}</title><link>{l}</link><pubDate>{d}</pubDate></item>" for t, l, d in entries)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'.encode()


A_FEED = rss(("Alpha headline about auctions", "https://a.test/1", "Tue, 08 Dec 2026 21:00:00 GMT"))
B_FEED = rss(("Beta headline about streaming", "https://b.test/1", "Tue, 08 Dec 2026 22:00:00 GMT"))


def fetcher(table):
    def fetch(url):
        value = table[url]
        if isinstance(value, Exception):
            raise value
        return value
    return fetch


def test_doc_lists_headlines_and_the_state_of_each_source():
    doc = build_news_doc(CFG, NOW, fetcher({SRC_A.url: A_FEED, SRC_B.url: B_FEED}))
    assert doc["schema_version"] == "1.0"
    assert (doc["tab"], doc["title"]) == ("adtech", "AdTech")
    assert doc["generated"] == doc["checked"] == "2026-12-09T06:00:00Z"
    assert doc["status"] == "ok"
    assert [(s["id"], s["status"], s["items"]) for s in doc["sources"]] == [("a", "ok", 1), ("b", "ok", 1)]
    assert doc["sources"][0]["home"] == "https://a.test/"
    assert doc["sources"][1]["newest"] == "2026-12-08T22:00:00Z"
    assert len(doc["highlights"]) + len(doc["items"]) == 2
    assert doc["summary"] is None


def test_published_items_carry_only_public_fields():
    doc = build_news_doc(CFG, NOW, fetcher({SRC_A.url: A_FEED, SRC_B.url: B_FEED}))
    item = (doc["highlights"] + doc["items"])[0]
    assert set(item) == {"id", "title", "url", "source", "source_id", "published", "also"}
    assert re.fullmatch(r"[0-9a-f]{12}", item["id"])
    assert item["published"].endswith("Z")


def test_a_failing_source_marks_the_tab_partial_and_keeps_the_rest():
    doc = build_news_doc(CFG, NOW, fetcher({SRC_A.url: A_FEED, SRC_B.url: FetchError("HTTP 403")}))
    assert doc["status"] == "partial"
    b = doc["sources"][1]
    assert (b["status"], b["items"], b["error"]) == ("error", 0, "HTTP 403")
    assert [i["source_id"] for i in doc["highlights"] + doc["items"]] == ["a"]


def test_a_source_that_returns_no_headlines_is_reported_empty():
    doc = build_news_doc(CFG, NOW, fetcher({SRC_A.url: A_FEED, SRC_B.url: b"<html>blocked</html>"}))
    assert doc["sources"][1]["status"] == "empty"
    assert doc["status"] == "partial"


def test_every_source_failing_gives_an_error_doc_without_headlines():
    doc = build_news_doc(CFG, NOW, fetcher({SRC_A.url: FetchError("timeout"), SRC_B.url: RuntimeError("boom")}))
    assert doc["status"] == "error"
    assert doc["highlights"] == doc["items"] == []
    assert doc["sources"][1]["error"] == "RuntimeError: boom"


def test_previous_headlines_survive_a_run_where_everything_failed():
    prev = {"schema_version": "1.0", "tab": "adtech", "generated": "2026-12-08T05:40:00Z", "checked": "2026-12-08T05:40:00Z",
            "status": "ok", "highlights": [{"id": "x"}], "items": [{"id": "y"}], "sources": [], "summary": None}
    new = build_news_doc(CFG, NOW, fetcher({SRC_A.url: FetchError("timeout"), SRC_B.url: FetchError("timeout")}))
    out = merge_with_previous(new, prev)
    assert out["highlights"] == [{"id": "x"}] and out["items"] == [{"id": "y"}]
    assert out["status"] == "stale"
    assert out["generated"] == "2026-12-08T05:40:00Z"
    assert out["checked"] == "2026-12-09T06:00:00Z"
    assert out["sources"] == new["sources"]


def test_fresh_headlines_replace_previous_ones():
    prev = {"generated": "2026-12-08T05:40:00Z", "highlights": [{"id": "x"}], "items": []}
    new = build_news_doc(CFG, NOW, fetcher({SRC_A.url: A_FEED, SRC_B.url: B_FEED}))
    assert merge_with_previous(new, prev) == new
    assert merge_with_previous(new, None) == new


SOURCES_YAML = """
id: adtech
title: AdTech
description: Programática, móvil y CTV
max_items: 10
boost_keywords: [ctv]
filter_keywords: [programmatic]
sources:
  - id: adexchanger
    name: AdExchanger
    url: https://www.adexchanger.com/feed/
    home: https://www.adexchanger.com/
  - id: adweek
    name: Adweek
    url: https://www.adweek.com/feed/
    home: https://www.adweek.com/
    weight: 0.6
    filter: true
"""


def test_module_config_is_read_from_yaml(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML, encoding="utf-8")
    cfg = load_module_config(path)
    assert (cfg.id, cfg.title, cfg.max_items, cfg.highlights) == ("adtech", "AdTech", 10, 3)
    assert cfg.boost_keywords == ("ctv",)
    assert [s.id for s in cfg.sources] == ["adexchanger", "adweek"]
    assert cfg.sources[1].filter is True and cfg.sources[1].weight == 0.6
    assert cfg.sources[0].filter is False and cfg.sources[0].weight == 1.0


def test_module_config_refuses_feeds_that_are_not_https(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML.replace("https://www.adweek.com/feed/", "http://www.adweek.com/feed/"), encoding="utf-8")
    with pytest.raises(ValueError, match="https"):
        load_module_config(path)


def test_module_config_refuses_repeated_source_ids(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML.replace("id: adweek", "id: adexchanger"), encoding="utf-8")
    with pytest.raises(ValueError, match="adexchanger"):
        load_module_config(path)


def test_module_config_never_allows_more_than_ten_headlines(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML.replace("max_items: 10", "max_items: 25"), encoding="utf-8")
    with pytest.raises(ValueError, match="10"):
        load_module_config(path)


def test_module_config_never_allows_more_highlights_than_headlines(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML.replace("max_items: 10", "max_items: 10\nhighlights: 12"), encoding="utf-8")
    with pytest.raises(ValueError, match="highlights"):
        load_module_config(path)


def test_module_config_refuses_weights_outside_zero_to_one(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SOURCES_YAML.replace("weight: 0.6", "weight: 3"), encoding="utf-8")
    with pytest.raises(ValueError, match="weight"):
        load_module_config(path)
