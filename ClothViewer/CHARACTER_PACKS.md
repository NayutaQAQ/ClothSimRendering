# 人物包规范（Character Pack）

ClothViewer 用「人物包」管理不同角色。所有人物包只放在本地，目录内容被根目录 `.gitignore` 忽略。

## 目录分类

| 目录 | 放什么 | 共享/提交 |
|---|---|---|
| `characters_local/` | 合法来源：自制、CC0/CC-BY、明确允许个人使用的模型 | 不提交、不分享 |
| `characters_disputed/` | 有版权/授权争议：受版权保护角色的同人模型、游戏提取模型等 | **仅本地学习，不提交、不分享、不商用** |
| `assets/` | 可随应用分发的 CC0 / CC-BY 资产（含署名文件） | 可随应用分发 |

## 最小结构

```text
characters_<category>/<character_id>/
  manifest.json          # 必需
  SOURCE.md              # 强烈建议：来源 URL、作者、许可、争议说明
  source_highres.blend   # 或 model.glb / model.fbx + textures/
  cloth_cache/           # 可选：按服装/动作烘焙的布料缓存
  thumb.png              # 可选
```

## manifest.json 字段

```json
{
  "schema": "clothviewer.character_pack.v1",
  "id": "tifa_blenderkit",
  "display_name": "蒂法·洛克哈特（Tifa Lockhart）",
  "category": "disputed",
  "source": "BlenderKit free asset by VR Avatars",
  "source_url": "https://...",
  "license_note": "本地学习，不再分发",
  "model_file": "source_highres.blend",
  "height_m": 1.50,
  "forward_axis": "-Y",
  "rig": {
    "armature": "Tifa.rig",
    "type": "canonical_humanoid_20_bones",
    "bone_map": {
      "root": "hips", "spine_01": "spine", "spine_02": "chest", "spine_03": "upper_chest",
      "neck_01": "neck", "head": "head",
      "upperarm_l": "upperarm_l", "lowerarm_l": "lowerarm_l", "hand_l": "hand_l",
      "upperarm_r": "upperarm_r", "lowerarm_r": "lowerarm_r", "hand_r": "hand_r",
      "thigh_l": "thigh_l", "calf_l": "calf_l", "foot_l": "foot_l", "ball_l": "toe_l",
      "thigh_r": "thigh_r", "calf_r": "calf_r", "foot_r": "foot_r", "ball_r": "toe_r"
    }
  },
  "body_mesh": "Tifa_Body",
  "legs_mesh": "Tifa_Legs",
  "stockings_object": "Tifa_Legs_Stockings",
  "outfit_meshes": ["Tifa_SkirtTop", "Tifa_Boots"],
  "hair_meshes": ["Tifa_Hair"],
  "actions": {"idle": "Tifa_idle", "wave": "Tifa_wave", "walk": "Tifa_walk", "recline": "Tifa_recline", "lying": "Tifa_lying"},
  "cameras": {"full": [[0.0, -3.30, 0.92], [0.0, 0.0, 0.79], 70.0]}
}
```

## 当前已接入

- `characters_disputed/tifa_blenderkit/`：蒂法·洛克哈特（BlenderKit 免费同人模型，VR Avatars 制作；适配器 `scripts/tifa_pack.py`）。
  - 原始 1268 骨 Rigify+MMD 混合骨架重映射为 20 骨标准人形骨架 `Tifa.rig`；
  - 重新生成 re-silk-addon 丝袜 `Tifa_Legs_Stockings`；
  - 5 个 MakeHuman 动作通过方向匹配重定向为 `Tifa_idle / Tifa_wave / Tifa_walk / Tifa_recline / Tifa_lying`；
  - 材质替换为 Cycles 友好的图集 Principled 材质；裙摆拆分为独立 `Tifa_Skirt`（腰带与上衣留在 `Tifa_SkirtTop`）。`Tifa_Skirt` 采用按原裙摆外轮廓包络重建的 `72×18` 规则四边环裙（保留原图集 UV 与材质、顶边 2.2 cm `Support` 固定带），避免源模型 0.9 mm 预置紧褶叠层导致的自碰撞互缠。
