"""Download an RSS/Atom feed and turn it into headlines (title, link, source, time). Article text is never kept."""
from __future__ import annotations

import calendar
import html
import re
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import requests

from .model import Item

USER_AGENT = "Mozilla/5.0 (compatible; superapp-news/1.0; +https://github.com/pauquevedo/superapp)"
TIMEOUT_S = 20
MAX_TITLE = 300
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "cmpid", "ocid"}
_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


class FetchError(Exception):
    """A feed could not be downloaded; the message is shown as the source's error."""


def fetch_bytes(url: str, get: Callable = requests.get) -> bytes:
    resp = get(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"},
               timeout=TIMEOUT_S)
    if resp.status_code != 200:
        raise FetchError(f"HTTP {resp.status_code}")
    return resp.content


def clean_title(raw: str | None) -> str:
    text = raw or ""
    for _ in range(2):
        text = html.unescape(_TAG.sub(" ", text))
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


def parse_feed(content: bytes, *, source_id: str, source: str, now: datetime) -> list[Item]:
    parsed = feedparser.parse(content)
    items: list[Item] = []
    for entry in parsed.entries:
        title = clean_title(entry.get("title"))
        link = safe_url(_entry_link(entry))
        published = _entry_time(entry)
        if not title or not link or not published:
            continue
        summary = clean_title(entry.get("summary"))
        items.append(Item(title=title, url=normalize_url(link), source_id=source_id, source=source,
                          published=min(published, now), match_text=f"{title} {summary}"))
    return items
