"""Download an RSS/Atom feed and turn it into headlines (title, link, source, time). Article text is never kept."""
from __future__ import annotations

import calendar
import html
import re
import time
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import requests

from .model import Item

USER_AGENT = "Mozilla/5.0 (compatible; superapp-news/1.0; +https://github.com/pauquevedo/superapp)"
TIMEOUT_S = 20          # per connection / per read
TOTAL_S = 45            # whole download, so a feed that trickles cannot hold the job
MAX_BYTES = 5_000_000   # no real feed is this big
MAX_TITLE = 300
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "cmpid", "ocid"}
_TAG = re.compile(r"</?[A-Za-z][^<>]*>")  # a real tag starts with a letter: "Spend < $5M" is not a tag
_SPACE = re.compile(r"\s+")


class FetchError(Exception):
    """A feed could not be downloaded; the message is shown as the source's error."""


def fetch_bytes(url: str, get: Callable = requests.get, now: Callable[[], float] = time.monotonic) -> bytes:
    resp = get(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"},
               timeout=TIMEOUT_S, stream=True)
    try:
        if resp.status_code != 200:
            raise FetchError(f"HTTP {resp.status_code}")
        start, size, chunks = now(), 0, []
        for chunk in resp.iter_content(chunk_size=65536):
            size += len(chunk)
            if size > MAX_BYTES:
                raise FetchError("feed demasiado grande")
            chunks.append(chunk)
            if now() - start > TOTAL_S:
                raise FetchError("tiempo agotado")
        return b"".join(chunks)
    finally:
        resp.close()


def clean_title(raw: str | None) -> str:
    """Plain text: entities decoded (up to three levels of escaping) and any tag they reveal removed."""
    text = raw or ""
    for _ in range(3):
        text = _TAG.sub(" ", html.unescape(text))
    text = _SPACE.sub(" ", text).strip()
    if len(text) > MAX_TITLE:
        text = text[: MAX_TITLE - 1].rstrip() + "…"
    return text


def safe_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    return url.strip()


def normalize_url(url: str) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, urlencode(query), ""))


def _entry_link(entry) -> str | None:
    for link in entry.get("links") or []:
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            return link["href"]
    return entry.get("link")


def _entry_time(entry) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


_IMG_TAG = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
_IMG_EXT = re.compile(r"\.(?:jpe?g|png|webp|gif|avif)(?:$|[?#])", re.I)
_SLUG = re.compile(r"[^a-z0-9]+")
MAX_IMAGE_URL = 1000


def photo_url(url: str | None) -> str:
    """A photo address the page can show: https only (http is upgraded), no data: or other schemes."""
    if not url or not isinstance(url, str):
        return ""
    url = html.unescape(url.strip())
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.netloc or len(url) > MAX_IMAGE_URL or '"' in url or " " in url:
        return ""
    if parts.netloc.endswith("bing.com") and parts.path == "/th":  # Bing News thumbnail: as it is (asking for a size
        query = [(k, v) for k, v in parse_qsl(parts.query) if k in ("id", "pid")]  # pads small photos with white)
        url = urlunsplit(("https", "www.bing.com", "/th", urlencode(query), ""))
    return url


def _entry_image(entry) -> str:
    candidates = []
    for media in (entry.get("media_content") or []):
        kind = (media.get("medium") or media.get("type") or "").lower()
        if kind.startswith("image") or (not kind and _IMG_EXT.search(media.get("url") or "")):
            candidates.append(media.get("url"))
    candidates += [m.get("url") for m in entry.get("media_thumbnail") or []]
    candidates += [l.get("href") for l in entry.get("links") or []
                   if l.get("rel") == "enclosure" and str(l.get("type", "")).startswith("image")]
    candidates.append(entry.get("news_image"))  # Bing News
    for field_ in ("summary", "content"):
        raw = entry.get(field_)
        texts = [c.get("value", "") for c in raw] if isinstance(raw, list) else [raw or ""]
        for text in texts:
            m = _IMG_TAG.search(text)
            if m:
                candidates.append(m.group(1))
    for c in candidates:
        url = photo_url(c)
        if url:
            return url
    return ""


def _unwrap(link: str) -> str:
    """Bing News wraps each article in a click-tracking address; keep the article's own address."""
    parts = urlsplit(link)
    if parts.netloc.endswith("bing.com") and parts.path.lower() == "/news/apiclick.aspx":
        real = parse_qs(parts.query).get("url", [""])[0]
        if safe_url(real):
            return real
    return link


def _publisher(entry) -> str:
    src = entry.get("source")
    name = src.get("title") if isinstance(src, dict) else None
    name = name or entry.get("news_source") or ""
    name = clean_title(name)
    if name.startswith(("http://", "https://")):  # some Google News entries name the medium only by its address
        name = urlsplit(name).netloc.removeprefix("www.")
    return re.sub(r"\s+on MSN$", "", name)  # "Barron's on MSN" -> "Barron's"


def parse_feed(content: bytes, *, source_id: str, source: str, now: datetime, aggregator: bool = False) -> list[Item]:
    """Headlines of one feed. With aggregator=True (Google News, Bing News) each headline keeps its own medium as
    its source ("<source_id>:<medium>"), so the per-source limits and the "also in" note work per medium."""
    parsed = feedparser.parse(content)
    items: list[Item] = []
    for entry in parsed.entries:
        title = clean_title(entry.get("title"))
        link = safe_url(_entry_link(entry))
        published = _entry_time(entry)
        if not title or not link or not published:
            continue
        sid, name = source_id, source
        if aggregator:
            link = _unwrap(link)
            publisher = _publisher(entry)
            if publisher:
                if title.endswith(f" - {publisher}"):  # Google News adds the medium to the title
                    title = title[: -len(publisher) - 3].rstrip()
                sid, name = f"{source_id}:{_SLUG.sub('-', publisher.lower()).strip('-')}", publisher
        summary = clean_title(entry.get("summary"))
        items.append(Item(title=title, url=normalize_url(link), source_id=sid, source=name,
                          published=min(published, now), match_text=f"{title} {summary}", image=_entry_image(entry)))
    return items
