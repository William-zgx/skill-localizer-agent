#!/usr/bin/env python3
"""Unified Skill Localizer v2 command line interface."""

from __future__ import annotations

import argparse
import json
import sys

sys.dont_write_bytecode = True

from skill_localizer_lib import (
    SCHEMA_VERSION,
    atomic_write_text,
    build_display_overlay,
    build_scan,
    default_catalog_path,
    default_display_overlay_path,
    default_index_path,
    doctor_index,
    dump_json,
    index_status,
    load_json,
    load_or_refresh_index,
    refresh_if_needed,
    render_catalog_markdown,
    render_display_overlay_markdown,
    render_search_markdown,
    search_index,
)


def cmd_refresh(args: argparse.Namespace) -> int:
    result = refresh_if_needed(
        if_stale=args.if_stale,
        quiet=args.quiet,
        source=args.source,
        include_inactive_plugins=not args.active_only,
        roots=args.root,
    )
    return 0 if result.get("ok") else 1


def cmd_search(args: argparse.Namespace) -> int:
    index = load_json(args.index) if args.index else load_or_refresh_index()
    results = search_index(
        index,
        args.query,
        top_k=args.top_k,
        include_inactive=args.include_inactive,
        include_duplicates=args.include_duplicates,
    )
    payload = {"ok": True, "query": args.query, "results": results, "index": args.index or str(default_index_path())}
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_search_markdown(args.query, results, show=args.show))
    return 0


