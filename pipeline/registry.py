"""tabs.json: the list of tabs (order, icon, name, public or private, kind) and its rules.

Kinds:
  news      public; built from modules/<id>/sources.yaml by the shared news script
  data      public; built by the tab's own script, modules/<id>/build.py
  external  a link (or later an embedded page) to another app, e.g. the radar for Finanzas
  soon      placeholder until its phase arrives

    python -m pipeline.registry check       # validate tabs.json
    python -m pipeline.registry build-list  # JSON list of every tab with published data
    python -m pipeline.registry build-list --for daily  # the same without tabs refreshed weekly (Radio)

A tab may say "refresh": "weekly": the daily job then builds it on Mondays, on "Run workflow", and on any day its
last check is more than WEEKLY_MAX_AGE old (GitHub sometimes skips a scheduled run).

GitHub skipped the very first scheduled run (10 Dec 2026), so the morning has several scheduled tries. Each try
asks for --only-stale: the tabs whose data is not from today yet (Berlin date). The first try that runs builds
them; the later ones find nothing left and do nothing. A tab that failed is retried by the next try.

    python -m pipeline.registry build-list --for daily --only-stale
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .news import load_module_config

KINDS = {"news", "data", "external", "soon", "calendar"}
REFRESH = {"daily", "weekly"}
WEEKLY_MAX_AGE = timedelta(days=6)
PUBLISHED_KINDS = {"news", "data"}
REQUIRED = ("id", "name", "icon", "order", "visibility", "kind")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
BERLIN = ZoneInfo("Europe/Berlin")


def load_tabs(path: Path) -> list[dict]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return sorted(raw["tabs"], key=lambda t: t.get("order", 0) if isinstance(t.get("order"), int) else 0)


def load_groups(path: Path) -> list[dict]:
    """The sections shown as the top row (Hoy, Radio, Finanzas, Noticias, Trabajo, Personal), in order."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [g for g in raw.get("groups") or [] if isinstance(g, dict)]


def validate(tabs: list[dict], root: Path) -> list[str]:
    root = Path(root)
    errors: list[str] = []
    try:
        groups = load_groups(root / "tabs.json")
    except (OSError, ValueError):
        groups = []
    group_ids = [g.get("id") for g in groups]
    for g in groups:
        if not g.get("id") or not g.get("name"):
            errors.append(f"sección sin id o nombre: {g}")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(g.get("color", ""))):
            errors.append(f"sección {g.get('id')}: 'color' tiene que ser como #2F6FA8")
    for value, count in Counter(t.get("id") for t in tabs).items():
        if count > 1:
            errors.append(f"id repetido: {value}")
    for value, count in Counter(t.get("order") for t in tabs).items():
        if count > 1:
            errors.append(f"order repetido: {value}")
    for t in tabs:
        tid, kind = t.get("id", "?"), t.get("kind")
        errors += [f"{tid}: falta '{f}'" for f in REQUIRED if t.get(f) in (None, "")]
        if t.get("id") and not ID_PATTERN.match(str(t["id"])):
            errors.append(f"{tid}: el id solo puede llevar minúsculas, números y guiones")
        if "order" in t and not isinstance(t["order"], int):
            errors.append(f"{tid}: 'order' tiene que ser un número entero")
        if t.get("visibility") not in ("public", "private"):
            errors.append(f"{tid}: 'visibility' tiene que ser public o private")
        if kind not in KINDS:
            errors.append(f"{tid}: kind desconocido '{kind}' (válidos: {', '.join(sorted(KINDS))})")
        if kind in PUBLISHED_KINDS and t.get("visibility") == "private":
            errors.append(f"{tid}: una pestaña privada no puede publicar datos (kind '{kind}')")
        if kind == "news":
            path = root / "modules" / tid / "sources.yaml"
            if not path.is_file():
                errors.append(f"{tid}: falta modules/{tid}/sources.yaml")
            else:
                try:
                    load_module_config(path)
                except (ValueError, KeyError, TypeError) as exc:
                    errors.append(f"{tid}: {exc}")
        if kind == "data" and not (root / "modules" / tid / "build.py").is_file():
            errors.append(f"{tid}: falta modules/{tid}/build.py")
        if kind == "external":
            if not str(t.get("url", "")).startswith("https://"):
                errors.append(f"{tid}: 'url' tiene que empezar por https://")
            if t.get("embed_url") and not str(t["embed_url"]).startswith("https://"):
                errors.append(f"{tid}: 'embed_url' tiene que empezar por https://")
        if groups and t.get("group") not in group_ids:
            errors.append(f"{tid}: 'group' tiene que ser una de las secciones ({', '.join(map(str, group_ids))})")
        if t.get("refresh", "daily") not in REFRESH:
            errors.append(f"{tid}: 'refresh' tiene que ser daily o weekly")
        if kind == "calendar":
            if t.get("visibility") != "private":
                errors.append(f"{tid}: el calendario tiene que ser privado")
            cid = str(t.get("client_id", ""))
            if cid and not re.fullmatch(r"[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com", cid):
                errors.append(f"{tid}: 'client_id' no parece un ID de cliente de Google (…apps.googleusercontent.com)")
        if kind == "soon" and not t.get("phase"):
            errors.append(f"{tid}: falta 'phase' (en qué fase llega)")
    return errors


