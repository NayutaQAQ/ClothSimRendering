---
title: Agent 指令模板
page_type: operation
status: current
created: 2026-04-07
updated: 2026-11-06
---

# Agent 指令模板

## 1. 新会话冷启动

```text
这个项目使用 wiki-first 的编译式知识库。
先读 AGENTS.md、docs/wiki/session-brief.md、docs/wiki/index.md，按 standard 模式理解结构。
然后用三句话复述：知识放哪、怎么查、什么时候写回。
复述完再开始任务：<任务>
```

## 2. 摄入新资料

```text
把这些材料编译进知识库：
<文件或链接>

要求：
1. 先登记 manifests/raw_sources.csv
2. 按 SCHEMA 的目录职责选择页面，已有 canonical 页优先更新
3. 补 sources 和 evidence_level
4. 更新领域页的来源地图
5. 跑 kb.py refresh 和 kb.py check
```

## 3. 提问并沉淀

```text
用 standard 模式回答：<问题>

回答后判断是否值得写回：
- 稳定结论、重要差异、可复用比较 → 写回对应页面
- 一次性信息 → 只回答，不落盘
写回时不要复制整段回答，只留结论、依据、边界和未决问题。
```

## 4. 只想快速问

```text
用 quick 模式回答，不要读 raw。
问题：<问题>
```

## 5. 发现信息不足时

Agent 应具体指出缺什么，而不是笼统说"信息不足"：

- 缺哪份 raw 或外部来源
- 缺哪张已有页面
- 缺的是目标不清、范围不清，还是证据不够
