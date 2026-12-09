from datetime import datetime, timezone

import pytest

from pipeline.feeds import FetchError, clean_title, fetch_bytes, normalize_url, parse_feed, safe_url

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>X</title>
<item><title>Magnite Buys &lt;b&gt;Yospace&lt;/b&gt; &amp;amp; more</title>
<link>https://www.AdExchanger.com/a/?utm_source=rss&amp;utm_medium=rss&amp;p=7#comments</link>
<pubDate>Tue, 08 Dec 2026 21:15:00 +0000</pubDate>
<description>Long article text that must never be stored</description></item>
<item><title>No date</title><link>https://x.test/b</link></item>
<item><title>Bad link</title><link>javascript:alert(1)</link><pubDate>Tue, 08 Dec 2026 20:00:00 GMT</pubDate></item>
<item><title>   </title><link>https://x.test/c</link><pubDate>Tue, 08 Dec 2026 20:00:00 GMT</pubDate></item>
<item><title>From the future</title><link>https://x.test/d</link><pubDate>Fri, 11 Dec 2026 08:00:00 GMT</pubDate></item>
</channel></rss>"""

ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>T</title>
<entry><title type="html">Godot 4.8 RC 3</title><link rel="alternate" href="https://godotengine.org/article/rc3/"/>
<updated>2026-12-08T12:00:00Z</updated></entry></feed>"""


def test_rss_item_keeps_headline_link_and_time_only():
    items = parse_feed(RSS, source_id="adexchanger", source="AdExchanger", now=NOW)
    first = items[0]
    assert first.title == "Magnite Buys Yospace & more"
    assert first.url == "https://www.adexchanger.com/a/?p=7"
    assert first.published == datetime(2026, 12, 8, 21, 15, tzinfo=timezone.utc)
    assert (first.source_id, first.source) == ("adexchanger", "AdExchanger")
    assert "must never be stored" not in str(first.to_json())


def test_rss_drops_items_without_date_safe_link_or_title():
    titles = [i.title for i in parse_feed(RSS, source_id="s", source="S", now=NOW)]
    assert "No date" not in titles
    assert "Bad link" not in titles
    assert "" not in titles


def test_future_dates_are_clamped_to_now():
    items = {i.title: i for i in parse_feed(RSS, source_id="s", source="S", now=NOW)}
    assert items["From the future"].published == NOW


def test_summary_is_kept_in_memory_for_keyword_matching():
    first = parse_feed(RSS, source_id="s", source="S", now=NOW)[0]
    assert "must never be stored" in first.match_text


def test_atom_entry():
    [item] = parse_feed(ATOM, source_id="godot", source="Godot", now=NOW)
    assert item.title == "Godot 4.8 RC 3"
    assert item.url == "https://godotengine.org/article/rc3/"
    assert item.published == datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def test_html_page_instead_of_feed_gives_no_items():
    assert parse_feed(b"<html><body>Access denied</body></html>", source_id="s", source="S", now=NOW) == []


def test_clean_title_unescapes_twice_strips_tags_and_caps_length():
    assert clean_title("It&amp;#8217;s <i>here</i>\n  now") == "It’s here now"
    assert len(clean_title("a" * 500)) == 300
    assert clean_title("a" * 500).endswith("…")


def test_clean_title_never_leaves_markup_even_when_escaped_twice():
    assert clean_title("&amp;lt;b&amp;gt;Bold&amp;lt;/b&amp;gt; news") == "Bold news"
    assert "<" not in clean_title("Triple &amp;amp;lt;script&amp;amp;gt;alert(3)&amp;amp;lt;/script&amp;amp;gt; three")


def test_clean_title_keeps_real_comparison_signs():
    assert clean_title("Spend &lt; $5M as CPMs &gt; $10") == "Spend < $5M as CPMs > $10"
    assert clean_title("Spend < $5M as CPMs > $10") == "Spend < $5M as CPMs > $10"


def test_normalize_url_removes_tracking_and_fragment():
    url = "https://Example.com/x?utm_campaign=a&id=3&fbclid=z&gclid=q#top"
    assert normalize_url(url) == "https://example.com/x?id=3"


def test_safe_url_accepts_only_web_links():
    assert safe_url("https://a.test/x") == "https://a.test/x"
    assert safe_url("http://a.test/x") == "http://a.test/x"
    assert safe_url("javascript:alert(1)") is None
    assert safe_url("data:text/html,hi") is None
    assert safe_url("/relative/path") is None
    assert safe_url(None) is None


class _Resp:
    def __init__(self, status, chunks=(b"<rss/>",), on_chunk=None):
        self.status_code, self._chunks, self._on_chunk, self.closed = status, list(chunks), on_chunk, False

    def iter_content(self, chunk_size):
        for chunk in self._chunks:
            if self._on_chunk:
                self._on_chunk()
            yield chunk

    def close(self):
        self.closed = True


def test_fetch_bytes_returns_body_on_200():
    assert fetch_bytes("https://a.test/feed", get=lambda url, **kw: _Resp(200, [b"o", b"k"])) == b"ok"


def test_fetch_bytes_raises_readable_error_on_http_error():
    with pytest.raises(FetchError, match="HTTP 403"):
        fetch_bytes("https://a.test/feed", get=lambda url, **kw: _Resp(403))


def test_fetch_bytes_gives_up_on_a_feed_that_trickles_forever():
    clock = iter(range(0, 1000, 10))  # every chunk "takes" 10 seconds
    resp = _Resp(200, [b"x"] * 50)
    with pytest.raises(FetchError, match="tiempo"):
        fetch_bytes("https://a.test/feed", get=lambda url, **kw: resp, now=lambda: next(clock))
    assert resp.closed


def test_fetch_bytes_refuses_huge_responses():
    resp = _Resp(200, [b"x" * 1_000_000] * 10)
    with pytest.raises(FetchError, match="grande"):
        fetch_bytes("https://a.test/feed", get=lambda url, **kw: resp)
