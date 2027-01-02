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

## [2027-01-02] 17:28 +08:00 | build | 守岸人胸口/颈肩/腰部灰褐半透明修复
- 只读分析用户提供的同底模参考工程 `守岸人-MonsoonFinal`：EEVEE + `ShaderToRGB` 三阶卡通自发光，完全不接 alpha 透明；`ZZZ_上身衣纱`（4336 面）替换原 `胸前`（4336 面）并去掉 `Alpha_D` 贴图的 alpha 通道、提亮暗部；独立 `ZZZ_素体·蕾丝内衣` 提供不透明肤色；`HideReplacedBase` 显式隐藏替换/冲突面。
- 顶点量化共面检测定位本地根因：`声痕`（mean alpha 0.003）1948 面与 `胸口` 皮肤 1948 面双向 100% 共面，Cycles 主光线先命中共面透明层并跳过皮肤看到暗处，导致胸口/颈肩/腰部灰褐半透明；`MI_Bangs+`、眼睛高光与局部贴花经核验须保留。
- `ClothViewer/scripts/anime_look.py` 新增 `_delete_coplanar_invisible_overlays()`：自动识别并删除与实体层 1:1 共面的近全透明 overlay 面；`run_final_looks.py` 全量 7 模型 42 视角重渲染零报错，守岸人 6 视角肤色恢复白皙、装饰清晰、背面正常；对比图 `_work/ref_monsoon/sheet_shorekeeper_chest_fix.png`；详见 `records/run-20270102-03.md`。

## [2027-01-02] 19:50 +08:00 | build | 红叶姿势与丝袜收尾并改为默认人物
- 修复预览错位袜壳、半躺/躺姿道具相交及走路膝窝，红叶 270 帧逐帧检查通过；隐藏玛丽·萝丝原装和泳装。详见 records/run-20270102-04.md。
<!-- kb:auto:end -->

## 查询深度

- `quick`：本页 + `index.md`
- `standard`：加读相关领域页、概念页、论文卡
- `deep`：wiki 不足时才读 `raw/` 或外部来源
