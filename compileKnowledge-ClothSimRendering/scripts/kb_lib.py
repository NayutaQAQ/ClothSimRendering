"""知识库共享工具：路径、frontmatter、哈希、Token 估算。"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIKI = ROOT / "docs" / "wiki"
MANIFESTS = ROOT / "manifests"
RAW = ROOT / "raw"
RAW_MANIFEST = MANIFESTS / "raw_sources.csv"
STATE_MANIFEST = MANIFESTS / "compile_state.csv"

PAGE_TYPES = {
    "domain",
    "concept",
    "paper",
    "synthesis",
    "strategy",
    "record",
    "operation",
    "meta",
}

STATUSES = {"current", "exploratory", "archived", "proposal", "closed"}
EVIDENCE_LEVELS = {
    "literature",
    "literature-synthesis",
    "hypothesis",
    "local-exploration",
    "locally-verified",
}
OUTCOMES = {"positive", "negative", "inconclusive", "invalidated"}
RAW_KINDS = {"paper", "article", "book", "web", "data", "code", "transcript", "other"}
RAW_STATUSES = {"inbox", "compiled", "archived"}
STATE_VALUES = {"synced", "uncompiled", "missing_raw", "missing_compiled"}

DIR_PAGE_TYPE = {
    "domains": "domain",
    "concepts": "concept",
    "papers": "paper",
    "syntheses": "synthesis",
    "strategy": "strategy",
    "records": "record",
    "operations": "operation",
}

# 记录目录自己的索引与状态页是导航页，不算运行记录本身
META_PAGES = {"records/index.md", "records/status.md"}

REQUIRED_ROOT_PAGES = [
    "SCHEMA.md",
    "index.md",
    "session-brief.md",
    "current-status.md",
    "project-overview.md",
    "architecture.md",
]
REQUIRED_OPERATIONS = ["workflow.md", "agent-prompts.md"]
REQUIRED_TEMPLATES = ["domain.md", "concept.md", "paper.md", "synthesis.md", "record.md"]
REQUIRED_DIRS = ["domains", "concepts", "papers", "syntheses", "strategy", "records", "operations", "_templates"]

RAW_FIELDS = ["source_id", "title", "kind", "raw_rel_path", "status", "compiled_into", "notes"]
STATE_FIELDS = [
    "source_id",
    "raw_rel_path",
    "raw_sha1",
    "compiled_into",
    "compiled_sha1",
    "state",
    "updated_at",
    "notes",
]

# 默认预算为控制阅读成本的软护栏（超预算仅警告）；允许 Agent 按需自行提高，并同步更新 SCHEMA.md 预算表。
# 默认预算为控制阅读成本的软护栏（超预算仅警告）；允许 Agent 按需自行提高，并同步更新 SCHEMA.md 预算表。
PAGE_BUDGETS = {
    "session-brief.md": 4000,
    "index.md": 6000,
    "current-status.md": 5000,
    "log.md": 12000,
    "SCHEMA.md": 10000,
}
DIR_BUDGETS = {
    "domains": 6000,
    "concepts": 7000,
    "syntheses": 7000,
    "papers": 4000,
    "records": 8000,
    "strategy": 5000,
    "operations": 6000,
}
DEFAULT_BUDGET = 6000

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def sha1_file(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """解析简单 YAML frontmatter；只支持标量与行内列表，不引入额外依赖。"""
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = -1
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end == -1:
        return {}, text

    data: dict[str, object] = {}
    for raw_line in lines[1:end]:
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            data[key] = [item.strip().strip("'\"") for item in inner.split(",") if item.strip()] if inner else []
        else:
            data[key] = value.strip("'\"")
    return data, "\n".join(lines[end + 1 :])


def as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(";") if item.strip()]
    return []


def iter_wiki_pages(include_templates: bool = False):
    for path in sorted(WIKI.rglob("*.md")):
        rel = path.relative_to(WIKI).as_posix()
        if not include_templates and rel.startswith("_templates/"):
            continue
        yield path, rel


def expected_page_type(rel: str) -> str | None:
    if rel in META_PAGES:
        return "meta"
    if "/" not in rel:
        return "meta"
    return DIR_PAGE_TYPE.get(rel.split("/", 1)[0])


def resolve_compiled_paths(value: str) -> list[Path]:
    results: list[Path] = []
    for rel in as_list(value):
        direct = ROOT / rel
        if direct.exists():
            results.append(direct)
            continue
        wiki_relative = WIKI / rel
        results.append(wiki_relative)
    return results


def combined_compiled_sha1(value: str) -> str:
    digest = hashlib.sha1()
    for path in sorted(resolve_compiled_paths(value), key=lambda p: p.as_posix()):
        if path.exists():
            digest.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
            digest.update(sha1_file(path).encode("utf-8"))
    return digest.hexdigest()


def estimate_tokens(text: str) -> int:
    """中文按 1 字 1 token 保守估算，其他字符按 4:1。"""
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    other = len(text) - cjk
    return max(1, int(cjk + other / 4))


def page_budget(rel: str, frontmatter: dict[str, object]) -> int:
    override = frontmatter.get("token_budget")
    if isinstance(override, int) and not isinstance(override, bool) and override > 0:
        return override
    if isinstance(override, str) and override.strip().isdigit() and int(override.strip()) > 0:
        return int(override.strip())
    if rel in PAGE_BUDGETS:
        return PAGE_BUDGETS[rel]
    if "/" in rel:
        return DIR_BUDGETS.get(rel.split("/", 1)[0], DEFAULT_BUDGET)
    return DEFAULT_BUDGET


def is_date(value: object) -> bool:
    return isinstance(value, str) and bool(DATE_RE.match(value))
