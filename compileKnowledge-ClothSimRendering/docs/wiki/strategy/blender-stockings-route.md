---
title: 策略：Blender 基座与丝袜专项路线
page_type: strategy
domains: [cloth-and-appearance]
aliases: [路线, Blender, 丝袜, 阶段计划]
evidence_level: literature-synthesis
sources: [src-resilk-addon, src-clothcode, src-nedo-blender, src-flexora, src-stocking-tension, src-comfyui-wardrobe-studio, src-garment-image-diffusion]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# 策略：Blender 基座与丝袜专项路线

## 目标

用专业工具做仿真虚拟模特：实时调整动作、角度与光影，比较不同布料材质效果，追求衣物动效、张力变化、浸润效果，以及丝袜透肤、光泽、贴合的真实感；仅学习用途，主要用 AI 开发。

## 当前路线

1. **仿真与渲染基座**：Blender 5.3.1（免费开源、内置 Cloth 与 5.2+ 实验性 Cloth Dynamics、Cycles/EEVEE、Python 可全自动无头运行）；用 Python 脚本做批量生成、渲染与指标测量。
2. **丝袜作为专项优先攻克**：以 re-silk-addon 为起点拆解材质与几何节点；把应变 → 光学厚度 → 透明度/颜色吸收 → 菲涅尔/各向异性高光 → 湿润变化做成可参数化的 Blender 着色器链路，再用真实布样或参考图校准。
3. **虚拟模特与动作**：复用 MakeHuman/MPFB2 模型（ClothLab/ArtSource/human.glb）或 MMD/VRM 模型；用骨骼姿态与相机动画实现「实时调整动作和角度」。
4. **布料动效分层**：宽松衣物先用传统 Cloth / Cloth Dynamics 验证垂坠与褶皱；需要多层无穿透、软体接触或针织撕裂时再评估 nedo-blender / Flexora。
5. **AI 的定位**：负责贴图/图案生成（ComfyUI 类工作流）、参数搜索与脚本编排，不直接接管物理求解；物理与光学用可解释、可调试的传统/神经求解器与着色器。

## 依据

- re-silk-addon 已把丹尼尔厚度、应变驱动、Beer-Lambert、湿润与破洞整合为 Blender 插件，并回归测试到 Blender 5.3.1；stocking-tension 与 Koikatsu 着色器给出可复现的最小公式闭环（见 [丝袜光学耦合](../concepts/stocking-optics-strain.md)）。
- clothcode 证明无头 Python 管线 + 客观测量门 + 自动调参可行（见 [Blender 布料求解器选项](../concepts/blender-cloth-solvers.md)）。
- NeDO 论文与 nedo-blender 提供无穿透多层布料路线，但 CPU 性能与集成成熟度需实测（见 [参考项目评估](../syntheses/blender-stockings-route.md)）。

## 风险

- 丝袜光学参数与物理应变未做实物标定，可能「看起来像」但不可复现真实丹尼尔/拉伸关系。
- Cloth Dynamics 仍是实验性且缺自碰撞；Blender 版本升级可能改动节点接口。
- nedo-blender 为社区集成、CPU 求解，复杂动作可能达不到交互帧率；Flexora 整件烘焙依赖 NVIDIA CUDA 13+ 与额外磁盘。
- 透明/半透明材质在 EEVEE 的排序、阴影与噪点问题可能影响观感，需要 Cycles 对照。

## 下一步

- 下一轮在 Blender 5.3.1 跑通 re-silk-addon + human.glb 的最小可看场景（预设、姿势、相机、灯光、EEVEE/Cycles 对照）。
- 建立无头脚本测量穿透、拉伸与渲染耗时，形成本项目的质量门。
- 实测 nedo-blender 在本机的帧时间，决定是否纳入常规模板。
