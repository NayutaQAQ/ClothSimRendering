---
title: Wiki Log
page_type: meta
status: current
created: 2026-04-07
updated: 2026-11-06
---

# Wiki Log

> 追加式日志：新条目写在文件末尾，最新内容在最后。

## [2026-04-07] bootstrap | universal compile-knowledge project
- Created a multi-agent wiki-first project scaffold
- Added cross-agent config files for Codex, Claude, Cursor, and Windsurf
- Initialized the raw/wiki/manifest/script layers for a reusable compile-first workflow

## [2026-04-07] optimize | token-efficient workflow and delta tracking
- Added `session-brief.md` generation to reduce session start context cost
- Added `quick / standard / deep` query depth rules across agent config files
- Added `compile_state.csv` plus hash-based delta scripts for incremental rebuild decisions

## [2026-04-07] compile | llm wiki pattern
- Added the original LLM Wiki pattern article as a raw source
- Registered it in `raw_sources.csv`
- Compiled a dedicated concept page summarizing the pattern and its boundaries

## [2026-05-07] cleanup | generic initialization reset
- Removed four unrelated raw sources from `raw/knowledge-architecture/`
- Deleted their derived feature pages and cleared the corresponding manifest/index references
- Reset status and source-tracking pages so the system now starts from a minimal generic baseline

## [2026-11-06] refactor | 模板结构收敛
- 页面类型与目录一一对应：domain / concept / paper / synthesis / strategy / record / operation / meta
- 新增 `evidence_level`、`sources`、`aliases`、`local_evidence` 等受控字段
- 建立 `_templates/` 五个骨架，支持 `kb.py new` 生成页面
- 8 个脚本合并为 `kb.py`，新增 `check / refresh / delta / new` 子命令
- 修复中文 token 估算，预算检查不再失效
- 六份 agent 规则收敛为一份权威规则加五份指针
- 删除 `features/`、`ideas/`、`sources-and-data.md`、`docs/wiki/README.md`

## [2026-11-06] fix | session-brief 最近日志取最新条目
- `recent_log_entries` 改为按条目日期排序，不再依赖日志文件顺序
- `log.md` 恢复追加式排列，最新条目放在末尾

## [2026-11-14] optimize | 知识页纯净性规则
- AGENTS 增加“知识页纯净性”：禁止工作过程、防御性套话和空节填充
- SCHEMA 增加写作约束，明确知识页的“下一步”只写研究缺口
- workflow 写回规则补“压缩不是搬运”和三类删减内容
- 模板去掉“暂无”等诱导填充

## [2026-12-28] research | 实时服装与丝袜外观
- 建立领域地图、论文卡和材料／模拟综合路线，登记论文及官方资料。

## [2026-12-28] 19:53 +08:00 | UE 布料棚景首轮实测
- 登记 MakeHuman 模型、皮肤贴图和两篇针织力学／光学论文；为最终基准建立独立运行记录。
- 记录两次废弃的资产试跑，保留最终三档分辨率、十张画质原图与逐帧数据的入口。

## [2026-12-29] 19:26 +08:00 | research | Blender 基座与丝袜专项调研
- 转向 Blender 5.3 + Python 基座，UE 路线综合归档为历史基线。
- 新增丝袜光学、湿润织物、针织纱线级外观、Blender 求解器四张概念页与 5 篇论文卡。
- 克隆 9 个参考项目到 `refs/`，登记 19 个新来源，输出参考项目评估综合与策略页。

## [2026-12-29] 21:28 +08:00 | run | re-silk-addon × human.glb 首轮实测
- 在 Blender 5.3.1 安装并启用 re-silk-addon，`BlenderLab/` 跑通腿部副本套丝袜与 Cycles 渲染，出六组预设/湿润对照。
- 记录整身网格套用覆盖到脸、CC0 贴图 UV 错位、灯光过曝、walk 动作肩部塌陷与脚部脱离等问题及解法。
- 第二轮优化：修复脚踝断层（移除紧身服壳与手部残留、脚尖加固设 0）；新增腿部粗细张力场 `RE_HoopTension`，大腿更透、小腿脚踝更实。

