"""Build a news tab's JSON from its sources.yaml: download every feed, rank, and record each source's state."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Callable

import yaml

from .feeds import FetchError, parse_feed
from .photos import add_photos
from .model import ModuleConfig, Source, iso_z
from .rank import select

SCHEMA_VERSION = "1.0"
MAX_ITEMS_ALLOWED = 10  # project rule: at most 10 headlines per tab
MAX_ERROR = 200


def load_module_config(path: Path) -> ModuleConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    sources: list[Source] = []
    for entry in raw.get("sources") or []:
        sid, url = str(entry["id"]), str(entry["url"])
        if any(s.id == sid for s in sources):
            raise ValueError(f"{path}: la fuente '{sid}' está repetida")
        if not url.startswith("https://"):
            raise ValueError(f"{path}: la fuente '{sid}' tiene que usar https")
        weight = float(entry.get("weight", 1.0))
        if not 0 < weight <= 1:
            raise ValueError(f"{path}: weight de '{sid}' tiene que estar entre 0 y 1")
        sources.append(Source(id=sid, name=str(entry["name"]), url=url, home=str(entry.get("home", "")),
                              weight=weight, filter=bool(entry.get("filter", False)),
                              aggregator=bool(entry.get("aggregator", False))))
    if not sources:
        raise ValueError(f"{path}: no hay fuentes")
    max_items = int(raw.get("max_items", MAX_ITEMS_ALLOWED))
    if not 1 <= max_items <= MAX_ITEMS_ALLOWED:
        raise ValueError(f"{path}: max_items tiene que estar entre 1 y {MAX_ITEMS_ALLOWED}")
    highlights = int(raw.get("highlights", 3))
    if not 0 <= highlights <= max_items:
        raise ValueError(f"{path}: highlights tiene que estar entre 0 y max_items ({max_items})")
    return ModuleConfig(
        id=str(raw["id"]), title=str(raw["title"]), sources=tuple(sources), description=str(raw.get("description", "")),
        max_items=max_items, highlights=highlights, max_per_source=int(raw.get("max_per_source", 3)),
        max_age_hours=float(raw.get("max_age_hours", 36)), fallback_age_hours=float(raw.get("fallback_age_hours", 168)),
        half_life_hours=float(raw.get("half_life_hours", 12)),
        boost_keywords=tuple(str(k) for k in raw.get("boost_keywords") or ()),
        filter_keywords=tuple(str(k) for k in raw.get("filter_keywords") or ()),
        exclude_keywords=tuple(str(k) for k in raw.get("exclude_keywords") or ()),
        exclude_sources=tuple(str(k).lower() for k in raw.get("exclude_sources") or ()),
        latin_only=bool(raw.get("latin_only", False)),
        photos=bool(raw.get("photos", True)),
    )


def _error_text(exc: Exception) -> str:
    text = str(exc) if isinstance(exc, FetchError) else f"{type(exc).__name__}: {exc}"
    return text[:MAX_ERROR]


def build_news_doc(cfg: ModuleConfig, now: datetime, fetch: Callable[[str], bytes]) -> dict:
    def one(src: Source):
        try:
            got = parse_feed(fetch(src.url), source_id=src.id, source=src.name, now=now, aggregator=src.aggregator)
            return got, ("ok" if got else "empty"), None
        except Exception as exc:  # each source fails alone
            return [], "error", _error_text(exc)

    with ThreadPoolExecutor(max_workers=min(8, len(cfg.sources))) as pool:
        results = list(pool.map(one, cfg.sources))

    items, sources = [], []
    for src, (got, status, error) in zip(cfg.sources, results):
        items.extend(got)
        sources.append({"id": src.id, "name": src.name, "home": src.home, "status": status, "items": len(got),
                        "newest": iso_z(max(i.published for i in got)) if got else None, "error": error})

    highlights, rest = select(items, cfg, now)
    if cfg.photos:
        add_photos(highlights + rest, fetch)
    if all(s["status"] == "ok" for s in sources):
        status = "ok"
    elif highlights or rest:
        status = "partial"
    else:
        status = "error"
    stamp = iso_z(now)
    return {"schema_version": SCHEMA_VERSION, "tab": cfg.id, "title": cfg.title, "description": cfg.description,
            "generated": stamp, "checked": stamp, "status": status, "sources": sources,
            "highlights": [i.to_json() for i in highlights], "items": [i.to_json() for i in rest], "summary": None}


def merge_with_previous(new: dict, prev: dict | None) -> dict:
    """A run that found nothing keeps the last headlines, marked stale, instead of blanking the tab."""
    if new["highlights"] or new["items"] or not prev or not (prev.get("highlights") or prev.get("items")):
        return new
    out = dict(prev)
    out.update(status="stale", checked=new["checked"], sources=new["sources"])
    return out