def _last_checked(root: Path, tab_id: str) -> datetime:
    """When data/<tab>.json was last checked. Raises if it is missing or unreadable."""
    doc = json.loads((Path(root) / "data" / f"{tab_id}.json").read_text(encoding="utf-8"))
    checked = datetime.fromisoformat(str(doc.get("checked") or doc.get("generated")).replace("Z", "+00:00"))
    return checked if checked.tzinfo else checked.replace(tzinfo=timezone.utc)


def _weekly_due(root: Path | None, tab_id: str, now: datetime | None) -> bool:
    """A weekly tab is due when its data is missing, unreadable or last checked more than WEEKLY_MAX_AGE ago."""
    if root is None:
        return False
    try:
        checked = _last_checked(root, tab_id)
    except (OSError, ValueError, TypeError, AttributeError):
        return True
    return (now or datetime.now(timezone.utc)) - checked > WEEKLY_MAX_AGE


def stale_today(tab_ids: list[str], root: Path, now: datetime | None = None) -> list[str]:
    """The tabs whose data was not built today, by the calendar in Berlin. Missing or unreadable data counts as not built."""
    today = (now or datetime.now(timezone.utc)).astimezone(BERLIN).date()
    stale = []
    for tab_id in tab_ids:
        try:
            if _last_checked(root, tab_id).astimezone(BERLIN).date() == today:
                continue
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        stale.append(tab_id)
    return stale


def build_list(tabs: list[dict], when: str = "all", root: Path | None = None, now: datetime | None = None) -> list[str]:
    """Public tabs with data. when="daily" leaves out the weekly tabs, unless their last check is too old."""
    return [t["id"] for t in tabs if t.get("kind") in PUBLISHED_KINDS and t.get("visibility") == "public"
            and (when == "all" or t.get("refresh", "daily") == "daily" or _weekly_due(root, t["id"], now))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.registry", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "build-list"])
    parser.add_argument("--root", default=".")
    parser.add_argument("--for", dest="when", choices=["all", "daily"], default="all",
                        help="daily: sin las pestañas semanales")
    parser.add_argument("--only-stale", action="store_true",
                        help="solo las pestañas cuyos datos aún no son de hoy (hora de Berlín)")
    args = parser.parse_args(argv)
    root = Path(args.root)
    tabs = load_tabs(root / "tabs.json")
    errors = validate(tabs, root)
    if args.command == "check":
        for e in errors:
            print(f"ERROR {e}")
        if not errors:
            weekly = len(build_list(tabs)) - len(build_list(tabs, "daily"))
            print(f"tabs.json OK: {len(tabs)} pestañas, {len(build_list(tabs))} con datos ({weekly} {'semanal' if weekly == 1 else 'semanales'})")
        return 1 if errors else 0
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    ids = build_list(tabs, args.when, root=root)
    print(json.dumps(stale_today(ids, root) if args.only_stale else ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
