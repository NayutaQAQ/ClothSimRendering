---
title: 无贴图的多尺度针织面料表面渲染模型（2026）
page_type: paper
domains: [cloth-and-appearance]
aliases: [knitted fabric rendering, texture-free knit, 针织渲染, 线圈参数化]
evidence_level: literature
sources: [src-knit-texture-free-2026]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 无贴图的多尺度针织面料表面渲染模型（2026）

## 这篇是什么

Apoorv Khattar、Jean-Marie Aubry、Ling-Qi Yan、Zahra Montazeri，Computer Graphics Forum（Eurographics 2026）。首个无贴图、基于表面的针织面料外观模型：把线圈参数化为粗曲线并直接映射到面料网格上。

## 机制

- 不建显式纱线或纤维几何，也不依赖预烘焙纹理；线圈以参数化粗曲线表示，保留纱线级模型特有的立体感。
- 曲率感知的视差映射（curvature-aware parallax mapping），使掠射角下外观连贯，产生深度、视差与轮廓保持等体积效果。
- 多尺度形式：在纹理足迹上聚合几何与可见性，并调整粗糙度，使远距离渲染稳定。

## 证据

- 论文以渲染对比展示近景与远景的针织外观、掠射角表现；属于方法验证，未给出与实物测量对照的定量误差。

## 边界

- 面向离线/路径追踪的表面渲染模型，不是物理模拟；未包含拉伸引起的线圈变形或透肤光学。
- 作者与既有表面织物模型（[2023](surface-cloth-2023.md)、[2024](multiscale-cloth-2024.md)）同一脉络，专注针织而非机织。

## 可迁移点

- 为丝袜表面提供「程序化线圈 + 视差 + 距离过滤」的着色器设计依据：近景靠线圈曲线与视差，远景靠多尺度粗糙度收敛，避免摩尔纹。
- 与 [针织与纱线级外观](../../concepts/yarn-knit-rendering.md) 中的工程实现（贴图线圈、几何节点线圈）互补。

## 关联

- 概念：[针织与纱线级外观](../../concepts/yarn-knit-rendering.md)
- 相关论文：[织物反射与透射](surface-cloth-2023.md)、[多尺度织物外观](multiscale-cloth-2024.md)
