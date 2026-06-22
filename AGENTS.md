# AGENTS.md

## Project Intent

Skill Localizer is an Agent Skill that builds a derived Chinese catalog and search index for local Agent Skills.

It must remain usable by any coding agent that can read `SKILL.md` and run local Python scripts.

## Safety Rules

- Do not modify scanned skill folders.
- Keep source skill names, paths, and original descriptions intact.
- Write generated cache files only under the configured Skill Localizer cache directory.
- Keep hook behavior optional, fail-open, and disableable with `SKILL_LOCALIZER_DISABLE=1`.
- Do not add network calls to scanning, indexing, search, or catalog generation.

## Validation

Run before publishing changes:

```bash
python3 -m py_compile scripts/*.py
python3 -m unittest tests/test_portability.py
python3 scripts/skill_index.py refresh --if-stale
python3 scripts/skill_index.py doctor
python3 scripts/skill_index.py search "查找本地辅助工具" --top-k 3
python3 scripts/skill_index.py search "处理本地工作流" --top-k 3
```

If your Agent runtime provides a Skill validator, run it against this repository as an additional check.
