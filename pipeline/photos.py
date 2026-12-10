"""Photos for the chosen headlines: the one in the feed, or else the article's own og:image / twitter:image.

Only the address is kept (the page shows it hotlinked, without sending which page asked); nothing is downloaded
into the repo. A headline whose article cannot be read just stays without a photo. Google News links are not
followed (they only lead to the article through Google's own page): instead the same headline is looked up in
Bing News, which gives the article's own address and its photo.
"""
from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Callable
from datetime import datetime, timezone
from urllib.parse import quote, urljoin, urlsplit

from .feeds import parse_feed, photo_url
from .model import Item

MAX_LOOKUPS = 12
_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""")
WANTED = ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src")
SKIP_HOSTS = ("news.google.com",)
BING_SEARCH = "https://www.bing.com/news/search?q={q}&format=rss&setlang=en-us"
_WORD = re.compile(r"[^\W_]+")


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) >= 3}


def overlap(a: str, b: str) -> float:
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / max(len(wa), len(wb)) if wa and wb else 0.0


SAME_ARTICLE = 0.75  # same headline: Bing's address replaces Google's
SAME_STORY = 0.45    # same story told by another medium: only its photo is borrowed


def bing_match(item: Item, fetch: Callable[[str], bytes]) -> tuple[Item | None, bool]:
    """The best match for this headline in Bing News, and whether it is the very same article."""
    url = BING_SEARCH.format(q=quote(item.title))
    found = parse_feed(fetch(url), source_id="bing", source="Bing News", now=datetime.now(timezone.utc), aggregator=True)
    scored = sorted(((overlap(h.title, item.title), h) for h in found if not urlsplit(h.url).netloc.endswith(SKIP_HOSTS)),
                    key=lambda p: p[0], reverse=True)
    if not scored or scored[0][0] < SAME_STORY:
        return None, False
    return scored[0][1], scored[0][0] >= SAME_ARTICLE


def page_photo(page: bytes, base: str) -> str:
    text = page[:600_000].decode("utf-8", "replace")
    found: dict[str, str] = {}
    for tag in _META.findall(text):
        attrs = {k.lower(): v.strip("\"'") for k, v in _ATTR.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in WANTED and attrs.get("content") and key not in found:
            found[key] = attrs["content"]
    for key in WANTED:
        if key in found:
            url = photo_url(urljoin(base, html.unescape(found[key])))
            if url:
                return url
    return ""


UPGRADE = 3  # the highlights are shown big: a small Bing thumbnail is swapped for the article's own photo


def _small(image: str) -> bool:
    return urlsplit(image).netloc.endswith("bing.com")


def add_photos(items: list[Item], fetch: Callable[[str], bytes]) -> None:
    todo = [i for n, i in enumerate(items) if not i.image or (n < UPGRADE and _small(i.image))][:MAX_LOOKUPS]

    def one(item: Item) -> None:
        try:
            if urlsplit(item.url).netloc.endswith(SKIP_HOSTS):
                hit, same = bing_match(item, fetch)
                if not hit:
                    return
                if same:
                    item.url = hit.url  # the article itself instead of Google's page
                item.image = hit.image or (page_photo(fetch(hit.url), hit.url) if not same else "")
            if (not item.image or _small(item.image)) and not urlsplit(item.url).netloc.endswith(SKIP_HOSTS):
                item.image = page_photo(fetch(item.url), item.url) or item.image
        except Exception:  # a page that cannot be read just has no photo
            pass

    if todo:
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(one, todo))
