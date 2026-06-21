---
name: skill-localizer
description: Chinese Skill display overlay, catalog, router, and refresh helper for local Codex Skills. Use when the user asks in Chinese to display, find, choose, compare, audit, explain, localize, or route to installed Skills; when slash/picker Skill metadata should be shown in Chinese; when Chinese prompts should match OpenAI, GitHub, browser, UI, testing, PDF, Lark/Feishu, internal platform, or plugin Skills; or when maintaining the derived Chinese Skill index without modifying original Skill folders.
---

# Skill Localizer

Use this skill to show, search, route, and expose picker-facing Chinese display metadata for local Codex Skills without changing source Skill folders.

## Rules

- Never modify scanned Skill folders.
- Treat each `SKILL.md` as the source of truth.
- Write persistent outputs only under `${CODEX_HOME:-$HOME/.codex}/skill-localizer/`.
- Keep exact Skill names, qualified names, and paths unchanged.
- Explain results in Chinese and include why a Skill matched.
- Read the top matching `SKILL.md` before relying on that Skill for task execution.
- Install or uninstall hooks only when the user explicitly asks for automatic refresh.
- Keep picker display metadata derived and fail-open; selection must still resolve to the original Skill path or qualified name.

## Router Workflow

Refresh the v2 index when it is missing or stale:

```bash
python3 ~/.codex/skills/skill-localizer/scripts/skill_index.py refresh --if-stale --quiet
```

Search with the user's Chinese request:

```bash
python3 ~/.codex/skills/skill-localizer/scripts/skill_index.py search "<query>" --top-k 5 --show normal
```

Show the Chinese catalog:

```bash
python3 ~/.codex/skills/skill-localizer/scripts/skill_index.py catalog --include-inactive
```

Show the Chinese display overlay for Skill picker UIs:

```bash
python3 ~/.codex/skills/skill-localizer/scripts/skill_index.py display --format json
```

Use the highest-confidence active result as a router hint. Read that result's `SKILL.md`, then follow its instructions normally.

## Scripts

- `scripts/skill_index.py`: unified v2 entrypoint for `refresh`, `search`, `display`, `catalog`, `status`, `doctor`, and `scan`.
- `scripts/scan_skills.py`: compatibility wrapper for v2 scanning.
- `scripts/build_index.py`: compatibility wrapper for v2 index generation.
- `scripts/search_index.py`: compatibility wrapper for v2 search.
- `scripts/install_hook.py`: optional hook installer for `SessionStart` and `UserPromptSubmit`.

## Outputs

- `~/.codex/skill-localizer/zh-CN/skills.v2.json`
- `~/.codex/skill-localizer/zh-CN/catalog.md`
- `~/.codex/skill-localizer/zh-CN/display-overlay.v1.json`
- `~/.codex/skill-localizer/manifest.json`
- `~/.codex/skill-localizer/logs/refresh.log`

## Schema

Read `references/index-schema.md` before changing index fields, refresh behavior, or hook behavior.
