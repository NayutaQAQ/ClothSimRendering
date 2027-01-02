# ClothViewer 丝袜展示台（双击即用）

基于 Blender 5.3.1 便携版 + re-silk-addon + NeDO 的丝袜/服装展示应用：虚拟模特（默认模特 / 蒂法 / 玛丽·萝丝系列 / 守岸人·裸足）可切换丝袜类型、丹尼尔厚度、动作、发型、上衣，支持「人物 × 服装 × 动作」真实垂坠与自碰撞布料烘焙缓存，自由调整 3D 视角并一键渲染。打开工程默认展示 **玛丽·萝丝·泳装 + 半躺翘二郎腿**（黑丝 60D，半躺机位）。

## 启动

双击本目录的 **`启动丝袜展示台.bat`**（便携 Blender 已内置插件与配置，不依赖本机安装的 Blender）。打开后 3D 视口右侧会自动出现「丝袜展示台」面板；若被收起，按 `N` 或点顶栏「展示台」菜单 →「显示/隐藏丝袜展示台面板」。

## 面板功能

- **人物**：默认模特（MakeHuman） / 蒂法（`characters_disputed/tifa_blenderkit`） / 玛丽·萝丝 / 玛丽·萝丝·泳装 / 玛丽·萝丝·比基尼（`characters_disputed/marie_rose_rigmodels` 及其变体） / 守岸人·裸足（`characters_disputed/anime_packs/shorekeeper`） / 小刻·泳装（`characters_disputed/anime_packs/endfield_kay`） / 佩丽卡（`characters_disputed/anime_packs/endfield_pelica`）。切换人物后，丝袜预设/丹尼尔/袜长/湿润/张力、5 个动作、机位和转台继续可用；本地人物包使用各自自带的发型与服装（发型/上衣下拉在默认模特上生效）。
- **丝袜**：类型（黑丝 60D / 黑丝 45D / 黑丝 30D / 白丝 15D / 白丝 30D / 白丝 45D / 白丝 60D / 哑光肉丝 / 渔网袜 / 珠光黑丝 / 珠光肉丝 / 马油黑丝 / 马油肉丝）、**丹尼尔滑块**（5～200D，纤维粗细：数值越大越厚实越不透；切换丝袜类型时先套用该类型默认丹尼尔，之后可手动覆盖；渔网无丹尼尔输入时自动禁用并忽略）、袜长（连裤 / 过膝 / 及膝）、湿润（干燥 / 涉水 / 雨淋 / 水花）、腿部张力透肤滑杆（大腿比小腿脚踝更透的程度，0 关闭）。30D/45D 由项目层映射到插件对应基础预设（黑丝用 `BLACK_60D` 基底、白丝用 `WHITE_15D` 基底）再写入着色器「丹尼尔厚度 (D)」输入，不改插件本体；共享材质切换预设/湿润时也会显式重写丹尼尔，避免残留上一个值。
- **动作**：站立待机、挥手、走路、半躺翘二郎腿（带躺椅）、躺着抬腿露脚底（带垫子）；后两个为静态姿势 + 呼吸/脚踝微动循环，自动切换对应机位与道具。半躺姿势右腿抬高跨过左膝、不穿插；躺着姿势整体前移 0.5 m，头部/枕头/垫子均离开背景墙。
- **造型**：发型（长直发 / 马尾 / 短波波 / 双马尾 / 无）、上衣（白色一字肩长袖 / 白色系带衬衫 / 白色细吊带背心 / 白色罗纹背心 / 白色V领短袖 / 白色无袖衬衫 / 亮片抹胸短裙 / 黑色无袖直筒短裙 / 条纹衬衫+半裙套装 / 无）。前 6 件为浅色柔软面料上衣（CC-BY，作者 punkduck / Mindfront），后 3 件为保留的旧选项；全部经过自动贴合与姿态防穿模处理。蒂法与玛丽·萝丝使用固定人物包服装。
- **布料烘焙与缓存（人物 × 服装 × 动作）**：面板中独立卡片（图标为布料修改器图标）。
  - **服装下拉**：`关闭布料（纯蒙皮贴合）` 表示不启用布料缓存、只用骨骼蒙皮与原防穿模处理；选择具体裙装/上衣后可烘焙。
    - 默认模特：9 件上衣/连衣裙可选（连衣裙/套装类固定腰线以上，普通上衣固定肩颈领口一圈；上衣下拉与布料服装下拉会自动同步）。
    - 蒂法：`蒂法短裙（裙摆垂坠+自碰撞）`（`Tifa_Skirt`；只拆出裙摆布料，白色上衣、黄色腰带、扣带留在 `Tifa_SkirtTop` 保持蒙皮；`Support` 固定点取裙摆最上方 2.2 cm，正好藏在腰带下）。
    - 玛丽·萝丝：`玛丽·萝丝百褶短裙（裙摆垂坠+自碰撞）`（`Marie_Skirt`，红格百褶裙摆；`Support` 固定腰线最上方 1.8 cm）。
  - **烘焙当前组合**：如果当前「人物×服装×动作」已有有效缓存，直接加载应用（秒开、不重算）；没有则现场烘焙。
  - **强制重烘**：忽略已有缓存重新烘焙（参数与旧缓存不同也会自动生成新签名 `.pc2` 并清理旧文件）。
  - **启用布料缓存** 开关：开 = 命中缓存的动作回放 `.pc2` 垂坠结果；关 = 立即恢复纯蒙皮显示（原 Armature 与 Shrinkwrap 开关状态自动还原）。
  - **删缓存**：删除当前「人物×服装×动作」的 `.pc2` 文件并清出索引，衣物回到纯蒙皮。
  - **状态显示**：显示缓存后端（`NeDO` 或 `传统Cloth(回退)`）、帧数、耗时、自相交对数与入体点数的「纯蒙皮基线 → 烘焙后」对比，以及主边拉伸上限。
  - **切动作自动调用**：切人物或切 5 个动作时自动查找并套用对应组合的缓存；若该动作尚未烘焙，状态栏提示「当前动作缓存：未烘焙」，衣物保持纯蒙皮不会卡住或乱飞。
  - **存储位置与格式**：`ClothViewer/cloth_cache/` 下每份缓存是标准 Blender POINTCACHE2（`.pc2`，逐帧顶点局部坐标二进制缓存）文件，通过 `MESH_CACHE` 修改器（`CV_ClothCache`）以 `OVERWRITE` 模式回放；`index.json` 记录后端、参数签名、帧区间、质量指标与文件名。回放期间非缓存修改器自动静音，避免蒙皮被叠加两次或被 Shrinkwrap 压平褶皱。`.pc2` 与 `index.json` 仅保存在本地，不进入 git。
