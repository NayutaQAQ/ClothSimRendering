---
title: Blender 布料求解器选项
page_type: concept
domains: [cloth-and-appearance]
aliases: [Blender cloth, Cloth Dynamics, XPBD Solver, NeDO, nedo-blender, 布料模拟, 神经物理]
evidence_level: literature-synthesis
sources: [src-blender-gn-physics-2026, src-blender-cloth-dynamics-manual, src-blender52-cloth-benchmark, src-clothcode, src-nedo-blender, src-nedo-repo, src-nedo-2026]
status: current
local_evidence: run:run-20261231-01 (verified)
created: 2026-12-29
updated: 2026-12-31
---

# Blender 布料求解器选项

## 定义

Blender 5.3 中可用于服装/布料的三条路线：传统 Cloth 修改器、5.2 起实验性的 Cloth Dynamics（Geometry Nodes + XPBD Solver）、以及社区集成的神经求解器 NeDO（nedo-blender / Flexora）。另有 Blender 外的 PyTorch 实现 zhojyu/nedo 可导出回 Blender。

## 多来源共识

- **传统 Cloth 修改器**：长期稳定，支持自碰撞与压力等完整设置。clothcode 在 5.2 实测：`--background` 下逐帧推进不会驱动布料，必须 `bpy.ops.ptcache.bake(bake=True)` 配合 `temp_override(point_cache=...)`；驱动布料的是姿态骨骼而非旋转骨架物体；`WIND` 强度不是物理单位（人体尺度需数百到数千）；`rest_shape_key` 在 5.2 无头下无效。
- **Cloth Dynamics（5.2+）**：官方内置节点组资产，内部由新 `XPBD Solver` 节点求解；支持钉住、Stretchiness/Bendiness、撕裂（All/Custom/Voronoi）、重力、阻尼、碰撞体与自定义效应器。官方手册明确仍为实验性且缺自碰撞；碰撞体必须是闭合流形网格；Substeps 建议 <20；输出 Residual Error（≤1 为好）可作为质量门。官方博客计划后续加自碰撞、流体求解器与 Jolt 刚体。
- **第三方实测（Tech Otaku Lab）**：1,764 顶点布料落球 72 帧，5.2 Cloth Dynamics 默认 0.88 s vs 5.2 旧 Cloth 2.37 s vs 3.6 旧 Cloth 3.09 s（约 2.7 倍，CPU 8 线程）；默认 Bendiness=0 像纸一样硬，0.1–0.5 才变软；未测自碰撞/更多顶点；5.2 起几何节点修改器输入需 `modifier.properties.inputs.Socket_7.value`。
- **NeDO（学习型迭代求解器）**：[论文](../papers/cloth/nedo-2026.md) 用约 11 万参数的图神经网络做隐式欧拉增量势的优化步，训练无监督；社区扩展 nedo-blender 提供 Cotton/Silk/Chiffon/Denim/Leather/Canvas 预设（密度 0.07–0.65 kg/m²、弯曲 0.00005–0.015）、LIVE 4 子步×5 迭代到 HIGH 10×15、自碰撞 + DAT 无穿透、缝合、撕裂、软体耦合；无 PyTorch/CUDA 依赖（C99 + AVX2/FMA，NumPy 回退）。
- **性能是 CPU 相关的**：nedo-blender README 的 Windows（Ryzen 7 1700）数据为 841 顶点 11.3 FPS、3844 顶点无自碰撞 3.0 FPS、开自碰撞+DAT 2.0 FPS；Apple M4 上分别为 63.2、18.1、7.3 FPS。Flexora 的整件 NeDO 烘焙需要 NVIDIA 计算能力 ≥8.0 与 CUDA ≥13.0 驱动，GPU 求解渔网/针织场景约 20–268 ms/帧（RTX 5070 Laptop）。

## 分歧与边界

- 两套新系统默认材质不同，第三方 2.7 倍只是「同场景默认参数」的耗时对比，不是同材质公平比较；自碰撞、高顶点数、多层未测。
- Cloth Dynamics 无自碰撞，多层衣物与贴身丝袜的穿插需靠碰撞体/间距规避，或改用 NeDO/Flexora。
- NeDO 依赖预训练权重与输入约定，nedo-blender 为非官方社区集成；官方 PyTorch 版本需 Linux + NVIDIA GPU。实时性取决于网格顶点数、子步与迭代，不能把论文的 45K 三角 GPU 数据套到 CPU 扩展上。
- clothcode 的测量门阈值（穿透 ≤12 mm、拉伸 ≤1.30、压缩 ≥0.55、收敛速度 ≤0.05 m/s）是工程经验值，不是行业标准。

