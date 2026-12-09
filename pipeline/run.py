"""Build one tab's JSON.

    python -m pipeline.run --tab adtech             # writes data/adtech.json
    python -m pipeline.run --tab adtech --out out   # what the daily job does

A news tab uses the shared news script with modules/<tab>/sources.yaml. A data tab runs its own
modules/<tab>/build.py, which must define build(tab, now, root) -> dict (and may take fetch=, to download through
the runner's limits). Private tabs are refused.
"""
from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

from .feeds import fetch_bytes
from .news import build_news_doc, load_module_config, merge_with_previous
from .registry import load_tabs

default_fetch = fetch_bytes


def _previous(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _load_script(path: Path, tab_id: str):
    spec = importlib.util.spec_from_file_location(f"superapp_module_{tab_id.replace('-', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_tab(tab_id: str, *, root: Path, out_dir: Path, now: datetime, fetch) -> Path:
    root = Path(root)
    tab = next((t for t in load_tabs(root / "tabs.json") if t.get("id") == tab_id), None)
    if tab is None:
        raise ValueError(f"la pestaña '{tab_id}' no existe en tabs.json")
    if tab.get("visibility") != "public":  # fail closed: anything not exactly "public" is never built
        raise ValueError(f"'{tab_id}' no es pública ({tab.get('visibility')!r}): una pestaña privada nunca publica datos")
    kind = tab.get("kind")
    if kind == "news":
        cfg = load_module_config(root / "modules" / tab_id / "sources.yaml")
        doc = merge_with_previous(build_news_doc(cfg, now, fetch), _previous(root / "data" / f"{tab_id}.json"))
    elif kind == "data":
        build = _load_script(root / "modules" / tab_id / "build.py", tab_id).build
        takes_fetch = "fetch" in inspect.signature(build).parameters
        doc = build(tab, now, root, fetch=fetch) if takes_fetch else build(tab, now, root)
    else:
        raise ValueError(f"'{tab_id}' no genera datos (kind '{kind}')")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{tab_id}.json"
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.run", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tab", required=True)
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="data")
    args = parser.parse_args(argv)
    try:
        path = run_tab(args.tab, root=Path(args.root), out_dir=Path(args.out), now=datetime.now(timezone.utc),
                       fetch=default_fetch)
    except ValueError as exc:  # a config the owner edited by hand: say what to fix, without a traceback
        print(f"::error title={args.tab}::{exc}")
        return 1
    doc = json.loads(path.read_text(encoding="utf-8"))
    count = len(doc.get("highlights", [])) + len(doc.get("items", []))
    stations = doc.get("stations") or []
    if stations:
        what = f"{sum(s.get('status') == 'ok' for s in stations)} de {len(stations)} emisoras suenan por https"
    elif doc.get("layout") == "brief":
        what = "brief"
    else:
        what = f"{count} titulares"
    print(f"{args.tab}: {doc.get('status')} · {what} · {path}")
    for st in stations:  # the weekly radio check, one line per station, readable in the job log
        mark = "OK  " if st.get("status") == "ok" else ("HTTP" if st.get("url") and not st.get("https") else "XX  ")
        print(f"{mark} {st.get('country')} {st.get('name')} | {st.get('url')} | {st.get('type')} | {st.get('error') or ''}".rstrip(" |"))
        if st.get("status") != "ok":
            print(f"::warning title={args.tab}/{st.get('id')}::{st.get('error') or 'caída'}")
    for src in doc.get("sources", []):
        if src.get("status") != "ok":
            print(f"::warning title={args.tab}/{src['id']}::{src['status']} {src.get('error') or ''}".rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
