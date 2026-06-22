#!/usr/bin/env python3
"""Portability contract tests for non-Codex Skill Localizer installs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import install_hook  # noqa: E402
import skill_localizer_lib as lib  # noqa: E402


@contextmanager
def patched_env(**updates: str):
    old = {key: os.environ.get(key) for key in updates}
    try:
        for key, value in updates.items():
            os.environ[key] = value
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def write_skill(root: Path, name: str = "portable-demo") -> Path:
    skill_dir = root / name
    skill_dir.mkdir(parents=True)
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text(
        "---\n"
        f"name: {name}\n"
        "description: Demonstrates a portable non-Codex skill root.\n"
        "---\n\n"
        "# Portable Demo\n",
        encoding="utf-8",
    )
    return skill_md


class PortabilityTests(unittest.TestCase):
    def test_cache_home_prefers_skill_localizer_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "agent-cache" / "skill-localizer"
            codex = Path(tmp) / "codex-home"
            with patched_env(SKILL_LOCALIZER_HOME=str(cache), CODEX_HOME=str(codex)):
                self.assertEqual(lib.cache_home(), cache)
                self.assertEqual(lib.default_index_path(), cache / "zh-CN" / "skills.v2.json")

    def test_default_scan_roots_can_come_from_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "agent-skills"
            codex_home = Path(tmp) / "codex-home"
            write_skill(root, "portable-env-root")
            write_skill(codex_home / "skills", "portable-default-root")
            with patched_env(
                SKILL_LOCALIZER_ROOTS=str(root),
                SKILL_LOCALIZER_HOME=str(Path(tmp) / "cache"),
                CODEX_HOME=str(codex_home),
            ):
                scan = lib.build_scan(include_inactive_plugins=False)
            names = {skill["name"] for skill in scan["skills"]}
            self.assertIn("portable-env-root", names)
            self.assertIn("portable-default-root", names)

    def test_refresh_accepts_explicit_root_and_custom_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "runtime-skills"
            cache = Path(tmp) / "runtime-cache"
            write_skill(root, "portable-refresh-root")
            env = os.environ.copy()
            env.update(
                {
                    "SKILL_LOCALIZER_HOME": str(cache),
                    "PYTHONDONTWRITEBYTECODE": "1",
                }
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "skill_index.py"),
                    "refresh",
                    "--root",
                    str(root),
                    "--source",
                    "test",
                ],
                cwd=str(REPO_ROOT),
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            index = json.loads((cache / "zh-CN" / "skills.v2.json").read_text(encoding="utf-8"))
            self.assertEqual({doc["name"] for doc in index["documents"]}, {"portable-refresh-root"})

    def test_hook_command_can_target_installed_skill_directory(self) -> None:
        skill_dir = Path("/opt/example-agent/skills/skill-localizer")
        command = install_hook.hook_command(skill_dir=skill_dir)
        self.assertIn(str(skill_dir / "scripts" / "skill_index.py"), command)
        self.assertNotIn("/.codex/skills/skill-localizer", command)


if __name__ == "__main__":
    unittest.main()
