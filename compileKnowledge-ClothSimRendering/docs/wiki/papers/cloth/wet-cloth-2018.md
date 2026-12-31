---
title: 液体—织物相互作用的多尺度模型（2018）
page_type: paper
domains: [cloth-and-appearance]
aliases: [wet cloth, liquid fabric interaction, libWetCloth, 湿润布料, 毛细渗流]
evidence_level: literature
sources: [src-wet-cloth-2018]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 液体—织物相互作用的多尺度模型（2018）

## 这篇是什么

Yun (Raymond) Fei、Christopher Batty、Eitan Grinspun、Changxi Zheng，SIGGRAPH 2018 / ACM TOG。研究部分或完全饱和的机织与针织物和液体相互作用的动力学，覆盖浮力、非线性拖曳、孔隙（毛细）压力、滴流与对流扩散。开源实现：`nepluno/libWetCloth`。

## 机制

- 把湿织物看作水、空气、纤维固体的连续介质混合物（mixture theory），同时追踪饱和度（saturation）标量，饱和度影响孔隙压力。
- 从纤维构成的孔隙微结构推导均匀化的各向异性拖曳与孔隙压力模型。
- 除整体液体与织物运动外，另推导准静态流动模型，描述液体在织物内部的扩散。

## 证据

- 作者展示飞溅、拧毛巾、与障碍物碰撞等场景，并与简单物理实验做定性对比；论文以方法可行性验证为主，没有给出可与实时渲染直接对比的量化外观误差。

## 边界

- 求解液体与织物的耦合动力学，不是实时渲染模型；计算量远高于着色器近似，不能直接用于实时视口。
- 不含光学外观模型（颜色变深、水膜高光、透光变化需另接渲染）。

## 可迁移点

- 为「浸润」提供物理量定义：饱和度场 + 各向异性渗流；实时场景可用遮罩/顶点属性近似饱和度，再驱动着色器的颜色、粗糙度、透光与光泽变化（见 [湿润织物外观](../../concepts/wet-fabric-appearance.md)）。

## 关联

- 概念：[湿润织物外观](../../concepts/wet-fabric-appearance.md)
- 来源：https://www.cs.columbia.edu/cg/wetcloth/