## [2026-12-30] 19:07 +08:00 | app | ClothViewer 双击应用首版
- 打包便携 Blender 5.3.1（内置 re-silk-addon）+ `viewer.blend`（贴图全打包、内嵌面板脚本）+ 双击启动器。
- 新增半躺翘二郎腿、躺着抬腿露脚底两个静态+微动循环动作与躺椅/垫子道具；接入 MakeHuman-2 CC0 上衣 5 件、发型 4 款。
- 面板支持 9 种丝袜预设、袜长、湿润、腿部张力滑杆、动作/发型/上衣切换、13 个机位、转台与一键渲染；GUI 启动与无头功能测试通过。

## [2026-12-30] 20:21 +08:00 | fix | ClothViewer 姿势/服装/资源修正
- 半躺翘二郎腿：右腿抬高跨过左膝（72 帧左右腿零重叠），手臂改放坐垫上（消除约 8000 个手臂/手部顶点陷入躺椅）；躺姿整体前移 0.5 m，垫/头/枕距墙 0.25–0.48 m。
- 删除 `lace_top`/`ruffle_top`，新增 6 件 MakeHuman CC-BY 浅色上衣（一字肩/系带衬衫/细吊带/罗纹背心/V 领/无袖衬衫）；自动贴合管线（权重扩散 + 静止推离 + 后置 `OUTSIDE_SURFACE` Shrinkwrap）使 9 件上衣关键帧穿入 0–1 点（≤2 mm）。
- 新增概念页《服装贴合、姿态防穿模与跨模型复用》，记录通用解法、丝袜跨模型复用边界、VRoid/MPFB2/动漫目标与版权角色风险。

## [2026-12-30] 21:32 +08:00 | build | NeDO 布料验证、人物包目录与蒂法接入
- 便携 Blender 安装 `nedo_sim` 1.7.0；NeDO 小规模裙装验证 24 帧 6.9 s、0 人体穿入、最多 7 对自相交；传统 Cloth 回退 0.44 s、1 点 2.2 mm 穿入、9 对自相交；强制 NeDO 不可用/异常时自动回退验证通过。
- 建立 `characters_local/` 与 `characters_disputed/` 本地人物目录、`.gitignore`、`CHARACTER_PACKS.md`；接入 BlenderKit 免费蒂法模型：1268 骨混合骨架重映射为 20 骨标准人形，生成 4148 顶点丝袜，重定向 5 个动作，Cycles 图集材质修复白模/面部遮罩。
- viewer 面板新增「人物」切换（默认模特/蒂法），丝袜预设/袜长/湿润/张力/动作/机位继续可用；`test_viewer.py` 与 `test_fallback.py` 通过。

## [2026-12-31] 13:38 +08:00 | build | 布料烘焙缓存面板、蒂法裙摆垂坠自碰撞与玛丽·萝丝接入
- 面板新增「布料烘焙与缓存（人物×服装×动作）」卡片：烘焙当前组合（命中秒开/未烘焙现场 NeDO 优先+回退）、强制重烘、启用缓存开关、删缓存；缓存以标准 `.pc2` 落盘 `ClothViewer/cloth_cache/` 并在切人物/动作时自动套用。
- 裙摆采用外轮廓包络 72×18 规则四边网格、刚性主骨同序 `DIRECT_TARGET` 固定、纯蒙皮起点原位沉降 24 帧、自碰撞 DAT 开而 `JointBodyDAT` 关、75 s NeDO 时间预算熔断、双后端公平指标选优并公开 `quality_gate_passed`。
- 蒂法裙摆 5 动作全 NeDO 烘焙（4 个满分过门，`recline` 入体 603→50 自相交 210 对如实标未全过）；玛丽·萝丝两套 rigmodels 预览 OBJ 配准合并，20 骨 `Marie.rig`、re-silk 丝袜 `Marie_Legs_Stockings`、5 动作方向误差 0.0° 接入第三人物，另有 5 组裙摆缓存。
- `test_viewer.py`、面板按钮操作符矩阵测试与 `validation/test_fallback.py` 全部通过；细节见 `records/run-20261231-01.md`。

