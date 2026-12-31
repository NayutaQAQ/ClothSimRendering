---
title: 针织与纱线级外观
page_type: concept
domains: [cloth-and-appearance]
aliases: [knit, jersey, 纬编, 线圈, yarn-level, stitch, 针织纹理, 渔网]
evidence_level: literature-synthesis
sources: [src-stitch-meshes-2012, src-knit-texture-free-2026, src-resilk-addon, src-flexora, src-clothweaver-weaveit]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 针织与纱线级外观

## 定义

丝袜是纬编平针（single jersey）针织物：纱线弯成线圈并逐行互锁，形成 V 形纵行（wale）与横列（course）。外观（线圈高光、透孔、各向异性）与力学（线圈变形、脱散、抽丝梯纹）都来自线圈结构，区别于经纬交织的梭织布。表示层级从重到轻：逐线圈几何 → 参数化表面模型 → 贴图/程序化着色。

## 多来源共识

- 线圈是可建模的几何单元：[Stitch Meshes](../papers/cloth/stitch-meshes-2012.md) 从服装表面网格生成逐线圈的纱线级网格，支持增针/减针；Flexora 用 NeDO + 逐线圈模型模拟针织/渔网的逐针脱开与抽丝梯纹。
- 不建显式纱线也能得到针织立体感：[无贴图多尺度针织模型](../papers/cloth/knit-texture-free-2026.md) 把线圈表示为参数化粗曲线，配曲率感知视差与多尺度过滤，近景有视差、远景稳定。
- 工程着色器用贴图/程序化线圈近似：re-silk-addon 用 `knit_loop_256.png` 以 220 tiles/m 平铺（约 0.56 mm 线圈间距），按相机距离 0.12–0.42 m 淡入，并用线圈孔隙调制透光；stocking-tension 用程序化菱格纹（`vUv·(72,96)`）并在挤压处加密；filament-lab 用各向异性丝袜着色器 + 针织纹。
- 商业几何节点方案（Weave It）已把 **Knit (Jersey)** 作为组织之一（纵行/横列计数、纱线更细），并提供 Nylon 材质（光滑紧密、双色微闪、无毛羽）；这印证了「纬编 + 尼龙」的参数化方向，但插件为商业且未标明支持 Blender 5.3。

## 分歧与边界

- 贴图线圈只改外观，不改变力学；拉伸时贴图只能整体缩放/淡化，无法表现线圈张开、滑移或脱散。逐线圈几何（Stitch Meshes、Flexora）能表现脱散但面数与计算成本高。
- 丝袜线圈尺度约 0.5 mm，远小于屏幕像素时必然走样，需要按距离淡出到平均粗糙度/法线（多尺度过滤），否则产生摩尔纹。
- Weave It 的「Knit (Jersey)」与丝袜实际线圈（更细、更密、双面/圆筒针织）仍有差距，不能直接等同于丝袜级仿真。

## 机制

- 贴图线圈：`uv × tiles_per_meter` 采样 `knit_loop` 高度/密度/闪光通道 → Bump 法线 + 孔隙透光系数 + 微闪遮罩；按 `View Distance` 与 `Facing` 淡出。
- 程序化线圈：网格坐标取 fract 后做菱形距离 `smoothstep`，得到线圈暗纹；拉伸时缩放 UV，挤压时加深。
- 逐线圈：stitch mesh 每条边对应一列线圈，逐线圈受拉/脱开；Flexora 在局部求解器里按列计算受力与脱圈数，NeDO 负责面片/整件烘焙。

## 可迁移点

- Blender 中优先用「程序化/贴图线圈 + 距离淡出」做实时外观，再用几何节点在近景生成逐线圈细节（或后期接 Flexora 类逐针模型）处理破洞与抽丝。
- 线圈纹理需按米制 UV（re-silk-addon 的 `RE_Metric_UV`）铺，避免不同部位拉伸导致纹路密度不一致。

## 来源

- [Stitch Meshes（2012）](../papers/cloth/stitch-meshes-2012.md)
- [无贴图多尺度针织模型（2026）](../papers/cloth/knit-texture-free-2026.md)
- [re-silk-addon 源码要点](../../../raw/cloth-research/resilk-addon-source.md)
- [Flexora 要点](../../../raw/cloth-research/flexora-source.md)
- [Cloth Weaver 与 Weave It 辨析](../../../raw/cloth-research/clothweaver-weaveit-source.md)

## 相关页面

- [丝袜的应变—厚度—透光—光泽耦合](stocking-optics-strain.md)
- [Blender 布料求解器选项](blender-cloth-solvers.md)
