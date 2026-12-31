---
title: 服装贴合、姿态防穿模与跨模型复用
page_type: concept
domains: [cloth-and-appearance]
aliases: [garment clipping, 穿模, 衣服穿模, 自动贴合, 权重扩散, Shrinkwrap, Surface Deform, pose clearance, 丝袜跨模型, VRM, MMD, VRoid, MPFB2, 二次元模型, 动漫模型]
evidence_level: locally-verified
sources: [src-resilk-addon, src-clothcode]
status: current
local_evidence: run:run-20261231-01 (verified)
created: 2026-12-30
updated: 2026-12-31
---

# 服装贴合、姿态防穿模与跨模型复用

## 定义

穿模（clipping）指衣物顶点落到人体表面内侧，渲染时皮肤从衣服里透出来。根因有三类：资产与当前体型不匹配（MakeHuman 资产未执行 `.mhclo` 贴合）、蒙皮权重与人体不一致（低模大三角形上尤其明显）、动作中松散布料被身体追上。它不等于「必须手工逐顶点微调」；大部分可用统一管线自动消除。

## 多来源共识

- 贴身衣物应与人体共用同一套变形来源：要么从人体拷贝/扩散权重，要么直接用 Surface Deform 绑定人体表面；跨拓扑硬套旧权重会在大幅动作时产生厘米级穿插。
- 静止姿态先保证衣物在体外，再谈动作：`.mhclo` 拟合、最近面法线推离或 Shrinkwrap 都是「先贴合再蒙皮」。
- 动作中仍会穿插的松散部分，可用「只向外推」的碰撞修正兜底；要获得真实垂坠、褶皱与自碰撞则必须用布料模拟，不能只靠贴合。

## 分歧与边界

- 权重扩散能平顺衣摆/袖口，但扩散过度会让衣物偏离人体局部变形；3 次左右、保留 4 个骨骼影响是较稳的折中。
- Surface Deform 对紧身衣跟随精确，却不会解决「原本离体 2–3 cm 的松量」在弯腰时被身体追上；需要后置碰撞修正或布料求解。
- 后置 Shrinkwrap（`OUTSIDE_SURFACE`）只把陷入人体的顶点推回体表，不改变体外形状；代价是紧身裙在大幅抬腿时会被推成贴身状态，失去自然裙摆。
- 手工微调并非完全不可替代：极端姿势、宽大裙摆、自碰撞和美术风格化褶皱仍需要布料求解器参数或美术修正。

## 机制