- `characters_disputed/marie_rose_rigmodels/`：玛丽·萝丝（rigmodels 公开预览 OBJ，DOA5 移植；适配器 `scripts/marie_pack.py`）。
  - 两套 OBJ 通过同拓扑脸部相似配准（`s=1.033253`, `t=(0.057664, 0.025433, 0)`）合并：完整素体/脸/双马尾来自 `PRLBFSXW0J8U9IR4XWQ1AJQII`，白衬衫/红格百褶裙/鞋靴/袖套来自 `WZ50DMJFBH9L0UVLVF0V73VH5`；
  - 源 OBJ 无骨骼权重，按实测关节位置建 20 骨 `Marie.rig`，用空间胶囊距离权重 + 网格扩散绑定；
  - 重新生成丝袜 `Marie_Legs_Stockings`（原配紧身袜壳不叠加，避免双壳 z-fighting）；鞋靴 `Marie_Shoes` 保留；
  - 动作 `Marie_idle / Marie_wave / Marie_walk / Marie_recline / Marie_lying`；红格裙 `Marie_Skirt` 同样采用外轮廓包络 `72×18` 规则四边环裙（保留红格裙材质与图集 UV、顶边 1.8 cm `Support`），接入布料缓存面板（`marie_skirt`）。
- `characters_disputed/marie_rose_rigmodels/` 的泳装变体（`MARIE_SWIM`，适配器 `scripts/marie_swim_pack.py`）：N52 34k 泳装模型（`preview_N52BXTN2PKNCKOFUQEOJ9NT5I/`，完整身体含手指脚趾、花朵镂空泳装、黑蝴蝶结双马尾）。
  - 对象前缀统一为 `MSwim`（避免与 `CV_Marie` 的 `Marie` 前缀冲突）：`MSwim.rig / MSwim_Body / MSwim_Face / MSwim_Eyes / MSwim_Lashes / MSwim_Hair / MSwim_Swimsuit / MSwim_Legs / MSwim_Legs_Stockings`；动作 `MSwim_idle / MSwim_wave / MSwim_walk / MSwim_recline / MSwim_lying`。
  - N52 身体与 PRLB 身体同一 raw 坐标帧，直接复用 `marie_pack.SKELETON`；脸/发拓扑与 PRLB 同源但尺度大 1.4%，用同拓扑 ICP 逆变换把 PRLB 的带 alpha 睫毛/发片与高光虹膜眼球映射到 N52 头部坐标系（N52 自带 `kas_matuge` 睫毛是无 alpha 纯黑 JPG，自带眼球偏暗）。
  - 身体焊接 UV 缝后自动封闭颈部开口（`_cap_body_openings`），消除下巴下方可见的空心黑洞；其余开口位于泳装遮盖区内。
  - 泳装为紧身贴合（无垂坠布料），面板 `cloth_garment` 固定为 `none`；`MSwim_Swimsuit` 采用胶囊权重 + `push_out_of_body(4.5 mm)` + `CV_FitSub`（Catmull-Clark 1 级细分）+ `CV_PoseClear`（OUTSIDE_SURFACE 3.5 mm），始终位于丝袜壳（1.5 mm 间隙）之外。细分是为了解决 N52 泳装原网格只有 1948 面、粗三角弦面在臀部/裆部凸面下陷 2~3 mm 导致丝袜与皮肤透出深色/肉色斑块的问题（细分后新增顶点被 shrinkwrap 推到 3.5 mm，斑块消失，裆部后侧缝隙的残留已不可见）。
  - 丝袜 `MSwim_Legs_Stockings` 复用 re-silk-addon 单壳流程（`PANTYHOSE` / `CYCLES` / `hoop_strain` gain 0.9），并应用 2026-12-31 的防穿模修复：腿部副本直接沿用身体逐顶点权重（不再重算），`RE_Pose_Refit` 外扩 1.5 mm。

## 布料烘焙缓存（「人物 × 服装 × 动作」）

