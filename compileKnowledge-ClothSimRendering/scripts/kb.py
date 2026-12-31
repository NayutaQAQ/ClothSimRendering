"""知识库统一入口：新建页面、校验、刷新、增量报告。

用法：
    python scripts/kb.py new domain <slug>
    python scripts/kb.py new paper <domain>/<slug>
    python scripts/kb.py check
    python scripts/kb.py refresh
    python scripts/kb.py delta
    python scripts/kb.py budget records/run-YYYYMMDD-01.md 12000 --reason "详细记录多次失败调试过程"
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

import kb_lib as lib

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

AUTO_START = "<!-- kb:auto:start -->"
AUTO_END = "<!-- kb:auto:end -->"
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
LOCAL_EVIDENCE_RE = re.compile(r"^run:[A-Za-z0-9._/-]+ \((failed|verified)\)$")
RECORD_HEADING_RE = re.compile(r"^## (结果|失败与解释|证据位置|合同 / 设置)\s*$", re.MULTILINE)
ENTRY_DATE_RE = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\]")
BUDGET_TABLE_START = "<!-- kb:budget-table:start -->"
BUDGET_TABLE_END = "<!-- kb:budget-table:end -->"
BUDGET_ROW_RE = re.compile(r"^\|\s*`(PAGE:[^`]+|DIR:[^`]+|DEFAULT)`\s*\|\s*(\d+)\s*\|\s*$", re.MULTILINE)
RECORD_PLACEHOLDERS = (
    "这次运行要验证什么。",
    "模型、数据、预算、对照、停止条件。",
    "只写事实和数字，不写解释。",
    "失败模式、可疑点、是否需要重跑。",
    "日志、检查点、输出目录的相对路径。",
    "环境版本、数据与模型来源、关键超参数、对照组、成功判据与资源/时间预算（写具体数值）。",
    "列出可复核的实测数字与指标（基线对比、耗时、误差），标明哪些来自运行记录。",
    "详写尝试过的方案与参数、观察到的现象、失败根因证据、未达标项与适用边界；负结果必须保留。",
    "日志、JSON/CSV 指标文件、渲染图、脚本路径等（写可定位的相对路径）。",
)

TEMPLATE_BY_TYPE = {
    "domain": "domain.md",
    "concept": "concept.md",
    "paper": "paper.md",
    "synthesis": "synthesis.md",
    "record": "record.md",
}
TARGET_DIR = {
    "domain": "domains",
    "concept": "concepts",
    "paper": "papers",
    "synthesis": "syntheses",
    "record": "records",
}


def read_rows(path: Path, expected: list[str], errors: list[str]) -> list[dict[str, str]]:
    if not path.exists():
        errors.append(f"缺少文件：{path.relative_to(lib.ROOT)}")
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != expected:
            errors.append(f"{path.name} 列不匹配：期望 {expected}，实际 {reader.fieldnames}")
        return list(reader)


def check_layout(errors: list[str]) -> None:
    if not (lib.ROOT / "AGENTS.md").exists():
        errors.append("缺少文件：AGENTS.md")
    for name in lib.REQUIRED_ROOT_PAGES:
        if not (lib.WIKI / name).exists():
            errors.append(f"缺少文件：docs/wiki/{name}")
    for name in lib.REQUIRED_DIRS:
        if not (lib.WIKI / name).is_dir():
            errors.append(f"缺少目录：docs/wiki/{name}/")
    for name in lib.REQUIRED_OPERATIONS:
        if not (lib.WIKI / "operations" / name).exists():
            errors.append(f"缺少文件：docs/wiki/operations/{name}")
    for name in lib.REQUIRED_TEMPLATES:
        if not (lib.WIKI / "_templates" / name).exists():
            errors.append(f"缺少模板：docs/wiki/_templates/{name}")
    for name in ("index.md", "status.md"):
        if not (lib.WIKI / "records" / name).exists():
            errors.append(f"缺少记录目录入口：docs/wiki/records/{name}")


def check_pages(errors: list[str], warnings: list[str]) -> None:
    inbound: set[Path] = set()
    pages: list[tuple[Path, str, dict[str, object], str]] = []

    for path, rel in lib.iter_wiki_pages():
        text = path.read_text(encoding="utf-8")
        fm, _ = lib.parse_frontmatter(text)
        pages.append((path, rel, fm, text))

        if not fm:
            errors.append(f"{rel}: 缺少 frontmatter")
            continue

        for key in ("title", "page_type", "status", "created", "updated"):
            if not fm.get(key):
                errors.append(f"{rel}: 缺少字段 {key}")

        page_type = str(fm.get("page_type", ""))
        if page_type and page_type not in lib.PAGE_TYPES:
            errors.append(f"{rel}: 非法 page_type '{page_type}'")
        expected = lib.expected_page_type(rel)
        if expected and page_type and page_type != expected:
            errors.append(f"{rel}: page_type '{page_type}' 与目录不匹配，应为 '{expected}'")
        if page_type == "meta" and "/" in rel and rel not in lib.META_PAGES:
            errors.append(f"{rel}: meta 页面只能放在 docs/wiki 根目录或记录目录入口")

        status = str(fm.get("status", ""))
        if status and status not in lib.STATUSES:
            errors.append(f"{rel}: 非法 status '{status}'")

        for key in ("created", "updated"):
            value = fm.get(key)
            if value and not lib.is_date(value):
                errors.append(f"{rel}: {key} 不是 YYYY-MM-DD")

        evidence = str(fm.get("evidence_level", ""))
        if evidence and evidence not in lib.EVIDENCE_LEVELS:
            errors.append(f"{rel}: 非法 evidence_level '{evidence}'")

        if page_type not in ("meta", "record", "operation"):
            if not evidence:
                errors.append(f"{rel}: 缺少字段 evidence_level")
            if "sources" not in fm:
                errors.append(f"{rel}: 缺少字段 sources")
            if "domains" not in fm:
                errors.append(f"{rel}: 缺少字段 domains")

        if page_type == "record":
            if not fm.get("run_id"):
                errors.append(f"{rel}: record 缺少字段 run_id")
            outcome = str(fm.get("outcome", ""))
            if outcome not in lib.OUTCOMES:
                errors.append(f"{rel}: record 的 outcome 非法或缺失 '{outcome}'")
            if not evidence:
                errors.append(f"{rel}: record 缺少字段 evidence_level")

        local = fm.get("local_evidence")
        if local and not LOCAL_EVIDENCE_RE.match(str(local)):
            warnings.append(f"{rel}: local_evidence 建议写成 'run:<id> (failed|verified)'")

        if page_type in ("paper", "concept", "synthesis"):
            match = RECORD_HEADING_RE.search(text)
            if match:
                warnings.append(
                    f"{rel}: 出现记录页标题 '{match.group(1)}'，文献页不应写运行结果正文，改用 local_evidence 指针"
                )

        tb_raw = fm.get("token_budget")
        if tb_raw is not None and tb_raw != "":
            ok_tb = (isinstance(tb_raw, int) and not isinstance(tb_raw, bool) and tb_raw > 0) or (
                isinstance(tb_raw, str) and tb_raw.strip().isdigit() and int(tb_raw.strip()) > 0
            )
            if not ok_tb:
                errors.append(f"{rel}: token_budget 必须是正整数（当前为 '{tb_raw}'）")

        tokens = lib.estimate_tokens(text)
        budget = lib.page_budget(rel, fm)
        if tokens > budget:
            warnings.append(
                f"{rel}: est_tokens={tokens} 超出预算 {budget}（可拆页，或用 kb.py budget {rel} <新预算> --reason <原因> 自助提高预算）"
            )
        if page_type == "record":
            for ph in RECORD_PLACEHOLDERS:
                if ph in text:
                    warnings.append(f"{rel}: 含未填写的模板占位文字（'{ph[:14]}...'），请补充真实过程、数据与失败解释")
                    break

        for match in lib.LINK_RE.finditer(text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#", "/")):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{rel}: 死链 -> {target}")
            else:
                inbound.add(resolved)

    index_path = lib.WIKI / "index.md"
    index_text = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    for path, rel, fm, _ in pages:
        if rel == "index.md" or fm.get("page_type") == "meta":
            continue
        if path.resolve() in inbound:
            continue
        if rel in index_text or path.stem in index_text:
            continue
        warnings.append(f"{rel}: 孤立页，没有入链，也没有出现在 index.md")


def raw_distribution_policy() -> set[str]:
    """Read optional manifests/raw_distribution_policy.txt flags (absent by default = strict)."""
    pf = lib.MANIFESTS / "raw_distribution_policy.txt"
    if not pf.exists():
        return set()
    flags = set()
    for line in pf.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            flags.add(s)
    return flags


def check_raw_manifest(errors: list[str], warnings: list[str]) -> None:
    rows = read_rows(lib.RAW_MANIFEST, lib.RAW_FIELDS, errors)
    seen: set[str] = set()
    tracked: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        source_id = (row.get("source_id") or "").strip()
        raw_rel = (row.get("raw_rel_path") or "").strip()
        kind = (row.get("kind") or "").strip()
        status = (row.get("status") or "").strip()
        compiled_into = (row.get("compiled_into") or "").strip()

        if not source_id:
            errors.append(f"raw_sources.csv 第 {idx} 行：source_id 为空")
        elif source_id in seen:
            errors.append(f"raw_sources.csv 第 {idx} 行：source_id 重复 {source_id}")
        else:
            seen.add(source_id)

        if not raw_rel:
            errors.append(f"raw_sources.csv 第 {idx} 行：raw_rel_path 为空")
        else:
            tracked.add(raw_rel.replace("\\", "/").lower())
            if not (lib.ROOT / raw_rel).exists():
                if "absent_raw_is_warning" in raw_distribution_policy():
                    warnings.append(f"raw_sources.csv 第 {idx} 行：raw 文件未随仓库提供/本地缺失 {raw_rel}（外部大文件策略，仅警告）")
                else:
                    errors.append(f"raw_sources.csv 第 {idx} 行：raw 文件不存在 {raw_rel}")

        if kind and kind not in lib.RAW_KINDS:
            errors.append(f"raw_sources.csv 第 {idx} 行：非法 kind '{kind}'")
        if status and status not in lib.RAW_STATUSES:
            errors.append(f"raw_sources.csv 第 {idx} 行：非法 status '{status}'")

        if status == "compiled" and not compiled_into:
            errors.append(f"raw_sources.csv 第 {idx} 行：compiled 记录缺少 compiled_into")
        for path in lib.resolve_compiled_paths(compiled_into):
            if not path.exists():
                errors.append(f"raw_sources.csv 第 {idx} 行：编译页不存在 {path.relative_to(lib.ROOT)}")

    if lib.RAW.exists():
        for path in sorted(lib.RAW.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(lib.ROOT).as_posix()
            if rel.replace("\\", "/").lower() not in tracked:
                errors.append(f"未登记的 raw 文件：{rel}")

    if not rows:
        warnings.append("raw_sources.csv 还没有任何来源，先导入首批材料")


def check_compile_state(errors: list[str], warnings: list[str]) -> None:
    rows = read_rows(lib.STATE_MANIFEST, lib.STATE_FIELDS, errors)
    raw_rows = read_rows(lib.RAW_MANIFEST, lib.RAW_FIELDS, [])
    raw_ids = {(row.get("source_id") or "").strip() for row in raw_rows}
    state_ids: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        source_id = (row.get("source_id") or "").strip()
        state_ids.add(source_id)
        raw_rel = (row.get("raw_rel_path") or "").strip()
        compiled_into = (row.get("compiled_into") or "").strip()
        raw_sha1 = (row.get("raw_sha1") or "").strip()
        compiled_sha1 = (row.get("compiled_sha1") or "").strip()
        state = (row.get("state") or "").strip()

        rp = lib.ROOT / raw_rel if raw_rel else None
        if raw_rel and not rp.exists():
            if "absent_raw_is_warning" not in raw_distribution_policy():
                errors.append(f"compile_state.csv 第 {idx} 行：raw 不存在 {raw_rel}")
        elif raw_rel and rp is not None and "verify_existing_raw_sha1" in raw_distribution_policy() and raw_sha1 and SHA1_RE.match(raw_sha1):
            actual = lib.sha1_file(rp)
            if actual != raw_sha1:
                errors.append(f"compile_state.csv 第 {idx} 行：raw_sha1 与本地文件哈希不符 {raw_rel}（请运行 kb.py refresh 或核对文件）")
        if raw_sha1 and not SHA1_RE.match(raw_sha1):
            errors.append(f"compile_state.csv 第 {idx} 行：raw_sha1 格式非法")
        if compiled_sha1 and not SHA1_RE.match(compiled_sha1):
            errors.append(f"compile_state.csv 第 {idx} 行：compiled_sha1 格式非法")
        if state and state not in lib.STATE_VALUES:
            errors.append(f"compile_state.csv 第 {idx} 行：非法 state '{state}'")
        for path in lib.resolve_compiled_paths(compiled_into):
            if not path.exists():
                errors.append(f"compile_state.csv 第 {idx} 行：编译页不存在 {path.relative_to(lib.ROOT)}")

    missing = raw_ids - state_ids
    extra = state_ids - raw_ids
    if missing:
        warnings.append(f"compile_state.csv 缺少 {len(missing)} 个来源，运行 kb.py refresh")
    if extra:
        warnings.append(f"compile_state.csv 有 {len(extra)} 个已删除来源，运行 kb.py refresh")


def check_schema_budget_table(errors: list[str]) -> None:
    """防止 kb_lib.py 预算常量与 SCHEMA.md 预算表漂移（改代码默认预算必须同步文档表）。"""
    schema = lib.WIKI / "SCHEMA.md"
    if not schema.exists():
        return
    text = schema.read_text(encoding="utf-8")
    if BUDGET_TABLE_START not in text or BUDGET_TABLE_END not in text:
        errors.append("SCHEMA.md 缺少 kb:budget-table 标记块（无法核对预算表与 kb_lib.py 是否一致）")
        return
    block = text.split(BUDGET_TABLE_START, 1)[1].split(BUDGET_TABLE_END, 1)[0]
    rows = {m.group(1): int(m.group(2)) for m in BUDGET_ROW_RE.finditer(block)}
    expected = {f"PAGE:{k}": int(v) for k, v in lib.PAGE_BUDGETS.items()}
    expected.update({f"DIR:{k}": int(v) for k, v in lib.DIR_BUDGETS.items()})
    expected["DEFAULT"] = int(lib.DEFAULT_BUDGET)
    diffs = []
    for k, v in expected.items():
        if rows.get(k) != v:
            diffs.append(f"{k}: 文档={rows.get(k)} 代码={v}")
    extra = sorted(set(rows) - set(expected))
    if extra:
        diffs.append(f"多余行 {extra}")
    if diffs:
        errors.append("SCHEMA.md 预算表与 scripts/kb_lib.py 常量不一致（请同步两处）：" + "；".join(diffs[:8]))


def cmd_check(_: argparse.Namespace) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    check_layout(errors)
    check_pages(errors, warnings)
    check_schema_budget_table(errors)
    check_raw_manifest(errors, warnings)
    check_compile_state(errors, warnings)

    if errors:
        print(f"kb check: FAILED（错误 {len(errors)}，警告 {len(warnings)}）")
        for item in errors[:50]:
            print(f"  ERROR {item}")
        for item in warnings[:100]:
            print(f"  WARN  {item}")
        return 1

    print(f"kb check: OK（警告 {len(warnings)}）")
    for item in warnings[:100]:
        print(f"  WARN  {item}")
    return 0


def extract_bullets(text: str, heading: str, limit: int) -> list[str]:
    result: list[str] = []
    capture = False
    for line in text.splitlines():
        if line.strip() == f"## {heading}":
            capture = True
            continue
        if capture and line.startswith("## "):
            break
        if capture and line.startswith("- "):
            result.append(line)
            if len(result) >= limit:
                break
    return result


def recent_log_entries(text: str, limit: int = 2) -> list[str]:
    entries: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if current:
                entries.append(current)
            current = [line]
        elif current and line.startswith("- "):
            current.append(line)
    if current:
        entries.append(current)

    # 按条目日期排序，避免最新条目写在顶部时被当成最旧；
    # 同一天或无日期时保留文件原顺序。
    def sort_key(item: tuple[int, list[str]]) -> tuple[str, int]:
        index, entry = item
        match = ENTRY_DATE_RE.match(entry[0])
        return (match.group(1) if match else "", index)

    ordered = [entry for _, entry in sorted(enumerate(entries), key=sort_key)]

    flat: list[str] = []
    for entry in ordered[-limit:]:
        if flat:
            flat.append("")
        flat.extend(entry)
    return flat


def rebuild_session_brief() -> None:
    brief_path = lib.WIKI / "session-brief.md"
    status_path = lib.WIKI / "current-status.md"
    log_path = lib.WIKI / "log.md"

    brief = brief_path.read_text(encoding="utf-8")
    status_text = status_path.read_text(encoding="utf-8")
    log_text = log_path.read_text(encoding="utf-8")

    start = brief.find(AUTO_START)
    end = brief.find(AUTO_END)
    if start == -1 or end == -1 or end < start:
        raise SystemExit("session-brief.md 缺少 kb:auto 标记，无法刷新")

    completed = extract_bullets(status_text, "已完成", 5) or ["- 暂无"]
    next_steps = extract_bullets(status_text, "下一步", 4) or ["- 暂无"]
    blockers = extract_bullets(status_text, "阻塞项", 3) or ["- 暂无"]
    logs = recent_log_entries(log_text, 2) or ["- 暂无"]

    block = ["## 当前快照", "", *completed, "", "## 下一步", "", *next_steps, "", "## 阻塞项", "", *blockers, "", "## 最近日志", "", *logs]
    head = brief[: start + len(AUTO_START)]
    tail = brief[end:]
    brief_path.write_text(head + "\n" + "\n".join(block) + "\n" + tail, encoding="utf-8", newline="\n")


def cmd_refresh(_: argparse.Namespace) -> int:
    errors: list[str] = []
    rows = read_rows(lib.RAW_MANIFEST, lib.RAW_FIELDS, errors)
    if errors:
        for item in errors:
            print(f"  ERROR {item}")
        return 1

    old_notes: dict[str, str] = {}
    if lib.STATE_MANIFEST.exists():
        with lib.STATE_MANIFEST.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                source_id = (row.get("source_id") or "").strip()
                if source_id:
                    old_notes[source_id] = (row.get("notes") or "").strip()

    today = date.today().isoformat()
    output: list[dict[str, str]] = []
    for row in rows:
        source_id = (row.get("source_id") or "").strip()
        raw_rel = (row.get("raw_rel_path") or "").strip()
        compiled_into = (row.get("compiled_into") or "").strip()
        raw_path = lib.ROOT / raw_rel if raw_rel else None
        compiled_paths = lib.resolve_compiled_paths(compiled_into)

        raw_exists = bool(raw_path and raw_path.exists())
        compiled_exists = bool(compiled_paths) and all(path.exists() for path in compiled_paths)

        if not raw_exists:
            state = "missing_raw"
        elif compiled_into and not compiled_exists:
            state = "missing_compiled"
        elif compiled_into:
            state = "synced"
        else:
            state = "uncompiled"

        output.append(
            {
                "source_id": source_id,
                "raw_rel_path": raw_rel,
                "raw_sha1": lib.sha1_file(raw_path) if raw_exists and raw_path else "",
                "compiled_into": compiled_into,
                "compiled_sha1": lib.combined_compiled_sha1(compiled_into) if compiled_into else "",
                "state": state,
                "updated_at": today,
                "notes": old_notes.get(source_id, ""),
            }
        )

    with lib.STATE_MANIFEST.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=lib.STATE_FIELDS)
        writer.writeheader()
        writer.writerows(output)

    rebuild_session_brief()
    print(f"kb refresh: 已更新 manifests/compile_state.csv 与 docs/wiki/session-brief.md（{len(output)} 条来源）")
    return 0


def cmd_delta(_: argparse.Namespace) -> int:
    if not lib.STATE_MANIFEST.exists():
        print("kb delta: 缺少 manifests/compile_state.csv，先运行 kb.py refresh")
        return 1

    stale: list[str] = []
    drift: list[str] = []
    missing: list[str] = []

    with lib.STATE_MANIFEST.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            source_id = (row.get("source_id") or "").strip()
            raw_rel = (row.get("raw_rel_path") or "").strip()
            compiled_into = (row.get("compiled_into") or "").strip()
            raw_sha1 = (row.get("raw_sha1") or "").strip()
            compiled_sha1 = (row.get("compiled_sha1") or "").strip()

            raw_path = lib.ROOT / raw_rel if raw_rel else None
            if not raw_path or not raw_path.exists():
                missing.append(f"{source_id}: raw 不存在 -> {raw_rel}")
                continue

            if raw_sha1 and lib.sha1_file(raw_path) != raw_sha1:
                stale.append(f"{source_id}: raw 已变化 -> {raw_rel}")

            if compiled_into:
                if not all(path.exists() for path in lib.resolve_compiled_paths(compiled_into)):
                    missing.append(f"{source_id}: 编译页缺失 -> {compiled_into}")
                    continue
                if compiled_sha1 and lib.combined_compiled_sha1(compiled_into) != compiled_sha1:
                    drift.append(f"{source_id}: 编译页已变化 -> {compiled_into}")

    if not stale and not drift and not missing:
        print("kb delta: OK（无漂移）")
        return 0

    print("kb delta: 检测到变化")
    for item in stale:
        print(f"  STALE   {item}")
    for item in drift:
        print(f"  DRIFT   {item}")
    for item in missing:
        print(f"  MISSING {item}")
    return 1


def cmd_new(args: argparse.Namespace) -> int:
    template_name = TEMPLATE_BY_TYPE[args.type]
    template_path = lib.WIKI / "_templates" / template_name
    if not template_path.exists():
        print(f"kb new: 缺少模板 {template_path.relative_to(lib.ROOT)}")
        return 1

    rel = args.path.replace("\\", "/")
    if not rel.endswith(".md"):
        rel += ".md"
    dest = lib.WIKI / TARGET_DIR[args.type] / rel
    if dest.exists():
        print(f"kb new: 文件已存在 {dest.relative_to(lib.ROOT)}")
        return 1

    slug = Path(rel).stem
    title = args.title.strip() or slug.replace("-", " ")
    today = date.today()
    text = template_path.read_text(encoding="utf-8")
    text = (
        text.replace("{{title}}", title)
        .replace("{{date}}", today.isoformat())
        .replace("{{date_compact}}", today.strftime("%Y%m%d"))
        .replace("{{slug}}", slug)
    )

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8", newline="\n")
    print(f"kb new: 已创建 {dest.relative_to(lib.ROOT)}")
    print("下一步：在 docs/wiki/index.md 补一行路由，并填写 frontmatter。")
    return 0


def _replace_frontmatter_fields(text: str, updates: dict[str, str | None]) -> str:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("目标文件缺少 --- frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end < 0:
        raise ValueError("frontmatter 未闭合")
    fm_lines = lines[1:end]
    remaining_updates = dict(updates)
    out_fm = []
    for line in fm_lines:
        if ":" in line:
            k = line.split(":", 1)[0].strip()
            if k in remaining_updates:
                val = remaining_updates.pop(k)
                if val is not None:
                    out_fm.append(f"{k}: {val}")
                continue
        out_fm.append(line)
    for k, val in remaining_updates.items():
        if val is not None:
            out_fm.append(f"{k}: {val}")
    body = "\n".join(lines[end + 1:])
    return "---\n" + "\n".join(out_fm) + "\n---\n" + body


def cmd_budget(args: argparse.Namespace) -> int:
    raw = (args.path or "").replace("\\", "/").strip()
    if raw.startswith("docs/wiki/"):
        rel = raw[len("docs/wiki/"):]
    else:
        rel = raw
    target = (lib.WIKI / rel).resolve()
    if not str(target).startswith(str(lib.WIKI.resolve()) + str(Path("/"))) and target != lib.WIKI.resolve():
        # PurePosix/Windows safe containment check
        try:
            target.relative_to(lib.WIKI.resolve())
        except ValueError:
            print(f"budget 目标越界：{args.path}")
            return 1
    try:
        target.relative_to(lib.WIKI.resolve())
    except ValueError:
        print(f"budget 目标越界：{args.path}")
        return 1
    if not target.exists() or not target.is_file():
        print(f"budget 目标页面不存在：{target}")
        return 1
    rel_norm = target.relative_to(lib.WIKI.resolve()).as_posix()
    text = target.read_text(encoding="utf-8")
    fm, _ = lib.parse_frontmatter(text)

    if args.reset:
        new_text = _replace_frontmatter_fields(text, {"token_budget": None, "budget_reason": None, "updated": date.today().isoformat()})
        target.write_text(new_text, encoding="utf-8")
        fm2, _ = lib.parse_frontmatter(new_text)
        b2 = lib.page_budget(rel_norm, fm2)
        print(f"budget reset OK: {rel_norm} -> 默认预算 {b2}")
        return 0

    if args.tokens is None:
        b_cur = lib.page_budget(rel_norm, fm)
        tok = lib.estimate_tokens(text)
        print(f"{rel_norm}: est_tokens={tok}, 当前预算={b_cur}, 单页覆盖值={fm.get('token_budget', '无')}，理由={fm.get('budget_reason', '无')}")
        return 0

    if int(args.tokens) <= 0:
        print("预算必须是正整数")
        return 1
    reason = (args.reason or "").replace("\n", " ").replace("\r", " ").strip().strip("'\"")
    updates = {"token_budget": str(int(args.tokens)), "updated": date.today().isoformat()}
    if reason:
        updates["budget_reason"] = reason
    new_text = _replace_frontmatter_fields(text, updates)
    target.write_text(new_text, encoding="utf-8")
    tok = lib.estimate_tokens(new_text)
    print(f"budget set OK: {rel_norm} -> token_budget={int(args.tokens)} (est_tokens={tok}, 备注={reason or '未填'})")
    return 0


def _replace_frontmatter_fields(text: str, updates: dict[str, str | None]) -> str:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("目标文件缺少 --- frontmatter")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end < 0:
        raise ValueError("frontmatter 未闭合")
    fm_lines = lines[1:end]
    remaining_updates = dict(updates)
    out_fm = []
    for line in fm_lines:
        if ":" in line:
            k = line.split(":", 1)[0].strip()
            if k in remaining_updates:
                val = remaining_updates.pop(k)
                if val is not None:
                    out_fm.append(f"{k}: {val}")
                continue
        out_fm.append(line)
    for k, val in remaining_updates.items():
        if val is not None:
            out_fm.append(f"{k}: {val}")
    body = "\n".join(lines[end + 1:])
    return "---\n" + "\n".join(out_fm) + "\n---\n" + body


def cmd_budget(args: argparse.Namespace) -> int:
    raw = (args.path or "").replace("\\", "/").strip()
    if raw.startswith("docs/wiki/"):
        rel = raw[len("docs/wiki/"):]
    else:
        rel = raw
    target = (lib.WIKI / rel).resolve()
    try:
        target.relative_to(lib.WIKI.resolve())
    except ValueError:
        print(f"budget 目标越界：{args.path}")
        return 1
    if not target.exists() or not target.is_file():
        print(f"budget 目标页面不存在：{target}")
        return 1
    rel_norm = target.relative_to(lib.WIKI.resolve()).as_posix()
    text = target.read_text(encoding="utf-8")
    fm, _ = lib.parse_frontmatter(text)

    if args.reset:
        new_text = _replace_frontmatter_fields(text, {"token_budget": None, "budget_reason": None, "updated": date.today().isoformat()})
        target.write_text(new_text, encoding="utf-8")
        fm2, _ = lib.parse_frontmatter(new_text)
        b2 = lib.page_budget(rel_norm, fm2)
        print(f"budget reset OK: {rel_norm} -> 默认预算 {b2}")
        return 0

    if args.tokens is None:
        b_cur = lib.page_budget(rel_norm, fm)
        tok = lib.estimate_tokens(text)
        print(f"{rel_norm}: est_tokens={tok}, 当前预算={b_cur}, 单页覆盖值={fm.get('token_budget', '无')}，理由={fm.get('budget_reason', '无')}")
        return 0

    if int(args.tokens) <= 0:
        print("预算必须是正整数")
        return 1
    reason = (args.reason or "").replace("\n", " ").replace("\r", " ").strip().strip("'\"")
    updates = {"token_budget": str(int(args.tokens)), "updated": date.today().isoformat()}
    if reason:
        updates["budget_reason"] = reason
    new_text = _replace_frontmatter_fields(text, updates)
    target.write_text(new_text, encoding="utf-8")
    tok = lib.estimate_tokens(new_text)
    print(f"budget set OK: {rel_norm} -> token_budget={int(args.tokens)} (est_tokens={tok}, 备注={reason or '未填'})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="kb.py", description="知识库统一入口")
    sub = parser.add_subparsers(dest="command", required=True)

    p_new = sub.add_parser("new", help="从模板新建页面")
    p_new.add_argument("type", choices=sorted(TEMPLATE_BY_TYPE))
    p_new.add_argument("path", help="相对类型目录的路径，例如 jepa 或 jepa/i-jepa")
    p_new.add_argument("--title", default="", help="页面标题，默认由文件名推导")
    p_new.set_defaults(func=cmd_new)

    p_check = sub.add_parser("check", help="校验结构、链接、字段、预算与 manifest")
    p_check.set_defaults(func=cmd_check)

    p_refresh = sub.add_parser("refresh", help="重算哈希并刷新 session-brief")
    p_refresh.set_defaults(func=cmd_refresh)

    p_delta = sub.add_parser("delta", help="报告来源与编译页漂移")
    p_delta.set_defaults(func=cmd_delta)

    p_budget = sub.add_parser("budget", help="查询/设置/重置单页 token_budget 覆盖（允许自助提高预算）")
    p_budget.add_argument("path", help="wiki 相对路径，例如 records/run-YYYYMMDD-01.md")
    p_budget.add_argument("tokens", nargs="?", type=int, default=None, help="新的正整数预算；不填则只查询")
    p_budget.add_argument("--reason", default="", help="提高预算的理由（写入 budget_reason 字段）")
    p_budget.add_argument("--reset", action="store_true", help="移除单页预算覆盖，恢复默认预算")
    p_budget.set_defaults(func=cmd_budget)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
