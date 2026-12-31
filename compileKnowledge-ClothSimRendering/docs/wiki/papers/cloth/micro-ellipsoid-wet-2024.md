---
title: 湿多孔材料渲染的微椭球模型（2024）
page_type: paper
domains: [cloth-and-appearance]
aliases: [wet porous materials, WetSpongeCake, micro-ellipsoid, 微椭球, 湿织物渲染]
evidence_level: literature
sources: [src-micro-ellipsoid-wet-2024]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 湿多孔材料渲染的微椭球模型（2024）

## 这篇是什么

Gaole Pan、Yuang Cui、Jian Yang、Beibei Wang，arXiv:2401.15628（v1 2024-01，v3 2025-02）。研究湿多孔材料（湿布、湿沙、潮湿墙面、湿雕塑）的物理渲染模型，同时支持反射与透射。

## 机制

- 在介质（media）域扩展各向异性辐射传输方程，引入孔隙率（porosity）与饱和度（saturation）两个参数。
- 提出「微椭球」粒子：把每个不可见的微观颗粒视为可透射椭球（类比 micro-flake），统计描述介质的整体光学行为。
- 在该介质之上给出实用的 BSDF 模型 WetSpongeCake（position-free 框架），以孔隙率与饱和度等物理参数控制外观，包含反射与透射。

## 证据

- 作者用湿布、不同液体饱和的沙、潮湿雕塑等例子验证，报告能与真实外观较接近；属于外观匹配层面的验证，不是定量实测数据集。

## 边界

- 参数（孔隙率、饱和度）需外部给定或由模拟提供；论文未给出织物纤维级各向异性与拉伸耦合。
- 面向离线渲染的 BSDF 推导，未涉及实时引擎实现与性能。

## 可迁移点

- 说明「湿」至少包含两个独立参数：孔隙率（材料固有）与饱和度（随时间/位置变化）；实时着色器可把饱和度作为遮罩输入，分别控制颜色、反射与透射。
- 与 [液体—织物相互作用模型](wet-cloth-2018.md) 互补：前者给动力学与饱和度来源，后者给光学映射。

## 关联

- 概念：[湿润织物外观](../../concepts/wet-fabric-appearance.md)
- 来源：https://arxiv.org/abs/2401.15628
