---
title: LLM Wiki 模式
page_type: concept
domains: [knowledge-engineering]
aliases: [LLM wiki, 编译式知识库, compile-first, wiki-first, 知识编译]
evidence_level: literature-synthesis
sources: [src-llm-wiki-pattern]
status: current
created: 2026-04-07
updated: 2026-11-06
---

# LLM Wiki 模式

## 定义

让 Agent 维护一套持续生长的 Markdown wiki，作为原始来源与最终回答之间的稳定知识层。它与"每次提问都临时检索原文"的 RAG（检索增强生成）相对：知识编译一次，之后持续更新，而不是每次重新推导。

## 多来源共识

- 传统 RAG 每次查询都重新检索片段、重新拼装答案，跨多份文档的综合每次都从零开始。
- 编译式 wiki 把提炼、交叉引用和矛盾标记提前做好，知识可以复利。
- 三层结构是这套模式的最小骨架：不可变来源、可维护 wiki、约束 Agent 的规则层。
- `index` 与 `log` 是规模变大后仍能导航的两个关键点。
- 好的查询结果本身也值得写回，成为新的稳定知识页。

## 分歧与边界

- wiki 不能替代来源核对；涉及原文细节、页码和数字时仍需回到 raw。
- 没有强制写回规则时，Agent 会退回普通聊天行为，wiki 很快失效。
- 来源层与编译层边界不清时，知识溯源会断裂。
- 这套模式解决的是长期积累，不解决即时召回速度；两者可以并存，但不要混为一谈。

## 机制

- 摄入：新来源进入 raw，登记 manifest，读取后写入或更新相关页面。
- 查询：先读索引与摘要，再按需展开专题页，最后才下沉到 raw。
- 校验：检查链接、字段、来源映射和页面预算；更高的要求是检查重复、矛盾和孤立页。
- 写回：稳定结论、重要差异、可复用比较和决策，都进入对应页面，而不是停在聊天里。

## 可迁移点

- 任何长期项目都可以用"raw / wiki / schema"三层起步，不需要向量数据库。
- 页面按职责分目录（来源卡、概念、综合、记录），避免所有内容堆进同一个 features 目录。
- 用机器可读字段标记证据等级，回答时能直接说明结论强度。

## 来源

- `src-llm-wiki-pattern`：`raw/knowledge-architecture/llm-wiki-core-pattern.md`

## 相关页面

- [知识工程（示例领域）](../domains/knowledge-engineering.md)
- [工作流](../operations/workflow.md)
- [结构说明](../architecture.md)