- **视角**：机位下拉（full / legs / feet / side / back / top / recline_front / recline_side / recline_legs / lying_front / lying_side / lying_soles / lying_top）、「转台开/停」环绕、「渲染当前视角」（Cycles 64 采样，存到 `renders/`）。
- **鼠标操作（Blender 默认键位）**：中键拖动 = 旋转；**Shift + 中键拖动 = 平移**（右键是上下文菜单，不是平移）；滚轮 = 缩放；`N` 收起/展开面板；`Z` 再按 `R` 或点右上角着色球切到「渲染」模式（画面变灰时用）。

## 目录

- `启动丝袜展示台.bat`：双击启动。
- `BlenderPortable/`：便携 Blender 5.3.1（`portable/` 内已装 re-silk-addon、开启自动运行脚本）。
- `viewer.blend`：展示工程（贴图已全部打包，内含 `viewer_ui.py` 面板脚本，以及 MakeHuman、蒂法、玛丽·萝丝三个人物）。
- `cloth_cache/`：「人物×服装×动作」布料点缓存目录（`*.pc2` 与 `index.json`，运行时生成/预烘焙）。
- `assets/`：选用的服装/发型原始文件与 `CREDITS.md`（CC0 与 CC-BY 资产均列明来源与作者）。
- `characters_local/`：本地合法来源人物包（内容被 `.gitignore` 忽略，不提交/不分享）。
- `characters_disputed/`：有版权/授权争议的本地人物包（蒂法、玛丽·萝丝及其泳装/比基尼变体、守岸人、小刻·泳装、佩丽卡，仅本地学习，不提交/不分享；各自子目录有 `SOURCE.md` 与 `manifest.json`）。
- `validation/`：NeDO / 传统 Cloth 小规模验证脚本与结果（`out/validation_report.json`、`out/validation_sheet.png`）。
- `CHARACTER_PACKS.md`：人物包目录规范、manifest 字段说明与布料缓存规范。
- `scripts/`：`build_base.py`（重建基础场景）、`build_viewer.py`（组装 viewer.blend）、`viewer_ui.py`（面板与操作符）、`cloth_backends.py`（NeDO/传统 Cloth 求解与统一 `.pc2` 导出、预滚动过渡）、`cloth_cache.py`（按人物×服装×动作的缓存索引/应用/烘焙编排）、`tifa_pack.py`（蒂法适配器与裙摆拆分）、`marie_pack.py`（玛丽·萝丝适配器与跨源合并）、`pose_lib.py`（世界空间摆姿 + 微动循环）、`cv_props.py`（躺椅/垫子）、`asset_lib.py`/`catalog.py`（资产导入、自动贴合与绑定）、`test_viewer.py`（无头功能测试）、`anime_look.py`（二次元 MMD 材质重建）、`eye_patch.py`（MMD 共面眼层前移与凉鞋岛隐藏）、`barefoot_rebuild.py`（脱鞋后皮肤片裸足重构，依赖 open3d）、`resilk_helper.py`（re-silk 丝袜壳通用生成）、`marie_bikini_pack.py`（玛丽·萝丝比基尼人物包）、`shorekeeper_pack.py`（守岸人裸足人物包）、`endfield_pack.py`（终末地小刻泳装/佩丽卡人物包：PMX 导入、中文材质与隐藏叠加片处理、赤足/丝袜目标、脚底补洞、5 动作重定向）。
- `renders/`：面板「渲染当前视角」的输出。