## [2026-12-31] 13:58 +08:00 | governance | 同步改造知识库与模版：自助提预算、详实运行记录与外部 raw 哈希策略
- 同时修改 `compileKnowledge-ClothSimRendering` 与 `D:\code\compileKnowledge-模版`（两库 `kb.py`、`kb_lib.py`、`AGENTS.md`、`SCHEMA.md`、`workflow.md`、`_templates/record.md` 同步一致）。
- `kb_lib.py`：默认预算提高（`records` 3000→8000，`concepts` 5000→7000，`log.md` 8000→12000 等），`page_budget` 支持 `int` 或数字字符串 `token_budget`；超预算保持警告不阻断。
- `kb.py`：新增 `budget` 子命令（查询/设置 `token_budget` 与 `budget_reason`/`--reset`）；新增错误校验（`token_budget` 非正整数、`SCHEMA.md` 预算表与 `kb_lib.py` 常量不一致）与警告（运行记录残留模板占位句、预算超限附提预算提示），警告打印上限 30→100；新增 `manifests/raw_distribution_policy.txt` 可选策略（`absent_raw_is_warning` 外部未分发文件缺失仅警告、`verify_existing_raw_sha1` 本地存在文件强制 SHA1 比对，实测篡改文件会被拦截报错、缺失文件给警告、恢复后 0 警告）。
- `AGENTS.md` / `workflow.md` / `SCHEMA.md`：区分「知识页纯净性（不写过程）」与「运行记录详实原则（`records/` 详写过程与负结果）」，写明自助提预算与修改检查脚本的授权和完整性底线；修复了 `SCHEMA.md` 旧预算表（1500/2500）与代码常量（3000/5000）不一致的历史漂移。
- 修复前一条 `log.md` 因 PowerShell 双引号内反引号转义产生的回车/制表符控制字符损坏，改用文件脚本写入保证内容纯净。

## [2026-12-31] 13:53 +08:00 | governance+release | 知识库与模版治理改造、详实复盘与 GitHub 建仓推送
- 同步修改项目知识库与 `D:\code\compileKnowledge-模版` 的 `kb.py`、`kb_lib.py`、`AGENTS.md`、`SCHEMA.md`、`workflow.md` 与记录模板：提高默认预算（`records` 8000、`concepts` 7000 等），新增 `kb.py budget` 命令与 `budget_reason`、`SCHEMA` 预算表一致性错误检查、`token_budget` 正整数错误检查、记录占位句警告、`raw_distribution_policy.txt`（外部未分发 raw 缺失仅警告 + 本地存在文件强制 SHA1 校验）。
- 规则新增「运行记录详实原则」（`records/` 详写过程/参数/失败因果）与「Token 预算与检查脚本调整权限」（可自助提预算、必要改检查脚本但绝不可删完整性校验，改动须记日志）。
- `run-20261231-01` 用新预算命令提至 `token_budget: 30000` 后扩写为约 2.44 万估算 token 的详实工程复盘；修复 `log.md` 历史反引号转义控制字符损坏。
- 新建公开 GitHub 仓库 `https://github.com/NayutaQAQ/ClothSimRendering`（`main` 分支），`.gitignore` 排除版权模型、`.blend`、缓存、外部 PDF 与构建产物；首提交 `aceff6a9` 推送成功并经 GitHub API 远端目录树核验零违规；详见 `records/run-20261231-02.md`。

## [2027-01-01] 01:37 +08:00 | build | 守岸人裸足深度优化：去绑带印与脚底凸起
- 定位旧 `zipper_close` 在 bmesh 重编号后用旧索引做 conform（986 顶点连投 6 次）与贪心桥接扭转导致脚底凸起；记录烘焙误写全部材质黑图、IK 姿态未烘焙掉回绑定姿态、高斯 RBF 偏移超趾半径过冲、Decimate 合并出 31 mm 跨环细边等负结果。
- 新增 `ClothViewer/scripts/barefoot_rebuild.py`（自标定融球融合 + 封闭体素抛光 + 解析截面袖口贴合 + 单材质 Cycles 烘焙与异常/蓝晕修补 + 原趾甲贴合）；`run_shoesoff.py shorekeeper` 以 BelowNormal 跑通 7 视角约 95 s；正常视角无带印、脚底平滑、五趾蓝甲完整。
- 新增概念页《沿绑带预切开皮肤的裸足重建与贴图接续》与运行记录 `records/run-20270101-01.md`；`test_viewer.py` 回归通过。详见运行记录。

