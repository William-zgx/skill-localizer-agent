---
name: skill-localizer
description: Use when a Chinese-speaking user or Agent runtime needs to display, find, choose, compare, audit, explain, localize, or route among installed Agent Skills; when picker metadata should be shown in Chinese; or when maintaining a derived Chinese Skill index without modifying source Skill folders.
---

# Skill Localizer

Use this skill to show, search, route, and expose picker-facing Chinese display metadata for local Agent Skills without changing source Skill folders.

## Rules

- Never modify scanned Skill folders.
- Treat each `SKILL.md` as the source of truth.
- Write persistent outputs only under the configured Skill Localizer cache directory: `SKILL_LOCALIZER_HOME` when set, otherwise the Codex-compatible fallback `${CODEX_HOME:-$HOME/.codex}/skill-localizer/`.
- Keep exact Skill names, qualified names, and paths unchanged.
- Explain results in Chinese and include why a Skill matched.
- Read the top matching `SKILL.md` before relying on that Skill for task execution.
- Treat hooks as optional runtime adapters. Install or uninstall Codex hooks only when the user explicitly asks for automatic refresh.
- Keep picker display metadata derived and fail-open; selection must still resolve to the original Skill path or qualified name.
- Do not add network calls to scanning, indexing, searching, catalog generation, or picker display generation.

## Configuration

- `SKILL_LOCALIZER_HOME`: cache directory for generated index, catalog, display overlay, manifest, and logs.
- `SKILL_LOCALIZER_ROOTS`: optional list of additional Skill roots for default discovery, separated by the OS path separator (`:` on POSIX).
- `SKILL_LOCALIZER_DISABLE_DEFAULT_ROOTS=1`: scan only roots from `SKILL_LOCALIZER_ROOTS` when no explicit `--root` is passed.
- `SKILL_LOCALIZER_DISABLE=1`: disable refresh work and exit successfully.
- `refresh --root PATH` / `refresh --skills-dir PATH` and `scan --root PATH` / `scan --skills-dir PATH` scan the explicit roots passed for that command.

## Router Workflow

From the Skill Localizer directory, refresh the v2 index when it is missing or stale:

```bash
python3 scripts/skill_index.py refresh --if-stale --quiet
```

Search with the user's Chinese request:

```bash
python3 scripts/skill_index.py search "<query>" --top-k 5 --show normal
```

Show the Chinese catalog:

```bash
python3 scripts/skill_index.py catalog --include-inactive
```

Show the Chinese display overlay for Skill picker UIs:

```bash
python3 scripts/skill_index.py display --format json
```

Use the highest-confidence active result as a router hint. Read that result's `SKILL.md`, then follow its instructions normally.

## Scripts

- `scripts/skill_index.py`: unified v2 entrypoint for `refresh`, `search`, `display`, `catalog`, `status`, `doctor`, and `scan`.
- `scripts/scan_skills.py`: compatibility wrapper for v2 scanning.
- `scripts/build_index.py`: compatibility wrapper for v2 index generation.
- `scripts/search_index.py`: compatibility wrapper for v2 search.
- `scripts/install_hook.py`: optional Codex adapter hook installer for `SessionStart` and `UserPromptSubmit`.

## Outputs

- `${SKILL_LOCALIZER_HOME}/zh-CN/skills.v2.json`
- `${SKILL_LOCALIZER_HOME}/zh-CN/catalog.md`
- `${SKILL_LOCALIZER_HOME}/zh-CN/display-overlay.v1.json`
- `${SKILL_LOCALIZER_HOME}/manifest.json`
- `${SKILL_LOCALIZER_HOME}/logs/refresh.log`

If `SKILL_LOCALIZER_HOME` is unset, the backward-compatible default writes these files under `${CODEX_HOME:-$HOME/.codex}/skill-localizer/`.

## Schema

Read `references/index-schema.md` before changing index fields, refresh behavior, or hook behavior.
