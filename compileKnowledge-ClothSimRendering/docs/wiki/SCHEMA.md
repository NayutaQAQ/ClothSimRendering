---
title: Wiki Schema
page_type: meta
status: current
created: 2026-04-07
updated: 2026-11-06
---

# Wiki Schema

本页是知识库的字段与结构规范。行为规则见仓库根目录 `AGENTS.md`；本页只回答"页面怎么放、字段怎么填"。

## 1. 分层与目录职责

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| `raw/` | PDF、网页、数据、代码快照、访谈记录 | 编译结论、总结 |
| `docs/wiki/papers/` | 单篇来源卡：作者做了什么、证据、边界 | 实验结果正文 |
| `docs/wiki/concepts/` | 跨来源的机制、术语、原理 | 单篇论文摘要 |
| `docs/wiki/syntheses/` | 多来源共识、分歧、证据强度 | 单次运行记录 |
| `docs/wiki/domains/` | 领域地图、路由别名、关键未知 | 长篇论文复述 |
| `docs/wiki/strategy/` | 目标、路线、文献驱动的假设 | 运行结果 |
| `docs/wiki/records/` | 运行记录、结果、失败、证据位置；`index.md` 放运行总表，`status.md` 放开发侧状态 | 文献结论 |
| `docs/wiki/operations/` | 知识库自身流程与提示词 | 项目知识 |

**边界铁律**：文献结论与运行记录必须分开存放。论文页只允许一行 `local_evidence: run:<id> (failed|verified)` 指向记录，不复制结果正文。运行记录量大时，整库拆成独立仓库。

## 2. 页面类型

`page_type` 与所在目录一一对应，校验脚本强制检查：

| page_type | 目录 |
|---|---|
| `domain` | `domains/` |
| `concept` | `concepts/` |
| `paper` | `papers/` |
| `synthesis` | `syntheses/` |
| `strategy` | `strategy/` |
| `record` | `records/` |
| `operation` | `operations/` |
| `meta` | 根目录基础页（index、session-brief、current-status、log、SCHEMA、README），以及 `records/index.md`、`records/status.md` |

## 3. frontmatter

```yaml
---
title: 页面标题
page_type: concept
domains: [knowledge-engineering]
aliases: [别名, alias]
evidence_level: literature-synthesis
sources: [src-llm-wiki-pattern]
status: current
local_evidence: run:g7-h55 (failed)
created: YYYY-MM-DD
updated: YYYY-MM-DD
---
```

必需字段：`title`、`page_type`、`status`、`created`、`updated`。

`meta`、`operation`、`record` 之外的页面必需：`evidence_level`、`sources`（可为空数组）、`domains`。

`record` 额外必需：`run_id`、`outcome`。

可选字段：

- `aliases`：检索别名，中英文都写，供 Agent 做关键词路由。
- `local_evidence`：一行本地证据指针，如 `run:g7-h55 (failed)`。只允许出现在 `papers/`、`concepts/`、`syntheses/` 的 frontmatter 或正文一行中，不复制结果正文。
- `token_budget`：单页预算覆盖值（正整数或纯数字字符串；默认预算不够时可自助提高）。
- `budget_reason`：可选，说明为何设置/提高 `token_budget`（便于审计预算变更原因）。

### 受控枚举

```text
status:         current | exploratory | archived | proposal | closed
evidence_level: literature | literature-synthesis | hypothesis | local-exploration | locally-verified
outcome:        positive | negative | inconclusive | invalidated
```

`evidence_level` 的含义：

- `literature`：来源原文直接支持。
- `literature-synthesis`：多来源综合得出的结论。
- `hypothesis`：推断或待验证假设，没有直接证据。
- `local-exploration`：本地初步尝试。
- `locally-verified`：本地复现或验证通过。

回答涉及证据的问题时，必须能说出结论属于哪一级。

## 4. 页面结构

### domain（领域页，固定 7 段）

1. 研究什么 / 不研究什么
2. 当前最重要共识（3–5 条）
3. 关键概念链接
4. 来源 / 论文地图（按子类分组，每项一行结论）
5. 关键未知与争议
6. 本地证据指针（只写 `run:<id>` 和状态）
7. 相关领域与别名

### concept（概念页）

定义 → 多来源共识 → 分歧与边界 → 机制 → 可迁移点 → 来源 → 相关页面。不复制论文卡正文。

### paper（单来源卡）

这是什么（作者、年份、问题）→ 机制 → 证据 → 边界 → 可迁移点 → 关联。

### synthesis（跨来源综合）

问题 → 纳入范围 → 结论 → 分歧 → 证据强度 → 缺口与下一步。

### record（运行记录）

问题 → 合同 / 设置 → 结果 → 失败与解释 → 证据位置 → 决策与下一步。

### strategy（策略页）

目标 → 当前路线 → 依据 → 风险 → 下一步。

### 写作约束

- 每节只写事实与判断；没有内容就删除整节，不写“暂无”。
- 不写编辑过程、版本记录、会议讨论和任务待办。
- 边界用一句“适用条件 / 失效场景”表达，不写免责声明。
- 一项内容只出现一次，其余页面链接过来。
- 知识页的“下一步”只写研究缺口，不写任务分配和排期。
- 上述纯净性约束只针对知识页；`docs/wiki/records/` 运行记录页按 `AGENTS.md`「运行记录详实原则」详写过程、参数、失败因果与实测数值。