## 重建（可选）

```powershell
$bl = 'D:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
& $bl --background --python ClothViewer/scripts/build_base.py     # -> ClothViewer/_work/base.blend
& $bl --background --python ClothViewer/scripts/build_viewer.py   # -> ClothViewer/viewer.blend
```

## 自动贴合与防穿模

每件上衣导入后依次执行三步，无需手动改顶点：

1. 从人体转移蒙皮权重，并在衣服网格上做 3 次权重扩散（让衣摆、袖口平顺跟随，不刚性粘在单根骨骼上）；
2. 静止姿态下把陷入人体的衣服顶点沿表面法线推到「人体表面 + 3 mm」；
3. 在骨架修改器之后加一层 `CV_PoseClear` Shrinkwrap（`OUTSIDE_SURFACE`，偏移 2 mm）：只把在动作中陷入人体的顶点推回体表外，衣服原本在体外的部分保持不动。

实测（[validate_final.py](_work/validate_final.py) 同口径）：9 件上衣在待机 / 走路 / 半躺 / 躺姿的关键帧里，穿入人体的顶点数为 0（个别 1 个顶点、约 2 mm，低于 1.5 mm 判定阈值外的噪声）；默认一字肩上衣在三个动作的全部 72/25 帧里最大穿入 0–1 个顶点（≤1.9 mm）。

## 布料模拟验证（NeDO 主 + 传统 Cloth 自动回退）

- 便携 Blender 已安装 `nedo_sim` 1.7.0（NeDO Neural Physics，原生 C99 + AVX2/FMA 后端，无需 PyTorch/CUDA）。
- `scripts/cloth_backends.py`：`bake_with_fallback()` 先尝试 NeDO（自碰撞 + DAT + Pin Target），不可用/失败/帧数不足时自动回退到传统 Blender Cloth。
- `validation/run_cloth_validation.py`：在行走的 MakeHuman 角色上生成一条带褶裥的伞裙（56×14 网格、顶部腰头固定、人体腿部为碰撞体），分别用 NeDO 与传统 Cloth 烘焙 24 帧并统计自相交三角面对数、人体穿入、最大边拉伸与耗时。当前结果（RTX 5070 Ti / 本机 CPU）：
  - NeDO：24 帧约 6.9 s；人体穿入 0；非相邻自相交最多 7 对；最大拉伸 1.463。
  - 传统 Cloth：24 帧约 0.44 s；人体穿入 1 个顶点（2.23 mm）；非相邻自相交最多 9 对；最大拉伸 1.515。
  - 强制禁用 NeDO / 模拟 NeDO 初始化异常时，`bake_with_fallback()` 均成功自动回退到传统 Cloth。
- 详细报告：`validation/out/validation_report.json`；对照图：`validation/out/validation_sheet.png`。

## 预烘焙缓存实测（本机生成）