- 管理入口：`scripts/cloth_cache.py`（`bake_current`、`apply_cloth_cache`、`ensure_pin_group`、`garment_choices`、`status_lines`）。
- 后端求解：`scripts/cloth_backends.py` 的 `bake_to_pc2()`（NeDO 优先 + 预滚动过渡/沉降 + 质量门；失败自动回退传统 Blender Cloth，并统一导出为 POINTCACHE2 `.pc2`）。
- 落盘位置：`ClothViewer/cloth_cache/index.json` 记录逻辑键 `<CHAR>|<garment>|<pose>`（如 `TIFA|tifa_skirt|recline`、`MARIE|marie_skirt|idle`、`MAKEHUMAN|shift_dress|walk`）与后端、耗时、纯蒙斯基线指标、烘焙后指标、参数签名；点缓存文件为同目录 `<char>__<garment>__<pose>__<sig10>.pc2`。
- 回放：通过 `MESH_CACHE`（`CV_ClothCache`，`OVERWRITE` / `SCENE`）回放；启用缓存期间自动静音同一衣物上的 Armature / Shrinkwrap 等非缓存修改器，关闭或删除缓存时自动恢复原修改器开关，回到纯蒙皮状态。`.pc2` 与 `index.json` 在 `.gitignore` 中忽略，仅保留在本地。

## 新增人物（流程）