## 机制

- Cloth Dynamics：XPBD 约束 + 子步 + 约束迭代；几何节点内是 typed bundle 世界；可用 `Set Effector`/Collider 修改器或 Effector Collection 传入碰撞体与自定义力。
- NeDO：每子步 `x = argmin ½/Δt²‖x−x̃‖²_M + E_elastic + E_gravity + E_contact + E_friction + E_stitch`；迭代 K 次 GNN 更新（5–15）；DAT 在迭代间截断穿透；Blender 桥做 Z-up↔Y-up 旋转。
- 无头管线（clothcode）：参数化几何 → 垂坠 → 指标测量 → 自动调参（穿透→增 `distance_min`、减 `mass`；拉伸→增 `tension`；堆积→增 `bending`）→ 驱动动作 → 烘焙 → 渲染。
- nedo-blender 1.7 无头 API：`obj.nedo_obj.role = "CLOTH"|"COLLIDER"`、`pin_group` + `pin_target_object` + `pin_mode="HARD"`；`scene.nedo_scene.quality_preset`、`enable_self_collision`、`enable_dat`、`enable_joint_body_dat`、`bake_mode="POINT_CACHE"`、`cache_dir`；`bridge.get_session().bake_timeline(context, start, end, mode="POINT_CACHE")` 返回 `(frames, seconds)` 并挂 `NeDO_Cache`（MESH_CACHE）修改器。Blender 5.3 的碰撞设置挂在 `collider.collision`（需先加 `COLLISION` 修改器），不是 `collision_settings`。
- 自动回退模式：把 NeDO 封装为「可用性检查 → 初始化 → 烘焙 → 校验帧数 → 失败清理」；任一环节异常或帧数不足则清除 NeDO 修改器并改用传统 Cloth 的 `bpy.ops.ptcache.bake_all(bake=True)`。两后端输出同一套逐帧指标（非相邻三角面 BVH 相交、顶点入体深度、边拉伸比），使回退对上层透明。
- 统一 `.pc2` 缓存切换：POINTCACHE2 头 `<12siiffi`（magic `POINTCACHE2\0`、v1、点数、start_frame、采样率、样本数）+ `<f4` `(S,N,3)` 物体局部坐标。NeDO 写盘前已用 `positions[vertex_inv_perm]` 还原 Morton 重排（>2048 顶点触发）并转局部坐标；传统 Cloth 烘焙后逐帧读 `to_mesh()` 局部坐标导出 `.pc2` 并释放内存点缓存。两者统一写成目标帧区间的 `.pc2` 后用 `MESH_CACHE`（`OVERWRITE`、`play_mode="SCENE"`）回放即可秒切。
- 缓存回放与修改器栈：缓存位置已含骨骼形变，回放时必须静音同一衣物上的 Armature/Shrinkwrap/Cloth（只留 `CV_ClothCache`），否则蒙皮叠加两次或被 Shrinkwrap 压平褶皱；关闭缓存时按事先快照恢复原修改器 `show_viewport/show_render` 并摘除缓存修改器。测量缓存指标前必须恢复角色原始 action 与时间轴区间，使碰撞体与缓存帧严格对齐。
- NeDO pin 与接触半径语义（源码核实）：`pin_mode="HARD"` 表示每子步刚性指定固定点位置（`inertial/candidate[pin_indices] = pin_targets`），并非冻结在世界原点；`pin_target_object` 在顶点数与衣物相同时走 `DIRECT_TARGET`（按原顶点序精确取目标网格同序顶点），不同时走 `SURFACE_TARGET`（最近三角形重心+局部坐标偏移）。`cloth_contact_radius` 直接是目标表面间距 `r_f`（`act = dist < r_f`），不是 2r。
- 固定点防撕裂（跨骨剪切）：若固定点各自绑到最近身体三角形或骨权重混了大腿，髋屈 90° 时相邻固定点被往骨盆与大腿两向拉开十几厘米，HARD pin 直接把腰头撕成星爆状高拉伸。正确做法是让 `Support` 固定点全部刚性跟随单一主骨（裙用 `hips`、领口用 `upper_chest`），并建同顶点序、100% 该骨蒙皮的临时代理网格作 `pin_target_object`（触发 `DIRECT_TARGET`），传统 Cloth 的 Armature 前级也同权。
- JointBodyDAT 与道具冲突、自碰撞网格形态：多道具（躺椅+垫子盒体）场景开启 `enable_joint_body_dat=True` 时，衣物夹在髋与坐垫之间会被联合连续截断拉裂（自相交可上千对、最大拉伸上百倍）；关闭 `enable_joint_body_dat`（保留 `enable_dat` 自碰撞截断与点面接触）后自相交降到个位数到数十对。`query_radius`（默认 12 mm）不宜调太小（如 3 mm），否则 DAT 快照漏掉跨步碰撞产生隧道效应。
- 裙摆模拟网格与初始条件（本机对照验证）：游戏预雕刻紧褶裙（褶壁静止间距约 0.9 mm，约 48% 顶点 2 mm 内有非相邻面）对从零自碰撞极不友好；按外轮廓包络重建均匀规则四边环裙（如 72×18、UV 环向映射回原裙图集、保留原材质）后裙褶由物理真实形成，站立/挥手/走路自相交可低至 0 对。初始位置直接用目标姿态纯蒙皮面片（保持 `self_pairs=0`），在原位静止预沉降约 24 帧后精确播放 `[start..end]` 动作区间；不要人为推离深陷点（法线点积判内外在凹区会误推上千个体外点，反而造出数百对初始自相交），也不必从站立快速扫腿过渡到躺姿（会把裙卷进髋与坐垫）。预滚模拟放在正帧号时间轴上，完成后只把动作对齐的样本用 `write_pc2` 写成 `frame_start=start`，避开首步冷启动尖峰；测回放指标前恢复原 action 与时间轴，使碰撞体与缓存帧对齐。
- 分层动作与骨骼重定向工程规则（Blender 5.3 本机核实）：赋 `arm.animation_data.action` 后必须显式赋 `action_slot = action.slots[0]`（空 `act.slots` 集合布尔值为 False，新建 slot 应判断 `hasattr` 而非非空）；逐骨循环改 `pose_bone.matrix_basis`（或分解后写 `location`/`rotation_quaternion`）做 `keyframe_insert`，不要在不调 `view_layer.update()` 的情况下调 `pose_bone.matrix` setter（其内部用旧父矩阵缓存换算局部 location，会把骨盆写到错误高度并烤进 fcurve）。解析关系：在骨架局部空间 `M_basis = (A_parent_pose · B_p⁻¹·B)⁻¹ · A_pose`（无父用 `B⁻¹·A_pose`）；相邻帧四元数须保证 `q.dot(prev_q)≥0`（否则 `LINEAR` 插值穿过零向量产生 1 帧翻转）。视图层依赖图在集合 `hide_viewport=True` 时不会对 `frame_set` 重算该集合内骨架动作（读到旧缓存），读取/采样姿态前须保证骨架所在集合可见。