下表数据直接摘自本地 `ClothViewer/cloth_cache/index.json`（共 **11 份**预烘焙缓存，合计 `.pc2` 约 **12.74 MB**），全部通过真实 NeDO 自碰撞或传统 Cloth 物理求解产生；未通过工程门限的组合如实标「未全过(取较优)」（含义见下方管线第 5 点）。

| 人物 | 服装 | 动作 | 缓存帧 | 后端 | 总耗时(s) | 质量门 | 自相交对(基线→缓存) | 入体点(基线→缓存) | 最大穿深mm(基线→缓存) | 拉伸p95 / 最坏主边 |
|---|---|---|---|---|---|---|---|---|---|---|
| 蒂法 | 蒂法短裙 | 站立 | 1–60 | NeDO | 19.8 | 通过 | 0→0 | 0→0 | 0.0→0.0 | 1.059 / 1.401 |
| 蒂法 | 蒂法短裙 | 挥手 | 1–40 | NeDO | 15.5 | 通过 | 0→0 | 0→0 | 0.0→0.0 | 1.059 / 1.401 |
| 蒂法 | 蒂法短裙 | 走路 | 1–26 | NeDO | 17.1 | 通过 | 0→0 | 95→25 | 35.99→13.15 | 1.165 / 2.788 |
| 蒂法 | 蒂法短裙 | 半躺 | 1–72 | NeDO | 58.2 | 未全过(取较优) | 0→210 | 603→50 | 49.59→33.94 | 2.013 / 12.495 |
| 蒂法 | 蒂法短裙 | 躺姿 | 1–72 | NeDO | 36.6 | 通过 | 0→5 | 798→66 | 51.56→23.49 | 1.956 / 7.426 |
| 玛丽·萝丝 | 红格短裙 | 站立 | 1–60 | NeDO | 17.2 | 通过 | 0→0 | 44→44 | 24.91→24.99 | 1.131 / 2.359 |
| 玛丽·萝丝 | 红格短裙 | 挥手 | 1–40 | NeDO | 13.8 | 通过 | 0→0 | 44→44 | 23.84→23.84 | 1.156 / 2.361 |
| 玛丽·萝丝 | 红格短裙 | 走路 | 1–26 | NeDO | 14.3 | 通过 | 0→13 | 50→50 | 26.43→26.43 | 1.682 / 7.044 |
| 玛丽·萝丝 | 红格短裙 | 半躺 | 1–72 | 传统Cloth | 51.4 | 未全过(取较优) | 0→1229 | 346→205 | 78.52→66.13 | 1.461 / 3.127 |
| 玛丽·萝丝 | 红格短裙 | 躺姿 | 1–72 | NeDO | 53.6 | 未全过(取较优) | 223→268 | 560→84 | 33.38→24.09 | 2.586 / 10.674 |
| 默认模特 | 直筒短裙 | 站立 | 1–60 | NeDO | 178.6 | 通过 | 184→185 | 0→0 | 0.0→0.0 | 1.037 / 2.283 |

说明：
- **蒂法裙摆 5 个动作 100% 使用 NeDO 烘焙**，`idle / wave / walk / lying` 四个满分过门（`idle` 与 `wave` 自相交和入体均为 0）；`recline` 入体点从 603 降到 50（减少 91.7%）、拉伸 p95=2.01，自相交 210 对未达 ≤150 门限，但明显优于传统回退结果，因此保留 NeDO 并如实标记未全过门。
- **玛丽·萝丝红格短裙**：`idle / wave / walk` 为 NeDO 满分过门（`idle`/`wave` 自相交 0）；`lying` 用 NeDO（入体 560→84，减少 85%，因拉伸 p95=2.59 略高于 2.5 标未全过门）；`recline` 因 NeDO 拉伸过大（p95=7.95）自动回退传统 Cloth（入体 346→205，拉伸 p95=1.46，但自相交 1229 对仍偏高，标未全过门）。
- **默认模特直筒裙演示**：`shift_dress` 站立为 NeDO 满分过门（入体 0、穿透 0、p95=1.037；自相交基线固有 184 对、烘焙后 185 对，基线感知自相交门限为 `184×1.2≈220` 故判定过门）。
- 剩余未预烘焙的「人物×上衣×动作」组合不会显示假效果：切到时若未缓存，面板提示「当前动作缓存：未烘焙」，衣物保持纯蒙皮贴合；点「烘焙当前组合」即可现场生成（NeDO 75 秒超时自动回退传统 Cloth 保证产出）。


