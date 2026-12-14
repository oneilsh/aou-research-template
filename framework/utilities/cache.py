"""List the query cache written by cached_query() (framework/shared/utilities.R).

The cache lives at $CACHE_ROOT (default data/cache/, gitignored). Each entry is
<name>_<key>.csv plus a <name>_<key>.sql sidecar holding the exact query, and a
row in manifest.csv saying who made it, from which CDR, when, and how big it is.

The cache stays inside the secure environment. It never crosses the air-gap.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

_COLUMNS = ("name", "key", "backend", "cdr", "experiment", "created_utc",
            "rows", "query_seconds")


def default_cache_root() -> Path:
    return Path(os.environ.get("CACHE_ROOT") or "data/cache").expanduser()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache-root", default=None, help="default: $CACHE_ROOT or data/cache")
    args = p.parse_args(argv)
    root = Path(args.cache_root).expanduser() if args.cache_root else default_cache_root()
    manifest = root / "manifest.csv"
    if not manifest.exists():
        print(f"No cache manifest at {manifest}")
        return 0
    with manifest.open(newline="") as f:
        rows = [[r.get(c, "") for c in _COLUMNS] for r in csv.DictReader(f)]
    table = [list(_COLUMNS)] + rows
    widths = [max(len(r[i]) for r in table) for i in range(len(_COLUMNS))]
    for r in table:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip())
    print(f"\n{len(rows)} entr{'y' if len(rows) == 1 else 'ies'} in {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
