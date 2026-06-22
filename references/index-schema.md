# Index Schema

The Skill Localizer index is a derived cache. It is safe to delete and rebuild. It must not become the source of truth.

## Locations

Persistent outputs:

```text
${SKILL_LOCALIZER_HOME}/zh-CN/skills.v2.json
${SKILL_LOCALIZER_HOME}/zh-CN/catalog.md
${SKILL_LOCALIZER_HOME}/zh-CN/display-overlay.v1.json
${SKILL_LOCALIZER_HOME}/manifest.json
${SKILL_LOCALIZER_HOME}/logs/refresh.log
```

`SKILL_LOCALIZER_HOME` is the configured cache directory. When unset, the backward-compatible default is `${CODEX_HOME:-$HOME/.codex}/skill-localizer/`.

Persistent writes outside the configured Skill Localizer cache directory are blocked by default.

## Top-Level Shape

```json
{
  "schema_version": 2,
  "locale": "zh-CN",
  "built_at": "2026-06-21T00:00:00Z",
  "generator": "skill-localizer",
  "source_scan": {
    "generated_at": "2026-06-21T00:00:00Z",
    "roots": [],
    "counts": {}
  },
  "dedupe": "none",
  "duplicates": {},
  "documents": [],
  "idf": {},
  "warnings": [],
  "errors": []
}
```

The refresh manifest also records `generator_files`, a list of Skill Localizer package files that affect generated output. `refresh --if-stale` rebuilds when any scanned Skill file or generator file changes.

## Document Fields

Each document is one Skill instance. Same-name Skills are not dropped.

```json
{
  "doc_id": "stable-path-hash",
  "name": "example-helper",
  "qualified_name": "example-pack:example-helper",
  "display_name_zh": "示例辅助工具",
  "display_title_zh": "示例辅助工具",
  "display_summary_zh": "处理示例工作流相关任务，帮助在本地 Skill 中选择对应能力。",
  "display_quality": {
    "level": "generated",
    "warnings": []
  },
  "category": "general",
  "category_label_zh": "通用工作流",
  "path": "/absolute/path/SKILL.md",
  "skill_dir": "/absolute/path",
  "source": "plugin",
  "source_type": "plugin",
  "active": true,
  "plugin_id": "example-pack",
  "marketplace": "example-marketplace",
  "description": "Original frontmatter description",
  "description_zh": "Chinese display description",
  "intent_zh": "Chinese routing intent",
  "keywords_zh": ["示例", "辅助"],
  "aliases_zh": ["示例辅助工具"],
  "headings": [],
  "resources": {
    "scripts": [],
    "references": [],
    "assets_count": 0
  },
  "stats": {
    "bytes": 123,
    "mtime_ns": 123,
    "sha256": "..."
  },
  "token_counts": {},
  "canonical": true,
  "duplicate_group": "",
  "warnings": []
}
```

## Display Overlay

`display-overlay.v1.json` is the picker-facing derived cache. It is safe to delete and rebuild. It does not replace the v2 index and must not become the source of truth.

```json
{
  "schema_version": 1,
  "locale": "zh-CN",
  "built_at": "2026-06-21T00:00:00Z",
  "generator": "skill-localizer",
  "source_index": {
    "schema_version": 2,
    "built_at": "2026-06-21T00:00:00Z",
    "documents": 458
  },
  "entries": []
}
```

Each entry is one picker-display candidate. Default overlay generation includes active canonical Skills only; debug views may opt into inactive or duplicate entries.

```json
{
  "doc_id": "stable-path-hash",
  "qualified_name": "example-pack:example-helper",
  "path": "/absolute/path/SKILL.md",
  "active": true,
  "canonical": true,
  "display_title_zh": "示例辅助工具",
  "display_summary_zh": "处理示例工作流相关任务，帮助在本地 Skill 中选择对应能力。",
  "display_category_zh": "通用工作流",
  "search_terms_zh": ["示例辅助工具", "示例", "辅助"],
  "route_intent_zh": "当用户需要通用工作流时，优先考虑 `example-pack:example-helper`。",
  "display_quality": {
    "level": "generated",
    "warnings": []
  },
  "original": {
    "name": "example-helper",
    "qualified_name": "example-pack:example-helper",
    "path": "/absolute/path/SKILL.md",
    "description": "Original frontmatter description",
    "source": "plugin",
    "source_type": "plugin",
    "plugin_id": "example-pack",
    "marketplace": "example-marketplace"
  }
}
```

Picker integration should:

- match by `path` first, then `qualified_name`
- display `display_title_zh`, `display_summary_zh`, and `display_category_zh`
- search against `search_terms_zh`
- resolve execution back to `original.path` or `original.qualified_name`
- fail open to original Skill metadata when the overlay is missing, stale, or unreadable

## Roots

Root selection is generic:

- `SKILL_LOCALIZER_ROOTS`, when set, adds Skill roots to default discovery. Use the OS path separator (`:` on POSIX).
- `SKILL_LOCALIZER_DISABLE_DEFAULT_ROOTS=1` disables built-in discovery roots so `SKILL_LOCALIZER_ROOTS` can define an isolated runtime build.
- `refresh --root PATH` / `refresh --skills-dir PATH` scans the explicit roots passed for that refresh.
- `scan --root PATH` / `scan --skills-dir PATH` scans the explicit roots passed for that scan without writing source Skill folders.

Default discovery also scans local Agent Skill roots and Codex-compatible locations when present:

- `$HOME/.agents/skills`
- `${CODEX_HOME:-$HOME/.codex}/skills`, including `.system`
- `/etc/codex/skills` when present
- plugin cache roots under `${CODEX_HOME:-$HOME/.codex}/plugins/cache`

Plugin roots from enabled plugins are active. Other plugin cache roots may be indexed as inactive so the catalog can explain cached but unavailable Skills.

## Refresh Safety

- `refresh --if-stale` compares `path + size + mtime_ns` from `SKILL.md`, optional agent metadata, and Skill Localizer generator files.
- Rebuilds use a lock directory to avoid concurrent writers.
- JSON, catalog, and display overlay files are written through temporary files and atomic replacement.
- Scanned Skill folders are read-only inputs.
- Scanning, indexing, search, catalog generation, and display overlay generation must not use network calls.
- `SKILL_LOCALIZER_DISABLE=1` exits successfully without writing.
- Hook commands are fail-open and never block runtime work.

## Optional Codex Hook Safety

The Codex hook is an optional adapter, not the universal integration path. It must:

- never modify source Skills
- never require network access
- redirect output away from the UI
- exit `0` even when refresh fails
- be installed only by explicit user request
