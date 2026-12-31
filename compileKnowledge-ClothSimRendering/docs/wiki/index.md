---
title: 知识库路由
page_type: meta
status: current
created: 2026-04-07
updated: 2026-12-30
---

# 知识库路由

> 本页只回答"什么问题该去哪个领域"，不记录更新时间线。时间线写 `log.md`。

## 30 秒启动

1. [session-brief.md](session-brief.md)：当前快照、下一步、最近变更。
2. 本页：按问题找领域。
3. 进入领域页后，再按"关键概念 / 来源地图"展开。

## 问题 → 领域

按关键词找到领域页，领域页的 `aliases` 负责同义词路由。新增领域后在这里补一行。

| 关键词或问题 | 领域页 |
|---|---|
| 布料模拟、丝袜、透肤、湿润、针织、Blender 求解器、Cloth Dynamics、NeDO、UE 布料 | [实时角色服装与织物外观](domains/cloth-and-appearance.md) |
| 知识库怎么组织、怎么编译、怎么写回 | [知识工程（示例）](domains/knowledge-engineering.md) |

## 概念索引

| 概念 | 一句话 |
|---|---|
| [LLM Wiki 模式](concepts/llm-wiki-pattern.md) | 把来源持续编译成稳定 wiki，而不是每次从原文临时检索 |
| [丝袜的应变—厚度—透光—光泽耦合](concepts/stocking-optics-strain.md) | 光学厚度、Beer-Lambert、菲涅尔与各向异性高光如何随拉伸与视角变化 |
| [湿润织物外观与浸润模拟](concepts/wet-fabric-appearance.md) | 吸水变深、水膜高光、透光变化与饱和度/渗流 |
| [针织与纱线级外观](concepts/yarn-knit-rendering.md) | 纬编线圈的贴图、参数化表面与逐线圈几何三种表示 |
| [Blender 布料求解器选项](concepts/blender-cloth-solvers.md) | 传统 Cloth、Cloth Dynamics 与 NeDO 的能力、性能与边界 |
| [服装贴合、姿态防穿模与跨模型复用](concepts/garment-fit-and-pose-clearance.md) | 权重扩散 + 静止推离 + 后置 Shrinkwrap 的自动防穿模管线，以及丝袜/动漫模型生态复用边界 |

## 来源卡与综合

- 单篇来源卡：`papers/`，按 `papers/<domain>/<slug>.md` 存放。
- 跨来源综合：[Blender 基座与丝袜专项：参考项目评估与实施路线](syntheses/blender-stockings-route.md)；[实时角色衣物与丝袜：技术路线（UE 时期，已归档）](syntheses/real-time-character-clothing.md)。
- 策略：[Blender 基座与丝袜专项路线](strategy/blender-stockings-route.md)。

## 项目记录

- 开发记录入口：[records/index.md](records/index.md)，运行状态见 [records/status.md](records/status.md)。只有问题涉及“做过什么、结果、失败、证据”时才进入，本页不列单条运行。
- 文献结论与运行记录必须分开：论文卡、概念页、综合页最多写一行 `local_evidence: run:<id> (failed|verified)`，不复制结果正文。
- 运行量大时，把 `records/` 拆成独立仓库，主库只留指针。

## 规范与操作

- [SCHEMA.md](SCHEMA.md)：字段、枚举、页面结构、预算。
- [architecture.md](architecture.md)：分层、数据流、多库拆分。
- [project-overview.md](project-overview.md)：这个知识库的目标与边界。
- [workflow.md](operations/workflow.md)：摄入、查询、校验、写回。
- [agent-prompts.md](operations/agent-prompts.md)：冷启动和日常指令模板。
