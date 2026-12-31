---
title: Blender 基座与丝袜专项：参考项目评估与实施路线
page_type: synthesis
domains: [cloth-and-appearance]
aliases: [Blender 路线, 丝袜专项, 参考项目评估, re-silk-addon, clothcode, nedo-blender, Flexora]
evidence_level: literature-synthesis
sources: [src-resilk-addon, src-stocking-tension, src-koikatsu-stockings-shader, src-nedo-blender, src-nedo-repo, src-nedo-2026, src-clothcode, src-flexora, src-filament-lab, src-comfyui-wardrobe-studio, src-garment-image-diffusion, src-clothweaver-weaveit, src-blender-gn-physics-2026, src-blender-cloth-dynamics-manual, src-blender52-cloth-benchmark]
status: current
created: 2026-12-29
updated: 2026-12-29
---

# Blender 基座与丝袜专项：参考项目评估与实施路线

## 问题

在「个人学习、AI 辅助开发为主、聚焦衣物动效与丝袜高保真」的目标下，选择仿真/渲染基座与参考项目，并确定验证顺序。运行环境：Blender 5.3.1（Python 3.13.13、NumPy 2.3.4），RTX 5070 Ti 16 GB，Ryzen 7 9700X 8 核 16 线程，47 GB 内存。

## 纳入范围

本次克隆并核验 9 个仓库（`D:\code\ClothSimRendering\refs\`），另记录 2 个未克隆仓库与 5 篇论文、3 份 Blender 官方/社区资料。排除：UE Chaos 路线（保留为历史基线）、商业插件本体、纯 2D 生图模型作为仿真方案。

## 结论

- **基座：Blender 5.3.1 + Python**。传统 Cloth 稳定可用；5.2+ 的 Cloth Dynamics 为实验性、缺自碰撞，默认 Bendiness=0 像纸，需调到 0.1–0.5；第三方落球测试约 2.7 倍于旧 Cloth（非同材质比较）。
- **丝袜材质首选起点：re-silk-addon**（GPL-3.0，3.6–5.3+，9 预设，几何节点面积应变 + 主曲率 + Beer-Lambert + 湿润/破洞，EEVEE/Cycles 双分支）。公式与系数是工程近似，未标定实物。
- **公式参考**：stocking-tension（MIT 代码；应变→透明度/粗糙度/菲涅尔/透光的最小闭环，腿部模型 CC BY 4.0）；Koikatsu-StockingsShader（光程厚度 + `exp(−Density·thickness)` + 各向异性/sheen；仓库无许可文件，只读参考）。
- **自动化范式：clothcode**（MIT，Blender 5.2 无头管线 + 测量门 + `auto_settle/auto_tune`；碰撞体是原始体而非人体，不能直接当成品）。
- **进阶物理**：nedo-blender（GPL-3.0，CPU C99 后端、无 PyTorch，Cotton/Silk/Chiffon/Denim 等预设，自碰撞 + DAT 无穿透 + 撕裂；Windows 性能取决于 CPU）；Flexora（NeDO + 逐线圈针织/渔网，白丝袜撕裂案例，整件烘焙需 NVIDIA 计算能力 ≥8.0 与 CUDA ≥13.0）；官方 zhojyu/nedo 作论文复现与 `render_blender.py` 导出参考。
- **视觉/交互参考**：filament-lab（MIT，Three.js 90 Hz 弹簧网格 + 破洞梯纹 + 各向异性着色）。
- **AI 定位**：ComfyUI-Wardrobe-Studio（提示词/面料色板）、HiGarment（ICCV 2025，2D 平面款式图生服装图，MIT 仓库但数据集受限）、UniCond-Garment（仅 README，无代码）——只用于概念、贴图与参数探索，不接管物理仿真。
- **名称纠正**：ClothWeaver 在参考资料中被误写成纱线几何节点插件；Cloth Weaver 是打版/缝制套件，纱线几何节点商业插件是 Weave It（含 Knit Jersey 与 Nylon 材质，支持 Blender 5.1/5.2）。
- **可复用资产**：`ClothLab/ArtSource/human.glb`（MakeHuman/MPFB2 CC0 模型，CMU 走路动作）可导入 Blender 当虚拟模特；`refs/` 下已有 `re-silk-addon` 等完整源码。

## 推荐顺序（下一轮起）

1. **阶段 1**：Blender 5.3.1 导入 human.glb → 安装 re-silk-addon → 套用丝袜预设 → 摆姿势/转相机/布光 → EEVEE 与 Cycles 出对照图。
2. **阶段 2**：按 clothcode 思路写无头脚本，测穿透/拉伸/收敛；对比传统 Cloth 与 Cloth Dynamics（Bendiness、Residual Error）。
3. **阶段 3**：试 nedo-blender 的 LIVE/BALANCED 耗时与画质；需要逐线圈撕裂时再评估 Flexora。
4. **阶段 4**：湿润、透光、针织纹理参数化；引入 AI 贴图与参数搜索。

## 分歧

- UE 路线（历史）vs Blender 路线（现行）：[旧综合](real-time-character-clothing.md) 已归档，仅作对照。
- 贴图线圈 vs 逐线圈几何：前者实时、只能近似外观；后者可表现脱散但成本高。
- CPU 神经求解器 vs 传统/XPBD：前者无穿透与多层能力强但受 CPU 限制；后者更快但需自建接触与质量门。

## 证据强度

论文结论为 literature；项目能力、性能数字来自作者/维护者自报或第三方单次测试（literature，未本地复现）；路线排序与阶段划分是 literature-synthesis + hypothesis。

## 缺口与下一步

- 本机 Blender 5.3.1 上各方案的实际耗时与画质尚未测量。
- 丝袜实物在不同丹尼尔、拉伸、底色与入射角下的透光/高光曲线仍缺。
- Cloth Dynamics 在 5.3 的自碰撞状态、re-silk-addon 在本机的安装与渲染耗时待实测。

## 关联

- [Blender 布料求解器选项](../concepts/blender-cloth-solvers.md)
- [丝袜的应变—厚度—透光—光泽耦合](../concepts/stocking-optics-strain.md)
- [湿润织物外观与浸润模拟](../concepts/wet-fabric-appearance.md)
- [针织与纱线级外观](../concepts/yarn-knit-rendering.md)
- [策略：Blender 基座与丝袜专项路线](../strategy/blender-stockings-route.md)
