from datetime import datetime, timedelta, timezone

from pipeline.model import Item, ModuleConfig, Source
from pipeline.rank import keyword_hits, select

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)


def mk(src, n, hours_ago, title=None, text=""):
    title = title or f"{src}{n}alpha {src}{n}beta {src}{n}gamma"
    slug = "-".join(title.lower().split())
    return Item(title=title, url=f"https://{src}.test/{slug}", source_id=src, source=src.upper(),
                published=NOW - timedelta(hours=hours_ago), match_text=text or title)


def cfg(**kw):
    sources = kw.pop("sources", tuple(Source(id=s, name=s.upper(), url=f"https://{s}.test/feed") for s in "abcdef"))
    return ModuleConfig(id="t", title="T", sources=sources, **kw)


def everything(hl, rest):
    return hl + rest


def test_highlights_come_from_three_different_sources():
    items = [mk("a", 1, 0.5), mk("a", 2, 1), mk("a", 3, 1.5), mk("a", 4, 2), mk("b", 1, 5), mk("c", 1, 6)]
    hl, _ = select(items, cfg(), NOW)
    assert len(hl) == 3
    assert {i.source_id for i in hl} == {"a", "b", "c"}


def test_no_source_gets_more_than_its_cap():
    items = [mk("a", n, n * 0.1) for n in range(1, 11)] + [mk("b", n, n * 0.1) for n in range(1, 6)]
    hl, rest = select(items, cfg(), NOW)
    got = everything(hl, rest)
    assert sum(i.source_id == "a" for i in got) == 3
    assert sum(i.source_id == "b" for i in got) == 3
    assert len(got) == 6


def test_tab_shows_three_highlights_and_seven_more_at_most():
    items = [mk(s, n, n) for s in "abcdef" for n in range(1, 4)]
    hl, rest = select(items, cfg(), NOW)
    assert (len(hl), len(rest)) == (3, 7)


def test_old_items_stay_out_when_there_is_enough_fresh_news():
    fresh = [mk(s, 1, 2) for s in "abcdef"] + [mk(s, 2, 3) for s in "abcd"]
    old = mk("e", 9, 100)
    hl, rest = select(fresh + [old], cfg(), NOW)
    assert old not in everything(hl, rest)


def test_window_widens_to_a_week_when_news_is_scarce_but_never_further():
    few = [mk("a", 1, 2), mk("b", 1, 3)]
    older, ancient = mk("c", 1, 100), mk("d", 1, 200)
    hl, rest = select(few + [older, ancient], cfg(), NOW)
    assert {i.source_id for i in everything(hl, rest)} == {"a", "b", "c"}


def test_window_widens_when_the_per_source_cap_leaves_too_few_headlines():
    # 11 fresh stories but only from two sources: the cap of 3 each would leave 6 on screen
    fresh = [mk("a", n, n) for n in range(1, 7)] + [mk("b", n, n) for n in range(1, 6)]
    older = [mk("c", n, 100 + n) for n in range(1, 4)] + [mk("d", n, 100 + n) for n in range(1, 4)]
    hl, rest = select(fresh + older, cfg(), NOW)
    assert len(everything(hl, rest)) == 10


def test_filtered_source_only_passes_items_that_match_a_keyword():
    srcs = (Source(id="a", name="A", url="https://a.test/f"),
            Source(id="w", name="W", url="https://w.test/f", filter=True))
    c = cfg(sources=srcs, filter_keywords=("ctv", "programmatic"))
    items = [mk("w", 1, 1, title="Cable news ratings fall"),
             mk("w", 2, 1, title="CTV ad spend rises"),
             mk("w", 3, 1, title="Quarterly results", text="Quarterly results driven by programmatic growth"),
             mk("a", 1, 1, title="Rival network reshuffles anchors")]
    hl, rest = select(items, c, NOW)
    titles = {i.title for i in everything(hl, rest)}
    assert "Cable news ratings fall" not in titles
    assert {"CTV ad spend rises", "Quarterly results", "Rival network reshuffles anchors"} <= titles


def test_boost_keywords_lift_an_item_above_an_equal_one():
    items = [mk("a", 1, 2, title="Plain market update today"), mk("b", 1, 2, title="CTV measurement deal signed")]
    hl, _ = select(items, cfg(boost_keywords=("ctv",)), NOW)
    assert hl[0].title == "CTV measurement deal signed"


def test_same_story_from_two_sources_is_shown_once_with_the_other_source_noted():
    srcs = (Source(id="adx", name="AdExchanger", url="https://adx.test/f", weight=1.0),
            Source(id="vw", name="VideoWeek", url="https://vw.test/f", weight=0.9))
    items = [mk("vw", 1, 1, title="Magnite acquires Yospace for programmatic live sports ads"),
             mk("adx", 1, 2, title="Magnite Buys Yospace To Bring Programmatic Ads To Live Sports")]
    hl, rest = select(items, cfg(sources=srcs), NOW)
    [only] = everything(hl, rest)
    assert only.source_id == "adx"
    assert only.also == ["VW"]


def test_same_link_from_two_sources_is_shown_once():
    a = mk("a", 1, 1, title="Totally different wording here")
    b = mk("b", 1, 2, title="Another headline entirely")
    b.url = a.url + "?utm_source=rss"
    hl, rest = select([a, b], cfg(), NOW)
    assert len(everything(hl, rest)) == 1


def test_similar_headlines_from_the_same_source_stay_separate():
    items = [mk("a", 1, 1, title="Google ad revenue rises sharply"), mk("a", 2, 2, title="Google ad revenue rises sharply again")]
    hl, rest = select(items, cfg(), NOW)
    assert len(everything(hl, rest)) == 2


def test_different_companies_with_similar_wording_are_not_merged():
    items = [mk("a", 1, 1, title="Google ad revenue rises"), mk("b", 1, 1, title="Amazon ad revenue rises")]
    hl, rest = select(items, cfg(), NOW)
    assert len(everything(hl, rest)) == 2


def test_rest_is_newest_first_and_highlights_best_first():
    items = [mk(s, 1, h) for s, h in zip("abcdef", [1, 2, 3, 4, 5, 6])] + [mk(s, 2, h) for s, h in zip("abcd", [7, 8, 9, 10])]
    hl, rest = select(items, cfg(), NOW)
    assert [i.published for i in rest] == sorted((i.published for i in rest), reverse=True)
    assert [i.published for i in hl] == sorted((i.published for i in hl), reverse=True)


def test_keywords_match_whole_words_only_and_ignore_case():
    assert keyword_hits("roads and dspace", ("ads", "dsp")) == 0
    assert keyword_hits("CTV ads, In-App and more", ("ctv", "in-app", "ads")) == 3
    assert keyword_hits("Publicidad programática en España", ("programática",)) == 1