## [2027-01-01] 02:43 +08:00 | build | 守岸人裸足改用 Screened Poisson 曲面重建
- 用户复核旧融球版指出脚腕凹凸/脚底不平/脚趾黏连；诊断确认融球叠加场中尺度凸凹与趾缝融合，并记录 2D 投影/耳切/DP 补洞失效（面积 38–45 cm²、长边 44–95 mm）、CC 细分边界卷边、OIDN 灰模假面片、`Image.pixels` sRGB 编码误当线性顶点色等负结果。
- 重写 `ClothViewer/scripts/barefoot_rebuild.py` 为 open3d Screened Poisson 路线：Phong 镶嵌采样（α=0.75、0.7 mm，每侧 116,759 点）→ Poisson depth=10（每侧约 21.4 万顶点，自动跨缝保留五趾）→ Taubin 12 对 + 贴缝加权拉普拉斯 40 轮 → 解析袖口贴合 → 顶点色转移（自适应重心内缩、sRGB→线性、切口 3.8 mm 窄带内点替换与 12 轮平滑）→ 原趾甲外偏 0.35 mm。
- `run_shoesoff.py shorekeeper` 7 视角约 80 s 零报错，肤色 p99 与原始一致（`[255,235,229]`）；更新六联总览 `sheet_shorekeeper_barefoot.png` 与 4 模型对比图；新增 `records/run-20270101-02.md`，重写概念页《沿绑带预切开皮肤的裸足重建与贴图接续》；`test_viewer.py` 通过、`kb.py check` 零警告。

## [2027-01-01] 04:20 +08:00 | build | 查看器接入玛丽·萝丝比基尼与守岸人泊松裸足
- 新增 `scripts/marie_bikini_pack.py`（候选清单第三个 PRLB_bikini_29k，20 骨、比基尼防穿模、5 动作、re-silk 丝袜）与 `scripts/shorekeeper_pack.py`（泊松裸足 + MMD 权重迁移 + 清 IK + 髋部定位与 MMD 真实父链的动作重定向 + 丝袜目标 0.14 QEM 减面），共抽 `scripts/resilk_helper.py` 与 `scripts/eye_patch.py`。
- 注册 `MBIKINI`/`SHORE` 到 `build_viewer.py`、`viewer_ui.py`、`cloth_cache.py`、`test_viewer.py`；`build_viewer.py` 重建 viewer.blend 228s 零报错；`test_viewer.py` 全通过；13 张多动作/多丝袜方案渲染核对无穿模、裸足平滑五趾分离蓝甲完整；记录负结果与修复见 `records/run-20270101-03.md`。

## [2027-01-01] 14:02 +08:00 | build | 守岸人丝袜下脚踝脚背坑洼修复
- 量化定位：裸足角度起伏 p90 仅 1.15°，但 0.14 QEM 减面后的丝袜目标在脚踝/脚背出现 23–41 mm 长条三角面、角度起伏 p90 达 24.05°，被半透明黑丝高光放大为斜向坑洼。
- `barefoot_rebuild.py` 新增 `make_stocking_target()`（2 mm 体素下采样 + Poisson depth=7 + Taubin 32，26,793 顶点均匀目标），`shorekeeper_pack.py` 改用它并从原 PMX 迁移蒙皮权重；可见裸足 42.9 万顶点不减面，re-silk 壳 26,983 顶点 / 40.8 s。
- 重建 viewer.blend 零报错、`test_viewer.py` 全通过；黑丝/白丝/马油黑与 idle/walk/recline/lying 特写复核斜向褶皱消失，对比图 `ClothViewer/_work/shore_stocking_fix/sheet_before_after.png`；详实复盘见 `records/run-20270101-04.md`。
- 2027-01-01 18:28：守岸人脚部新增 k=4 局部权重混合、脚踝开放环桥接，并关闭撕裂/抽丝材质输入；Blender 全量构建成功，近景残留暗线与受压褶皱如实记录在 `records/run-20270101-05.md`。
- 2027-01-01 19:40：为守岸人丝袜投影目标增加一级 Catmull-Clark 细分。clay 对照显示半躺姿势环形投影台阶明显减少；躺姿残留横褶皱记录在 `records/run-20270101-06.md`。

## [2027-01-02] 02:43 +08:00 | build | 查看器丝袜 30D/45D 预设、丹尼尔滑块与默认角色姿势
- 确认插件仅 9 个固定材质预设但支持 5–200D 丹尼尔输入；`viewer_ui.py` 新增 `PRESET_MAP`（黑丝 30/45 映射 `BLACK_60D` 基底、白丝 30/45 映射 `WHITE_15D` 基底）与 `BLACK_30D/BLACK_45D/WHITE_30D/WHITE_45D` 预设，面板加独立「丹尼尔」滑块，调用插件 `set_denier` 并在切预设/湿润/袜长时显式写回（共享材质不自动重置）；渔网自动禁用。
- 默认角色改为玛丽·萝丝·泳装 `MARIE_SWIM`、默认姿势改为半躺 `recline`（同步 `build_viewer.py` 保存状态）。
- 重建 `viewer.blend` 零报错；全量重建后 `SHORE` 脚趾包边因泊松数值微差出现最多约 0.94 mm 浅穿模，新增 `CV_ToeClear`（仅 `CV_ToeBox`，`OUTSIDE_SURFACE` 0.8 mm）并在现存工程补齐；`test_viewer.py` 全通过（含丹尼尔与默认状态断言）；渲染 `_work/denier_check/sheet_denier.png` 与默认状态图确认；复盘见 `records/run-20270102-01.md`。