## 布料烘焙管线（包络模拟网格 + 纯蒙皮起点原位沉降 + 刚性主骨固定 + 双后端统一 `.pc2`）

1. **模拟用裙摆网格**：源游戏短裙是预雕刻的紧褶资产（褶壁静止间距仅约 0.9 mm，近半数顶点周围 2 mm 内有非相邻折面，且内外折层在纯蒙皮骨权跳变下会被撕开）。`tifa_pack.build_clean_skirt_from_envelope()` 按原裙摆外轮廓包络生成 `72×18`（1,296 顶点 / 1,224 四边面）规则环裙，UV 环向映射回原裙图集矩形、保留原材质（蒂法黑短裙、玛丽红格裙各自保留原贴图），裙摆的褶皱与垂坠完全由物理模拟真实形成。
2. **纯蒙皮起点 + 原位预沉降（不人为推挤网格）**：直接在目标动作首帧的纯蒙皮裙摆位置（此时 `self_pairs=0`）释放布料，在目标姿态原地做 24 帧重力/自碰撞/碰撞体预沉降，随后精确播放完整动作区间 `[start..end]`。模拟时间轴全部放在正帧号 `1..(24+帧数)`（临时骨架 action 在结束后完整恢复原 `action/slot/rotation_mode`），完成后只把对应 `start..end` 的样本用 `write_pc2` 写成 `start_frame=start` 的标准 `.pc2`，从而避开冷启动第一步尖峰、避免快速站立→躺姿扫掠把裙卷进身体。实验验证：人为把深陷碰撞体的点推移十几厘米会反而制造自相交，因此默认 `initial_fit_mode="none"`。
3. **刚性主骨固定点（防髋屈撕裂）**：`Support` 固定组（蒂法裙摆顶边 2.2 cm、玛丽裙摆顶边 1.8 cm、连衣裙腰线或上衣肩颈）统一刚性跟随单一主骨（自动按固定点骨权重选出，裙摆为 `hips`）。NeDO 侧用一个与裙摆同顶点数、同顶点序、100% 该主骨蒙皮的临时 `Armature` 代理网格作 `pin_target_object`（触发 NeDO `DIRECT_TARGET` 同序精确取点，并在预沉降首帧对齐初始固定点坐标），避免固定点分别绑到骨盆与大腿三角形后在髋屈时被 HARD pin 撕裂腰头；传统 Cloth 侧前级 Armature 也用同样的主骨刚性权重。烘焙结束后恢复原非固定骨权重并删除代理网格。
4. **自碰撞 DAT 开启、`JointBodyDAT` 关闭 + 75 秒超时熔断**：NeDO 开 `enable_self_collision` 与 `enable_dat`（自碰撞穿透截断），关闭 `enable_joint_body_dat`（实测与躺椅/垫多道具碰撞体叠加会把裙摆拉裂），`query_radius` 保持默认 12 mm（调小会漏 DAT 跨步碰撞产生隧道效应）。同时给 `sess.step_bake_frame` 包了一层**时间预算熔断**（默认 75 秒）：超时自动抛出异常让 NeDO `bake_timeline` 自身清理半烘焙输出并进入传统 Cloth 回退，保证面板点击烘焙在有限时间内（通常十几秒到两分钟）必定产出可用缓存，不会无限卡死。
5. **精确指标 + 双后端公平比较 + 如实过门标志**：
   - 指标在真实 `MESH_CACHE` 回放状态下测量（先恢复角色原动作保证碰撞体与缓存帧对齐）：非相邻三角面 BVH **真实几何相交**对数、对**所有碰撞体**（身体 + 躺椅/垫子）的入体点数与穿深（用向量化**立体角（solid angle）法**做精确闭合曲面内外判定，避免凹区法线点积把大腿间隙空气中的点误判为在体内；穿深用欧氏距离），以及边拉伸比（同时报全部边 `max_stretch`、≥2 mm 主边 `max_stretch_main`、`p95/p99/p999` 分位数）；并先记录纯蒙斯基线 `baseline_metrics` 做对比。
   - 工程门限：`stretch_p95 ≤ 2.5`、`stretch_p99 ≤ 9.0`、`stretch_p999 ≤ 18.0`、`max_self_pairs ≤ max(150, 纯蒙斯基线自相交×1.2)`（避免误罚固有叠褶的资产）、`max_penetration_mm ≤ 30` 且坐标有限。
   - 若首选 NeDO 过门 -> 直接用 NeDO；否则跑传统 Cloth 回退，若传统过门则用传统。若两者都未过门（例如躺姿褶皱局部张力偏大或半躺叠折稍多），按透明启发式分数（重罚自相交与入体：`5*self + 4*inside + 2*pen_mm + ...`）选更优的一方，并在 `index.json` 写入 `quality_gate_passed=False` 与 `selection_note`，面板状态栏显示「质量门：未全过，已取两后端较优结果」——绝不把差回退包装成过门成功。

