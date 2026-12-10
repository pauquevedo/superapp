"""Photos of the news, aggregator feeds (Bing News, Google News) and the company-tab filters."""
from datetime import datetime, timedelta, timezone

from pipeline.feeds import parse_feed, photo_url
from pipeline.model import Item, ModuleConfig, Source
from pipeline.photos import add_photos, page_photo
from pipeline.rank import latin_script, select

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
DATE = "Thu, 10 Dec 2026 09:00:00 GMT"


def rss(items: str, extra_ns: str = "") -> bytes:
    return (f'<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" {extra_ns}>'
            f"<channel><title>t</title>{items}</channel></rss>").encode()


def test_photo_from_media_content_enclosure_or_img_tag():
    feed = rss(f"""
      <item><title>Uno</title><link>https://a.com/1</link><pubDate>{DATE}</pubDate>
        <media:content url="https://a.com/1.jpg" medium="image"/></item>
      <item><title>Dos</title><link>https://a.com/2</link><pubDate>{DATE}</pubDate>
        <enclosure url="http://a.com/2.png" type="image/png" length="1"/></item>
      <item><title>Tres</title><link>https://a.com/3</link><pubDate>{DATE}</pubDate>
        <description>&lt;img src="https://a.com/3.webp"&gt; texto</description></item>
      <item><title>Cuatro</title><link>https://a.com/4</link><pubDate>{DATE}</pubDate></item>""")
    items = parse_feed(feed, source_id="a", source="A", now=NOW)
    assert [i.image for i in items] == ["https://a.com/1.jpg", "https://a.com/2.png", "https://a.com/3.webp", ""]


def test_only_https_photos_are_kept():
    assert photo_url("http://x.com/a.jpg") == "https://x.com/a.jpg"
    assert photo_url("//x.com/a.jpg") == "https://x.com/a.jpg"
    for bad in ("data:image/png;base64,AAAA", "javascript:alert(1)", "ftp://x.com/a.jpg", 'https://x.com/a".jpg', ""):
        assert photo_url(bad) == ""
    assert photo_url("http://www.bing.com/th?id=ONUT.abc&pid=News") == "https://www.bing.com/th?id=ONUT.abc&pid=News"


def test_bing_news_gives_the_article_address_its_medium_and_photo():
    feed = rss(f"""<item><title>AppLovin sube</title>
      <link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;url=https%3a%2f%2ffinance.yahoo.com%2fa%2fb.html&amp;c=1</link>
      <pubDate>{DATE}</pubDate><News:Source>Barron's on MSN</News:Source>
      <News:Image>http://www.bing.com/th?id=ONUT.x&amp;pid=News</News:Image></item>""",
               'xmlns:News="https://www.bing.com/news/search?q=x&amp;format=rss"')
    [item] = parse_feed(feed, source_id="bing", source="Bing News", now=NOW, aggregator=True)
    assert item.url == "https://finance.yahoo.com/a/b.html"
    assert item.source == "Barron's" and item.source_id == "bing:barron-s"
    assert item.image.startswith("https://www.bing.com/th?id=ONUT.x")


def test_google_news_title_loses_the_medium_suffix():
    feed = rss(f"""<item><title>Moloco ficha a alguien - PPC Land</title>
      <link>https://news.google.com/rss/articles/abc?oc=5</link><pubDate>{DATE}</pubDate>
      <source url="https://ppc.land">PPC Land</source></item>""")
    [item] = parse_feed(feed, source_id="gnews", source="Google News", now=NOW, aggregator=True)
    assert item.title == "Moloco ficha a alguien" and item.source == "PPC Land" and item.source_id == "gnews:ppc-land"


def test_page_photo_reads_og_image_and_makes_it_absolute():
    page = b'<html><head><meta content="/img/a.jpg" property="og:image"><meta name="twitter:image" content="https://x/b.jpg"></head>'
    assert page_photo(page, "https://site.com/news/1") == "https://site.com/img/a.jpg"
    assert page_photo(b"<html><head></head>", "https://site.com/") == ""


def test_add_photos_only_looks_up_headlines_without_one_and_survives_errors():
    a = Item("A", "https://a.com/1", "a", "A", NOW, image="https://a.com/ya.jpg")
    b = Item("B", "https://b.com/1", "b", "B", NOW)
    c = Item("C", "https://c.com/1", "c", "C", NOW)
    asked = []

    def fetch(url):
        asked.append(url)
        if "c.com" in url:
            raise OSError("down")
        return b'<meta property="og:image" content="https://b.com/foto.jpg">'

    add_photos([a, b, c], fetch)
    assert sorted(asked) == ["https://b.com/1", "https://c.com/1"]
    assert (a.image, b.image, c.image) == ("https://a.com/ya.jpg", "https://b.com/foto.jpg", "")


def cfg(**kw):
    base = dict(id="t", title="T", sources=(Source(id="bing", name="Bing", url="https://b", aggregator=True),),
                max_items=10, highlights=3, max_per_source=5)
    base.update(kw)
    return ModuleConfig(**base)


def item(title, source="Reuters", image="", hours=1):
    return Item(title, f"https://x.com/{abs(hash(title))}", f"bing:{source.lower()}", source, NOW - timedelta(hours=hours),
                match_text=title, image=image)


def test_quote_pages_unwanted_media_and_non_latin_headlines_stay_out():
    items = [item("Entravision Communications stock price, news, quote"), item("Entravision cierra un canal"),
             item("Entravision lanza Reyna", source="MarketScreener"), item("Moloco 发布 2026 假日季指数")]
    highlights, rest = select(items, cfg(exclude_keywords=("stock price, news, quote",),
                                         exclude_sources=("marketscreener",), latin_only=True), NOW)
    assert [i.title for i in highlights + rest] == ["Entravision cierra un canal"]
    assert latin_script("Señora Müller") and not latin_script("코오롱티슈진에 투자")


def test_with_the_same_story_the_one_with_a_photo_wins_and_keeps_it():
    items = [item("AppLovin stock jumps after short report", source="Benzinga"),
             item("AppLovin stock jumps after the short report", source="Barrons", image="https://p/1.jpg")]
    highlights, _ = select(items, cfg(), NOW)
    assert len(highlights) == 1 and highlights[0].image == "https://p/1.jpg"
