---
title: 开发记录状态
page_type: meta
status: current
created: 2026-11-06
updated: 2026-12-31
---

# 开发记录状态

> 本页只写运行与开发侧状态，不进入 `session-brief.md`，也不影响知识侧检索。

## 最近运行

- UE 5.8.4 下已建立 `ClothLab` 实时棚景（历史基线），最终结果及复现入口见 [首轮正式实测](run-20261228-03.md)；初版辅助面与底图问题见 [run-01](run-20261228-01.md) 和 [run-02](run-20261228-02.md)。
- 2026-12-29 项目目标转为「Blender 5.3 + Python 基座、丝袜材质专项」；9 个参考项目克隆在 `D:\code\ClothSimRendering\refs\`，索引见 `refs/README.md`。
- 2026-12-29 已在 Blender 5.3.1 安装 re-silk-addon（扩展 `cyrene_silk_oneclick`），`BlenderLab/` 跑通 human.glb 套丝袜并出六组对照图，见 [re-silk-addon 首轮实测](run-20261229-01.md)。

## 布料与人物包（2026-12-30 晚）

- 便携 Blender 安装 `nedo_sim` 1.7.0（原生 C99 后端）；`scripts/cloth_backends.py` 实现 NeDO 主路径 + 传统 Cloth 自动回退，`validation/run_cloth_validation.py` 与 `test_fallback.py` 验证通过（NeDO 24 帧 6.9 s、0 穿入、7 自相交；Cloth 0.44 s、1 点 2.2 mm、9 自相交；强制回退均成功）。
- 建立 `characters_local/`（合法来源）与 `characters_disputed/`（版权争议）本地目录及 `.gitignore`、`CHARACTER_PACKS.md`；蒂法 BlenderKit 免费模型接入为 20 骨标准人形骨架，生成 `Tifa_Legs_Stockings`，5 个动作重定向，面板「人物」下拉可在默认模特/蒂法间切换。见 [run-20261230-03](run-20261230-03.md)。

## 布料缓存与玛丽·萝丝（2026-12-31）

- 「人物×服装×动作」布料烘焙按钮与磁盘缓存（`ClothViewer/cloth_cache/` 标准 `.pc2` + `index.json`）接入面板；蒂法裙摆 5 动作全部由 NeDO 真实垂坠与自碰撞烘焙（4 个满分过门，`recline` 入体 603→50、自相交 210 对如实标未全过门）；玛丽·萝丝接入第三人物并预烘焙 5 动作裙摆缓存；默认模特亦示范了 `shift_dress` 缓存。全量回归与按钮操作符测试通过，见 [run-20261231-01](run-20261231-01.md)。

## 知识库治理改造与 GitHub 发布（2026-12-31）

- 同步改造了项目知识库与模版库（`D:\code\compileKnowledge-模版`）：提高默认 token 预算、新增 `kb.py budget` 自助预算工具与 `budget_reason`、`SCHEMA` 预算表一致性自动检查、运行记录详实原则与脚本修改权限规则、外部 raw 分发策略与 SHA1 强制校验；两库 `kb.py check` 均 0 错误 0 警告。见 [run-20261231-02](run-20261231-02.md)。
- 将 [run-20261231-01](run-20261231-01.md) 扩写为约 2.44 万估算 token 的完整工作过程与经验教训记录（`token_budget=30000`，由新工具自助设置）。
- 为项目代码与文档建立公开 GitHub 仓库 `https://github.com/NayutaQAQ/ClothSimRendering` 并推送 `main`（`.gitignore` 严格隔离本地版权模型、`.blend`、缓存与外部 PDF，远端树 API 核验零违规）。

## 下一步

- 降低躺/半躺裙摆自折叠重叠与局部张力（尤其传统 Cloth 回退自相交）；研究软装碰撞代理参数。
- 下一批角色：伊芙（UE 提取，UModel/FModel）与玛丽·萝丝（DOA 工具链或本地合法/同人包）；继续完善人物包导入器。
- 评估 MPFB2 + CC0 动漫目标或 VRoid/VRM 样例模型 + `mmd_fit` 的二次元分支；先验证模型许可与配套服装。
- 排查 walk 动作肩部塌陷与丝袜脚部脱离；补破洞/抽丝与 EEVEE 对照。

