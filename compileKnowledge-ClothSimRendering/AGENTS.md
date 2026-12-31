# 知识库 Agent 规则

本文件是唯一权威规则。`CLAUDE.md`、`.cursorrules`、`.windsurfrules` 及两个编辑器规则目录只保留摘要并指向本页，不要在各处重复维护规则。

## 默认立场

这是一个 `wiki-first` 的编译式知识库：

- `compile-first`：先把来源编译成稳定页面，再回答问题。
- `writeback`：形成稳定结论就写回，不留在聊天里。
- `wiki before raw`：先读编译页，不够再下沉到原始来源。
- `delta before rebuild`：先看变化，再做增量更新。
- `token thrift`：省阅读成本，但不牺牲准确性。

## 会话启动

非 trivial 任务开始前：

1. 读 `docs/wiki/session-brief.md`
2. 读 `docs/wiki/index.md`
3. 选择查询深度：
   - `quick`：只读上述两页
   - `standard`：加读相关领域页 / 概念页 / 论文卡
   - `deep`：只有 wiki 不足时才读 `raw/` 或外部来源

不要默认扫全库，也不要默认打开 `raw/`。

## 检索边界

默认检索排除 `docs/wiki/records/`。

- 只有问题明确涉及本地运行、结果、失败或证据时，才进入 `records/` 或记录库。
- 跨库回答时：先给文献结论并标 `evidence_level`，再给一行本地证据指针。
- 全库搜索必须排除记录目录：

```powershell
rg "关键词" docs/wiki --glob '!records/**'
```

- 不要因为 `records/` 里出现过某个关键词，就把它当作知识侧证据。

## 内容该放哪

| 内容 | 位置 |
|---|---|
| 原始 PDF、网页、数据、代码快照 | `raw/` |
| 单篇来源卡：做了什么、证据、边界 | `docs/wiki/papers/` |
| 跨来源共识与分歧 | `docs/wiki/syntheses/` |
| 术语、机制、可复用原理 | `docs/wiki/concepts/` |
| 领域地图、别名、关键未知 | `docs/wiki/domains/` |
| 目标、路线、文献驱动的假设 | `docs/wiki/strategy/` |
| 运行记录、结果、失败、证据 | `docs/wiki/records/` |
| 知识库自身流程 | `docs/wiki/operations/` |

一条结论只能有一个 canonical 页面。其他页面用链接引用，不复制正文。

**文献与运行必须分开**：论文页、概念页、综合页不写实验或运行结果正文；最多写一行 `local_evidence: run:<id> (failed|verified)`。运行记录不写文献结论。

## 知识页纯净性

本节约束 `papers/`、`concepts/`、`domains/`、`syntheses/`、`strategy/` 等知识页（**不约束 `records/` 运行记录页**）。知识页只放可复用的事实、机制、证据、边界和判断标准。

- 不写工作过程：谁改了什么、怎么查的、讨论经过、版本流水、任务待办。
- 不写防御性套话：本页旨在、需要注意的是、综上所述、可以看出、值得强调的是。
- 不写“我们尝试了……”的叙事；本地尝试只留一行 `local_evidence`。
- 没有内容的段落直接删除，不写“暂无”“待补充”“后续完善”。
- 不确定的内容标 `hypothesis` 并写清边界，不用免责声明代替证据等级。
- 一项内容只出现一次，其他页面链接到 canonical 页。

落盘前自检：删掉这句话，读者判断会改变吗？不会就删。

## 运行记录详实原则（`records/`）

`docs/wiki/records/` 是本地工作过程、调试因果链、负结果与经验教训的主仓库，**应当详细记录，不做过度压缩**（与上面的「知识页纯净性」互补而非冲突）。

- 每次非 trivial 运行或工程任务都应写清：
  1. 目标、约束与停止条件；
  2. 环境版本、数据来源、模型/材料与关键参数（写具体数值，不写"调了一下参数"）；
  3. 工作过程时间线（做了什么、先后顺序、关键转折点和当时的判断依据）；
  4. 每项关键尝试的参数与真实测量数值（成功的、失败的、中途回退的都要留数据）；
  5. 根因证据（日志摘要、指标对比、源码位置、最小复现思路）与修复后的验证结果；
  6. 未达标项、残余缺陷与适用边界（必须显式写出，不许藏进平均值里）；
  7. 可定位的证据文件路径（脚本、JSON/CSV、日志、渲染图）。
- 经验教训沉淀分两层：可复用机制写进 `concepts/`（精炼），具体踩坑经过与复现条件写进 `records/`（详尽），用 `run_id` 关联，互不替代。
- 所有数字必须来自真实测量或脚本输出，严禁编造、美化、四舍五入成过门线内来「刷指标」；未过门或未达标项保留原始值。

## 工作规则

