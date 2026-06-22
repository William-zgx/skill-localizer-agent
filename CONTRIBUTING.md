# Contributing

Thanks for improving Skill Localizer.

## Development Principles

- Keep scanned skill folders read-only.
- Write generated cache files only under the configured Skill Localizer cache directory.
- Prefer deterministic local scripts; do not add network calls to scanning, indexing, search, or catalog generation.
- Preserve exact skill names and paths in output.
- Add regression tests or documented manual checks for search-ranking changes.
- Treat Codex hooks as optional adapters, fail-open and disableable with `SKILL_LOCALIZER_DISABLE=1`.

## Local Checks

Run:

```bash
python3 -m py_compile scripts/*.py
python3 -m unittest tests/test_portability.py
python3 scripts/skill_index.py refresh --if-stale
python3 scripts/skill_index.py doctor
```

Recommended search checks:

```bash
python3 scripts/skill_index.py search "创建 API key" --top-k 3
python3 scripts/skill_index.py search "github pr" --top-k 3
python3 scripts/skill_index.py search "前端应用" --top-k 3
python3 scripts/skill_index.py search "浏览器控制" --top-k 3
```

If available, also run:

```bash
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py .
```

## Pull Requests

Please include:

- What changed.
- Why it changed.
- Validation commands and results.
- Any compatibility impact for existing `scan_skills.py`, `build_index.py`, or `search_index.py` users.
