# Skill Localizer

Skill Localizer is a Chinese display overlay, catalog, search, and routing helper for local Agent Skills.

Skill Localizer 是一个面向 Agent Skill 的中文展示层、中文目录、中文检索和路由辅助工具。它读取本地已安装的 `SKILL.md`，生成派生中文索引和展示 overlay，帮助用户在 Skill 选择入口看懂中文说明，也帮助 Agent 用中文找到合适的 Skill，同时不修改任何原始 Skill 文件。

It scans installed `SKILL.md` files, builds a derived Chinese index plus a display overlay, and helps agents answer questions like "which skill should handle this task?" without changing the original skill folders.

## What It Does

- Builds a Chinese Skill picker display overlay from local skill metadata.
- Builds a Chinese Skill catalog from the same local metadata.
- Searches skills with Chinese or English queries, folding duplicate Skill instances by default.
- Keeps exact skill names and paths unchanged.
- Supports active and cached plugin skills.
- Can refresh through optional runtime adapters, including Codex hooks.
- Works as a general Agent Skill for any agent that can read `SKILL.md` and run local scripts.
- Provides a fail-open overlay contract for picker UIs; the selected entry still resolves to the original `SKILL.md`.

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

## Configuration

Generic / 通用配置:

- `SKILL_LOCALIZER_HOME`: generated cache directory for the index, catalog, display overlay, manifest, and logs.
- `SKILL_LOCALIZER_ROOTS`: additional Skill roots for default discovery, separated by the OS path separator (`:` on POSIX).
- `SKILL_LOCALIZER_DISABLE_DEFAULT_ROOTS=1`: scan only `SKILL_LOCALIZER_ROOTS` when no explicit `--root` is passed.
- `SKILL_LOCALIZER_DISABLE=1`: disable refresh work and exit successfully.

If `SKILL_LOCALIZER_HOME` is unset, the backward-compatible default is:

```text
${CODEX_HOME:-$HOME/.codex}/skill-localizer/
```

Default discovery scans local Agent Skill roots and Codex-compatible roots when they exist. `SKILL_LOCALIZER_ROOTS` adds roots to that default set.

Root flags / 根目录参数:

- `refresh --root PATH` / `refresh --skills-dir PATH` scans the explicit root(s) for that refresh.
- `scan --root PATH` / `scan --skills-dir PATH` scans the explicit root(s) without writing source Skill folders.

## Usage

Refresh the index:

```bash
python3 scripts/skill_index.py refresh --if-stale
```

Search in Chinese:

```bash
python3 scripts/skill_index.py search "查找本地辅助工具" --top-k 5
```

Show the Chinese catalog:

```bash
python3 scripts/skill_index.py catalog --include-inactive
```

Show the Chinese display overlay for Skill picker UIs:

```bash
python3 scripts/skill_index.py display --format json
python3 scripts/skill_index.py display --format markdown
```

Check health:

```bash
python3 scripts/skill_index.py doctor
```

Typical Chinese routing flow:

```bash
python3 scripts/skill_index.py refresh --if-stale --quiet
python3 scripts/skill_index.py search "我要处理本地工作流" --top-k 5
```

The agent should read the highest-confidence matching `SKILL.md` before using that Skill.

## Display Overlay

`refresh` writes `zh-CN/display-overlay.v1.json` alongside the v2 index. A Skill picker can consume this file to show a pure Chinese primary UI while keeping original Skill identity hidden in metadata.

Picker integration should:

- match overlay entries by `path` first, then `qualified_name`
- display `display_title_zh`, `display_summary_zh`, and `display_category_zh`
- search across `search_terms_zh`
- resolve selection back to `original.path` or `original.qualified_name`
- fail open to the original English metadata when the overlay is missing, stale, or unreadable

## Outputs

By default, persistent outputs are written under:

```text
${SKILL_LOCALIZER_HOME}/
```

When `SKILL_LOCALIZER_HOME` is unset, the backward-compatible default is `${CODEX_HOME:-$HOME/.codex}/skill-localizer/`.

The main files are:

- `zh-CN/skills.v2.json`
- `zh-CN/catalog.md`
- `zh-CN/display-overlay.v1.json`
- `manifest.json`
- `logs/refresh.log`

The generated index is a cache. Delete it at any time and rebuild it with `refresh`.

## Optional Codex Adapter Hook

Codex integration is optional. It is an adapter for Codex hook events, not the universal integration path for all Agent Skill runtimes.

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

It must not modify scanned `SKILL.md`, optional agent metadata, scripts, references, or assets in other skill folders. Persistent writes are restricted to the configured Skill Localizer cache directory unless a command explicitly writes to stdout. Scanning, indexing, search, catalog generation, and display overlay generation must not use network calls.

This project provides the derived overlay contract and cache. Runtime picker code must opt in to consuming `display-overlay.v1.json`; if it does not, the original picker UI remains unchanged.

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
python3 -m unittest tests/test_portability.py
python3 scripts/skill_index.py refresh --if-stale
python3 scripts/skill_index.py doctor
python3 scripts/skill_index.py display --format json
python3 scripts/skill_index.py search "查找本地辅助工具" --top-k 3
python3 scripts/skill_index.py search "处理本地工作流" --top-k 3
```

If your Agent runtime provides a Skill validator, run it against this repository as an additional check.


## License

MIT. See [LICENSE](LICENSE).