## 可迁移点

- 无头脚本沿用 clothcode 实测结论（ptcache 烘焙、姿态骨骼驱动）；Windows 便携 Blender 安装 `nedo_sim` 1.7.0 windows-x64 即可用原生 C99 后端（无需 PyTorch/CUDA），配合 NeDO 优先 + 失败/质量门自动回退传统 Cloth 保证产出可用缓存。
- 裙摆模拟优先保证初始非穿透、固定点同向刚体运动与适度接触间距，再调材质刚度；离群边拉伸用分位数门控并保留最坏值记录。

## 来源

- [Blender 博客：Geometry Nodes Physics](../../../raw/cloth-research/blender-gn-physics-2026.md)
- [Blender 5.3 手册：Cloth Dynamics](../../../raw/cloth-research/blender-cloth-dynamics-manual.md)
- [第三方 5.2 布料实测](../../../raw/cloth-research/blender52-cloth-benchmark-techotakulab.md)
- [clothcode 要点](../../../raw/cloth-research/clothcode-source.md)
- [nedo-blender 要点](../../../raw/cloth-research/nedo-blender-source.md)
- [nedo 仓库要点](../../../raw/cloth-research/nedo-repo-source.md)

## 相关页面

- [Neural Deformable Optimizer（2026）](../papers/cloth/nedo-2026.md)
- [丝袜的应变—厚度—透光—光泽耦合](stocking-optics-strain.md)