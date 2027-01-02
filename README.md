# ClothSimRendering（丝袜材质与布料模拟展示 + 编译式知识库）

本仓库包含围绕「角色丝袜光学/湿润表现 + 裙摆物理垂坠与自碰撞」的工程代码、构建脚本、本地知识库与早期 Unreal Engine 原型源码：

- **ClothViewer（主力展示台，Blender 5.3.1 + Python）**：基于便携 Blender 与 `re-silk-addon` 的丝袜材质/袜长/湿润/张力展示面板，支持默认模特（MakeHuman，含 CC0/CC-BY 上衣与发型资产）、本地人物包切换、5 个动作与道具、机位与转台渲染；内置 **NeDO 优先 + 传统 Blender Cloth 自动回退**的「人物 × 服装 × 动作」布料烘焙与标准 `.pc2` 点缓存系统。
- **compileKnowledge-ClothSimRendering（项目知识库）**：编译式（wiki-first）知识库，按文献/机制页与本地运行记录严格分层，记录各轮布料调参、骨骼重定向与资产清洗的真实数据与失败因果。
- **BlenderLab**：早期的基础场景与丝袜材质试验脚本（re-silk-addon 接入、材质预设、腿部分离与张力场）。
- **ClothLab**：早期 UE 5.8 丝袜材质与实时裙摆模拟原型（保留 C++ `Source/`、`Tools/` Python 工具、`Config/` 与 `.uproject` 配置；构建产物与二进制内容不入库）。

## 目录结构

```text
ClothSimRendering/
├── README.md                         # 本说明
├── 工作记录.md                       # 项目工作记录（每轮追加更新至尾部）
├── .gitignore                        # 本地模型/场景/外部PDF/构建产物忽略规则
├── BlenderLab/
│   ├── README.md
│   └── scripts/build_scene.py        # 丝袜材质与基础棚景构建
├── ClothLab/                         # UE 原型（仅源码与配置入库）
│   ├── ClothLab.uproject
│   ├── Config/  Source/  Tools/  README.md
│   └── ArtSource/                    # 含 CC0 的 human.glb 与 CC0 皮肤贴图（不含 _generated）
├── ClothViewer/
│   ├── README.md                     # 展示台详细使用说明、面板按钮说明、实测指标表
│   ├── CHARACTER_PACKS.md            # 人物包目录规范与布料缓存规范
│   ├── 启动丝袜展示台.bat            # 本地启动器（需先生成 viewer.blend）
│   ├── assets/                       # CC0 / CC-BY 服装与发型资产（许可与作者见 assets/CREDITS.md）
│   ├── characters_local/             # 仅保留 README；本地合法来源模型放这里（不入库）
│   ├── characters_disputed/          # 仅保留 README；版权有争议模型放这里（不入库、仅本地学习）
│   ├── scripts/                      # 构建、UI、布料求解/缓存、人物适配器与测试脚本
│   └── validation/                   # NeDO/传统Cloth 小规模验证与回退测试脚本（out/ 输出不入库）
├── compileKnowledge-ClothSimRendering/
│   ├── AGENTS.md  README.md          # 知识库规则与入口
│   ├── scripts/kb.py  kb_lib.py      # 知识库管理/校验脚本（含 budget 预算自助管理）
│   ├── manifests/                    # 来源登记表与外部 raw 哈希策略文件
│   └── docs/wiki/                    # 编译页、运行记录、SCHEMA 规范
└── refs/README.md                    # 外部参考项目索引（克隆的第三方源码目录本身不入库）
```

## 环境准备

1. **Blender 5.3.1 便携版**：下载 Windows x64 便携版并解压到 `ClothViewer/BlenderPortable/`，确保存在 `ClothViewer/BlenderPortable/blender.exe`（便携运行时不随仓库分发）。
2. **必需 Blender 扩展**（安装到该便携 Blender 的扩展目录并在首选项启用）：
   - `cyrene_silk_oneclick`（re-silk-addon，丝袜生成与材质预设；需对应 Cycles 材质支持）；
   - `nedo_sim` 1.7.0（NeDO 布料求解器；未安装或未启用时脚本仍可运行，布料烘焙会自动回退传统 Blender Cloth）。
3. **系统 Python（可选，用于知识库校验/工具脚本）**：Python 3.13（知识库脚本 `kb.py` 无第三方依赖，标准库即可运行；部分离线 OBJ 分析辅助脚本使用 numpy / Pillow）。

## 本地生成 `viewer.blend`（仓库不附带 `.blend`）

**为什么不提交 `viewer.blend`**：Blender 保存时会打包所有贴图与内嵌网格，体积超过 GitHub 单文件 100 MB 限制，而且本地构建好的展示台打包了仅限本地使用的角色模型数据。仓库提供完整可重复构建的脚本与 CC0/CC-BY 默认资产。

