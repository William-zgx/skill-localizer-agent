#!/usr/bin/env python3
"""Install or uninstall the optional Skill Localizer refresh hooks."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path
from typing import Optional

sys.dont_write_bytecode = True

from skill_localizer_lib import codex_home


HOOK_MARKER = "skill-localizer-refresh"


def hook_command(skill_dir: Optional[Path] = None) -> str:
    if skill_dir is None:
        script = codex_home() / "skills" / "skill-localizer" / "scripts" / "skill_index.py"
    else:
        script = Path(skill_dir).expanduser() / "scripts" / "skill_index.py"
    quoted = shlex.quote(str(script))
    return (
        "SKILL_LOCALIZER_DISABLE=${SKILL_LOCALIZER_DISABLE:-0}; "
        '[ "$SKILL_LOCALIZER_DISABLE" = "1" ] && exit 0; '
        f"python3 {quoted} refresh --if-stale --quiet --source hook >/dev/null 2>&1 || true"
    )


def session_hook_entry(skill_dir: Optional[Path] = None) -> dict:
    return {
        "matcher": "startup|resume|clear|compact",
        "hooks": [
            {
                "type": "command",
                "command": hook_command(skill_dir=skill_dir),
                "timeout": 5,
                "statusMessage": "Refreshing Skill Chinese index",
                "metadata": {"id": HOOK_MARKER, "event": "SessionStart"},
            }
        ],
    }


def prompt_hook_entry(skill_dir: Optional[Path] = None) -> dict:
    return {
        "hooks": [
            {
                "type": "command",
                "command": hook_command(skill_dir=skill_dir),
                "timeout": 5,
                "metadata": {"id": HOOK_MARKER, "event": "UserPromptSubmit"},
            }
        ],
    }


def load_hooks(path: Path) -> dict:
    if not path.exists():
        return {"hooks": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_save_hooks(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    json.loads(text)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def is_localizer_entry(entry: dict) -> bool:
    return any(h.get("metadata", {}).get("id") == HOOK_MARKER for h in entry.get("hooks", []))


def remove_existing(data: dict) -> None:
    hooks = data.setdefault("hooks", {})
    for event in ("SessionStart", "UserPromptSubmit"):
        existing = hooks.get(event, [])
        hooks[event] = [entry for entry in existing if not is_localizer_entry(entry)]


def install(path: Path, dry_run: bool, skill_dir: Optional[Path] = None) -> None:
    data = load_hooks(path)
    hooks = data.setdefault("hooks", {})
    remove_existing(data)
    hooks.setdefault("SessionStart", []).append(session_hook_entry(skill_dir=skill_dir))
    hooks.setdefault("UserPromptSubmit", []).append(prompt_hook_entry(skill_dir=skill_dir))
    if dry_run:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        atomic_save_hooks(path, data)
        print(path)


def uninstall(path: Path, dry_run: bool) -> None:
    data = load_hooks(path)
    remove_existing(data)
    if dry_run:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        atomic_save_hooks(path, data)
        print(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Install or uninstall optional Skill Localizer refresh hooks.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--install", action="store_true")
    action.add_argument("--uninstall", action="store_true")
    parser.add_argument("--hooks-json", default=str(codex_home() / "hooks.json"))
    parser.add_argument(
        "--skill-dir",
        type=Path,
        help="Skill Localizer install directory to target in installed hook commands.",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    path = Path(args.hooks_json).expanduser()
    if args.install:
        install(path, args.dry_run, skill_dir=args.skill_dir)
    else:
        uninstall(path, args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