## 玛丽·萝丝人物包说明

- **来源与版权**：角色版权属光荣特库摩（Koei Tecmo）《死或生》系列；模型来自 rigmodels.com 的第三方移植公开预览 OBJ（无需登录下载），具体 URL、哈希目录名与许可以及争议说明见 `characters_disputed/marie_rose_rigmodels/SOURCE.md` 与 `manifest.json`。仅本地个人学习使用，不提交、不分发、不商用。
- **合并与清洗**：源 OBJ 无骨骼权重。用两套模型共有的同拓扑脸部网格做相似配准（缩放 1.033253 + 平移，13301 个共同顶点最大残差 6.7e-6），把完整素体/脸/眼/双马尾（来自比基尼版 `PRLBFSXW0J8U9IR4XWQ1AJQII`）与经典校服（来自校服版 `WZ50DMJFBH9L0UVLVF0V73VH5`）精确拼在一起；身高归一到约 1.47 m、朝 `-Y`、脚底 `Z=0`。
- **骨架与动作**：按肢体截面环拟合肩/肘/腕/髋/膝/踝位置，建立 20 骨 `Marie.rig`；蒙皮用对 3D 位置平滑的胶囊距离权重 + 网格邻接扩散（褶层 1 mm 间距处内外层权重一致，不会因骨权跳变撕裂）；5 个动作 `Marie_*` 由 MakeHuman 动作方向匹配重定向生成。
- **丝袜与鞋靴**：腿部由 re-silk-addon 重新生成 `Marie_Legs_Stockings`（面板上丝袜类型/袜长/湿润/张力对玛丽·萝丝同样生效），原模型的紧身袜壳不再叠加（避免双层壳 z-fighting）；鞋靴单独保留为 `Marie_Shoes`，裙腰以上固定 `Marie_Skirt` 的红格百褶裙可参与布料烘焙。
- **已知建模取舍**：源 OBJ 无手指级骨骼，20 骨骨架的手骨整体驱动手掌；双马尾与睫毛绑在 `head` 骨上跟随头部刚性运动（不做头发物理模拟）；衬衫下摆裁剪在裙腰固定带遮盖区内以防百褶谷底穿透。

## 已知限制

- 走路动作在肩部极限摆动帧略僵，属于源动捕与蒙皮限制。
- 连指包脚没有分趾轮廓；大幅抬腿时丝袜贴合依赖插件 `RE_Pose_Refit`，个别帧可能有轻微穿插。
- `CV_PoseClear`（Shrinkwrap）只解决「衣服陷进身体」的穿模，不提供布料垂坠/自碰撞；需要自然裙摆褶皱时请在下方的布料卡片中选择裙装并点击烘焙（或直接使用预烘焙缓存）。
- 布料缓存是按具体动作帧区间离线烘焙的：若播放时把当前时间轴拖出缓存帧范围，或大幅修改骨骼姿势动作本身，需要点「强制重烘」重新生成对应缓存。缓存只在「启用布料缓存」勾选时生效。
- 蒂法与玛丽·萝丝人物包为固定服装（可在布料卡片开关裙摆模拟，或在默认模特上更换 9 件上衣），仅限本地学习，不随公开仓库分发。
- 便携版约 1 GB（Blender 本体），`viewer.blend`（含三个人物打包贴图）与本地 `cloth_cache/` 体积随预烘焙数量增长，`assets/` 约 131 MB。

## 二次元 MMD 模型材质与裸足重构工具（本地学习管线）