## [2027-01-02] 04:10 +08:00 | build | 终末地小刻泳装与佩丽卡 PMX 渲染适配并接入查看器
- 格式检查：`终末地小刻泳装.zip`、`终末地佩丽卡.zip` 均为 MMD PMX 2.0 同源终末地底模（小刻 86,826 顶点/777 骨/44 材质，佩丽卡 69,414 顶点/679 骨/15 材质），贴图 4K/2K。
- 渲染适配：`anime_look.py` 补中文材质分类（面/肌/素体皮肤、目/目白/目HL/睫眉眼层、发/尾头发、发影/目影黑色半透明阴影面片）与 `.001` 基名匹配；默认隐藏材质（佩丽卡 alpha=0 `表情` 同面叠加片）改为**删除面片**，修复共面透明层导致主光线跳过真实脸的灰褐脸；佩丽卡删除前凸 `口内` 保持闭口；修复 mmd_tools `mmd_armature` 与 resilk_helper `Armature` 叠加造成双倍蒙皮。
- 丝袜壳：Kay 复制 `素体·腿足`（16,402 顶点、保留原权重）、Pelica 复制 `丝袜` 腿面（1,861 顶点、底层改肤色）作 re-silk 目标；新增 `endfield_pack._close_stocking_foot_holes()` 补合脚底开放边界（Kay 55 环约 81 cm²，Pelica 2 环约 159 cm²；黑丝内壁掩盖、白丝/抬脚露肤的根因），加 `CV_BodyClear` 防姿势穿模。
- 查看器：新增 `endfield_pack.py`（`build_kay_into_scene` / `build_pelica_into_scene`）、`KAY`/`PELICA` 人物枚举、隐藏集合、丝袜/骨架/动作映射、布料缓存映射与两条回归测试；重建 `viewer.blend` 5 分 33 秒零报错（88 张图包），`test_viewer.py` 全通过；小刻/佩丽卡 5 动作与多丝袜预设视觉复核正常，验收图 `_work/endfield_final/sheet_endfield.png`；复盘见 `records/run-20270102-02.md`。

## [2027-01-02] 17:28 +08:00 | build | 守岸人胸口/颈肩/腰部灰褐半透明修复
- 只读分析用户提供的同底模参考工程 `守岸人-MonsoonFinal`：EEVEE + `ShaderToRGB` 三阶卡通自发光，完全不接 alpha 透明；`ZZZ_上身衣纱`（4336 面）替换原 `胸前`（4336 面）并去掉 `Alpha_D` 贴图的 alpha 通道、提亮暗部；独立 `ZZZ_素体·蕾丝内衣` 提供不透明肤色；`HideReplacedBase` 显式隐藏替换/冲突面。
- 顶点量化共面检测定位本地根因：`声痕`（mean alpha 0.003）1948 面与 `胸口` 皮肤 1948 面双向 100% 共面，Cycles 主光线先命中共面透明层并跳过皮肤看到暗处，导致胸口/颈肩/腰部灰褐半透明；`MI_Bangs+`、眼睛高光与局部贴花经核验须保留。
- `ClothViewer/scripts/anime_look.py` 新增 `_delete_coplanar_invisible_overlays()`：自动识别并删除与实体层 1:1 共面的近全透明 overlay 面；`run_final_looks.py` 全量 7 模型 42 视角重渲染零报错，守岸人 6 视角肤色恢复白皙、装饰清晰、背面正常；对比图 `_work/ref_monsoon/sheet_shorekeeper_chest_fix.png`；详见 `records/run-20270102-03.md`。

## [2027-01-02] 19:50 +08:00 | build | 红叶姿势与丝袜收尾并改为默认人物
- 修复预览错位袜壳、半躺/躺姿道具相交及走路膝窝，红叶 270 帧逐帧检查通过；隐藏玛丽·萝丝原装和泳装。详见 records/run-20270102-04.md。
