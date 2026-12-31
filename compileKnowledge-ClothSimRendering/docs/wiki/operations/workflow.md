---
title: 工作流
page_type: operation
status: current
created: 2026-04-07
updated: 2026-11-06
---

# 工作流

## 1. 摄入（ingest）

1. 原始文件放进 `raw/`，保持原文件名。
2. 在 `manifests/raw_sources.csv` 登记：`source_id`、`title`、`kind`、`raw_rel_path`、`status`。
3. Agent 读来源与现有相关页面，判断应更新哪一类页面。
4. 写页面，补 `sources`、`evidence_level`，必要时更新领域页地图。
5. 在 `log.md` 追加一条，更新 `current-status.md`。
6. 跑 `python scripts/kb.py refresh` 和 `python scripts/kb.py check`。

同一来源可以编译进多个页面，在 `compiled_into` 中用 `;` 分隔。

## 2. 查询（query）

### 三档深度

- `quick`：`session-brief.md` + `index.md`。适合导航和状态确认。
- `standard`：加读相关领域页、概念页、来源卡。适合绝大多数问答。
- `deep`：wiki 不足时才读 `raw/` 或外部来源。适合核对原文、重编译。

### 检索顺序

1. 按关键词到 `index.md` 找领域。
2. 进领域页看"关键概念"和"来源地图"。
3. 进概念页看共识与分歧，再到来源卡看单篇证据。
4. 只有需要页码、原文数字或核对结论时，才下沉到 `raw/`。
5. 默认跳过 `records/`；只有问题涉及本地运行、结果、失败或证据时才进入。

不要每次从 raw 重新拼答案。也不要只读概念页就当作读过原文。

## 3. 写回判断

满足任一条件就写回：

- 形成稳定结论。
- 解释了一个重要差异或取舍。
- 产出会重复使用的比较、清单或判断标准。
- 改变了项目状态、优先级或理解方式。

不必写回：一次性闲聊、纯临时草稿、尚未成形的发散猜想、现有页面已完整覆盖且没有新增价值的重复回答、工作进展、任务待办、会议纪要。

写回位置按 `SCHEMA.md` 的目录职责表选择。优先更新已有 canonical 页面，避免建高度重叠的新页。

文献页（`papers/`、`concepts/`、`syntheses/`）不写运行结果正文；本地尝试只在 frontmatter 或正文写一行 `local_evidence: run:<id> (failed|verified)`。运行结果、日志和证据路径写 `records/`。

写回时只保留：结论、关键依据、适用边界、未决问题。不要把整段聊天搬进 wiki。

知识页（`papers/`、`concepts/`、`domains/`、`syntheses/`、`strategy/`）写回是压缩，不是搬运；`records/` 运行记录页相反，必须详实保留过程与证据（见 `AGENTS.md`「运行记录详实原则」）。

知识页落盘前删三类内容：

1. 过程：怎么查的、改了哪些文件、讨论了几轮（这些过程写进 `records/`，不在知识页删光）。
2. 套话：本页旨在、需要注意的是、综上所述、可以看出。
3. 重复：现有 canonical 页已覆盖的结论，只加链接。

知识页判断标准：删掉这句话，读者判断会改变吗？不会就删。运行记录页判断标准相反：删掉这个参数、失败现象或根因证据，读者还能复现和吸取教训吗？不能就保留。

## 4. 证据等级

写页面时同步标注：

- `literature`：原文直接支持。
- `literature-synthesis`：多来源综合。
- `hypothesis`：推断或待验证。
- `local-exploration`：本地初步尝试。
- `locally-verified`：本地复现或验证通过。

回答涉及证据强弱的问题时，要把等级说出来，不要让人猜。

## 5. 校验与维护

```powershell
python scripts/kb.py check     # 结构、链接、字段、预算、manifest、SCHEMA预算表一致性
python scripts/kb.py refresh   # 重算哈希，重建 session-brief 自动区
python scripts/kb.py delta     # 查看来源与编译页漂移
python scripts/kb.py budget records/run-YYYYMMDD-01.md 12000 --reason "完整记录多轮调试参数与负结果"
```

`check` 的规则：

- 错误：必需文件缺失、死链、枚举非法、目录与页面类型不符、manifest 不完整/哈希不存在、`token_budget` 非正整数、`SCHEMA.md` 预算表与 `kb_lib.py` 常量不一致。
- 警告：孤立页、超 token 预算、运行记录页残留未填模板占位句、文献页混入记录正文标题。

错误必须清零。警告按实际情况处理：孤立页补入口或合并；超预算可拆页，也可直接用 `kb.py budget`（或 `token_budget` + `budget_reason`）自助提预算并注明原因，或调整 `kb_lib.py` 类别默认预算（同步 `SCHEMA.md` 预算表）。必要时允许按 `AGENTS.md` 规则修改 `scripts/kb.py` / `scripts/kb_lib.py` 检查逻辑，但不得删除死链、字段、manifest、证据分离与预算表一致性等完整性校验，并须在 `log.md` 记录脚本改动。

## 6. 会话结束

1. `log.md` 追加一条，写日期、动作、结果。
2. 更新 `current-status.md` 的三个区块，只写知识侧状态。
3. 运行和开发状态写 `records/status.md`，不要写进 `current-status.md`。
4. 跑 `refresh` 和 `check`。
5. 有稳定结论但没写回，任务不算完成。
