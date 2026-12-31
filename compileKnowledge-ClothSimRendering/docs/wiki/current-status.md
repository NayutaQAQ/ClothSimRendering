---
title: Current Status
page_type: meta
status: current
created: 2026-12-28
updated: 2026-12-31
---

# Current Status

## 已完成

- 建立实时角色衣物与织物外观领域地图、论文卡和综合路线。
- 收录布料动力学、织物外观论文及 UE 官方资料入口，区分文献证据与工程假设。
- 增加针织弹性与拉伸光学来源卡，给出用真实布样校准刚度和透肤近似的思路。
- 转向 Blender 基座：新增丝袜光学耦合、湿润织物、针织纱线级外观、Blender 求解器四张概念页与 5 篇论文卡。
- 克隆并评估 9 个参考项目（re-silk-addon、stocking-tension、Koikatsu-StockingsShader、nedo-blender、nedo、clothcode、Flexora、filament-lab、ComfyUI-Wardrobe-Studio），纠正 ClothWeaver/Weave It 名称混淆。
- 在 Blender 5.3.1 实测 re-silk-addon × human.glb：六组预设/湿润出图，确认整身网格需先拆腿部副本（stocking_h 归一化）、CC0 贴图头部 UV 错位；修复脚踝断层并加腿部粗细张力场（大腿更透）。
- 完成 ClothViewer 双击应用首版：便携 Blender + 面板（丝袜/动作/发型/上衣/机位/转台/渲染），新增翘二郎腿与躺着抬腿动作、CC0 上衣 5 件与发型 4 款。
- 形成「服装贴合、姿态防穿模与跨模型复用」概念页：权重扩散 + 静止推离 + 后置 `OUTSIDE_SURFACE` Shrinkwrap 的通用管线、跨模型丝袜复用边界、VRoid/MPFB2 等更高起点与动漫资产许可边界。
- 补充 Blender 布料求解器概念页：nedo-blender 1.7 无头 API、NeDO 主 + 传统 Cloth 自动回退模式、Blender 5.3 碰撞设置 API；补充游戏模型骨架归一化、A/T-pose 方向匹配重定向与 Koikatsu 材质 Cycles 化机制。
- 更新布料求解器与服装贴合概念页并补充本地证据（`run:run-20261231-01`）：统一 `.pc2` 缓存回放与修改器静音、刚性主骨固定点防跨骨剪切、`JointBodyDAT` 与道具冲突、外轮廓包络规则网格替代预置紧褶叠层、无骨骼 OBJ 跨源配准与单壳丝袜；`run-20261231-01` 本地验证通过。

## 下一步

- 评估 MPFB2 + CC0 动漫目标或 VRoid/VRM 样例模型 + `mmd_fit` 的二次元分支；优先选同 base/rig 配套服装与 Skin Mask 的生态。
- 降低躺/半躺姿态裙摆自折叠重叠与局部拉伸张力（尤其回退 Cloth 自相交）。
- 扩展人物包：伊芙及 3DMigoto/UE 提取模型导入器；保持本地版权模型不入库。
- 排查 walk 动作肩部塌陷与丝袜脚部脱离；补破洞/抽丝与 EEVEE 对照。

## 阻塞项

- 缺少同一丝袜布样在固定曝光、不同底色及多组拉伸条件下的实物参考。
