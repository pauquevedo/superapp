"""Choose the 3 highlights and the rest of a news tab, without any AI.

Score = source weight x recency (halves every `half_life_hours`) x keyword boost x coverage (same story in
several sources). Highlights come from different sources when possible; no source fills more than
`max_per_source` places. The same story from two sources is shown once, noting the other source.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from .feeds import normalize_url
from .model import Item, ModuleConfig

MIN_SHARED_WORDS = 3
MIN_SIMILARITY = 0.6
STOPWORDS = {
    # en
    "the", "and", "for", "with", "from", "that", "this", "into", "its", "are", "was", "will", "has", "have", "not",
    "but", "how", "why", "what", "who", "new", "now", "after", "over", "more", "than", "you", "your", "our", "out",
    # es
    "del", "las", "los", "por", "para", "con", "una", "que", "como", "más", "sus", "sin", "sobre", "ante", "tras",
    "entre", "este", "esta", "son", "hay", "fue", "ser", "muy", "pero", "qué", "cómo",
    # de
    "der", "die", "das", "und", "mit", "von", "für", "den", "dem", "des", "ein", "eine", "auf", "ist", "sich", "nicht",
    "auch", "bei", "nach", "aus", "wie", "wird", "zum", "zur", "über",
}
_WORD = re.compile(r"[^\W_]+")


def latin_script(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return not letters or sum(1 for c in letters if c < "\u0250") / len(letters) >= 0.7


def keyword_hits(text: str, keywords) -> int:
    lowered = text.lower()
    return sum(1 for kw in keywords if re.search(rf"(?<!\w){re.escape(kw.lower())}(?!\w)", lowered))


def _words(title: str) -> set[str]:
    return {w for w in _WORD.findall(title.lower()) if len(w) >= 3 and w not in STOPWORDS}


def _same_story(a: set[str], b: set[str]) -> bool:
    shared = len(a & b)
    return shared >= MIN_SHARED_WORDS and shared / len(a | b) >= MIN_SIMILARITY


@dataclass
class _Story:
    item: Item
    words: set[str]
    link: str
    sources: set[str] = field(default_factory=set)


def _weight(weights: dict[str, float], source_id: str) -> float:
    """An aggregator's headline ("bing:reuters") weighs what its feed ("bing") weighs."""
    return weights.get(source_id, weights.get(source_id.split(":", 1)[0], 1.0))


def _merge_duplicates(items: list[Item], weights: dict[str, float]) -> list[_Story]:
    stories: list[_Story] = []
    for it in sorted(items, key=lambda i: (-_weight(weights, i.source_id), not i.image, i.published)):
        words, link = _words(it.title), normalize_url(it.url)
        for story in stories:
            if link == story.link or (it.source_id not in story.sources and _same_story(words, story.words)):
                if it.source_id not in story.sources:
                    if it.source != story.item.source and it.source not in story.item.also:
                        story.item.also.append(it.source)
                    story.sources.add(it.source_id)
                if not story.item.image and it.image:
                    story.item.image = it.image
                break
        else:
            stories.append(_Story(item=replace(it, also=list(it.also)), words=words, link=link, sources={it.source_id}))
    return stories


def select(items: list[Item], cfg: ModuleConfig, now: datetime) -> tuple[list[Item], list[Item]]:
    weights = {s.id: s.weight for s in cfg.sources}
    filtered = {s.id for s in cfg.sources if s.filter}
    pool = [i for i in items if i.source_id.split(":", 1)[0] not in filtered or keyword_hits(i.match_text, cfg.filter_keywords)]
    if cfg.latin_only:
        pool = [i for i in pool if latin_script(i.title)]
    if cfg.exclude_sources:
        pool = [i for i in pool if i.source.lower() not in cfg.exclude_sources]
    if cfg.exclude_keywords:
        pool = [i for i in pool if not keyword_hits(i.title, cfg.exclude_keywords)]

    def stories_within(hours: float) -> list[_Story]:
        return _merge_duplicates([i for i in pool if now - i.published <= timedelta(hours=hours)], weights)

    def score(s: _Story) -> float:
        age_h = max(0.0, (now - s.item.published).total_seconds() / 3600)
        recency = 0.5 ** (age_h / cfg.half_life_hours)
        boost = 1 + 0.25 * min(keyword_hits(s.item.match_text, cfg.boost_keywords), 2)
        coverage = 1 + 0.3 * (len(s.sources) - 1)
        photo = 1.15 if s.item.image else 1.0  # with the same news, the one with a photo goes first
        return _weight(weights, s.item.source_id) * recency * boost * coverage * photo

    def pick(stories: list[_Story]) -> tuple[list[_Story], list[_Story]]:
        ranked = sorted(stories, key=lambda s: (score(s), s.item.published), reverse=True)
        per_source: Counter = Counter()
        chosen: set[int] = set()

        def take(s: _Story, into: list[_Story]) -> None:
            into.append(s)
            chosen.add(id(s))
            per_source[s.item.source_id] += 1

        highlights: list[_Story] = []
        for s in ranked:  # first pass: one per source
            if len(highlights) < cfg.highlights and per_source[s.item.source_id] == 0:
                take(s, highlights)
        for s in ranked:  # second pass: fill up if there are fewer sources than highlights
            if len(highlights) < cfg.highlights and id(s) not in chosen and per_source[s.item.source_id] < cfg.max_per_source:
                take(s, highlights)
        rest: list[_Story] = []
        for s in ranked:
            if len(highlights) + len(rest) >= cfg.max_items:
                break
            if id(s) not in chosen and per_source[s.item.source_id] < cfg.max_per_source:
                take(s, rest)
        return highlights, rest

    # Widen the window when what can actually be shown (after the per-source cap) falls short.
    highlights, rest = pick(stories_within(cfg.max_age_hours))
    if len(highlights) + len(rest) < cfg.max_items:
        highlights, rest = pick(stories_within(cfg.fallback_age_hours))

    highlights.sort(key=lambda s: (score(s), s.item.published), reverse=True)
    rest.sort(key=lambda s: s.item.published, reverse=True)
    return [s.item for s in highlights], [s.item for s in rest]