1. 把模型放入 `characters_local/` 或 `characters_disputed/`，写 `SOURCE.md` 与符合 v1 字段的 `manifest.json`；
2. 参照 `scripts/tifa_pack.py`（有源骨骼权重的 `.blend` 模型）或 `scripts/marie_pack.py`（无权重 OBJ、需跨源配准合并的模型）实现专用适配器：单位/朝向归一化 → 网格清洗与拆分 → 20 骨骨架与蒙皮 → 裸腿提取 + re-silk 丝袜生成 → 动作重定向 → 人物包 manifest；
3. 在 `scripts/cloth_cache.py` 注册该角色的 `garment_choices` / `garment_object` / `body_collider` / `ensure_pin_group` / `sim_settings_for`，并在 `scripts/viewer_ui.py` 与 `scripts/build_viewer.py` 注册人物枚举、集合显隐与动作前缀。
4. 独立验证脚本可继续使用 `scripts/cloth_backends.bake_with_fallback()`（保留兼容 `validation/test_fallback.py`）。
5. 丝袜防穿模要点（2026-12-31 修复，所有人物通用）：`make_*_legs` 生成的腿部副本**不要重算权重**（`_weld_copy` 已复制身体的逐顶点顶点组），保证动作中身体腿部表面与丝袜 shrinkwrap 目标网格逐顶点重合；生成丝袜后调用 `build_scene.ensure_stock_clearance(stock, 0.0015)`（面板侧 `viewer_ui._ensure_stock_clearance`）把 `RE_Pose_Refit`（`OUTSIDE_SURFACE`）的 `offset` 设为 1.5 mm；切换袜长后也要重新设置一次。
- `characters_disputed/marie_rose_rigmodels/` 的比基尼变体（`MBIKINI`，适配器 `scripts/marie_bikini_pack.py`）：候选清单 `_work/inspect_marie_candidates.py` 的第三个模型 `PRLB_bikini_29k`（`src_PRLBFSXW0J8U9IR4XWQ1AJQII`），自带白色比基尼、长直双马尾、虹膜与带 alpha 睫毛。复用 `marie_pack.SKELETON` 与 `raw_to_blender`；颈/脚底/指尖开口补封；比基尼外扩 3.5 mm + `CV_PoseClear` 2.5 mm；`MBikini_Legs_Stockings` 由 `scripts/resilk_helper.py` 生成（1.5 mm 间隙）；动作 `MBikini_idle / MBikini_wave / MBikini_walk / MBikini_recline / MBikini_lying`；`cloth_garment` 固定为 `none`。
- `characters_disputed/anime_packs/shorekeeper/`（适配器 `scripts/shorekeeper_pack.py`，PMX 本体在 `_work/mmd_dl/shorekeeper/`）：鸣潮守岸人优化后裸足版。通过 `anime_look` + `eye_patch` + `barefoot_rebuild`（open3d Screened Poisson 泊松重建，见 `scripts/barefoot_rebuild.py`）得到无带印、平滑脚底、五趾分离与蓝紫趾甲的裸足；MMD 顶点组权重按最近点迁移到主体/裸足/趾甲/眼层，清除 IK 约束后将 MakeHuman 5 动作重定向到 20 根核心 MMD 骨（`足D/ひざD/足首D/足先EX` 链驱动腿部，`センター` 为躯干根）；腿部丝袜壳 `Shore_Legs_Stockings` 由小腿 + 2 mm 均匀重采样裸足（`barefoot_rebuild.make_stocking_target()`，体素下采样 + Poisson depth=7 + Taubin 32 轮，共 26,793 顶点目标）生成，避免 QEM 长条三角面在黑丝下形成斜向坑洼（可见裸足保持约 42.9 万顶点不减面）；`_fit_stocking_foot()` 对脚踝接缝与脚尖连指包边做平滑/外扩，并加 `CV_ToeClear`（仅 `CV_ToeBox` 组，`OUTSIDE_SURFACE` 0.8 mm）把泊松数值微差造成的趾尖浅穿模推回裸足表面外；动作 `Shore_idle / Shore_wave / Shore_walk / Shore_recline / Shore_lying`；`cloth_garment` 固定为 `none`。仅限本地学习静态/交互渲染。
- `characters_disputed/anime_packs/endfield_kay/`（适配器 `scripts/endfield_pack.py::build_kay_into_scene`，PMX 本体在 `_work/mmd_dl/endfield_kay/`）：《明日方舟：终末地》小刻·泳装（Champagne Tide，绿豆qwq 移植、底模 茶叶味香皂）。导入 PMX 后 `anime_look` 重建中文材质（`面/肌/素体` 皮肤、`目/目白/目HL/睫眉` 眼层、`发/尾` 头发、`发影/目影` 黑色半透明阴影面片），删除 `衣装·绑带凉鞋A/B/C` 三组鞋面保留 4K 赤足；`Kay_Legs` 复制 `素体·腿足` 面片保留原始 MMD 顶点权重（`足D/ひざD/足首D/足先EX` D 链）作为丝袜目标，复用 `Armature` 修改器（不叠加第二套变形），`Kay_Legs_Stockings` 由 re-silk 生成（15,033 顶点）；`_close_stocking_foot_holes()` 沿既有边界环补面三角化封闭脚底/趾底开口（约 81 cm²），`CV_BodyClear`（OUTSIDE_SURFACE 1 mm）防姿势穿模；动作 `Kay_idle / Kay_wave / Kay_walk / Kay_recline / Kay_lying`；`cloth_garment` 固定为 `none`。仅限本地学习静态/交互渲染。
- `characters_disputed/anime_packs/endfield_pelica/`（适配器 `scripts/endfield_pack.py::build_pelica_into_scene`，PMX 本体在 `_work/mmd_dl/endfield_pelica/`）：《明日方舟：终末地》佩丽卡（茶叶味香皂 配布）。`anime_look` 删除默认隐藏（alpha=0）且与脸部共面的 `表情` 叠加面片（避免主光线跳过真实脸部导致灰褐脸），删除前凸穿唇的 `口内` 保持闭口；`Pelica_Legs` 复制原 `丝袜` 腿面作为丝袜目标并把底层材质改为肤色，`Pelica_Legs_Stockings` 由 re-silk 生成（1,351 顶点）并补合脚底开口（2 环约 159 cm²，鞋内不可见亦完整封闭）；`CV_BodyClear` 防姿势穿模；动作 `Pelica_idle / Pelica_wave / Pelica_walk / Pelica_recline / Pelica_lying`；`cloth_garment` 固定为 `none`。仅限本地学习静态/交互渲染。
- 终末地模型通用渲染要点（`scripts/anime_look.py`）：中文材质名分类与重名 `.001` 后缀基名匹配；无贴图 `发影/目影` 作为黑色半透明阴影面片而非玻璃；默认隐藏（PMX alpha≤1e-4）材质必须**删除其面片**而不是只把 alpha 设 0，因为终末地表情面片与脸部完全共面，透明层仍会被主光线命中并从偏移后的射线跳过真实脸面，露出头部内部。相关踩坑与实测见知识库 `records/run-20270102-02.md`。