## 5. Token 预算

估算按中文字符 1:1、其他字符 4:1 折算。Token 预算是**软护栏**（超预算只产生警告，不产生错误），目的是控制检索阅读成本，而不是限制真实证据与经验教训的完整记录。默认预算不够时允许自助提高（见 `AGENTS.md`「Token 预算与检查脚本调整权限」），方式包括 `token_budget` 字段、`budget_reason` 字段、`python scripts/kb.py budget` 命令，或直接调整 `scripts/kb_lib.py` 的默认预算常量。

下面的默认预算表与 `scripts/kb_lib.py` 的 `PAGE_BUDGETS` / `DIR_BUDGETS` / `DEFAULT_BUDGET` 一一对应；**修改 `kb_lib.py` 默认预算常量时必须同步修改本表**，`kb.py check` 会校验两者一致（不一致报错误）。

<!-- kb:budget-table:start -->
| 范围键 | 预算 |
|---|---|
| `PAGE:session-brief.md` | 4000 |
| `PAGE:index.md` | 6000 |
| `PAGE:current-status.md` | 5000 |
| `PAGE:log.md` | 12000 |
| `PAGE:SCHEMA.md` | 10000 |
| `DIR:domains` | 6000 |
| `DIR:concepts` | 7000 |
| `DIR:syntheses` | 7000 |
| `DIR:papers` | 4000 |
| `DIR:records` | 8000 |
| `DIR:strategy` | 5000 |
| `DIR:operations` | 6000 |
| `DEFAULT` | 6000 |
<!-- kb:budget-table:end -->

- 单页临时提预算：写 frontmatter `token_budget: <正整数>`（配 `budget_reason: <原因>`）或运行 `python scripts/kb.py budget <wiki相对路径> <新预算> --reason "<原因>"`；用 `--reset` 恢复默认。单页覆盖值不需要登记到上面的默认表。
- `records/` 运行记录鼓励详写时间线、尝试参数、失败根因与实测数值；默认 8000 不够时可自行继续提高。
- 必要时也可直接修改 `scripts/kb.py`、`scripts/kb_lib.py` 的检查逻辑（权限与不可删除完整性检查的底线见 `AGENTS.md`）。

## 6. Manifest

### `manifests/raw_sources.csv`

```text
source_id,title,kind,raw_rel_path,status,compiled_into,notes
```

- `kind`：`paper | article | book | web | data | code | transcript | other`
- `status`：`inbox | compiled | archived`
- `compiled_into`：多个页面用 `;` 分隔。同一来源可以服务多个页面。

### `manifests/compile_state.csv`

```text
source_id,raw_rel_path,raw_sha1,compiled_into,compiled_sha1,state,updated_at,notes
```

`compiled_sha1` 是全部编译页哈希按路径排序后的组合哈希。

可选策略文件 `manifests/raw_distribution_policy.txt`（默认不存在 = 全部严格报错，由 `AGENTS.md`「检查脚本调整权限」约定）：

- `absent_raw_is_warning`：清单中登记的 raw 文件在本地缺失时只给警告而不报错（用于版权 PDF 或大文件不随仓库分发的场景）；
- `verify_existing_raw_sha1`：只要 raw 文件在本地存在，就用 `compile_state.csv` 的 `raw_sha1` 与实际文件哈希比对，不一致报错（加强哈希真实性校验）。

## 7. 检索边界

默认检索排除 `docs/wiki/records/`。

- 只有问题明确涉及本地运行、结果、失败或证据时，才进入 `records/` 或记录库。
- 跨库回答时：先给文献结论并标 `evidence_level`，再给一行本地证据指针。
- 全库搜索必须排除记录目录：`rg "关键词" docs/wiki --glob '!records/**'`。
- `records/` 里的关键词不能当作知识侧证据。

## 8. 命名

- 文件名用稳定英文 slug，小写、连字符；标题写在 `title`。
- 论文卡可放二级目录：`papers/<domain>/<slug>.md`。
- `source_id` 形如 `src-<slug>`，一旦登记不再改名。
- `run_id` 形如 `run-YYYYMMDD-NN`。

## 9. 校验

```powershell
python scripts/kb.py check     # 结构、链接、字段、预算、manifest
python scripts/kb.py refresh   # 重算哈希并重建 session-brief 自动区
python scripts/kb.py delta     # 查看来源与编译页漂移
```

`check` 报告分错误与警告：错误必须修；警告提示孤立页、超预算、记录页残留未填占位句、文献页混入记录正文等可优化项。

- 新增错误项：`token_budget` 非正整数、`SCHEMA.md` 预算表与 `kb_lib.py` 常量不一致。
- 预算超限永远是警告（不阻断 `check` 通过），可用 `kb.py budget` 自助提预算后清零。
- 文献页如果出现 `## 结果`、`## 失败与解释`、`## 证据位置`、`## 合同 / 设置` 这类记录页标题，会提示改用 `local_evidence` 指针（仅警告）。
