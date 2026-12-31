---
title: 实时角色服装与织物外观
page_type: domain
domains: [cloth-and-appearance]
aliases: [布料模拟, 丝袜, cloth simulation, hosiery, Blender, 针织, 湿润, 虚拟模特]
evidence_level: literature-synthesis
sources: [src-xpbd, src-small-steps, src-hood, src-surface-cloth, src-multiscale-cloth, src-neural-woven, src-epic-cloth, src-epic-substrate, src-pbd-code, src-hood-code, src-knit-elasticity-2018, src-knit-stretch-optics-2026, src-nedo-2026, src-wet-cloth-2018, src-micro-ellipsoid-wet-2024, src-stitch-meshes-2012, src-knit-texture-free-2026, src-resilk-addon, src-stocking-tension, src-koikatsu-stockings-shader, src-nedo-blender, src-clothcode, src-flexora, src-filament-lab, src-blender-gn-physics-2026, src-blender-cloth-dynamics-manual, src-blender52-cloth-benchmark, src-clothweaver-weaveit]
status: current
created: 2026-12-28
updated: 2027-01-01
---

# 实时角色服装与织物外观

## 1. 研究什么 / 不研究什么

- 研究：用 Blender + Python 做虚拟模特服装与丝袜仿真，比较布料材质、光影、动作与角度；丝袜的透肤、光泽、贴合、张力与浸润。
- 不研究：商用产品交付、游戏引擎运行时集成（UE 路线已归档为历史基线）、纯 2D 生图作为仿真替代。

## 2. 当前最重要共识（3–5 条）

- 运动、碰撞与表面外观是相关但不同的问题；视觉可信度要结合动画与光照评价。
- 丝袜外观的主链路是光学厚度（丹尼尔、视角、拉伸）→ 不透明度与颜色吸收 → 皮肤底色透出，再叠加菲涅尔/各向异性高光；湿润另改底色、水膜与透光（[概念](../concepts/stocking-optics-strain.md)）。
- 针织线圈决定丝袜的外观与脱散行为；贴图线圈可实时近似，逐线圈几何才能表现抽丝与撕裂（[概念](../concepts/yarn-knit-rendering.md)）。
- Blender 中有传统 Cloth、实验性 Cloth Dynamics（无自碰撞）与 NeDO 神经求解器三条路线，选择取决于层数、贴合与性能要求（[概念](../concepts/blender-cloth-solvers.md)）。
- 现有丝袜着色器参数均为工程近似，缺实物标定；织物外观随视距变化需要过滤。

## 3. 关键概念

- [丝袜的应变—厚度—透光—光泽耦合](../concepts/stocking-optics-strain.md)
- [湿润织物外观与浸润模拟](../concepts/wet-fabric-appearance.md)
- [针织与纱线级外观](../concepts/yarn-knit-rendering.md)
- [Blender 布料求解器选项](../concepts/blender-cloth-solvers.md)
- [沿绑带预切开皮肤的裸足重建与贴图接续](../concepts/strap-cut-foot-reconstruction.md)

## 4. 来源 / 论文地图

- 模拟基础：[XPBD](../papers/cloth/xpbd.md)、[子步](../papers/cloth/small-steps.md)、[HOOD](../papers/cloth/hood.md)、[NeDO](../papers/cloth/nedo-2026.md)。
- 织物外观：[表面织物模型](../papers/cloth/surface-cloth-2023.md)、[多尺度模型](../papers/cloth/multiscale-cloth-2024.md)、[实时神经机织](../papers/cloth/neural-woven-2024.md)、[无贴图针织模型](../papers/cloth/knit-texture-free-2026.md)。
- 针织结构：[Stitch Meshes](../papers/cloth/stitch-meshes-2012.md)；布样：[弹性与线圈几何](../papers/cloth/knit-elasticity-2018.md)、[拉伸与颜色变化](../papers/cloth/knit-stretch-optics-2026.md)。
- 液体与湿润：[液体—织物多尺度模型](../papers/cloth/wet-cloth-2018.md)、[微椭球湿多孔材料](../papers/cloth/micro-ellipsoid-wet-2024.md)。
- 工程实现（已克隆到 `refs/`）：re-silk-addon、stocking-tension、Koikatsu-StockingsShader、nedo-blender、zhojyu/nedo、clothcode、Flexora、filament-lab、ComfyUI-Wardrobe-Studio；要点见 [参考项目评估](../syntheses/blender-stockings-route.md)。
- 引擎参考（历史）：[Epic Panel Cloth](https://dev.epicgames.com/documentation/unreal-engine/panel-cloth-editor-overview)、[Epic Substrate](https://dev.epicgames.com/documentation/unreal-engine/overview-of-substrate-materials-in-unreal-engine?lang=en-US)。

## 5. 关键未知与争议

- 真实丝袜在双轴拉伸、不同底色与入射角下的透光率与高光曲线缺受控实测。
- 贴图线圈 vs 逐线圈几何在实时场景的取舍；Cloth Dynamics 在 5.3 的自碰撞进度。
- CPU 神经求解器（nedo-blender）与本机 GPU 方案的实际帧时间未测。

## 6. 本地证据指针

- run:run-20261228-03 (verified) —— UE 棚景历史基线，见 [记录](../records/run-20261228-03.md)。

## 7. 相关领域与别名

- 相关领域：[知识工程](knowledge-engineering.md)
- 综合：[Blender 基座与丝袜专项：参考项目评估与实施路线](../syntheses/blender-stockings-route.md)；[策略](../strategy/blender-stockings-route.md)
- 别名：布料模拟、丝袜、hosiery、cloth simulation、Blender、针织、湿润、虚拟模特
