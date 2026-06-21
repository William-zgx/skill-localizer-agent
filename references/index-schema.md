# Index Schema

The Skill Localizer index is a derived cache. It is safe to delete and rebuild. It must not become the source of truth.

## Locations

Persistent outputs:

```text
${CODEX_HOME:-$HOME/.codex}/skill-localizer/zh-CN/skills.v2.json
${CODEX_HOME:-$HOME/.codex}/skill-localizer/zh-CN/catalog.md
${CODEX_HOME:-$HOME/.codex}/skill-localizer/zh-CN/display-overlay.v1.json
${CODEX_HOME:-$HOME/.codex}/skill-localizer/manifest.json
${CODEX_HOME:-$HOME/.codex}/skill-localizer/logs/refresh.log
```

Persistent writes outside `${CODEX_HOME:-$HOME/.codex}/skill-localizer/` are blocked by default.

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

## Document Fields

Each document is one Skill instance. Same-name Skills are not dropped.

```json
{
  "doc_id": "stable-path-hash",
  "name": "github",
  "qualified_name": "github:github",
  "display_name_zh": "代码托管协作",
  "display_title_zh": "代码托管协作",
  "display_summary_zh": "处理 GitHub 仓库、Issue、Pull Request、评论和代码协作任务。",
  "display_quality": {
    "level": "override",
    "warnings": []
  },
  "category": "github",
  "category_label_zh": "GitHub 协作",
  "path": "/absolute/path/SKILL.md",
  "skill_dir": "/absolute/path",
  "source": "plugin",
  "source_type": "plugin",
  "active": true,
  "plugin_id": "github",
  "marketplace": "openai-curated-remote",
  "description": "Original frontmatter description",
  "description_zh": "Chinese display description",
  "intent_zh": "Chinese routing intent",
  "keywords_zh": ["GitHub", "PR"],
  "aliases_zh": ["GitHub PR"],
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
  "qualified_name": "github:github",
  "path": "/absolute/path/SKILL.md",
  "active": true,
  "canonical": true,
  "display_title_zh": "代码托管协作",
  "display_summary_zh": "处理 GitHub 仓库、Issue、Pull Request、评论和代码协作任务。",
  "display_category_zh": "GitHub 协作",
  "search_terms_zh": ["代码托管协作", "GitHub", "PR"],
  "route_intent_zh": "当用户需要查看或操作 GitHub PR、Issue、评论、仓库状态时使用。",
  "display_quality": {
    "level": "override",
    "warnings": []
  },
  "original": {
    "name": "github",
    "qualified_name": "github:github",
    "path": "/absolute/path/SKILL.md",
    "description": "Original frontmatter description",
    "source": "plugin",
    "source_type": "plugin",
    "plugin_id": "github",
    "marketplace": "openai-curated-remote"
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

Default refresh scans:

- `${CODEX_HOME:-$HOME/.codex}/skills`, including `.system`
- `$HOME/.agents/skills`
- `/etc/codex/skills` when present
- plugin cache roots under `${CODEX_HOME:-$HOME/.codex}/plugins/cache`

Plugin roots from enabled plugins are active. Other plugin cache roots may be indexed as inactive so the catalog can explain cached but unavailable Skills.

## Refresh Safety

- `refresh --if-stale` compares `path + size + mtime_ns` from `SKILL.md` and `agents/openai.yaml`.
- Rebuilds use a lock directory to avoid concurrent writers.
- JSON, catalog, and display overlay files are written through temporary files and atomic replacement.
- `SKILL_LOCALIZER_DISABLE=1` exits successfully without writing.
- Hook commands are fail-open and never block Codex work.

## Hook Safety

The optional hook must:

- never modify source Skills
- never require network access
- redirect output away from the UI
- exit `0` even when refresh fails
- be installed only by explicit user request
