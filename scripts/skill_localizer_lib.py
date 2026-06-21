#!/usr/bin/env python3
"""Shared helpers for skill-localizer v2 scripts."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]


SCHEMA_VERSION = 2
DEFAULT_LOCALE = "zh-CN"
MAX_DEFAULT_SKILL_BYTES = 512 * 1024
LOCK_TTL_SECONDS = 120
SESSION_REFRESH_DEBOUNCE_SECONDS = 300
PROMPT_REFRESH_DEBOUNCE_SECONDS = 30


CATEGORY_LABELS = {
    "ui-design": "界面与产品设计",
    "frontend": "前端应用",
    "testing": "测试与验证",
    "documents": "文档与文件处理",
    "collaboration": "协作与飞书/Lark",
    "internal-platform": "内部平台工具",
    "data": "数据与分析",
    "devops": "发布与运维",
    "observability": "监控与日志",
    "openai": "OpenAI 开发",
    "github": "GitHub 协作",
    "browser": "浏览器控制",
    "agent-workflow": "Agent 工作流",
    "media": "媒体与视觉资产",
    "general": "通用工作流",
}

KNOWN_ACTIVE_REMOTE_PLUGINS = {"github", "openai-developers", "product-design", "superpowers"}


CATEGORY_RULES = [
    ("openai", ["openai", "api-key", "api", "chatgpt", "agents-sdk", "responses"]),
    ("github", ["github", "pull", "request", "pr", "issue", "ci"]),
    ("browser", ["browser", "chrome", "playwright", "webgl", "three", "screenshot"]),
    ("frontend", ["frontend", "web", "react", "nextjs", "shadcn", "tailwind", "app", "ui"]),
    ("ui-design", ["ui", "ux", "design", "figma", "canva", "brand", "banner", "slides"]),
    ("testing", ["test", "testing", "qa", "emulator", "aitest", "bytest", "verify"]),
    ("documents", ["pdf", "doc", "docs", "document", "spreadsheet", "presentation", "bytedoc"]),
    ("collaboration", ["lark", "feishu", "calendar", "meeting", "minutes", "wiki", "sheet", "base"]),
    ("internal-platform", ["bytedance", "bytedcli", "bits", "bam", "tcc", "tce", "scm", "slardar"]),
    ("data", ["hive", "clickhouse", "sql", "data", "aeolus", "dorado", "tqs", "database", "rds"]),
    ("devops", ["deploy", "release", "pipeline", "ci", "goofy", "devbox"]),
    ("observability", ["log", "apm", "grafana", "slardar", "monitor"]),
    ("agent-workflow", ["skill", "agent", "subagent", "plan", "workflow", "mcp"]),
    ("media", ["image", "video", "remotion", "canvas", "visualization", "chart"]),
]


ZH_EXPANSIONS = {
    "api key": ["api", "key", "openai", "credential", "secret", "token"],
    "API key": ["api", "key", "openai", "credential", "secret", "token"],
    "密钥": ["key", "credential", "secret", "token", "auth"],
    "凭证": ["credential", "secret", "token", "auth", "api"],
    "前端": ["frontend", "web", "react", "nextjs", "ui", "html", "css"],
    "应用": ["app", "application", "frontend", "web"],
    "界面": ["ui", "ux", "frontend", "interface", "design"],
    "设计": ["design", "ui", "ux", "visual", "style", "figma"],
    "组件": ["component", "button", "modal", "form", "table"],
    "样式": ["style", "styling", "css", "tailwind", "shadcn"],
    "测试": ["test", "testing", "playwright", "qa", "verify"],
    "验证": ["verify", "validation", "test", "qa"],
    "浏览器": ["browser", "chrome", "playwright"],
    "控制": ["control", "use", "browser", "chrome"],
    "截图": ["screenshot", "browser", "playwright"],
    "三维": ["3d", "three", "threejs", "webgl", "scene", "canvas"],
    "3D": ["3d", "three", "threejs", "webgl", "scene", "canvas"],
    "场景": ["scene", "three", "threejs", "webgl", "canvas"],
    "文档": ["doc", "docs", "document", "documentation", "proposal", "spec"],
    "写作": ["writing", "doc", "communication", "proposal"],
    "pdf": ["pdf", "document", "render", "extract"],
    "PDF": ["pdf", "document", "render", "extract"],
    "飞书": ["feishu", "lark"],
    "会议": ["meeting", "minutes", "vc", "lark"],
    "消息": ["message", "im", "chat", "lark"],
    "表格": ["sheet", "sheets", "table", "base", "spreadsheet"],
    "幻灯片": ["slides", "presentation", "presentations"],
    "接口": ["api", "rpc", "http", "endpoint"],
    "服务": ["service", "psm", "platform"],
    "发布": ["release", "deploy", "ci", "pipeline"],
    "部署": ["deploy", "deployment", "vercel", "release"],
    "监控": ["monitor", "slardar", "grafana", "apm", "log"],
    "日志": ["log", "logs", "slardar"],
    "数据": ["data", "hive", "clickhouse", "sql", "query"],
    "实验": ["experiment", "ab", "libra"],
    "权限": ["permission", "auth", "iam"],
    "存储": ["storage", "tos", "cache", "rds"],
    "数据库": ["database", "db", "rds", "sql", "mysql"],
    "模型": ["model", "ai", "ml", "aigc"],
    "安装": ["install", "installer", "setup", "skill"],
    "skill": ["skill", "skills"],
    "Skill": ["skill", "skills"],
}


SPECIAL_SKILL_TEXT = {
    "openai-platform-api-key": {
        "description_zh": "创建、选择并安全写入 OpenAI API Key，适合配置 OPENAI_API_KEY、sk-proj 密钥和本地环境文件。",
        "intent_zh": "当用户需要创建、保存、确认或配置 OpenAI API Key 时使用。",
        "keywords_zh": ["OpenAI", "API Key", "密钥", "凭证", "环境变量", "OPENAI_API_KEY"],
    },
    "github": {
        "description_zh": "处理 GitHub 仓库、Issue、Pull Request、评论和代码协作任务。",
        "intent_zh": "当用户需要查看或操作 GitHub PR、Issue、评论、仓库状态时使用。",
        "keywords_zh": ["GitHub", "PR", "Pull Request", "Issue", "代码仓库"],
    },
    "gh-fix-ci": {
        "description_zh": "调查并修复 GitHub PR 或分支上的 CI 失败。",
        "intent_zh": "当用户需要修复 GitHub CI、检查失败流水线或重新验证 PR 时使用。",
        "keywords_zh": ["GitHub", "CI", "PR", "失败", "流水线"],
    },
    "gh-address-comments": {
        "description_zh": "处理 GitHub PR 评论和 review comment，并推动代码修改闭环。",
        "intent_zh": "当用户需要回复或落实 GitHub PR 评论时使用。",
        "keywords_zh": ["GitHub", "PR", "评论", "Review"],
    },
    "frontend-app-builder": {
        "description_zh": "构建可运行的前端应用，覆盖页面、组件、交互、样式和验证。",
        "intent_zh": "当用户要做前端应用、网页工具、React/Next.js 页面或 UI 工作流时使用。",
        "keywords_zh": ["前端", "应用", "React", "Next.js", "网页", "UI"],
    },
    "control-in-app-browser": {
        "description_zh": "控制 Codex 内置浏览器完成网页访问、调试、截图和交互验证。",
        "intent_zh": "当用户需要使用内置浏览器打开页面、测试网页或检查交互时使用。",
        "keywords_zh": ["浏览器", "控制", "截图", "网页测试", "Playwright"],
    },
    "control-chrome": {
        "description_zh": "控制用户 Chrome 浏览器完成网页操作、调试和资料访问。",
        "intent_zh": "当用户明确需要使用 Chrome 或当前 Chrome 资料进行网页操作时使用。",
        "keywords_zh": ["Chrome", "浏览器", "控制", "网页"],
    },
    "imagegen": {
        "description_zh": "生成或编辑位图图片，用于照片、插画、纹理、图标素材和视觉 mockup。",
        "intent_zh": "当用户需要创建或修改图片资产，而不是改代码或 SVG 时使用。",
        "keywords_zh": ["图片", "生成", "编辑", "视觉资产", "位图"],
    },
    "openai-docs": {
        "description_zh": "查询 OpenAI 与 Codex 官方文档，回答 API、模型、Codex 配置和产品能力问题。",
        "intent_zh": "当用户询问 OpenAI 产品、Codex 行为、API 文档或最新模型信息时使用。",
        "keywords_zh": ["OpenAI", "Codex", "官方文档", "API", "模型"],
    },
    "skill-localizer": {
        "description_zh": "用中文搜索、解释、选择本地 Codex Skill，并生成中文 Skill 目录。",
        "intent_zh": "当用户用中文查找、比较、审计或解释本地 Skill 时使用。",
        "keywords_zh": ["Skill", "中文", "搜索", "目录", "本地化"],
    },
}


@dataclass(frozen=True)
class RootSpec:
    root: Path
    source_type: str
    active: bool
    plugin_id: str = ""
    marketplace: str = ""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()


def cache_home() -> Path:
    return codex_home() / "skill-localizer"


def default_index_path(locale: str = DEFAULT_LOCALE) -> Path:
    return cache_home() / locale / "skills.v2.json"


def legacy_index_path(locale: str = DEFAULT_LOCALE) -> Path:
    return cache_home() / locale / "skills.json"


def default_catalog_path(locale: str = DEFAULT_LOCALE) -> Path:
    return cache_home() / locale / "catalog.md"


def manifest_path() -> Path:
    return cache_home() / "manifest.json"


def refresh_log_path() -> Path:
    return cache_home() / "logs" / "refresh.log"


def lock_path() -> Path:
    return cache_home() / ".refresh.lock"


def assert_safe_output(path: Path) -> None:
    resolved = path.expanduser().resolve()
    allowed = cache_home().resolve()
    if allowed != resolved and allowed not in resolved.parents:
        raise ValueError(f"persistent output must be inside {allowed}: {resolved}")


def append_log(message: str) -> None:
    path = refresh_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{now_iso()} {message}\n")


def load_json(path_or_dash: str | Path) -> Any:
    if str(path_or_dash) == "-":
        return json.load(sys.stdin)
    with Path(path_or_dash).expanduser().open("r", encoding="utf-8") as f:
        return json.load(f)


def dump_json(data: Any, path_or_dash: str | Path | None, compact: bool = False, safe: bool = True) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=None if compact else 2)
    if not path_or_dash or str(path_or_dash) == "-":
        print(text)
        return
    path = Path(path_or_dash).expanduser()
    if safe:
        assert_safe_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def atomic_write_text(text: str, path: Path, safe: bool = True) -> None:
    path = path.expanduser()
    if safe:
        assert_safe_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def atomic_write_json(data: Any, path: Path, compact: bool = False, safe: bool = True) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=None if compact else 2) + "\n"
    json.loads(text)
    atomic_write_text(text, path, safe=safe)


@contextmanager
def refresh_lock(ttl_seconds: int = LOCK_TTL_SECONDS):
    path = lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    acquired = False
    try:
        try:
            path.mkdir()
            acquired = True
            (path / "owner.json").write_text(
                json.dumps({"pid": os.getpid(), "created_at": now_iso()}, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except FileExistsError:
            try:
                age = time.time() - path.stat().st_mtime
            except FileNotFoundError:
                age = 0
            if age > ttl_seconds:
                shutil.rmtree(path, ignore_errors=True)
                path.mkdir()
                acquired = True
                (path / "owner.json").write_text(
                    json.dumps({"pid": os.getpid(), "created_at": now_iso(), "recovered_stale": True}, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            else:
                yield False
                return
        yield acquired
    finally:
        if acquired:
            shutil.rmtree(path, ignore_errors=True)


def read_text_lossy(path: Path, max_bytes: int | None = None) -> tuple[str, list[str]]:
    warnings: list[str] = []
    raw = path.read_bytes()
    if max_bytes is not None and len(raw) > max_bytes:
        raw = raw[:max_bytes]
        warnings.append("TRUNCATED_BY_MAX_BYTES")
    try:
        return raw.decode("utf-8"), warnings
    except UnicodeDecodeError:
        warnings.append("NON_UTF8_REPLACED")
        return raw.decode("utf-8", errors="replace"), warnings


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def stable_doc_id(path: str) -> str:
    return hashlib.sha256(path.encode("utf-8")).hexdigest()[:16]


def strip_yaml_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], str, list[str]]:
    warnings: list[str] = []
    if not text.startswith("---\n"):
        return {}, text, ["MISSING_FRONTMATTER"]

    end = text.find("\n---", 4)
    if end == -1:
        return {}, text, ["UNCLOSED_FRONTMATTER"]

    block = text[4:end].splitlines()
    body = text[end + len("\n---") :].lstrip("\n")
    data: dict[str, str] = {}
    i = 0
    while i < len(block):
        line = block[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if re.match(r"^\s+", line):
            i += 1
            continue
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            warnings.append(f"UNPARSED_FRONTMATTER_LINE:{i + 1}")
            i += 1
            continue
        key, value = match.group(1), match.group(2).strip()
        if value in {"|", "|-", ">", ">-"}:
            folded = value.startswith(">")
            parts: list[str] = []
            i += 1
            while i < len(block):
                next_line = block[i]
                if re.match(r"^[A-Za-z0-9_-]+:\s*", next_line):
                    break
                parts.append(next_line.strip())
                i += 1
            data[key] = (" " if folded else "\n").join(p for p in parts if p).strip()
            continue
        data[key] = strip_yaml_quotes(value)
        i += 1

    return data, body, warnings


def parse_openai_yaml(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    text, _ = read_text_lossy(path, 64 * 1024)
    data: dict[str, str] = {}
    in_interface = False
    for line in text.splitlines():
        if re.match(r"^\S", line):
            in_interface = line.strip() == "interface:"
            continue
        if not in_interface:
            continue
        match = re.match(r"^\s+([A-Za-z0-9_-]+):\s*(.+?)\s*$", line)
        if match:
            data[match.group(1)] = strip_yaml_quotes(match.group(2))
    return data


def extract_headings(body: str, limit: int = 20) -> list[str]:
    headings: list[str] = []
    for line in body.splitlines():
        match = re.match(r"^(#{1,3})\s+(.+?)\s*$", line)
        if match:
            headings.append(match.group(2).strip())
            if len(headings) >= limit:
                break
    return headings


def _relative_files(root: Path, base: Path) -> list[str]:
    if not root.is_dir():
        return []
    return [
        str(path.relative_to(base))
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    ]


def collect_resources(skill_dir: Path) -> dict[str, Any]:
    scripts = sorted(_relative_files(skill_dir / "scripts", skill_dir))
    references = sorted(_relative_files(skill_dir / "references", skill_dir))
    assets_dir = skill_dir / "assets"
    assets_count = len(list(assets_dir.rglob("*"))) if assets_dir.is_dir() else 0
    return {"scripts": scripts, "references": references, "assets_count": assets_count}


def tokenize(text: str) -> list[str]:
    text = text.lower()
    latin = re.findall(r"[a-z0-9][a-z0-9_.:/+-]*", text)
    split_latin: list[str] = []
    for term in latin:
        split_latin.append(term)
        split_latin.extend(t for t in re.split(r"[-_./:+]+", term) if len(t) >= 2)
    cjk_words = re.findall(r"[\u4e00-\u9fff]+", text)
    cjk_pieces: list[str] = []
    for word in cjk_words:
        cjk_pieces.append(word)
        cjk_pieces.extend(word[i : i + 2] for i in range(max(0, len(word) - 1)))
    return [t for t in split_latin if len(t) >= 2] + [t for t in cjk_pieces if t]


def expand_query(query: str) -> list[str]:
    expanded = tokenize(query)
    lower = query.lower()
    for key, values in ZH_EXPANSIONS.items():
        if key.lower() in lower:
            expanded.extend(values)
    return list(dict.fromkeys(t.lower() for t in expanded if t))


def load_codex_config() -> dict[str, Any]:
    path = codex_home() / "config.toml"
    if not path.is_file() or tomllib is None:
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        append_log(f"config parse failed: {exc}")
        return {}


def enabled_plugins() -> set[tuple[str, str]]:
    config = load_codex_config()
    enabled: set[tuple[str, str]] = set()
    for key, value in (config.get("plugins") or {}).items():
        if isinstance(value, dict) and value.get("enabled") is True and "@" in key:
            plugin, marketplace = key.split("@", 1)
            enabled.add((plugin, marketplace))
    return enabled


def plugin_aliases(plugin: str) -> set[str]:
    aliases = {plugin}
    if plugin == "browser-use":
        aliases.add("browser")
    if plugin == "computer-use":
        aliases.add("computer-use")
    return aliases


def parse_plugin_root(skills_root: Path) -> tuple[str, str, str]:
    parts = skills_root.parts
    try:
        cache_i = parts.index("cache")
    except ValueError:
        return "", "", ""
    rel = parts[cache_i + 1 :]
    if len(rel) < 3:
        return "", "", ""
    marketplace = rel[0]
    plugin_id = rel[1]
    version = rel[2] if len(rel) > 2 else ""
    return marketplace, plugin_id, version


def is_active_plugin_root(skills_root: Path, enabled: set[tuple[str, str]]) -> bool:
    marketplace, plugin_id, _ = parse_plugin_root(skills_root)
    if not marketplace or not plugin_id:
        return False
    if marketplace == "openai-curated-remote" and plugin_id in KNOWN_ACTIVE_REMOTE_PLUGINS:
        return True
    for plugin, market in enabled:
        if market == marketplace and plugin_id in plugin_aliases(plugin):
            return True
        if market == "openai-curated" and marketplace == "openai-curated-remote" and plugin_id in plugin_aliases(plugin):
            return True
    return False


def discover_plugin_skill_roots(include_inactive: bool = True) -> list[RootSpec]:
    cache = codex_home() / "plugins" / "cache"
    if not cache.is_dir():
        return []
    enabled = enabled_plugins()
    specs: list[RootSpec] = []
    for skills_root in sorted(cache.rglob("skills")):
        if not skills_root.is_dir():
            continue
        marketplace, plugin_id, _ = parse_plugin_root(skills_root)
        if not plugin_id:
            continue
        active = is_active_plugin_root(skills_root, enabled)
        if active or include_inactive:
            specs.append(RootSpec(skills_root, "plugin", active, plugin_id=plugin_id, marketplace=marketplace))
    return specs


def default_root_specs(include_inactive_plugins: bool = True) -> list[RootSpec]:
    specs = [
        RootSpec(codex_home() / "skills", "user", True),
        RootSpec(Path.home() / ".agents" / "skills", "agents", True),
    ]
    admin = Path("/etc/codex/skills")
    if admin.exists():
        specs.append(RootSpec(admin, "admin", True))
    specs.extend(discover_plugin_skill_roots(include_inactive=include_inactive_plugins))
    return specs


def root_source(root: Path) -> str:
    root = root.expanduser()
    if ".system" in root.parts:
        return "system"
    if root == codex_home() / "skills":
        return "codex"
    if root == Path.home() / ".agents" / "skills":
        return "agents"
    if str(root).startswith("/etc/codex"):
        return "admin"
    if ".codex" in root.parts and "plugins" in root.parts:
        return "plugin"
    if ".agents" in root.parts:
        return "repo"
    return "unknown"


def should_skip_skill_dir(path: Path, include_system: bool, include_archived: bool) -> bool:
    parts = set(path.parts)
    if "__pycache__" in parts:
        return True
    if not include_system and ".system" in parts:
        return True
    if not include_archived and ".archived" in parts:
        return True
    if "node_modules" in parts or ".git" in parts:
        return True
    return False


def find_skill_files(
    root_specs: list[RootSpec],
    include_system: bool = True,
    include_archived: bool = False,
    follow_symlinks: bool = False,
) -> tuple[list[tuple[RootSpec, Path]], list[str]]:
    found: list[tuple[RootSpec, Path]] = []
    warnings: list[str] = []
    for spec in root_specs:
        root = spec.root.expanduser()
        if not root.exists():
            warnings.append(f"ROOT_NOT_FOUND:{root}")
            continue
        if not root.is_dir():
            warnings.append(f"ROOT_NOT_DIRECTORY:{root}")
            continue
        for skill_md in root.rglob("SKILL.md"):
            skill_dir = skill_md.parent
            if should_skip_skill_dir(skill_dir, include_system, include_archived):
                continue
            if skill_md.is_symlink() and not follow_symlinks:
                warnings.append(f"SKIPPED_SYMLINK:{skill_md}")
                continue
            found.append((spec, skill_md))
    found.sort(key=lambda item: str(item[1]))
    return found, warnings


def infer_source_type(skill_md: Path, spec: RootSpec) -> str:
    if ".system" in skill_md.parts:
        return "system"
    return spec.source_type


def qualified_name(name: str, source_type: str, plugin_id: str) -> str:
    if source_type == "plugin" and plugin_id:
        return f"{plugin_id}:{name}"
    return name


def scan_skill_file(skill_md: Path, spec: RootSpec, max_skill_bytes: int = MAX_DEFAULT_SKILL_BYTES) -> dict[str, Any]:
    skill_dir = skill_md.parent
    stat = skill_md.stat()
    text, read_warnings = read_text_lossy(skill_md, max_skill_bytes)
    frontmatter, body, fm_warnings = parse_frontmatter(text)
    name = frontmatter.get("name") or skill_dir.name
    description = frontmatter.get("description", "")
    agent_yaml = skill_dir / "agents" / "openai.yaml"
    source_type = infer_source_type(skill_md, spec)
    qname = qualified_name(name, source_type, spec.plugin_id)
    body_excerpt = re.sub(r"\s+", " ", body).strip()[:500]
    warnings = read_warnings + fm_warnings
    if "name" not in frontmatter:
        warnings.append("MISSING_NAME")
    if "description" not in frontmatter:
        warnings.append("MISSING_DESCRIPTION")

    return {
        "name": name,
        "qualified_name": qname,
        "path": str(skill_md),
        "skill_dir": str(skill_dir),
        "source": source_type,
        "source_type": source_type,
        "active": spec.active,
        "plugin_id": spec.plugin_id,
        "marketplace": spec.marketplace,
        "frontmatter": {"name": frontmatter.get("name", ""), "description": description},
        "agent_metadata": parse_openai_yaml(agent_yaml),
        "headings": extract_headings(body),
        "body_excerpt": body_excerpt,
        "resources": collect_resources(skill_dir),
        "stats": {
            "bytes": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "sha256": sha256_file(skill_md),
        },
        "warnings": warnings,
    }


def build_scan(
    roots: list[str | Path] | None = None,
    include_system: bool = True,
    include_archived: bool = False,
    follow_symlinks: bool = False,
    include_inactive_plugins: bool = True,
    max_skill_bytes: int = MAX_DEFAULT_SKILL_BYTES,
) -> dict[str, Any]:
    if roots:
        specs = [RootSpec(Path(root).expanduser(), root_source(Path(root).expanduser()), True) for root in roots]
    else:
        specs = default_root_specs(include_inactive_plugins=include_inactive_plugins)
    found, warnings = find_skill_files(specs, include_system, include_archived, follow_symlinks)
    skills: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for spec, skill_md in found:
        try:
            skills.append(scan_skill_file(skill_md, spec, max_skill_bytes=max_skill_bytes))
        except Exception as exc:  # noqa: BLE001 - keep scanning other skills
            errors.append({"path": str(skill_md), "error": str(exc)})
    by_source_type = Counter(skill.get("source_type", "unknown") for skill in skills)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "roots": [
            {
                "path": str(spec.root),
                "source_type": spec.source_type,
                "active": spec.active,
                "plugin_id": spec.plugin_id,
                "marketplace": spec.marketplace,
            }
            for spec in specs
        ],
        "include_system": include_system,
        "include_archived": include_archived,
        "include_inactive_plugins": include_inactive_plugins,
        "skills": skills,
        "warnings": warnings,
        "errors": errors,
        "counts": {
            "roots": len(specs),
            "skill_files": len(found),
            "skills": len(skills),
            "active_skills": sum(1 for skill in skills if skill.get("active")),
            "inactive_skills": sum(1 for skill in skills if not skill.get("active")),
            "errors": len(errors),
            "warnings": len(warnings) + sum(len(s.get("warnings", [])) for s in skills),
            "by_source_type": dict(by_source_type),
        },
    }


def build_manifest_snapshot(include_inactive_plugins: bool = True) -> dict[str, Any]:
    specs = default_root_specs(include_inactive_plugins=include_inactive_plugins)
    found, warnings = find_skill_files(specs, include_system=True, include_archived=False, follow_symlinks=False)
    files: list[dict[str, Any]] = []
    for _spec, skill_md in found:
        for path in [skill_md, skill_md.parent / "agents" / "openai.yaml"]:
            if not path.is_file():
                continue
            stat = path.stat()
            files.append({"path": str(path), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns})
    files.sort(key=lambda item: item["path"])
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "files": files,
        "warnings": warnings,
        "counts": {"files": len(files), "skill_files": len(found)},
    }


def manifest_is_current(old: dict[str, Any] | None, new_snapshot: dict[str, Any]) -> bool:
    if not old or old.get("schema_version") != SCHEMA_VERSION:
        return False
    return old.get("files") == new_snapshot.get("files")


def text_for_category(category: str) -> str:
    return CATEGORY_LABELS.get(category, CATEGORY_LABELS["general"])


def infer_category(skill: dict[str, Any]) -> str:
    name = skill.get("name", "")
    qname = skill.get("qualified_name", "")
    text = " ".join(
        [
            qname,
            name,
            skill.get("plugin_id", ""),
            skill.get("frontmatter", {}).get("description", ""),
            skill.get("agent_metadata", {}).get("display_name", ""),
            skill.get("agent_metadata", {}).get("short_description", ""),
            " ".join(skill.get("headings", [])),
            " ".join(skill.get("resources", {}).get("scripts", [])),
            " ".join(skill.get("resources", {}).get("references", [])),
        ]
    ).lower()
    token_set = set(tokenize(text))
    if name in SPECIAL_SKILL_TEXT:
        if "github" in SPECIAL_SKILL_TEXT[name].get("keywords_zh", []):
            return "github"
    if "api" in token_set and "key" in token_set and "openai" in token_set:
        return "openai"
    scores = {category: sum(1 for term in terms if term in token_set) for category, terms in CATEGORY_RULES}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


def chinese_fields(skill: dict[str, Any], category: str) -> dict[str, Any]:
    name = skill.get("name", "")
    description = skill.get("frontmatter", {}).get("description", "")
    existing_zh = bool(re.search(r"[\u4e00-\u9fff]", description))
    special = SPECIAL_SKILL_TEXT.get(name, {})
    aliases: list[str] = []
    keywords: list[str] = []
    category_label = text_for_category(category)
    if category_label:
        aliases.append(category_label)
        keywords.append(category_label)
    metadata = skill.get("agent_metadata", {})
    if metadata.get("display_name"):
        aliases.append(metadata["display_name"])
    if special:
        keywords.extend(special.get("keywords_zh", []))
    text = " ".join([name, skill.get("qualified_name", ""), description, skill.get("plugin_id", "")]).lower()
    token_set = set(tokenize(text))
    for zh, terms in ZH_EXPANSIONS.items():
        if any(term.lower() in token_set for term in terms):
            keywords.append(zh)
    if "lark" in token_set or "feishu" in token_set:
        aliases.extend(["飞书", "Lark"])
        keywords.extend(["飞书", "Lark"])
    if "github" in token_set:
        aliases.append("GitHub")
        keywords.extend(["GitHub", "PR", "Issue"])
    if "openai" in token_set:
        aliases.append("OpenAI")
        keywords.append("OpenAI")
    if "pdf" in token_set:
        aliases.append("PDF")
        keywords.append("PDF")
    if "three" in token_set or "threejs" in token_set or "webgl" in token_set or "3d" in token_set:
        keywords.extend(["三维", "3D", "WebGL", "Three.js"])

    description_zh = special.get("description_zh")
    if not description_zh:
        if existing_zh:
            description_zh = description[:220]
        else:
            scope = category_label or "通用工作流"
            description_zh = f"用于{scope}相关任务；根据原始描述和 Skill 名称 `{name}` 生成的中文说明。"
    intent_zh = special.get("intent_zh") or f"当用户需要{category_label or '本地 Skill 能力'}时，优先考虑 `{skill.get('qualified_name') or name}`。"
    aliases = sorted(dict.fromkeys(a for a in aliases if a))
    keywords = sorted(dict.fromkeys(k for k in keywords if k))
    return {
        "display_name_zh": aliases[0] if aliases else name,
        "description_zh": description_zh,
        "intent_zh": intent_zh,
        "keywords_zh": keywords or [category_label or "通用"],
        "aliases_zh": aliases,
    }


def canonical_rank(doc: dict[str, Any]) -> tuple[int, str]:
    source_priority = {"user": 0, "system": 1, "agents": 2, "admin": 3, "plugin": 4, "unknown": 9}
    active_penalty = 0 if doc.get("active") else 10
    return (active_penalty + source_priority.get(doc.get("source_type", "unknown"), 9), doc.get("path", ""))


def build_document(skill: dict[str, Any]) -> dict[str, Any]:
    category = infer_category(skill)
    zh = chinese_fields(skill, category)
    name = skill.get("name", "")
    qname = skill.get("qualified_name") or name
    field_texts = {
        "qualified_name": qname,
        "name": name,
        "display_name_zh": zh["display_name_zh"],
        "description_zh": zh["description_zh"],
        "intent_zh": zh["intent_zh"],
        "keywords_zh": " ".join(zh["keywords_zh"]),
        "aliases_zh": " ".join(zh["aliases_zh"]),
        "description": skill.get("frontmatter", {}).get("description", ""),
        "headings": " ".join(skill.get("headings", [])),
        "resources": " ".join(skill.get("resources", {}).get("scripts", []))
        + " "
        + " ".join(skill.get("resources", {}).get("references", [])),
        "body_excerpt": skill.get("body_excerpt", ""),
        "plugin_id": skill.get("plugin_id", ""),
    }
    weights = {
        "qualified_name": 10,
        "name": 8,
        "display_name_zh": 7,
        "description_zh": 7,
        "intent_zh": 6,
        "keywords_zh": 8,
        "aliases_zh": 6,
        "description": 4,
        "headings": 3,
        "resources": 2,
        "body_excerpt": 1,
        "plugin_id": 4,
    }
    counts: Counter[str] = Counter()
    for field, text in field_texts.items():
        for token in tokenize(text):
            counts[token] += weights[field]

    return {
        "doc_id": stable_doc_id(skill.get("path", "")),
        "name": name,
        "qualified_name": qname,
        "display_name_zh": zh["display_name_zh"],
        "category": category,
        "category_label_zh": text_for_category(category),
        "path": skill.get("path", ""),
        "skill_dir": skill.get("skill_dir", ""),
        "source": skill.get("source", "unknown"),
        "source_type": skill.get("source_type", "unknown"),
        "active": bool(skill.get("active", True)),
        "plugin_id": skill.get("plugin_id", ""),
        "marketplace": skill.get("marketplace", ""),
        "description": skill.get("frontmatter", {}).get("description", ""),
        "description_zh": zh["description_zh"],
        "intent_zh": zh["intent_zh"],
        "keywords_zh": zh["keywords_zh"],
        "aliases_zh": zh["aliases_zh"],
        "headings": skill.get("headings", []),
        "resources": skill.get("resources", {}),
        "stats": skill.get("stats", {}),
        "token_counts": dict(counts),
        "canonical": False,
        "duplicate_group": "",
        "warnings": skill.get("warnings", []),
    }


def apply_duplicate_metadata(documents: list[dict[str, Any]]) -> dict[str, list[str]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for doc in documents:
        grouped[doc["name"]].append(doc)
    duplicates: dict[str, list[str]] = {}
    for name, group in grouped.items():
        group.sort(key=canonical_rank)
        group_id = hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]
        for index, doc in enumerate(group):
            doc["canonical"] = index == 0
            doc["duplicate_group"] = group_id if len(group) > 1 else ""
        if len(group) > 1:
            duplicates[name] = [doc["path"] for doc in group]
    return duplicates


def compute_idf(documents: list[dict[str, Any]]) -> dict[str, float]:
    doc_count = max(1, len(documents))
    df: Counter[str] = Counter()
    for doc in documents:
        df.update(doc.get("token_counts", {}).keys())
    return {term: math.log((doc_count + 1) / (freq + 0.5)) + 1 for term, freq in df.items()}


def build_index(scan: dict[str, Any]) -> dict[str, Any]:
    documents = [build_document(skill) for skill in scan.get("skills", [])]
    documents.sort(key=lambda d: (not d.get("active", True), d.get("qualified_name", ""), d.get("path", "")))
    duplicates = apply_duplicate_metadata(documents)
    idf = compute_idf(documents)
    return {
        "schema_version": SCHEMA_VERSION,
        "locale": DEFAULT_LOCALE,
        "built_at": now_iso(),
        "generator": "skill-localizer",
        "source_scan": {
            "generated_at": scan.get("generated_at"),
            "roots": scan.get("roots", []),
            "counts": scan.get("counts", {}),
        },
        "dedupe": "none",
        "duplicates": duplicates,
        "documents": documents,
        "idf": idf,
        "warnings": scan.get("warnings", []),
        "errors": scan.get("errors", []),
    }


def regression_boost(query: str, doc: dict[str, Any]) -> tuple[float, list[str]]:
    lower = query.lower()
    name_blob = " ".join([doc.get("name", ""), doc.get("qualified_name", ""), doc.get("plugin_id", "")]).lower()
    boosts: list[tuple[float, str]] = []
    if ("api key" in lower or "密钥" in query or "凭证" in query) and "openai-platform-api-key" in name_blob:
        boosts.append((45.0, "回归规则: OpenAI API Key"))
    github_pr_query = "github" in lower or "pr" in lower or "pull request" in lower or "拉取请求" in query
    if github_pr_query and ("github" in name_blob or name_blob.startswith("gh-")):
        boosts.append((30.0, "回归规则: GitHub/PR"))
        if any(term in query for term in ("评论", "回复")) or "comment" in lower:
            if "gh-address-comments" in name_blob:
                boosts.append((35.0, "回归规则: GitHub 评论"))
            elif "gh-fix-ci" in name_blob:
                boosts.append((-12.0, "降权: 评论场景非 CI 修复"))
        elif any(term in query for term in ("失败", "修复")) or "ci" in lower or "fail" in lower:
            if "gh-fix-ci" in name_blob:
                boosts.append((35.0, "回归规则: GitHub CI"))
            elif "gh-address-comments" in name_blob:
                boosts.append((-12.0, "降权: CI 场景非评论处理"))
        elif name_blob.endswith(":github") or name_blob == "github":
            boosts.append((40.0, "回归规则: 通用 GitHub PR"))
        elif "gh-fix-ci" in name_blob or "gh-address-comments" in name_blob:
            boosts.append((-15.0, "降权: 通用 PR 优先 GitHub 路由"))
    if ("前端" in query or "frontend" in lower) and ("frontend-app-builder" in name_blob or "build-web-apps" in name_blob):
        boosts.append((30.0, "回归规则: 前端应用"))
    if any(term in lower for term in ("dashboard", "landing page", "web app")) or any(term in query for term in ("看板", "仪表盘", "应用", "页面")):
        if "frontend-app-builder" in name_blob:
            boosts.append((45.0, "回归规则: 前端应用构建"))
    if ("浏览器" in query or "chrome" in lower or "browser" in lower) and ("browser" in name_blob or "chrome" in name_blob):
        boosts.append((28.0, "回归规则: 浏览器控制"))
    if ("三维" in query or "3d" in lower or "three" in lower or "webgl" in lower) and any(
        term in name_blob for term in ("three", "threejs", "visualization", "webgl", "canvas")
    ):
        boosts.append((25.0, "回归规则: 三维/可视化"))
    if ("三维" in query or "3d" in lower) and "api-mock" in name_blob:
        boosts.append((-25.0, "降权: API Mock 非三维场景"))
    return sum(score for score, _ in boosts), [reason for _, reason in boosts]


def score_document(query: str, query_terms: list[str], doc: dict[str, Any], idf: dict[str, float]) -> tuple[float, list[str], list[str]]:
    counts = doc.get("token_counts", {})
    score = 0.0
    matched: list[str] = []
    reasons: list[str] = []
    name_terms = set(tokenize(" ".join([doc.get("name", ""), doc.get("qualified_name", "")])))
    zh_terms = set(
        tokenize(
            " ".join(
                [
                    doc.get("display_name_zh", ""),
                    doc.get("description_zh", ""),
                    doc.get("intent_zh", ""),
                    " ".join(doc.get("keywords_zh", [])),
                    " ".join(doc.get("aliases_zh", [])),
                ]
            )
        )
    )
    for term in query_terms:
        tf = counts.get(term, 0)
        if tf:
            score += idf.get(term, 1.0) * (tf / (tf + 4))
            matched.append(term)
        if term in name_terms:
            score += 8.0
            matched.append(term)
            reasons.append(f"名称命中 {term}")
        if term in zh_terms:
            score += 5.0
            matched.append(term)
            reasons.append(f"中文字段命中 {term}")
    query_lower = query.lower()
    haystacks = {
        "名称": " ".join([doc.get("name", ""), doc.get("qualified_name", "")]).lower(),
        "中文说明": " ".join([doc.get("description_zh", ""), doc.get("intent_zh", ""), " ".join(doc.get("keywords_zh", []))]).lower(),
        "原描述": doc.get("description", "").lower(),
    }
    for label, haystack in haystacks.items():
        if query_lower and query_lower in haystack:
            score += 12.0 if label != "原描述" else 4.0
            reasons.append(f"{label}包含完整查询")
    boost, boost_reasons = regression_boost(query, doc)
    score += boost
    reasons.extend(boost_reasons)
    if doc.get("active"):
        score += 2.0
    else:
        score -= 10.0
    if doc.get("canonical"):
        score += 1.0
    return score, sorted(dict.fromkeys(matched)), sorted(dict.fromkeys(reasons))[:8]


def search_index(index: dict[str, Any], query: str, top_k: int = 5, include_inactive: bool = False) -> list[dict[str, Any]]:
    terms = expand_query(query)
    results: list[dict[str, Any]] = []
    for doc in index.get("documents", []):
        if not include_inactive and not doc.get("active", True):
            continue
        score, matched, reasons = score_document(query, terms, doc, index.get("idf", {}))
        if score > 0:
            item = dict(doc)
            item["score"] = round(score, 4)
            item["matched_terms"] = matched[:30]
            item["match_reasons"] = reasons or ["英文或中文索引字段相关"]
            results.append(item)
    results.sort(key=lambda d: (-d["score"], not d.get("active", True), d.get("qualified_name", d.get("name", ""))))
    return results[:top_k]


def render_search_markdown(query: str, results: list[dict[str, Any]], show: str = "normal") -> str:
    lines = ["# Skill 中文检索结果", "", f"查询：{query}", ""]
    if not results:
        lines.append("未找到高置信匹配。可以换成更具体的中文或英文关键词再试。")
        return "\n".join(lines)
    for i, doc in enumerate(results, 1):
        status = "启用" if doc.get("active") else "未启用/缓存"
        lines.extend(
            [
                f"## {i}. {doc.get('qualified_name') or doc['name']}",
                f"- 中文名：{doc.get('display_name_zh') or doc['name']}",
                f"- 匹配分：{doc.get('score')}",
                f"- 状态：{status}",
                f"- 类别：{doc.get('category_label_zh', doc.get('category', 'general'))}",
                f"- 中文说明：{doc.get('description_zh', '')}",
                f"- 使用意图：{doc.get('intent_zh', '')}",
                f"- 命中原因：{'；'.join(doc.get('match_reasons', [])) or '相关字段命中'}",
                f"- 路径：`{doc['path']}`",
            ]
        )
        if show in {"normal", "evidence"}:
            if doc.get("keywords_zh"):
                lines.append(f"- 中文关键词：{'、'.join(doc['keywords_zh'][:12])}")
            if doc.get("matched_terms"):
                lines.append(f"- 命中词：{', '.join(doc['matched_terms'][:20])}")
        if show == "evidence":
            lines.append(f"- 原描述：{doc.get('description', '')[:300]}")
            if doc.get("headings"):
                lines.append(f"- 主要标题：{', '.join(doc['headings'][:8])}")
        lines.append("")
    return "\n".join(lines).rstrip()


def render_catalog_markdown(index: dict[str, Any], include_inactive: bool = False) -> str:
    docs = [doc for doc in index.get("documents", []) if include_inactive or doc.get("active", True)]
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for doc in docs:
        grouped[doc.get("category_label_zh") or text_for_category(doc.get("category", "general"))].append(doc)
    lines = [
        "# Skill 中文目录",
        "",
        f"生成时间：{index.get('built_at', '')}",
        f"文档数：{len(docs)} / 总索引 {len(index.get('documents', []))}",
        "",
    ]
    for category in sorted(grouped):
        lines.append(f"## {category}")
        for doc in sorted(grouped[category], key=lambda d: d.get("qualified_name", d.get("name", ""))):
            qname = doc.get("qualified_name") or doc["name"]
            active = "" if doc.get("active", True) else "（未启用/缓存）"
            lines.append(f"- **{qname}**{active}：{doc.get('description_zh', '')}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_and_write_index(
    include_inactive_plugins: bool = True,
    compact: bool = False,
    write_legacy: bool = True,
) -> dict[str, Any]:
    scan = build_scan(include_inactive_plugins=include_inactive_plugins)
    index = build_index(scan)
    catalog = render_catalog_markdown(index, include_inactive=True)
    atomic_write_json(index, default_index_path(), compact=compact)
    atomic_write_text(catalog, default_catalog_path())
    if write_legacy:
        atomic_write_json(index, legacy_index_path(), compact=compact)
    return index


def refresh_if_needed(
    if_stale: bool = False,
    quiet: bool = False,
    source: str = "manual",
    include_inactive_plugins: bool = True,
) -> dict[str, Any]:
    if os.environ.get("SKILL_LOCALIZER_DISABLE") == "1":
        return {"ok": True, "status": "disabled", "message": "SKILL_LOCALIZER_DISABLE=1"}
    cache_home().mkdir(parents=True, exist_ok=True)
    snapshot = build_manifest_snapshot(include_inactive_plugins=include_inactive_plugins)
    old_manifest = None
    if manifest_path().is_file():
        try:
            old_manifest = load_json(manifest_path())
        except Exception as exc:  # noqa: BLE001
            append_log(f"manifest read failed: {exc}")
    index_exists = default_index_path().is_file() and default_catalog_path().is_file()
    if if_stale and index_exists and manifest_is_current(old_manifest, snapshot):
        result = {"ok": True, "status": "fresh", "index": str(default_index_path()), "catalog": str(default_catalog_path())}
        if not quiet:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return result
    with refresh_lock() as acquired:
        if not acquired:
            result = {"ok": True, "status": "locked", "message": "another refresh is running"}
            if not quiet:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            return result
        try:
            index = build_and_write_index(include_inactive_plugins=include_inactive_plugins)
            manifest = dict(snapshot)
            manifest.update(
                {
                    "refreshed_at": now_iso(),
                    "source": source,
                    "index": str(default_index_path()),
                    "catalog": str(default_catalog_path()),
                    "documents": len(index.get("documents", [])),
                    "active_documents": sum(1 for doc in index.get("documents", []) if doc.get("active")),
                }
            )
            atomic_write_json(manifest, manifest_path())
            append_log(f"refresh ok source={source} documents={manifest['documents']} active={manifest['active_documents']}")
            result = {
                "ok": True,
                "status": "refreshed",
                "index": str(default_index_path()),
                "catalog": str(default_catalog_path()),
                "documents": manifest["documents"],
                "active_documents": manifest["active_documents"],
            }
        except Exception as exc:  # noqa: BLE001
            append_log(f"refresh failed source={source}: {exc}")
            result = {"ok": False, "status": "failed", "error": str(exc), "stale_index": default_index_path().is_file()}
    if not quiet:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def load_or_refresh_index() -> dict[str, Any]:
    if not default_index_path().is_file():
        refresh_if_needed(if_stale=False, quiet=True, source="load")
    return load_json(default_index_path())


def index_status() -> dict[str, Any]:
    status: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "index_path": str(default_index_path()),
        "catalog_path": str(default_catalog_path()),
        "manifest_path": str(manifest_path()),
        "index_exists": default_index_path().is_file(),
        "catalog_exists": default_catalog_path().is_file(),
        "manifest_exists": manifest_path().is_file(),
    }
    if default_index_path().is_file():
        try:
            index = load_json(default_index_path())
            status.update(
                {
                    "documents": len(index.get("documents", [])),
                    "active_documents": sum(1 for doc in index.get("documents", []) if doc.get("active")),
                    "built_at": index.get("built_at"),
                    "warnings": len(index.get("warnings", [])),
                    "errors": len(index.get("errors", [])),
                }
            )
        except Exception as exc:  # noqa: BLE001
            status["index_error"] = str(exc)
    return status


def doctor_index(index: dict[str, Any]) -> dict[str, Any]:
    required = ["openai-docs", "imagegen", "openai-platform-api-key", "github", "frontend-app-builder"]
    names = {doc.get("name") for doc in index.get("documents", [])}
    qnames = {doc.get("qualified_name") for doc in index.get("documents", [])}
    missing = [name for name in required if name not in names and not any((q or "").endswith(f":{name}") for q in qnames)]
    missing_zh = [
        doc.get("qualified_name") or doc.get("name")
        for doc in index.get("documents", [])
        if not doc.get("description_zh") or not doc.get("intent_zh")
    ]
    return {
        "ok": not missing and not missing_zh,
        "missing_required": missing,
        "missing_chinese_fields": missing_zh[:50],
        "documents": len(index.get("documents", [])),
        "active_documents": sum(1 for doc in index.get("documents", []) if doc.get("active")),
    }


def print_warning(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)
