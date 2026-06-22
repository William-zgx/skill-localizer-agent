#!/usr/bin/env python3
"""Compatibility wrapper for building the Skill Localizer v2 index."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from skill_localizer_lib import (
    build_index,
    build_scan,
    default_index_path,
    dump_json,
    load_json,
    refresh_if_needed,
    render_catalog_markdown,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a local Chinese-searchable skill index.")
    parser.add_argument("--scan", help="Existing scan JSON path, or '-' for stdin. If omitted, scan v2 roots directly.")
    parser.add_argument("--root", "--skills-dir", action="append", help="Skill root to scan when --scan is omitted.")
    parser.add_argument("--index", "--output", default=str(default_index_path()), help="Output index path, or '-' for stdout.")
    parser.add_argument("--catalog", help="Optional catalog markdown path. Persistent writes must be under the configured Skill Localizer cache directory.")
    parser.add_argument("--dedupe", choices=["none", "name", "path"], default="none", help="Kept for compatibility; v2 always indexes every Skill instance.")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--active-only", action="store_true")
    parser.add_argument("--if-stale", action="store_true")
    args = parser.parse_args()

    if not args.scan and not args.root and args.index == str(default_index_path()) and not args.catalog:
        result = refresh_if_needed(if_stale=args.if_stale, quiet=False, source="build_index", include_inactive_plugins=not args.active_only)
        return 0 if result.get("ok") else 1

    if args.scan:
        scan = load_json(args.scan)
    else:
        scan = build_scan(roots=args.root, include_inactive_plugins=not args.active_only)
    if args.strict and scan.get("errors"):
        return 4
    index = build_index(scan)
    if args.index == "-":
        dump_json(index, "-", compact=args.compact)
    else:
        dump_json(index, args.index, compact=args.compact, safe=True)
        print(args.index)
        print(f"documents={len(index['documents'])}")
    if args.catalog:
        from skill_localizer_lib import atomic_write_text

        atomic_write_text(render_catalog_markdown(index, include_inactive=True), Path(args.catalog), safe=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
