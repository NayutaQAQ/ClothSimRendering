---
title: 湿润织物外观与浸润模拟
page_type: concept
domains: [cloth-and-appearance]
aliases: [wet cloth, 浸润, 湿润, 水膜, 吸水变深, 饱和度, saturation]
evidence_level: literature-synthesis
sources: [src-resilk-addon, src-wet-cloth-2018, src-micro-ellipsoid-wet-2024]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 湿润织物外观与浸润模拟

## 定义

织物吸水后的外观变化可拆成四件事：底色变深、表面光泽变化（水膜/水珠）、透光率改变、干燥与湿透区域的边界形态；对应的物理过程是液体在纤维孔隙中的渗流（wicking）与饱和度（saturation）分布。模拟与渲染是两个层次：一个产出饱和度/湿润遮罩，一个把湿润映射到光学参数。

## 多来源共识

- 「湿」至少需要两个独立量：孔隙率（材料固有）与饱和度（随位置/时间变化）；[微椭球模型](../papers/cloth/micro-ellipsoid-wet-2024.md) 以此参数化反射与透射 BSDF（WetSpongeCake）。
- 液体—织物动力学由混合物理论描述：饱和度影响孔隙（毛细）压力，拖曳与孔隙压力具各向异性，另有织物内准静态渗流、滴流与对流扩散（[Fei 等 2018](../papers/cloth/wet-cloth-2018.md)）。
- 工程着色器实现把湿润拆为独立效果并叠加：底色变暗、水膜 Coat、水珠、Sheen 衰减、透光增强；re-silk-addon 按底色亮度自适应变暗倍率 0.38–0.68（`luma^0.6`），水膜 Coat Roughness 0.17、水珠 0.062、Coat IOR 1.333，Sheen 最多衰减 0.96，并提供「涉水/雨淋/湿斑/汗渍」预设与 `RE_Wet_Mask` 顶点遮罩。
- 湿态会压低织物表面微结构对比：re-silk-addon 在湿核区衰减针织凹凸与褶皱光学深度，使湿白丝更贴肤透光；这与「水填满孔隙、折射率匹配」的物理直觉一致，但具体系数是工程取值。

## 分歧与边界

- 物理模拟（饱和度场 + 渗流）与着色器遮罩（手绘/程序化 `RE_Wet_Mask`）不是同一层：前者能产生自然的扩散/滴流/干湿边界，后者只能近似静态或预设形态。
- re-silk-addon 是丝袜专用且已包含湿润预设；[Fei 2018](../papers/cloth/wet-cloth-2018.md) 与 [微椭球 2024](../papers/cloth/micro-ellipsoid-wet-2024.md) 面向离线模拟/渲染，未提供实时实现与性能数据。
- 社区流传的「干燥与湿透分别独立计算」的说法未找到可核实的一手技术资料，不作为结论。

## 机制

- 湿核/湿边：re-silk-addon 用 `raw_wet` 经 `map_range(0.36, 0.56)` 得到湿核、外圈湿边，分别控制变暗、Coat、Sheen 衰减与透光；水珠用 Voronoi 球形冠/泪滴截面生成高度与粗糙度。
- 变暗：`wet_factor = mix(luma^0.6, 0.38, 0.68)`，再按湿边/湿核混合到基础色。
- 光泽：`Coat Weight += max(film·0.96, drop_mask)`，`Coat Roughness` 在膜 0.17 与水珠 0.062 间混合，`Coat IOR` 在织物 IOR 与 1.333 间按湿核混合。
- 透光：湿核 + 透光参数调制透光率，并压低褶皱/线圈带来的额外光学深度。

## 可迁移点

- Blender 中用顶点组或几何节点生成的 `wet_mask` 作为统一输入，驱动 Principled BSDF 的 Base Color（乘变暗系数）、Coat Weight/Roughness/IOR、Sheen Weight 与 Alpha/透光；遮罩可先用程序化噪声 + 重力流痕模拟，后续再接物理渗流。
- 干湿过渡宜用窄区间平滑（如 0.36–0.56）并保留外圈湿边，避免整片均匀变深。

## 来源

- [re-silk-addon 源码要点](../../../raw/cloth-research/resilk-addon-source.md)
- [液体—织物多尺度模型](../papers/cloth/wet-cloth-2018.md)
- [微椭球湿多孔材料模型](../papers/cloth/micro-ellipsoid-wet-2024.md)

## 相关页面

- [丝袜的应变—厚度—透光—光泽耦合](stocking-optics-strain.md)
- [针织与纱线级外观](yarn-knit-rendering.md)