- `scripts/anime_look.py`：将 MMD 节点材质重建为二次元平涂材质（Principled BSDF + 少量 Emission）。眼睛采用贴图发光防冲白；皮肤贴图的 alpha 若为遮罩则固定不透明；叠加层名字带 `+`/`hi`/`star` 优先判为贴花层；半透明贴花层通过 `Is Shadow Ray` 不投影阴影，避免胸口/腰侧发褐。
- 鸣潮系模型眼白/虹膜/高光共面叠层处理经验：不能隐藏眼白背板（会露肤色发粉），而是把虹膜层与高光层提取独立物体并朝镜头前移 1.4–2.2 mm；长离头发同理前移发丝与高光层并隐藏原位高光层。
- `scripts/barefoot_rebuild.py`：针对凉鞋把皮肤切成多片、脱鞋后留窄条镂空与绑带压痕的情况，提供自包含裸足表面重建：收集脚皮 5 岛 + 小腿低位皮的 `腿` 材质皮肤面 → Phong 镶嵌采样带平滑法线的定向点云 → open3d Screened Poisson 曲面重建（每侧约 21 万顶点，自动桥接全部绑带缝并保留五个独立脚趾）→ 轻度 Taubin + 贴缝加权拉普拉斯整平（消除残留浅沟）→ 解析小腿截面 `r(θ,z)` 袖口贴合与原腿平齐切分 → 顶点色转移（重心 UV 向三角形内部收缩避开切线 AO 暗边、sRGB→线性、贴缝带用最近干净内点肤色替换并平滑）→ 原 12 个趾甲岛沿新表面法线外偏 0.35 mm 贴合。依赖 `open3d`（`pip install open3d`，脚本会自动搜索系统 Python site-packages 并导入）。输出为静态姿态网格，仅供本地静态离线渲染。完整参数、负结果与运行数据见知识库 `records/run-20270101-02.md`（旧融球版见 `records/run-20270101-01.md`）。
- 使用约定：所有 Blender/Cycles 渲染子进程建议以 Windows `BELOW_NORMAL_PRIORITY_CLASS`（`0x00004000`）启动，避免抢占桌面；下载的 MMD 模型与本地渲染产物放在 `characters_disputed/` 或 `_work/`，已被 `.gitignore` 排除，不提交不分享。

## 本地人物包接入：玛丽·萝丝比基尼与守岸人裸足（动作 + 丝袜方案）

面板「人物」新增两项，均支持 5 个动作（站立待机 / 挥手 / 走路 / 半躺翘二郎腿 / 躺着抬腿露脚底）与全部丝袜预设（黑丝/白丝/肉丝/渔网/珠光/马油）、袜长（连裤袜/过膝/及膝）、湿润效果与腿部张力滑块。

- `MBIKINI`「玛丽·萝丝·比基尼」：`scripts/marie_bikini_pack.py`，来源为候选清单 `_work/inspect_marie_candidates.py` 的第三个模型 `PRLB_bikini_29k`（`src_PRLBFSXW0J8U9IR4XWQ1AJQII`，自带白色比基尼、长直双马尾、虹膜与带 alpha 睫毛）。复用 `marie_pack` 的 20 骨标准骨架与 `raw_to_blender` 坐标变换，补封颈/脚底/指尖开口，比基尼做 3.5 mm 外扩 + `OUTSIDE_SURFACE` 2.5 mm 防穿模；`MBikini_Legs_Stockings` 由通用 `scripts/resilk_helper.py` 生成，丝袜壳离腿面 1.5 mm。
- `SHORE`「守岸人·裸足」：`scripts/shorekeeper_pack.py` + `characters_disputed/anime_packs/shorekeeper/`（含 `SOURCE.md`、`manifest.json`、`hide_sandals_clean.json`）。导入 PMX → `anime_look` 材质重建 → `eye_patch` 眼层与凉鞋岛处理 → `barefoot_rebuild` 泊松裸足重建（保留 42.9 万顶点高精度裸足与蓝紫趾甲）→ 从原 MMD 顶点组按最近点迁移蒙皮权重到主体、裸足、趾甲与眼层 → 清除 IK 约束后以「旋转增量 + 髋部中心定位 + MMD 实际父链累计」把 MakeHuman 5 动作重定向到 20 根核心 MMD 骨（腿部映射实际带权重的 `足D/ひざD/足首D/足先EX` 链，躯干根映射到 `センター`）→ 用 `barefoot_rebuild.make_stocking_target()` 对裸足做 2 mm 均匀重采样（体素下采样 + Poisson depth=7 + Taubin 32 轮）后与小腿合并，经原 MMD 权重迁移再生成 `Shore_Legs_Stockings`（26,983 顶点；可见裸足保持约 42.9 万顶点不减面，整包构建约 85 s）。均匀目标避免 QEM 减面在脚踝/脚背形成 23–41 mm 长条三角面，黑丝/白丝下不再出现斜向坑洼。
- 两个人物包默认 `cloth_garment = none`（紧身服装走蒙皮 + 贴合防穿模，无布料烘焙缓存），机位按守岸人身高 1.674 m 单独校准（`SHORE_CAMS`）。依赖 `open3d`（泊松裸足）和 re-silk-addon（丝袜）；泛型丝袜壳生成已抽出到 `scripts/resilk_helper.py`。