- 任何收到的非代码文件都要登记到 `manifests/raw_sources.csv`。
- 任何可复用的知识结论都要写回 `docs/wiki/`，并补 `sources` 与 `evidence_level`。
- 新页面先用模板：`python scripts/kb.py new <type> <path>`。
- 新领域页上线后，在 `index.md` 加一行路由；不要在 `index.md` 列单条运行。
- `current-status.md` 只写知识侧状态；运行和开发状态写 `records/status.md`。
- 大范围整理前先跑 `python scripts/kb.py delta`。
- 不要为了凑指标把推断写成 `literature`；没有证据就标 `hypothesis`。
- 负结果、失败和勘误必须保留在记录页，不因指标差而删除。
- 单页 token 预算不足时可自助提高（见下节「Token 预算与检查脚本调整权限」）；必要时允许修改检查脚本。

## Token 预算与检查脚本调整权限

当现有 token 预算或检查脚本限制了**真实、详实**的知识与运行记录时，Agent 有明确授权自行调整，不必为了塞进预算而删减有价值的失败证据、调试因果链或经验教训。

### 1. 自助提高 token 预算（首选方式）

- Token 预算是控制阅读成本的**软护栏**：超预算在 `kb.py check` 中始终是**警告**，不会导致非零退出码；但应主动处理警告，而不是放任不管。
- 单页预算不足时，优先通过以下方式自助提预算并写明原因（三选一，效果等价）：
  - 运行命令：`python scripts/kb.py budget <wiki相对路径> <新预算> --reason "提预算原因"`（`--reset` 恢复默认；不带 `<新预算>` 只查询）；
  - 在页面 frontmatter 直接写 `token_budget: 12000`（正整数，数字字符串 `"12000"` 也可）和 `budget_reason: 提预算原因`。
- 某类页面普遍预算偏小、需要反复单页提预算时，直接调整 `scripts/kb_lib.py` 里的 `DIR_BUDGETS`、`PAGE_BUDGETS` 或 `DEFAULT_BUDGET` 类别默认值，并**同步更新 `docs/wiki/SCHEMA.md` 的预算表**（`kb.py check` 会自动校验两者一致，不一致报错）。
- `records/` 运行记录默认预算已提高到 8000；需要写完整多轮失败与验证过程时，可继续单页提高到 12000–20000 或更高，写明 `budget_reason` 即可，不视为违规。

### 2. 必要时允许修改检查脚本（含明确底线）

当检查脚本本身不合理、误判合法结构、校验能力不足或需要新增检查/子命令时，**允许直接修改 `scripts/kb.py` 与 `scripts/kb_lib.py`**（例如调整警告措辞、补充对未填占位记录的提醒、修复解析器缺陷、增加防漂移校验、新增管理子命令）。

为防止「改检查脚本刷绿指标」的投机取巧行为，修改必须遵守以下底线：

- **绝对不可删除、放宽或绕过完整性检查**：死链检查、必需文件与页面结构检查、frontmatter 必需字段与受控枚举校验、文献与运行记录分离（`local_evidence` 与记录正文标题约束）、`sources` 与 `manifests/raw_sources.csv` / `compile_state.csv` 的存在性与哈希真实性校验、`token_budget` 正整数合法性、`SCHEMA.md` 预算表与代码一致性校验。
- 外部大文件/PDF 不随仓库分发时，用显式策略文件 `manifests/raw_distribution_policy.txt`（格式见 `SCHEMA.md` 第 6 节）声明缺失降级为警告；该机制只放宽「文件不存在」，且必须同时开启 `verify_existing_raw_sha1` 保证本地存在的文件经过真实哈希比对，绝不允许跳过已存在文件的哈希核验。
- 预算超出的性质保持为**警告**（不得偷偷改成 `errors` 强迫他人削减真实记录，也不得伪造 `est_tokens` 计数公式来压低估算值）；`estimate_tokens` 的折算规则如需变更，必须在 `log.md` 说明理由并保持前后透明。
- 修改或新增任何校验后，对全库（包括历史页面）真实跑一遍，不能用「临时跳过某个目录」「把报错吞掉」的方式让检查通过。
- 任何对 `scripts/kb.py`、`scripts/kb_lib.py` 默认预算常量或规则脚本的修改，都必须在 `docs/wiki/log.md` 写明**改了哪些文件、具体改动内容、为什么改**，并在相关运行记录页中记录修改前后的行为差异。
- 改完后运行 `python scripts/kb.py refresh` 与 `python scripts/kb.py check`，确认错误清零。

## 会话结束

1. 在 `docs/wiki/log.md` 追加一条记录。
2. 更新 `docs/wiki/current-status.md`（只写知识侧）；运行和开发状态写 `docs/wiki/records/status.md`。
3. 运行 `python scripts/kb.py refresh`。
4. 运行 `python scripts/kb.py check`，错误清零后再结束。

代码改完但 wiki 没更新，任务视为未完成。

## 多库边界

当一个库同时承载文献和运行记录、且运行记录开始干扰检索时，按以下顺序拆分：

1. 新建独立记录库，复制运行记录与证据包，逐文件校验哈希。
2. 记录库验收后，原库用 `git rm` 删除记录，保留一行指针。
3. 两边各自维护 manifest 和校验脚本。

拆分细节见 `docs/wiki/architecture.md`。
