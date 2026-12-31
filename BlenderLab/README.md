# BlenderLab：re-silk-addon × human.glb 最小可看场景

Blender 5.3.1 无头脚本：导入 `ClothLab/ArtSource/human.glb`（MakeHuman 虚拟模特），用 `re-silk-addon`（RE 丝袜预设 V2.4.1）套用丝袜预设，搭棚景与三点光，Cycles（OptiX）渲染。

## 目录

- `scripts/build_scene.py`：唯一脚本（导入清理 → 腿部复制 → 套丝袜 → 张力场/参数 → 摆姿势 → 棚景灯光相机 → 渲染/存盘）。
- `out/`：成图（1080×1440 PNG）、`black60d_idle.blend`、每轮 `*_summary.json`（耗时/网格/材质/修改器）、`_final_legs_sheet.jpg` 与 `_final_full_sheet.jpg` 六预设对照拼图。

## 打开工程（GUI）

Blender 5.3 已安装并启用扩展 `cyrene_silk_oneclick`（用户配置 `user_default`）。打开 `out/black60d_idle.blend` 后：
- 选中 `Human_Legs_Stockings`，按 `N` 打开侧栏「RE 丝袜」面板可切换 9 种预设、袜长、丹尼尔、湿润/破洞等；
- 选中 `Human.rig` 可在时间轴切换 `idle` / `wave` 动作；`Human_Legs` 是隐藏的贴合参考素体，勿删；
- `Human_Legs_Stockings` 修改器栈末尾的 `RE_HoopTension` 是腿部粗细张力场（可删除以回到插件原始表现）。

## 复现命令

在 `D:\code\ClothSimRendering` 下执行（`pwsh`）：

```powershell
$bl = 'D:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
& $bl --background --python BlenderLab/scripts/build_scene.py -- --tag black60d_idle --preset BLACK_60D --length PANTYHOSE --pose idle --frame 20 --engine CYCLES --samples 64 --res 1080x1440 --shots full,legs,feet --save-blend
& $bl --background --python BlenderLab/scripts/build_scene.py -- --tag black60d_wet --preset BLACK_60D --pose idle --frame 20 --wet WADE --shots full,legs
```

参数：`--preset`（BLACK_60D / WHITE_15D / WHITE_60D / MATTE_FLESH / FISHNET / PEARL_BLACK / PEARL_FLESH / OIL_BLACK / OIL_FLESH）、`--length`（KNEE / THIGH / PANTYHOSE）、`--pose`（idle / wave / run / walk）、`--frame`、`--wet`（WADE / RAIN / SPLASH 等）、`--denier`、`--shots`（full / legs / legs_side / legs_back / feet / bust）、`--samples`、`--res`、`--hoop-gain`（腿部粗细张力场强度，默认 0.9，0 关闭）、`--toe`（脚尖加固强度，默认 0 关闭脚踝处着色台阶）、`--stretch`（覆盖物理拉伸透肤强度）。

## 两处重点优化（2026-12-29 第二轮）

1. **脚踝断层与脚部**：根因是 `human.glb` 中一块 2392 顶点的紧身服壳（z 0.111–1.446）与身体皮肤重叠，被误当成皮肤保留进腿部副本，它在脚踝 z≈0.11 处戛然而止形成一圈断口；同时 A 姿下垂的双手（z 0.87–1.0）也被裁进腿部副本套上丝袜。修复：只保留 4 类皮肤岛（身体 4170 / 头 3203 / 手 1817×2 / 脚 1224×2）与五官小岛，腿部副本再排除 `|x| > 0.30` 的手；套用后丝袜网格为单一连通体（7,045 顶点，脚踝边界边 0 条，原来 36 条）。另将材质输入「脚尖加固强度」设为 0，去掉脚背/脚踝处粗糙度与高光的着色台阶。
2. **腿部粗细 → 张力 → 透肉**：插件原有 `knee_stretch` 来自面面积应变，静态站姿下几乎为 0，所以整条腿透肉均匀。新增 `add_hoop_strain()`：按左右腿分 z 层用截面平均半径估算周长，归一化成 0（最细的脚踝）到 1（最粗的大腿）的 `hoop_strain` 属性，再用几何节点修改器 `RE_HoopTension` 把它按 `--hoop-gain` 加到 `knee_stretch` 上，驱动插件原有的 `stretch_tau = clamp(1 − STRETCH·knee, 0.08, 1)`、Beer-Lambert 提亮与掠射衰减。实测 `hoop_strain`：脚 0.14 / 脚踝 0.02 / 小腿 0.25 / 膝 0.40 / 大腿 0.84；最终 `knee_stretch`：脚 0.13 / 小腿 0.23 / 大腿 0.76，大腿明显更透更亮，小腿与脚踝更实。

## 其他实测记录与坑（Blender 5.3.1 + human.glb）

- **整身网格直接套连裤袜会把袜口算到脖子**：插件用目标网格 Z 范围归一化 `stocking_h`，`PANTYHOSE` 固定 0.96；必须对腿部副本套用。
- **贴图**：内置 `young_caucasian_female_special_suit` 的脸部/头发 UV 正确，但身体烘焙了深灰紧身服与橙色网格；CC0 皮肤 `skin_young_caucasian_female.jpg` 与身体/腿/手 UV 匹配但头部无头发。脚本按世界坐标混合：`z < 1.40` 用 CC0 皮肤，`z ≥ 1.40` 用内置贴图。
- **灯光曝光**：Area 灯 170/40/220/28 W + 深灰地面/背景，AgX Medium High Contrast；500–700 W 会把脚背过曝成灰白。
- **动作**：`idle`、`wave` 变形正常；`walk` 第 8 帧肩部出现塌陷团块，抬脚帧丝袜脚部与身体脚分离（原因未定位）。
- 插件每次套用会打印 `RE 丝袜: 1 unresolved evaluated foot clearance constraints`。
- **性能**：单次导入+清理+套用约 12–16 s；1080×1440/64 采样单张约 4.5–5.5 s（首次含 GPU 内核编译约 90 s）。
- **许可**：re-silk-addon 为 GPL-3.0-or-later；human.glb 为 MakeHuman/MPFB2 CC0 模型（动作来自 CMU 动捕，见 `ClothLab/ArtSource/vsim-CREDITS.md`）。
