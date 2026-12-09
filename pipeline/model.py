"""Shared data types: a headline (Item), a feed (Source) and a tab's settings (ModuleConfig)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone


def iso_z(moment: datetime) -> str:
    """UTC timestamp as 2026-12-09T06:00:00Z."""
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class Item:
    """One headline. Only title, link, source and time are ever published; match_text stays in memory."""
    title: str
    url: str
    source_id: str
    source: str
    published: datetime
    match_text: str = ""
    also: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        from .feeds import normalize_url  # local import: feeds imports this module
        return hashlib.sha1(normalize_url(self.url).encode("utf-8")).hexdigest()[:12]

    def to_json(self) -> dict:
        return {"id": self.id, "title": self.title, "url": self.url, "source": self.source,
                "source_id": self.source_id, "published": iso_z(self.published), "also": list(self.also)}


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    url: str
    home: str = ""
    weight: float = 1.0
    filter: bool = False


@dataclass(frozen=True)
class ModuleConfig:
    id: str
    title: str
    sources: tuple[Source, ...]
    description: str = ""
    max_items: int = 10
    highlights: int = 3
    max_per_source: int = 3
    max_age_hours: float = 36
    fallback_age_hours: float = 168
    half_life_hours: float = 12
    boost_keywords: tuple[str, ...] = ()
    filter_keywords: tuple[str, ...] = ()
