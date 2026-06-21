#!/usr/bin/env python3
"""Compatibility wrapper for searching the Skill Localizer v2 index."""

from __future__ import annotations

import argparse
import json
import sys

sys.dont_write_bytecode = True

from skill_localizer_lib import default_index_path, load_json, load_or_refresh_index, render_search_markdown, search_index


def main() -> int:
    parser = argparse.ArgumentParser(description="Search the local skill-localizer index.")
    parser.add_argument("query", nargs="?", help="Chinese or English search query.")
    parser.add_argument("--query", dest="query_flag", help="Chinese or English search query.")
    parser.add_argument("--index", default=str(default_index_path()), help="Index JSON path, or '-' for stdin.")
    parser.add_argument("--top-k", "--limit", type=int, default=5)
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--show", choices=["brief", "normal", "evidence"], default="normal")
    parser.add_argument("--skill", help="Show one exact skill name or qualified name.")
    parser.add_argument("--include-duplicates", action="store_true", help="Compatibility no-op; v2 always indexes duplicate instances.")
    parser.add_argument("--include-inactive", action="store_true")
    args = parser.parse_args()

    query = args.query_flag or args.query
    if not query and not args.skill:
        parser.error("provide a query or --skill")
    index = load_json(args.index) if args.index else load_or_refresh_index()
    if args.skill:
        results = [
            dict(doc, score=999.0, matched_terms=[args.skill], match_reasons=["精确 Skill 名称查询"])
            for doc in index.get("documents", [])
            if doc.get("name") == args.skill or doc.get("qualified_name") == args.skill
        ]
    else:
        results = search_index(index, query or "", top_k=args.top_k, include_inactive=args.include_inactive)

    if args.format == "json":
        print(json.dumps({"ok": True, "query": query, "results": results}, ensure_ascii=False, indent=2))
    else:
        print(render_search_markdown(query or args.skill or "", results, args.show))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
