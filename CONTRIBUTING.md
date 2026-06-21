# Contributing

Thanks for improving Skill Localizer.

## Development Principles

- Keep scanned skill folders read-only.
- Keep generated cache files out of git.
- Prefer deterministic local scripts over network calls.
- Preserve exact skill names and paths in output.
- Add regression tests or documented manual checks for search-ranking changes.

## Local Checks

Run:

```bash
python3 -m py_compile scripts/*.py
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

## Pull Requests

Please include:

- What changed.
- Why it changed.
- Validation commands and results.
- Any compatibility impact for existing `scan_skills.py`, `build_index.py`, or `search_index.py` users.
