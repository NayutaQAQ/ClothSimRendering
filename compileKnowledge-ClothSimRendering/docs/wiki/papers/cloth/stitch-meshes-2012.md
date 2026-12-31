---
title: 纱线级针织服装建模的 Stitch Meshes（2012）
page_type: paper
domains: [cloth-and-appearance]
aliases: [stitch mesh, knitted clothing, yarn-level, 针织网格, 线圈结构]
evidence_level: literature
sources: [src-stitch-meshes-2012]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 纱线级针织服装建模的 Stitch Meshes（2012）

## 这篇是什么

Cem Yuksel、Jonathan M. Kaldor、Doug L. James、Steve Marschner，SIGGRAPH 2012 / ACM TOG。研究如何为虚拟角色建立带纱线级细节的针织服装模型：从表示服装大尺度表面的多边形网格出发，自动生成更细的、表示线圈排布的「stitch mesh」。

## 机制

- 输入多边形表面 → 交互式工具生成 stitch mesh（每条边对应一列线圈，每个面内部按针织规则排布线圈）。
- 支持增针、减针等针织操作，使线圈沿曲面贴合，从而得到纱线级的几何与视觉细节。
- 输出可直接渲染或用于物理模拟的纱线级网格。

## 证据

- 论文展示了多种针织服装的建模与渲染结果；贡献在建模表示与工具，不在光学测量或实时性能。

## 边界

- 生成的是纱线级高面数几何，成本高；面向离线建模，不是实时运行时方案。
- 针对针织服装整体，不专门处理丝袜的透肤光学与高弹贴合。

## 可迁移点

- 丝袜是纬编平针结构，线圈（loop）是基本单元；该表示是「逐线圈」几何与撕裂模拟（如 Flexora 的针织/渔网模式）的理论源头，也解释了为什么表面贴图线圈（re-silk-addon 的 0.56 mm 线圈纹理）能近似外观但拉伸/脱散需要线圈级模型。

## 关联

- 概念：[针织与纱线级外观](../../concepts/yarn-knit-rendering.md)
- 来源：https://www.cs.cornell.edu/projects/stitchmeshes/
