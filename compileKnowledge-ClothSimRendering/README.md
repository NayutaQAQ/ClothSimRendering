# Compile Knowledge 模版

一个跨 Agent 的编译式知识库骨架：把零散来源持续编译成稳定、可校验、可追溯的 Markdown wiki，而不是每次提问都临时检索原文。

## 它解决什么问题

传统 RAG（检索增强生成）每次提问都重新检索片段、重新拼装答案，跨多份材料的综合无法积累。本模版把"提炼、交叉引用、标记矛盾"提前做完，后续查询先读编译层，必要时才回到原始来源。

三层结构：

- `raw/`：不可变来源，只读。
- `docs/wiki/`：编译后的稳定知识层，Agent 的默认入口。
- `AGENTS.md` + `SCHEMA.md`：规则层，约束行为与结构。

## 三步初始化

1. 改写 `docs/wiki/project-overview.md`，写清本库服务什么项目、回答哪类问题、不碰什么。
2. 把首批材料放进 `raw/`，在 `manifests/raw_sources.csv` 登记。
3. 运行：

```powershell
python scripts/kb.py refresh
python scripts/kb.py check
```

然后建第一批页面：

```powershell
python scripts/kb.py new domain <slug>
python scripts/kb.py new paper <domain>/<slug>
python scripts/kb.py new concept <slug>
```

最后在 `docs/wiki/index.md` 补一行"问题 → 领域"路由。

## 目录

```text
├── AGENTS.md                  # 唯一权威规则
├── CLAUDE.md  .cursorrules  .windsurfrules
│                              # 摘要，指向 AGENTS.md
├── docs/wiki/
│   ├── index.md               # 问题→领域路由
│   ├── session-brief.md       # 启动摘要（自动生成区）
│   ├── current-status.md      # 当前状态
│   ├── log.md                 # 时间线
│   ├── SCHEMA.md              # 字段、枚举、页面结构、预算
│   ├── project-overview.md    # 目标与边界（初始化时改写）
│   ├── architecture.md        # 分层、数据流、多库拆分
│   ├── _templates/            # domain / concept / paper / synthesis / record
│   ├── domains/               # 领域地图与路由
│   ├── concepts/              # 跨来源概念
│   ├── papers/                # 单来源卡
│   ├── syntheses/             # 跨来源综合
│   ├── strategy/              # 目标、路线、假设
│   ├── records/               # 运行记录；index.md 总表，status.md 开发侧状态
│   └── operations/            # 工作流与指令模板
├── manifests/
│   ├── raw_sources.csv        # 来源登记
│   └── compile_state.csv      # 哈希派生状态
├── raw/                       # 原始来源
└── scripts/
    ├── kb.py                  # 统一入口
    └── kb_lib.py              # 共享工具
```

## 常用命令

```powershell
python scripts/kb.py check     # 结构、链接、字段、预算、manifest
python scripts/kb.py refresh   # 重算哈希，重建 session-brief 自动区
python scripts/kb.py delta     # 查看来源与编译页漂移
python scripts/kb.py new <type> <path>
```

`check` 分错误与警告：错误必须修，警告提示孤立页、超预算等可优化项。

## 页面类型

| 类型 | 目录 | 回答什么 |
|---|---|---|
| `domain` | `domains/` | 这个领域有哪些子问题、去哪找 |
| `concept` | `concepts/` | 这个机制是什么、共识与分歧在哪 |
| `paper` | `papers/` | 作者做了什么、证据是什么、边界在哪 |
| `synthesis` | `syntheses/` | 多份来源合起来支持什么 |
| `strategy` | `strategy/` | 我们准备走哪条路、依据是什么 |
| `record` | `records/` | 这次运行做了什么、结果和失败是什么 |
| `operation` | `operations/` | 知识库自身怎么维护 |
| `meta` | 根目录 | 导航、状态、规范 |

每条结论只有一个 canonical 页面，其他页面链接过去，不复制正文。文献结论与运行记录必须分开：论文页最多写一行 `local_evidence: run:<id> (failed|verified)`。

## 记录隔离

如果也要在同一库存放项目开发记录，遵守四条规则，避免干扰知识检索：

1. **启动页只写知识侧**：`current-status.md` 不写开发流水账，开发与运行状态放 `records/status.md`。
2. **路由表不列单条运行**：`index.md` 只保留指向 `records/index.md` 的一行入口，运行总表由记录目录维护。
3. **检索默认排除**：Agent 默认不进 `records/`；全库搜索排除 `--glob '!records/**'`。
4. **论文页只留指针**：`papers/`、`concepts/`、`syntheses/` 只写一行 `local_evidence`，不复制结果正文。

`kb check` 会对第 4 条做告警：文献页出现 `## 结果`、`## 失败与解释`、`## 证据位置`、`## 合同 / 设置` 这类记录页标题时，会提示改用指针。

## 旧版页面去向

| 旧位置 | 新位置 |
|---|---|
| `features/llm-wiki-pattern.md` | `concepts/llm-wiki-pattern.md` |
| `operations/ingest-query-lint.md`、`query-writeback.md`、`token-efficient-workflow.md` | `operations/workflow.md` |
| `operations/how-to-instruct-agent.md` | `operations/agent-prompts.md` |
| `sources-and-data.md` | `SCHEMA.md` + `architecture.md` |
| `docs/wiki/README.md` | 本文件 |
| 8 个独立校验脚本 | `scripts/kb.py` + `scripts/kb_lib.py` |

## 适用边界

适合：项目知识持续沉淀、研究主题长期积累、Agent 跨会话恢复上下文。

不包含：向量数据库、在线检索服务、完整 session transcript 导出、重型多 Agent 研究流水线。这些能力按需接入，不预置。
