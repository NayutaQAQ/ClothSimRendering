---
title: Session Brief
page_type: meta
status: current
created: 2026-04-07
updated: 2026-11-06
---

# Session Brief

## 怎么用

- 会话开始先读本页，再读 `index.md`。
- `quick` 只看本页和路由表；`standard` 加读相关领域页、概念页；`deep` 才下沉到 `raw/`。
- 本页的自动区由 `python scripts/kb.py refresh` 从 `current-status.md` 和 `log.md` 生成，不要手改。

<!-- kb:auto:start -->
## 当前快照

- 建立实时角色衣物与织物外观领域地图、论文卡和综合路线。
- 收录布料动力学、织物外观论文及 UE 官方资料入口，区分文献证据与工程假设。
- 增加针织弹性与拉伸光学来源卡，给出用真实布样校准刚度和透肤近似的思路。
- 转向 Blender 基座：新增丝袜光学耦合、湿润织物、针织纱线级外观、Blender 求解器四张概念页与 5 篇论文卡。
- 克隆并评估 9 个参考项目（re-silk-addon、stocking-tension、Koikatsu-StockingsShader、nedo-blender、nedo、clothcode、Flexora、filament-lab、ComfyUI-Wardrobe-Studio），纠正 ClothWeaver/Weave It 名称混淆。

## 下一步

- 评估 MPFB2 + CC0 动漫目标或 VRoid/VRM 样例模型 + `mmd_fit` 的二次元分支；优先选同 base/rig 配套服装与 Skin Mask 的生态。
- 降低躺/半躺姿态裙摆自折叠重叠与局部拉伸张力（尤其回退 Cloth 自相交）。
- 扩展人物包：伊芙及 3DMigoto/UE 提取模型导入器；保持本地版权模型不入库。
- 排查 walk 动作肩部塌陷与丝袜脚部脱离；补破洞/抽丝与 EEVEE 对照。

## 阻塞项

- 缺少同一丝袜布样在固定曝光、不同底色及多组拉伸条件下的实物参考。

## 最近日志

## [2027-01-01] 04:20 +08:00 | build | 查看器接入玛丽·萝丝比基尼与守岸人泊松裸足
- 新增 `scripts/marie_bikini_pack.py`（候选清单第三个 PRLB_bikini_29k，20 骨、比基尼防穿模、5 动作、re-silk 丝袜）与 `scripts/shorekeeper_pack.py`（泊松裸足 + MMD 权重迁移 + 清 IK + 髋部定位与 MMD 真实父链的动作重定向 + 丝袜目标 0.14 QEM 减面），共抽 `scripts/resilk_helper.py` 与 `scripts/eye_patch.py`。
- 注册 `MBIKINI`/`SHORE` 到 `build_viewer.py`、`viewer_ui.py`、`cloth_cache.py`、`test_viewer.py`；`build_viewer.py` 重建 viewer.blend 228s 零报错；`test_viewer.py` 全通过；13 张多动作/多丝袜方案渲染核对无穿模、裸足平滑五趾分离蓝甲完整；记录负结果与修复见 `records/run-20270101-03.md`。

## [2027-01-01] 14:02 +08:00 | build | 守岸人丝袜下脚踝脚背坑洼修复
- 量化定位：裸足角度起伏 p90 仅 1.15°，但 0.14 QEM 减面后的丝袜目标在脚踝/脚背出现 23–41 mm 长条三角面、角度起伏 p90 达 24.05°，被半透明黑丝高光放大为斜向坑洼。
- `barefoot_rebuild.py` 新增 `make_stocking_target()`（2 mm 体素下采样 + Poisson depth=7 + Taubin 32，26,793 顶点均匀目标），`shorekeeper_pack.py` 改用它并从原 PMX 迁移蒙皮权重；可见裸足 42.9 万顶点不减面，re-silk 壳 26,983 顶点 / 40.8 s。
- 重建 viewer.blend 零报错、`test_viewer.py` 全通过；黑丝/白丝/马油黑与 idle/walk/recline/lying 特写复核斜向褶皱消失，对比图 `ClothViewer/_work/shore_stocking_fix/sheet_before_after.png`；详实复盘见 `records/run-20270101-04.md`。
- 2027-01-01 18:28：守岸人脚部新增 k=4 局部权重混合、脚踝开放环桥接，并关闭撕裂/抽丝材质输入；Blender 全量构建成功，近景残留暗线与受压褶皱如实记录在 `records/run-20270101-05.md`。
- 2027-01-01 19:40：为守岸人丝袜投影目标增加一级 Catmull-Clark 细分。clay 对照显示半躺姿势环形投影台阶明显减少；躺姿残留横褶皱记录在 `records/run-20270101-06.md`。
<!-- kb:auto:end -->

## 查询深度

- `quick`：本页 + `index.md`
- `standard`：加读相关领域页、概念页、论文卡
- `deep`：wiki 不足时才读 `raw/` 或外部来源
