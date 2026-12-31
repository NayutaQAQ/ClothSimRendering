---
title: Architecture
page_type: meta
status: current
created: 2026-04-07
updated: 2026-11-06
---

# Architecture

## 三层结构

1. `raw/`：不可变来源。PDF、网页、数据、代码快照。只读，改动前先登记。
2. `docs/wiki/`：编译后的稳定知识层。按页面职责分目录，是 Agent 的默认阅读入口。
3. `AGENTS.md` + `SCHEMA.md`：规则层。前者约束行为，后者约束结构。

## 数据流

```text
raw/  --登记-->  manifests/raw_sources.csv
  |                      |
  |  编译                |  反向映射
  v                      v
docs/wiki/papers|concepts|syntheses|domains|records
  |                      |
  +----> index.md 路由 <--+
  |
  +----> session-brief.md（自动生成）
```

来源与编译页是多对多：一个来源可以支撑多个页面，一个页面可以引用多个来源。`compiled_into` 用 `;` 分隔，页面 frontmatter 的 `sources` 是数组。

## 页面职责

- `papers/`：单篇来源回答"作者做了什么、证据是什么、边界在哪"。
- `concepts/`：跨来源回答"这个机制是什么、共识和分歧在哪"。
- `syntheses/`：回答"多份来源合起来支持什么"。
- `domains/`：回答"这个领域有哪些子问题、去哪找"。
- `strategy/`：回答"我们准备走哪条路、依据是什么"。
- `records/`：回答"这次运行做了什么、结果和失败是什么"。
- `operations/`：回答"知识库自身怎么维护"。

一条结论只有一个 canonical 页面，其他页面链接过去，不复制正文。

## 设计原则

- `compile-first`：先编译成稳定页面，再回答问题。
- `writeback mandatory`：稳定结论必须落盘。
- `wiki before RAG`：先查编译层，不默认每次检索原文。
- `small stable pages over giant timelines`：页面短、职责单一，历史进日志。
- `raw is evidence, wiki is consensus`：来源是证据，wiki 是共识。

## 规模变大后的拆分

当运行记录开始挤占文献检索时，按以下顺序拆成两个库：

1. 新建记录库，复制运行记录与证据包，逐文件比对哈希。
2. 记录库验收后，原库用 `git rm` 删除记录，保留一行 `local_evidence` 指针。
3. 两边各自维护 manifest、状态页和校验脚本。
4. 原库的 `index` 只保留文献路由，记录库的 `index` 只保留运行入口。

## 当前故意不做

- 不内建向量数据库和检索服务。
- 不依赖 Obsidian 插件。
- 不做完整 session transcript 导出与召回。
- 不让脚本自动改写 `index.md` 的路由语义。

这些能力可以在规模真正需要时再接入。
