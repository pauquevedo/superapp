"""Assemble the folder GitHub Pages publishes: only what the browser needs.

    python -m pipeline.site --out _site

It copies index.html, tabs.json, assets/ and the SA-5000 page (sa5000/, published at /superapp/sa5000/ while it is
on trial), and from data/ only the files of tabs that are public and build data today. A data file left behind by a
tab that later became private is never published.
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from .registry import build_list, load_tabs


def build_site(root: Path, out: Path) -> Path:
    root, out = Path(root), Path(out)
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    shutil.copy2(root / "index.html", out / "index.html")
    shutil.copy2(root / "tabs.json", out / "tabs.json")
    for name in ("manifest.webmanifest", "sw.js"):  # install as an app on the phone, open without a connection
        if (root / name).is_file():
            shutil.copy2(root / name, out / name)
    if (root / "assets").is_dir():
        shutil.copytree(root / "assets", out / "assets")
    if (root / "sa5000").is_dir():
        shutil.copytree(root / "sa5000", out / "sa5000")
    for tab_id in build_list(load_tabs(root / "tabs.json")):
        src = root / "data" / f"{tab_id}.json"
        if src.is_file():
            shutil.copy2(src, out / "data" / src.name)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.site", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="_site")
    args = parser.parse_args(argv)
    out = build_site(Path(args.root), Path(args.out))
    files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
    print(f"{out}: {len(files)} archivos")
    for f in files:
        print(f"  {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
