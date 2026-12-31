---
title: XPBD：带柔度的约束模拟
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-xpbd, src-pbd-xpbd-cpp]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# XPBD：带柔度的约束模拟

## 这篇是什么
Macklin、Müller、Chentanez，2016：针对基于位置的动力学（PBD）刚度依赖时间步长和迭代次数的问题。

## 机制与证据
扩展位置动力学（XPBD）引入约束柔度与累计拉格朗日乘子，估算约束力；论文与较昂贵的非线性求解器比较，展示相似外观。

## 边界与迁移
低迭代、未收敛时仍有额外柔软感，并非任何步长或迭代数下都完全一致；力估算不等于已校准的真实织物张力。可用于理解 UE 可选 XPBD 约束及张力可视化的潜在依据。

## 代码对照
PositionBasedDynamics 的 `solve_DistanceConstraint` 计算当前长度与静止长度之差，根据逆质量、时间步及刚度计算位置修正，并在调用中累计乘子；它只是单个约束函数，完整碰撞、迭代调度和材料表现还需查看整个工程。代码和 MIT 许可原文保存在 `raw/cloth-research/`。

## 关联
[综合路线](../../syntheses/real-time-character-clothing.md)