在仓库根目录执行（PowerShell 或命令提示符均可）：

```powershell
# 1) 构建基础场景（MakeHuman CC0 身体 + re-silk 丝袜 + 棚景 -> ClothViewer/_work/base.blend）
.\ClothViewer\BlenderPortable\blender.exe -b --python-exit-code 1 --python .\ClothViewer\scripts\build_base.py

# 2) 组装展示台（道具、5 个动作、发型、9 件上衣、面板脚本 -> ClothViewer/viewer.blend）
.\ClothViewer\BlenderPortable\blender.exe -b --python-exit-code 1 --python .\ClothViewer\scripts\build_viewer.py

# 3) 启动展示台（双击或用启动器）
.\ClothViewer\启动丝袜展示台.bat
```

- 如果你本地有自行合法取得的人物包并放入 `ClothViewer/characters_local/` 或 `ClothViewer/characters_disputed/`，`build_viewer.py` 会在对应源文件存在时自动尝试打包人物；源文件不存在时自动跳过，只构建默认模特展示台。
- 生成 `viewer.blend` 后打开 Blender，在 3D 视图按 **N** 打开右侧「丝袜展示台」面板即可使用。

## 布料烘焙与缓存（简要）

详细用法与实测指标见 [ClothViewer/README.md](ClothViewer/README.md)：

- 面板中「布料烘焙与缓存（人物 × 服装 × 动作）」卡片提供：`服装` 选择、`烘焙当前组合`（有缓存秒开，无缓存 NeDO 优先烘焙，75 秒超时或质量门不过时自动回退传统 Cloth）、`强制重烘`、`启用布料缓存` 开关、`删缓存`。
- 缓存保存在本地 `ClothViewer/cloth_cache/`（标准 POINTCACHE2 `.pc2` + `index.json`），不入库；切换人物/动作时命中缓存自动套用，未缓存动作自动回到纯骨骼蒙皮状态。

## 测试与回归

在本地已生成 `ClothViewer/viewer.blend` 后执行：

```powershell
# 面板、丝袜、三人物（若本地包存在）、缓存切换回归
.\ClothViewer\BlenderPortable\blender.exe -b .\ClothViewer\viewer.blend --python-exit-code 1 --python .\ClothViewer\scripts\test_viewer.py

# NeDO 不可用 / 初始化失败时的传统 Cloth 自动回退测试
.\ClothViewer\BlenderPortable\blender.exe -b .\ClothViewer\viewer.blend --python-exit-code 1 --python .\ClothViewer\validation\test_fallback.py
```

## 知识库使用

```powershell
cd compileKnowledge-ClothSimRendering

# 校验结构、死链、字段、预算、manifest、SCHEMA预算表一致性、raw SHA1（策略开启时）
py -3 scripts/kb.py check
py -3 scripts/kb.py refresh

# 查看/自助提高单页 token 预算（超预算仅为警告；见 AGENTS.md）
py -3 scripts/kb.py budget records/run-20261231-01.md
py -3 scripts/kb.py budget records/run-20261231-01.md 30000 --reason "详实记录多轮调试与负结果"
```

**关于 `raw/` 论文 PDF**：外部论文 PDF 因版权与体积原因不随仓库分发（`.gitignore` 忽略 `raw/`）。本地来源清单与哈希保留在 `manifests/raw_sources.csv` 与 `manifests/compile_state.csv`。库内启用了 `manifests/raw_distribution_policy.txt`：

- 在本机放入对应文件到 `raw/` 后，`check` 会严格校验每个文件的真实 SHA-1（哈希不符报错）；
- 克隆仓库未放入 PDF 时，清单内缺失的外部文件只产生警告而不使 `check` 失败（退出码 0），不会误报为结构错误。

## 版权与资产边界

- 本项目代码与自有文档仅供学习与研究参考。
- `ClothViewer/assets/` 内服装与发型来自 MakeHuman 2 社区资产仓库，分别采用 **CC0-1.0** 或 **CC-BY 3.0/4.0**（作者 punkduck、Mindfront），完整来源与署名见 [ClothViewer/assets/CREDITS.md](ClothViewer/assets/CREDITS.md)。
- `ClothLab/ArtSource/human.glb` 与皮肤贴图为 **MakeHuman / MPFB2 CC0** 资产（另见 `ClothLab/ArtSource/vsim-CREDITS.md` 与 `ClothLab/README.md`）。
- 外部工具（Blender、re-silk-addon、NeDO）遵循各自官方许可，本仓库不再分发其二进制。
- 《最终幻想》蒂法、《死或生》玛丽·萝丝、《Stellar Blade》伊芙、《鸣潮》守岸人、《明日方舟：终末地》小刻/佩丽卡等角色版权归各自权利人（Square Enix、Koei Tecmo、Shift Up、库洛游戏、鹰角网络等）所有。本项目**不分发、不托管**任何相关模型文件、提取模型、打包含其网格/贴图的 `.blend` 或衍生缓存；`characters_disputed/` 与 `characters_local/` 仅存放目录说明文件，本地模型须由使用者自行按当地法律与授权获取并仅限本地学习。

