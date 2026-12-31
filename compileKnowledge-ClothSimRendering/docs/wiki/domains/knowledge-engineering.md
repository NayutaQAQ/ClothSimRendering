---
title: 知识工程（示例领域）
page_type: domain
domains: [knowledge-engineering]
aliases: [知识库, 知识编译, wiki, LLM wiki, RAG, 检索增强生成, knowledge engineering]
evidence_level: literature-synthesis
sources: [src-llm-wiki-pattern]
status: current
created: 2026-11-06
updated: 2026-11-06
---

# 知识工程（示例领域）

> 这是模板自带的示例领域页，用于演示完整链路。可以改名、扩充，或直接删除后换成你的第一个领域。

## 1. 研究什么 / 不研究什么

- 研究：如何把零散原始材料持续编译成 Agent 可复用、可校验、可追溯的知识层；包括摄入、提炼、交叉引用、写回和一致性维护。
- 不研究：具体向量数据库产品选型、通用 RAG 服务平台实现、知识图谱的工业级存储方案。

## 2. 当前最重要共识（3–5 条）

- 编译一次优于每次临时检索：把来源提炼成稳定页面，后续查询不必重复拼装。
- 三层分离是底线：原始来源只读、编译层可维护、规则层约束 Agent 行为。
- 写回是知识复利的前提；只回答问题不写回，知识会停在聊天记录里。
- 索引与日志是规模变大后仍可导航的两个关键点，但索引必须保持"路由"形态，不能退化成更新时间线。
- 页面需要机器可读的证据标记，否则读者无法区分原文结论、综合推断和本地尝试。

## 3. 关键概念

- [LLM Wiki 模式](../concepts/llm-wiki-pattern.md)：把 raw 持续编译为 wiki，而不是每次从原文临时检索。

## 4. 来源 / 论文地图

- 模式文章：[LLM Wiki 模式](../concepts/llm-wiki-pattern.md)，提出 raw / wiki / schema 三层结构与 ingest、query、lint 操作。

## 5. 关键未知与争议

- 编译粒度：按来源建卡，还是按概念建页？两者需要并存，但边界容易重叠。
- 语义一致性：格式校验容易，概念重复与结论矛盾仍需人工或更强模型判断。
- 规模上限：页面数量增长后，路由表和别名是否足够支撑检索，尚未验证。

## 6. 本地证据指针

- 暂无

## 7. 相关领域与别名

- 相关领域：暂无
- 别名：知识库、知识编译、wiki、LLM wiki、RAG（检索增强生成）、knowledge engineering
