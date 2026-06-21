# Skill Localizer

Skill Localizer is a Chinese catalog, search, and routing helper for local Agent Skills.

Skill Localizer 是一个面向 Agent Skill 的中文目录、中文检索和路由辅助工具。它读取本地已安装的 `SKILL.md`，生成派生中文索引，帮助 Agent 用中文找到合适的 Skill，同时不修改任何原始 Skill 文件。

It scans installed `SKILL.md` files, builds a derived Chinese index, and helps agents answer questions like "which skill should handle this task?" without changing the original skill folders.

## What It Does

- Builds a Chinese Skill catalog from local skill metadata.
- Searches skills with Chinese or English queries.
- Keeps exact skill names and paths unchanged.
- Supports active and cached plugin skills.
- Refreshes automatically through optional Codex hooks.
- Works as a general Agent Skill for any agent that can read `SKILL.md` and run local scripts.
- Keeps the original runtime UI unchanged; Chinese display is provided through the generated catalog and router output.

## Install

Copy this repository folder into a skill root that your agent scans.

For Codex:

```bash
mkdir -p ~/.codex/skills
cp -R skill-localizer ~/.codex/skills/skill-localizer
```

For other agent runtimes, place the folder wherever that runtime discovers skills, then ensure the agent can:

- read `SKILL.md`
- execute Python scripts from `scripts/`
- preserve generated cache files outside the scanned Skill folders

## Usage

Refresh the index:

```bash
python3 scripts/skill_index.py refresh --if-stale
```

Search in Chinese:

```bash
python3 scripts/skill_index.py search "创建 API key" --top-k 5
```

Show the Chinese catalog:

```bash
python3 scripts/skill_index.py catalog --include-inactive
```

Check health:

```bash
python3 scripts/skill_index.py doctor
```

Typical Chinese routing flow:

```bash
python3 scripts/skill_index.py refresh --if-stale --quiet
python3 scripts/skill_index.py search "我要创建 OpenAI API key" --top-k 5
```

The agent should read the highest-confidence matching `SKILL.md` before using that Skill.

## Outputs

By default, persistent outputs are written under:

```text
~/.codex/skill-localizer/
```

The main files are:

- `zh-CN/skills.v2.json`
- `zh-CN/catalog.md`
- `manifest.json`
- `logs/refresh.log`

The generated index is a cache. Delete it at any time and rebuild it with `refresh`.

## Optional Codex Hook

To refresh automatically on session start and prompt submit:

```bash
python3 scripts/install_hook.py --install
```

To disable hook refresh temporarily:

```bash
export SKILL_LOCALIZER_DISABLE=1
```

To uninstall:

```bash
python3 scripts/install_hook.py --uninstall
```

## Safety Model

Skill Localizer treats installed skills as read-only input.

It must not modify scanned `SKILL.md`, `agents/openai.yaml`, scripts, references, or assets in other skill folders. Persistent writes are restricted to the Skill Localizer cache directory unless a command explicitly writes to stdout.

This project does not provide a native Codex overlay or global i18n layer. It provides a derived Chinese catalog and router that agents can consult before selecting a Skill.

## Compatibility

The primary v2 entrypoint is:

```bash
python3 scripts/skill_index.py
```

Compatibility wrappers are kept for existing workflows:

- `scripts/scan_skills.py`
- `scripts/build_index.py`
- `scripts/search_index.py`

## Development

Run validation:

```bash
python3 -m py_compile scripts/*.py
python3 scripts/skill_index.py refresh --if-stale
python3 scripts/skill_index.py doctor
```

If Codex's skill validator is available:

```bash
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py .
```

## License

MIT. See [LICENSE](LICENSE).