- 静止贴合：对每个衣物顶点求人体最近点与法线，若在表面内侧或距离小于偏移量，则移到 `最近点 + 法线 × 3 mm`；重复 2 次覆盖相邻面片。
- 权重：`DATA_TRANSFER`（最近面插值）从人体拷贝顶点组，再沿衣物网格边做拉普拉斯平滑 `W ← (1−f)·W + f·mean(neighbor W)`（f=0.5，3 次），裁剪到前 4 个骨骼并归一化。
- 姿态防穿：在 Armature 修改器之后加 `SHRINKWRAP`，目标为人体，`wrap_method=NEAREST_SURFACEPOINT`、`wrap_mode=OUTSIDE_SURFACE`、`offset=2 mm`；只移动在动作中陷入人体的顶点，逐帧自动生效。
- 权重偏移的来源：人体低模三角形很大时，权重在面内插值；衣服顶点即使与面同权重，若法线偏移或权重有 0.1 的差，在关节弯折处也会被放大成厘米级位移。因此「权重扩散 + 姿态外推」要配合使用。
- 丝袜跨模型：re-silk-addon 的丝袜是目标腿部网格的复制壳，预设/湿润/`hoop_strain` 逻辑可复用，但对象本身不能直接拷到不同拓扑模型；需对新模型提取腿部连通体，重新 `apply_oneclick`、`set_length`、`switch_preset`、重算张力场。插件 `mmd_fit.py` 已内置 MMD（左足/左ひざ）、VRM（`J_Bip_L_*`）、Mixamo、Rigify 膝链识别，说明可为动漫模型重建动态贴合；鞋、裙与重叠壳需先剔除。
- 更高起点：优先选「同一 base mesh + 同一 rig + 配套服装」的生态。VRoid Studio/VRM 的预设服装自带 Skin Mask（把衣下皮肤层涂黑隐藏），是生产化的防穿模方案；MakeHuman/MPFB2 用 `.mhclo` 自动拟合，并可叠加 CC0 动漫目标（Anime Stylized Enhanced #654、Toonify head #171、Super pointy jaw #721）保留现有丝袜管线；Character Creator/Marvelous Designer 属于商业一体化方案。
- 游戏/同人模型的骨架归一化：Rigify+MMD 混合骨架常有 1000+ 骨与多条并行约束链（DEF 链、cf_ 链、Rigify 控制链），只驱动 DEF 骨会导致部分网格留在 T-pose。可靠做法是保留原模型网格与贴图，按「旧骨 rest head 到标准人形骨段最近距离」把所有权重折叠到 20 骨标准人形骨架（排除非骨骼辅助顶点组），再对标准骨做动作重定向；源/目标 rest 姿态不同（A-pose vs T-pose）时，用「目标骨指向源姿态骨方向」的方向匹配，而不是直接复制世界旋转增量。
- Koikatsu/BlenderKit 风格材质的 Cycles 化：`Simple Shader`/`Gentex` 节点组在 Cycles 下会输出白色剪影；改用图集贴图（`Atlas light`）的 Principled BSDF 并连接贴图 Alpha，同时隐藏独立的眼/泪/舌叠加网格，可恢复脸、服装与头发贴图。丝袜/服装若用独立壳，直接复用该骨架的顶点组即可由 re-silk-addon 重新生成。
- 版权边界：玛丽·萝丝（死或生）、蒂法（最终幻想 VII）、伊芙（Stellar Blade）的官方模型未授权；同人/提取模型许可混乱且常禁再配布，不应进入项目资产库，可用 VRoid/MPFB2 制作同气质原创角色。MMD 模型（如 TDA 系）通常禁止再配布和拆件移植，只能本地按各自规约使用。
- 裙摆与上衣拆分：用空间哈希焊接 UV 缝重复顶点（只合并顶点不动 UV 环）后按多边形连通分量拆出裙摆（按 `z_min` 与面积筛选），比按高度平面一刀切干净（不会把腰带、扣带、上衣切碎）；拆出裙摆独立成 `*_Skirt` 参与布料，腰带与上身留在原蒙皮网格，`Support` 二值固定带取裙摆顶边 1.8–2.2 cm（藏在腰带遮盖区内）。
- 百褶裙自碰撞与蒙皮一致性：游戏百褶裙 U 形折边内外层静止间距约 0.9 mm（约 48% 顶点在 2 mm 内有非相邻面），自碰撞目标间距必须小于折层间距（如 0.5 mm）；设 2 mm 会在第 1 帧把所有折层强行撑开。同时 `DATA_TRANSFER`（`POLYINTERP_NEAREST`）从身体转蒙皮会在 1 mm 之隔的内外褶层间跳到不同骨骼（骨盆 vs 大腿），抬腿时纯蒙皮就把褶层撕开；改用骨骼段胶囊距离权重（3D 位置连续函数）+ 网格邻接扩散 + 髋骨偏置，相邻褶层权重一致。微边可用 `remove_doubles`（<0.6 mm）合并，但不要对褶层做跨层焊接或整体推离。
- 无骨骼 OBJ 跨源合并与丝袜单壳化：原始坐标常为 x 前后（-x 前）/y 上下/z 左右（+z 角色左），映射到 Blender `(X, Y, Z)=(s·z, s·(x−x0), s·(y−y_floor))`（正行列式）。两导出间差缩放+平移时用共享脸部点云相似 ICP 求 `s,t`（残差 <1e-4 验证同源）统一变换。按连通块/质心区分衬衫、短裙、袖套、原配长筒袜与鞋靴：原配紧身袜壳不叠加（避免与丝袜叠壳），鞋靴保留；截腿按 X 半径排除下垂指尖。无权重 OBJ 用胶囊权重比 Bone Heat 稳。MTL `map_Kd` 按材质名绑定；材质名用「短名+哈希」，勿截断完整路径前缀（同目录前缀相同会撞名串贴图）；皮肤/脸不接 Alpha，发片/睫毛接 Alpha + `DITHERED`。模拟裙摆可按外轮廓包络重建均匀四边环裙避开预置褶叠压。

- 蒙皮权重连续性与网格拓扑校验：裙摆内外褶层相距约 1 mm 时，`DATA_TRANSFER`（`POLYINTERP_NEAREST`）会让相邻两层取到骨盆/大腿不同骨权而撕裂；改用骨骼段胶囊距离权重（3D 位置连续函数）加邻域平滑可避免。裁剪腿部生成 re-silk 源腿时要同时限制高度与横向半径（如下肢高度内手指尖垂到髋部高度且 |X| 大于大腿外缘，漏限会把手指包进丝袜）。构建报告里核对每件 mesh 的实际材质名列表、顶点组数量与 XYZ 极值，比只看文件是否生成有效得多。
## 可迁移点

- 新服装入库统一走「单位检测 → 权重转移+扩散 → 静止推离 → 姿态外推」四步，不依赖手动改顶点。
- 展示台/实时预览用后置 Shrinkwrap 兜底；离线高质量镜头可换成布料模拟烘焙。
- 换人物模型时把丝袜视为「按新腿网格重新生成」，保留预设参数与张力算法；衣服则优先用目标生态的配套资产或重跑同一贴合管线。

## 来源

- [re-silk-addon 源码要点](../../../raw/cloth-research/resilk-addon-source.md)
- [clothcode 源码要点](../../../raw/cloth-research/clothcode-source.md)
- [VRoid 官方：AvatarSample 使用条件](https://vroid.pixiv.help/hc/en-us/articles/4402394424089)
- [VRoid 官方：Skin Mask 用法](https://vroid.pixiv.help/hc/en-us/articles/4405516267033-How-to-use-Skin-Masks)
- [MakeHuman 社区资产包](https://static.makehumancommunity.org/assets/assetpacks.html)
- [Anime target 列表（CC0）](https://zz85.github.io/midiviz/violinist/research/02_character_look.html)

## 相关页面

- [丝袜的应变—厚度—透光—光泽耦合](stocking-optics-strain.md)
- [Blender 布料求解器选项](blender-cloth-solvers.md)
- [ClothViewer 姿势/服装/资源修正运行记录](../records/run-20261230-02.md)
