#!/usr/bin/env python3
"""Distribution tests for keeping Skill Localizer generic."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
TESTS_DIR = REPO_ROOT / "tests"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(TESTS_DIR))

import skill_localizer_lib as lib  # noqa: E402
from test_portability import patched_env  # noqa: E402
from test_portability import write_skill  # noqa: E402


def _text_from_codes(codes: list[int]) -> str:
    return "".join(chr(code) for code in codes)


LEGACY_EXTERNAL_IDENTITY_CODES = [
    [111, 112, 101, 110, 97, 105, 45, 112, 108, 97, 116, 102, 111, 114, 109, 45, 97, 112, 105, 45, 107, 101, 121],
    [102, 114, 111, 110, 116, 101, 110, 100, 45, 97, 112, 112, 45, 98, 117, 105, 108, 100, 101, 114],
    [103, 104, 45, 102, 105, 120, 45, 99, 105],
    [103, 104, 45, 97, 100, 100, 114, 101, 115, 115, 45, 99, 111, 109, 109, 101, 110, 116, 115],
    [103, 105, 116, 104, 117, 98, 58, 103, 105, 116, 104, 117, 98],
]

LEGACY_EXTERNAL_EXAMPLE_CODES = [
    [79, 112, 101, 110, 65, 73, 32, 65, 80, 73, 32, 107, 101, 121],
    [103, 105, 116, 104, 117, 98, 32, 112, 114],
    [21069, 31471, 24212, 29992],
    [27983, 35272, 22120, 25511, 21046],
]


class GenericDistributionTests(unittest.TestCase):
    def test_packaged_source_does_not_embed_external_skill_identities(self) -> None:
        checked_roots = [
            REPO_ROOT / "scripts",
            REPO_ROOT / "references",
            REPO_ROOT / "README.md",
            REPO_ROOT / "SKILL.md",
            REPO_ROOT / "CONTRIBUTING.md",
            REPO_ROOT / "AGENTS.md",
            REPO_ROOT / "agents",
        ]
        package_text = "\n".join(
            path.read_text(encoding="utf-8") for path in self._files_under(checked_roots)
        )
        for identity in (_text_from_codes(codes) for codes in LEGACY_EXTERNAL_IDENTITY_CODES):
            self.assertNotIn(identity, package_text)

    def test_packaged_docs_do_not_use_external_skill_examples(self) -> None:
        docs = [REPO_ROOT / "README.md", REPO_ROOT / "SKILL.md", REPO_ROOT / "CONTRIBUTING.md", REPO_ROOT / "AGENTS.md"]
        docs_text = "\n".join(path.read_text(encoding="utf-8") for path in docs)
        for phrase in (_text_from_codes(codes) for codes in LEGACY_EXTERNAL_EXAMPLE_CODES):
            self.assertNotIn(phrase, docs_text)

    @staticmethod
    def _files_under(paths: list[Path]) -> list[Path]:
        files: list[Path] = []
        for path in paths:
            if path.is_file():
                files.append(path)
            elif path.is_dir():
                files.extend(child for child in path.rglob("*") if child.is_file() and child.suffix in {".py", ".md", ".yaml"})
        return files

    def test_doctor_has_no_fixed_external_skill_requirements(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            write_skill(root, "only-local-skill")
            scan = lib.build_scan(roots=[root], include_inactive_plugins=False)
            index = lib.build_index(scan)
            result = lib.doctor_index(index)
        self.assertEqual(result["missing_required"], [])
        self.assertTrue(result["ok"], result)

    def test_ci_named_skill_does_not_inject_github_display_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            write_skill(root, "beta-ci")
            scan = lib.build_scan(roots=[root], include_inactive_plugins=False)
            index = lib.build_index(scan)
            overlay = lib.build_display_overlay(index)
        fields: list[str] = []
        for entry in overlay["entries"]:
            fields.extend(
                [
                    entry.get("display_title_zh", ""),
                    entry.get("display_summary_zh", ""),
                    entry.get("display_category_zh", ""),
                    entry.get("route_intent_zh", ""),
                ]
            )
        rendered = "\n".join(fields)
        self.assertNotIn(_text_from_codes([71, 105, 116, 72, 117, 98]), rendered)

    def test_default_roots_can_be_disabled_for_isolated_runtime_builds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "isolated-skills"
            cache = Path(tmp) / "cache"
            codex_home = Path(tmp) / "codex-home"
            write_skill(root, "isolated-only")
            write_skill(codex_home / "skills", "default-root-skill")
            with patched_env(
                SKILL_LOCALIZER_ROOTS=str(root),
                SKILL_LOCALIZER_HOME=str(cache),
                SKILL_LOCALIZER_DISABLE_DEFAULT_ROOTS="1",
                CODEX_HOME=str(codex_home),
            ):
                scan = lib.build_scan(include_inactive_plugins=False)
        names = {skill["name"] for skill in scan["skills"]}
        self.assertEqual(names, {"isolated-only"})

    def test_manifest_staleness_includes_generator_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            write_skill(root, "manifest-demo")
            snapshot = lib.build_manifest_snapshot(roots=[root], include_inactive_plugins=False)
        self.assertTrue(lib.manifest_is_current(dict(snapshot), snapshot))
        changed = dict(snapshot)
        changed["generator_files"] = [dict(item) for item in snapshot["generator_files"]]
        changed["generator_files"][0]["mtime_ns"] += 1
        self.assertFalse(lib.manifest_is_current(snapshot, changed))

    def test_schema_documentation_uses_synthetic_examples(self) -> None:
        schema = (REPO_ROOT / "references" / "index-schema.md").read_text(encoding="utf-8")
        self.assertIn("example-helper", schema)
        for identity in (_text_from_codes(codes) for codes in LEGACY_EXTERNAL_IDENTITY_CODES):
            self.assertNotIn(identity, schema)


if __name__ == "__main__":
    unittest.main()