def cmd_display(args: argparse.Namespace) -> int:
    index = load_json(args.index) if args.index else load_or_refresh_index()
    overlay = build_display_overlay(
        index,
        include_inactive=args.include_inactive,
        include_duplicates=args.include_duplicates,
    )
    if args.format == "json":
        if args.output:
            dump_json(overlay, args.output, compact=args.compact, safe=True)
        else:
            print(json.dumps(overlay, ensure_ascii=False, indent=None if args.compact else 2))
    else:
        text = render_display_overlay_markdown(overlay)
        if args.output:
            from pathlib import Path

            atomic_write_text(text, Path(args.output), safe=True)
        else:
            print(text, end="")
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    index = load_json(args.index) if args.index else load_or_refresh_index()
    if args.format == "json":
        docs = [doc for doc in index.get("documents", []) if args.include_inactive or doc.get("active", True)]
        print(json.dumps({"ok": True, "documents": docs}, ensure_ascii=False, indent=2))
    else:
        text = render_catalog_markdown(index, include_inactive=args.include_inactive)
        if args.output:
            from pathlib import Path

            atomic_write_text(text, Path(args.output), safe=True)
        else:
            print(text, end="")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    status = index_status()
    if args.format == "json":
        print(json.dumps({"ok": True, "status": status}, ensure_ascii=False, indent=2))
    else:
        print("Skill Localizer 状态")
        print(f"- schema: {status['schema_version']}")
        print(f"- index: {status['index_path']} ({'存在' if status['index_exists'] else '缺失'})")
        print(f"- catalog: {status['catalog_path']} ({'存在' if status['catalog_exists'] else '缺失'})")
        print(f"- display overlay: {status['display_overlay_path']} ({'存在' if status['display_overlay_exists'] else '缺失'})")
        print(f"- manifest: {status['manifest_path']} ({'存在' if status['manifest_exists'] else '缺失'})")
        if "documents" in status:
            print(f"- documents: {status['documents']} total / {status['active_documents']} active")
            print(f"- built_at: {status.get('built_at')}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    index = load_json(args.index) if args.index else load_or_refresh_index()
    result = doctor_index(index)
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("Skill Localizer 诊断")
        print(f"- ok: {result['ok']}")
        print(f"- documents: {result['documents']} total / {result['active_documents']} active")
        if result["missing_required"]:
            print(f"- 缺少关键 Skill: {', '.join(result['missing_required'])}")
        if result["missing_chinese_fields"]:
            print(f"- 缺少中文字段: {', '.join(result['missing_chinese_fields'][:10])}")
        print(f"- display overlay: {result['display_overlay_entries']} / expected {result['display_overlay_expected_entries']}")
        if result["missing_display_fields"]:
            print(f"- 缺少展示字段: {', '.join(result['missing_display_fields'][:10])}")
        if result["placeholder_display_fields"]:
            print(f"- 展示占位文案: {', '.join(result['placeholder_display_fields'][:10])}")
        if result["duplicate_display_entries"]:
            print(f"- 重复展示条目: {', '.join(result['duplicate_display_entries'][:10])}")
    return 0 if result.get("ok") else 2


def cmd_scan(args: argparse.Namespace) -> int:
    scan = build_scan(
        roots=args.root,
        include_system=args.include_system,
        include_archived=args.include_archived,
        follow_symlinks=args.follow_symlinks,
        include_inactive_plugins=not args.active_only,
        max_skill_bytes=args.max_skill_bytes,
    )
    if args.format == "summary":
        counts = scan["counts"]
        print("Skill scan summary")
        print(f"- schema: {SCHEMA_VERSION}")
        print(f"- roots: {counts['roots']}")
        print(f"- skills: {counts['skills']}")
        print(f"- active: {counts['active_skills']}")
        print(f"- inactive: {counts['inactive_skills']}")
        print(f"- warnings: {counts['warnings']}")
        print(f"- errors: {counts['errors']}")
        for source, count in sorted(counts.get("by_source_type", {}).items()):
            print(f"- {source}: {count}")
    elif args.format == "jsonl":
        for skill in scan.get("skills", []):
            print(json.dumps(skill, ensure_ascii=False))
    else:
        dump_json(scan, args.output, compact=args.compact, safe=args.output not in {None, "-"})
    return 4 if args.strict and scan.get("errors") else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Skill Localizer v2: Chinese catalog, search, and refresh for local Agent Skills.")
    sub = parser.add_subparsers(dest="command", required=True)

    refresh = sub.add_parser("refresh", help="Build or refresh the Chinese Skill index.")
    refresh.add_argument("--if-stale", action="store_true", help="Skip rebuild when manifest and index are current.")
    refresh.add_argument("--quiet", action="store_true", help="Suppress stdout; intended for hooks.")
    refresh.add_argument("--active-only", action="store_true", help="Exclude inactive plugin cache roots.")
    refresh.add_argument("--source", default="manual", help="Refresh source label for logs and manifest.")
    refresh.add_argument("--root", "--skills-dir", action="append", help="Skill root to scan. Defaults to configured/default local Agent Skill roots.")
    refresh.set_defaults(func=cmd_refresh)

    search = sub.add_parser("search", help="Search Skills with Chinese or English queries.")
    search.add_argument("query")
    search.add_argument("--top-k", "--limit", type=int, default=5)
    search.add_argument("--format", choices=["markdown", "json"], default="markdown")
    search.add_argument("--show", choices=["brief", "normal", "evidence"], default="normal")
    search.add_argument("--index", help="Index JSON path. Defaults to v2 cache path.")
    search.add_argument("--include-inactive", action="store_true")
    search.add_argument("--include-duplicates", action="store_true", help="Include non-canonical duplicate Skill instances.")
    search.set_defaults(func=cmd_search)

    display = sub.add_parser("display", help="Show the Chinese display overlay for Skill picker UIs.")
    display.add_argument("--format", choices=["markdown", "json"], default="markdown")
    display.add_argument("--index", help="Index JSON path. Defaults to v2 cache path.")
    display.add_argument("--include-inactive", action="store_true")
    display.add_argument("--include-duplicates", action="store_true", help="Include non-canonical duplicate Skill instances.")
    display.add_argument("--output", help=f"Optional output path. Defaults to stdout; refresh writes {default_display_overlay_path()}.")
    display.add_argument("--compact", action="store_true")
    display.set_defaults(func=cmd_display)

    catalog = sub.add_parser("catalog", help="Show the Chinese Skill catalog.")
    catalog.add_argument("--format", choices=["markdown", "json"], default="markdown")
    catalog.add_argument("--index", help="Index JSON path. Defaults to v2 cache path.")
    catalog.add_argument("--include-inactive", action="store_true")
    catalog.add_argument("--output", help="Optional output path for markdown catalog.")
    catalog.set_defaults(func=cmd_catalog)

    status = sub.add_parser("status", help="Show cache status.")
    status.add_argument("--format", choices=["text", "json"], default="text")
    status.set_defaults(func=cmd_status)

    doctor = sub.add_parser("doctor", help="Validate coverage and Chinese fields.")
    doctor.add_argument("--format", choices=["text", "json"], default="text")
    doctor.add_argument("--index", help="Index JSON path. Defaults to v2 cache path.")
    doctor.set_defaults(func=cmd_doctor)

    scan = sub.add_parser("scan", help="Scan Skill metadata without writing source Skill folders.")
    scan.add_argument("--root", "--skills-dir", action="append", help="Skill root to scan. Defaults to configured/default local Agent Skill roots.")
    scan.add_argument("--include-system", action="store_true", default=True)
    scan.add_argument("--include-archived", action="store_true")
    scan.add_argument("--follow-symlinks", action="store_true")
    scan.add_argument("--active-only", action="store_true")
    scan.add_argument("--max-skill-bytes", type=int, default=512 * 1024)
    scan.add_argument("--format", choices=["json", "jsonl", "summary"], default="json")
    scan.add_argument("--output", default="-")
    scan.add_argument("--compact", action="store_true")
    scan.add_argument("--strict", action="store_true")
    scan.set_defaults(func=cmd_scan)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
