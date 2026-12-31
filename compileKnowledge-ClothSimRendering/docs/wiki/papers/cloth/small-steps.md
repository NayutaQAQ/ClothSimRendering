---
title: Small Steps：子步与迭代
page_type: paper
domains: [cloth-and-appearance]
aliases: []
evidence_level: literature
sources: [src-small-steps]
status: current
created: 2026-12-28
updated: 2026-12-28
---

# Small Steps：子步与迭代

## 这篇是什么
Macklin 等，2019：比较固定视觉帧内，多次小时间步与一次大步多次求解。

## 机制与证据
论文在其比较场景中观察到，多个子步各做一次 XPBD 迭代可降低约束误差与数值阻尼；还比较了隐式和显式方法。

## 边界与迁移
碰撞检测、调度及每次子步开销影响真实性能，不能假定 UE 的每个场景都更快；应在固定帧预算下测量穿透、抖动和耗时。

## 关联
[XPBD](xpbd.md)