## 最近优化（2026-12-29）

- 脚踝断层已修：移除紧身服壳与手部残留，丝袜单一连通体、脚踝边界边 0，脚尖加固设 0 消除着色台阶。
- 新增 `RE_HoopTension` 腿部粗细张力场（大腿 0.76 / 小腿 0.23 / 脚 0.13 的 `knee_stretch`），大腿比小腿更透肉。

## ClothViewer 应用（2026-12-30）

- `ClothViewer/` 双击应用首版完成：便携 Blender 5.3.1 + `viewer.blend` + `启动丝袜展示台.bat` + CC0 上衣 5 件/发型 4 款；动作 idle/wave/walk/半躺翘二郎腿/躺着抬腿露脚底（后两者带道具与微动循环）；13 个机位、转台、一键渲染。见 [run-20261230-01](run-20261230-01.md)。
- 第二轮修正完成：半躺右腿抬高（72 帧零重叠）、躺姿整体前移 0.5 m（垫/头/枕距墙 0.25–0.48 m）、删除 `lace_top`/`ruffle_top` 并新增 6 件 CC-BY 浅色上衣；自动贴合管线（权重扩散 + 静止推离 + 后置 `OUTSIDE_SURFACE` Shrinkwrap）使 9 件上衣关键帧穿入 0–1 点（≤2 mm）。见 [run-20261230-02](run-20261230-02.md)。

## 阻塞

- 丝袜光学与物理参数仍无实物标定；半躺/躺姿多碰撞体挤压区的布料自折叠重叠与局部张力控制仍是工程难点。

## 与知识侧的关系

- 知识侧状态写在 `../current-status.md`。
- 本页变化不需要刷新 `session-brief.md`。
- 论文页只通过 `local_evidence: run:<id> (failed|verified)` 引用本目录，不复制结果正文。

## 二次元 MMD 模型适配与脱鞋补脚（2026-12-31 ~ 2027-01-01）

- 本地下载 7 个保留 MMD 模型（散华、今汐、长离、椿、守岸人、折枝、拉毗）的二次元材质与眼部共面叠层修复已完成；MM 模型贴图 alpha 遮罩与眼白背板问题已定位。
- 四模型脱鞋试验完成（拉毗整腿丝袜脚、长离高跟袜壳、今汐蓝袜靴、守岸人拆凉鞋）；守岸人裸足完成新一轮深度清理（自标定融球+体素抛光+单材质烘焙修补），详见 [run-20270101-01](run-20270101-01.md)。静态网格仅限本地离线渲染。
- 守岸人裸足按用户复核意见二次重构：改用 open3d Screened Poisson 曲面重建（Phong 采样定向点云 + 贴缝加权拉普拉斯整平 + 解析袖口 + 顶点色 sRGB→线性与切口 AO 窄带修补 + 原趾甲投影），脚踝/脚底/脚趾均平滑无带印且五趾分离完整，肤色与原始一致，详见 [run-20270101-02](run-20270101-02.md)。
- 查看器接入 `MBIKINI` 与 `SHORE` 后（[run-20270101-03](run-20270101-03.md)），修复了 SHORE 穿黑丝/白丝时脚踝脚背的斜向坑洼：丝袜贴合目标由 QEM 减面改为 2 mm 均匀重采样（体素下采样 + Poisson depth=7 + Taubin 32），角度起伏 p90 从 24.05° 降到 4.60°，可见裸足不减面，详见 [run-20270101-04](run-20270101-04.md)。
- 2027-01-02 查看器面板新增 30D/45D 预设与独立丹尼尔滑块（5～200D，项目层映射到插件基础预设 + `set_denier`，不改插件），默认打开状态改为玛丽·萝丝·泳装 + 半躺；全量重建后为 SHORE 脚趾包边补 `CV_ToeClear` 防浅穿模，详见 [run-20270102-01](run-20270102-01.md)。