## 二次元模型本地适配补充

- `ClothViewer/scripts/anime_look.py` 与 `ClothViewer/scripts/barefoot_rebuild.py` 提供本地 MMD 模型的二次元材质重建与脱鞋裸足重构能力（裸足重构采用 open3d Screened Poisson 曲面重建，需 `pip install open3d`；仅本地静态渲染学习用，模型本体与 `_work` 渲染产物不入库）。详见 `ClothViewer/README.md` 与 `工作记录.md`。
- 面板「人物」新增两个本地人物包：玛丽·萝丝比基尼（第三个 rigmodels 候选 PRLB）与守岸人泊松裸足版，均支持 5 个动作与全套 re-silk 丝袜方案（预设/袜长/湿润/张力）；守岸人包把静态泊松裸足迁移 MMD 蒙皮权重并接入可动骨架，代码见 `ClothViewer/scripts/marie_bikini_pack.py`、`shorekeeper_pack.py`、`resilk_helper.py`。
- 守岸人丝袜贴合目标由 `barefoot_rebuild.make_stocking_target()` 生成：对高精度裸足做 2 mm 体素下采样 + Screened Poisson + Taubin 整平，得到边长均匀的贴合网格，避免 QEM 减面的长条三角面在黑丝/白丝下形成斜向坑洼；可见裸足保持约 42.9 万顶点不减面。丝袜脚尖连指包边另加 `CV_ToeClear`（仅脚尖顶点组，`OUTSIDE_SURFACE` 0.8 mm），消除泊松重建数值微差导致的趾尖浅穿模。
- 查看器丝袜面板支持 30D/45D 预设与独立「丹尼尔」滑块（5～200D）：插件仅提供 9 个基础材质预设，项目在 `viewer_ui.py` 用 `PRESET_MAP` 把项目预设映射到「基础预设 + 丹尼尔」，并调用插件 `set_denier` 写入共享着色器节点，未修改第三方插件。
- 默认打开为红叶·比基尼（`momiji_alt_rigmodels`）+ 半躺；缺少本地 FBX 时使用 MakeHuman。红叶沿用原装骨架，支持半躺、躺姿及其他三个动作；丝袜最高至大腿，袜尖整体沿脚趾轮廓包裹。玛丽·萝丝原装与泳装从人物列表隐藏，源文件与代码保留；玛丽·萝丝·比基尼仍可选。
- 新增《明日方舟：终末地》两个本地人物包（MMD PMX，适配器 `ClothViewer/scripts/endfield_pack.py`，仅本地学习）：
  - **小刻·泳装（KAY）**：`小刻-ChampagneTide.pmx`，删除 `衣装·绑带凉鞋A/B/C` 保留 4K 赤足；`Kay_Legs` 复制 `素体·腿足` 面片并保留原始 MMD 顶点权重作为丝袜目标；`Kay_Legs_Stockings` 由 re-silk 生成并自动补合脚底开口（约 81 cm²）。
  - **佩丽卡（PELICA）**：`佩丽卡.pmx`，删除入口腔 `口内` 保持闭口；`Pelica_Legs` 复制原 `丝袜` 腿面作丝袜目标、底层材质改为肤色以显示半透明丝袜透肤，`Pelica_Legs_Stockings` 由 re-silk 生成。
  - 终末地渲染适配：`anime_look.py` 增加中文材质名分类（`面/肌/素体` 皮肤、`目` 虹膜、`目白` 眼白、`目HL` 高光、`睫眉` 睫毛、`发/尾` 头发、`发影/目影` 黑色半透明阴影面片），对 Blender 重名材质 `.001` 后缀做基名匹配；默认隐藏材质（PMX alpha=0，如佩丽卡的 `表情` 同面叠加面片）直接删除其面片，避免共面透明层导致主光线跳过真实脸部；两包均支持 5 个动作（`Kay_*` / `Pelica_*`）与全套 re-silk 丝袜方案。
  - re-silk 丝袜壳脚底补合：终末地脚部 PMX 在脚底/趾底留有开放边界，re-silk 壳会继承成开口（黑丝时内壁发黑不明显，白丝或抬脚露脚底时露出裸肤）。`endfield_pack._close_stocking_foot_holes()` 用 `holes_fill` + 有序边界环兜底，沿既有边界顶点补面三角化（不新增顶点、蒙皮权重不变），并加 `CV_BodyClear`（`OUTSIDE_SURFACE` 1 mm）防姿势穿模。