## 守岸人实时交互实验（独立入口）

**固定躺姿抓带对照**：双击 `启动守岸人床面抓取实验.bat`，首次会在同目录复制一份 `viewer_bed.blend`。等待飘带落下，左键按住可见的后飘带布面，沿画面拖动，松手释放。固定根部和被遮住的布面不能抓；中键换视角，Esc 结束，关闭时不保存。两侧带尾和中段都已通过自动鼠标测试。入口使用本机 NeDO 1.7.0 的原生 CPU 路径（处理器计算），不依赖自研布料库。装饰仍有交叉，实时更新未达 30 次/秒。Newton 已有显卡求解和 Blender 回放对照，暂未接入实时入口。见[对照记录第 11 节](Blender实时交互验证方案.md#11-飘带布面抓取和显卡后端对照2027-01-03)。

双击 **`启动守岸人交互实验.bat`**，打开 `viewer_lab.blend`，默认守岸人站姿、EEVEE 实时渲染、自动进入交互。等蓝色圆点出现后再操作。正式入口仍打开原来的 `viewer.blend`。参见[执行方案和实测](Blender实时交互验证方案.md)。

- 左键拖「手腕」控制角色左臂，松手保持；横向拖「转头」，观察刘海、侧发和后发；点「侧后看飘带」后左右拖「平移」，观察双侧后飘带和裙摆。前裙片在正面更容易看清。
- 中键旋转、滚轮缩放。按 Esc 取消当前拖动，空闲时按 Esc 退出；「复位」回到进入时的姿势。修改动作、角色、丝袜设置或保存前会退出交互，以免临时状态写入工程。回到守岸人站姿后可再次开启。
- 实验版默认启用「精细袜面」，用原生 EEVEE 材质保留更完整的半透明和织物高光效果。关闭可切到轻量预览；切换保留当前姿势。出图继续使用场景相机和 Cycles 材质。
- 适用范围：站姿小范围拖动。14 条发束骨链和六块衣料实时更新，双脚随身体平移。后飘带按左右顺序分开，并避开同侧裙摆。两条测试轨迹未检出选区间或选区与腿部相交，但模拟网格单边仍可能伸长约 30%。这是站姿外观修正，不支持通用自碰撞、全身或躺姿家具接触。详见[第四轮实验记录](Blender实时交互验证方案.md)。

本机已有实验副本和编译结果。其他 Windows x64 机器需要包含 `Shore.rig` 的本地 `viewer.blend`、便携 Blender 及 Visual Studio C++ 工具。首次启动缺少动态库或实验副本时，批处理会尝试构建。更新代码后关闭实验窗口，在 `ClothViewer/` 下执行以下命令重建（会覆盖实验副本，先另存自己的修改）：

```powershell
.\scripts\build_ribbon.bat
.\BlenderPortable\blender.exe -b viewer.blend --python-exit-code 1 --python scripts/build_lab.py
.\BlenderPortable\blender.exe -b viewer_lab.blend --python-exit-code 1 --python validation/interaction_motion.py
.\BlenderPortable\blender.exe -b viewer_lab.blend --python-exit-code 1 --python validation/interaction_motion.py -- --stress
.\BlenderPortable\blender.exe --enable-event-simulate -t 8 --window-geometry 160 80 1760 1080 viewer_lab.blend --python validation/interaction_gui.py
```

前台验证自动退出，日志看 `PASS`；末尾可加 `-- --light` 对比轻量袜面。几何测试通过时显示 `RESTORE PASS`。后台执行 `validation/eevee_material_check.py` 可在同一机位复现旧版、轻量、精细 EEVEE 与 Cycles 的比较。结果仅保存在本机 `_work/interaction/`。
