#!/usr/bin/env python3
"""Compatibility wrapper for Skill Localizer v2 scan."""

from __future__ import annotations

import argparse
import json
import sys

sys.dont_write_bytecode = True

from skill_localizer_lib import MAX_DEFAULT_SKILL_BYTES, SCHEMA_VERSION, build_scan, dump_json


def print_summary(scan: dict) -> None:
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan local Agent Skills without modifying them.")
    parser.add_argument("--root", "--skills-dir", action="append", help="Skill root to scan. Defaults to configured/default local Agent Skill roots.")
    parser.add_argument("--include-system", action="store_true", default=True, help="Include .system skill folders. Enabled by default in v2.")
    parser.add_argument("--include-archived", action="store_true", help="Include .archived skill folders.")
    parser.add_argument("--follow-symlinks", action="store_true", help="Read symlinked SKILL.md files.")
    parser.add_argument("--active-only", action="store_true", help="Exclude inactive plugin cache roots.")
    parser.add_argument("--max-skill-bytes", type=int, default=MAX_DEFAULT_SKILL_BYTES)
    parser.add_argument("--format", choices=["json", "jsonl", "summary"], default="json")
    parser.add_argument("--output", default="-", help="Output path, or '-' for stdout. Persistent writes must be under the configured Skill Localizer cache directory.")
    parser.add_argument("--strict", action="store_true", help="Return non-zero when any parse errors occur.")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args()

    scan = build_scan(
        roots=args.root,
        include_system=args.include_system,
        include_archived=args.include_archived,
        follow_symlinks=args.follow_symlinks,
        include_inactive_plugins=not args.active_only,
        max_skill_bytes=args.max_skill_bytes,
    )
    if args.format == "summary":
        print_summary(scan)
    elif args.format == "jsonl":
        for skill in scan["skills"]:
            print(json.dumps(skill, ensure_ascii=False))
    else:
        dump_json(scan, args.output, compact=args.compact, safe=args.output != "-")
    if args.strict and scan["errors"]:
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
