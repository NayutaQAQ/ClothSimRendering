# ClothLab：实时布料与丝袜试验棚

双击 `Open-Studio.cmd` 启动，或用 `D:\UE\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe` 打开 `ClothLab.uproject`，加载 `Content/Studio/L_Studio.umap` 后按 Play。地图可编辑棚景、灯光与站台；进入游戏时加载角色、织物与动态镜头。

| 操作 | 按键 |
|---|---|
| 待机、走、跑、挥手 | `1` / `2` / `3` / `4` |
| 暂停、精调动作时间 | `Space`，暂停后按 `[` / `]` |
| 环绕、拉近拉远、全身与腿部特写、复位 | 方向键、`Z` / `X`、`F`、`R` |
| 裸腿、皮肤材质混合、遮罩外壳、半透明外壳 | `M` 循环 |
| 调丝袜覆盖率和视觉拉伸 | `-` / `=`；`G` 切换人工拉伸，`PageUp` / `PageDown` 调节 |
| 切换裙料、灯光和风 | `J`、`L`、`W` / `S` |
| 关闭/恢复裙摆模拟，显示应变 | `C`、`T` |
| 截屏、隐藏提示 | `F9`、`H` |

裙摆的三套设置分别偏向斜纹、软缎、硬帆布，使用不同弯曲柔度、阻尼与高光；参数未做布样标定。裙摆用 XPBD（Extended Position-Based Dynamics，扩展位置动力学）求解，热图显示约束边的伸长比。丝袜外壳继承人体骨骼姿态；材质拉伸按膝关节弯曲估算，也可手动覆盖。它不是物理张力或实测透光率。

## 复现

以下命令在 `ClothLab` 目录执行。默认使用 `D:/UE/UE_5.8`。需要 PowerShell 7；重制资产、拼图还需要 Python 和 Pillow。

```powershell
& D:/UE/UE_5.8/Engine/Build/BatchFiles/Build.bat ClothLabEditor Win64 Development "-Project=$PWD/ClothLab.uproject" -WaitMutex -NoHotReloadFromIDE
& ./Tools/Run-Lab.ps1 -Mode BuildAssets -Reimport
& ./Tools/Run-Lab.ps1 -Mode Play
& ./Tools/Run-Lab.ps1 -Mode Capture -Height 1440 -Warmup 3
& ./Tools/Run-Lab.ps1 -Mode Benchmark -Height 1080,1440,2160 -Repeats 2 -Seconds 8 -Warmup 4
```

最终证据在 `Evidence/run-20261228-03/`。`quality/1440p` 保留两种姿势下三种丝袜材质的 2560×1440 原图，以及四张棚景图。同一组姿势固定机位和光照；四张棚景改变了不止一个条件，仅作展示。`performance` 保存逐帧数据、日志、各条件汇总和单轮数据。较早的两次资产试跑保留用于定位问题。

基准在 UE 独立游戏模式屏外渲染，DX12、SM6、100% 渲染比例、关闭垂直同步、UE 默认 Epic 质量、关闭 Lumen 全局光照和反射。用同一个走路动作和镜头路径，每个组合预热后测两轮，第二轮交换顺序；不含截图或编辑器开销。`frame_ms` 是实际帧时间；`game_ms`、`render_ms` 和 `gpu_ms` 是引擎计时，不能相加。控制组保留同一件裙摆和网格更新路径，仅关闭求解。

## 资产与限制

- `ArtSource/human.glb`：MakeHuman / MPFB 2 成人模型及动画，取自 vsim 的 `4ff8859e0ca507f6b8bf159e5a7a141c13ef4aaf`。署名和动作来源见 `ArtSource/vsim-CREDITS.md`，走路来自动捕库 CMU Graphics Lab 07-01。清除制作辅助网格后，从皮肤网格截出丝袜外壳。
- `ArtSource/skin_young_caucasian_female.jpg`：MakeHuman System Assets 同 UV 的 CC0（公共领域授权）皮肤贴图，经 `ffunch/vrm-avatar-maker` 的 `1435345c66da752e0e7a3b6cbae2c09bb1766c98` 获取。替代原模型内置的带橙色接缝和网格的紧身服贴图。
- 棚景由 UE 基础几何和三盏矩形灯生成。裙摆没有自碰撞、布料叠层或人体三角面碰撞。胶囊代理体上的测量值不能证明渲染网格不穿模。
