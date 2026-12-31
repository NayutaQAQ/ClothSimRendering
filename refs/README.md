# 参考项目本地克隆

2026-12-29 为「Blender 基座 + 丝袜专项」调研克隆的参考仓库。均为 `--depth 1` 浅克隆；`Flexora` 额外用 `--filter=blob:limit=1m` 省略大体积媒体。知识库里的来源卡与要点见 `compileKnowledge-ClothSimRendering/docs/wiki/`。

| 目录 | 上游 | commit | 许可 | 用途 |
|---|---|---|---|---|
| `re-silk-addon` | MyRemme/re-silk-addon | `4adc6c0ff205` | GPL-3.0-or-later | Blender 丝袜插件（首选起点）：预设、应变驱动几何节点、Beer-Lambert 透肤、湿润/破洞 |
| `stocking-tension` | 790395245/stocking-tension | `0a288b210479` | 代码 MIT；腿部模型 CC BY 4.0 | 浏览器 Verlet 丝袜：应变→透明度/粗糙度/菲涅尔/透光公式 |
| `Koikatsu-StockingsShader` | Qes001/Koikatsu-StockingsShader | `bae1a957ef76` | 无许可文件（仅阅读） | 光程厚度 + Beer-Lambert 透明度、各向异性高光参数参考 |
| `nedo-blender` | Ni-zav/nedo-blender | `9097170fa7b2` | GPL-3.0-or-later | NeDO 的 Blender 扩展：CPU 神经布料求解、预设、自碰撞 + DAT、撕裂 |
| `nedo` | zhojyu/nedo | `2b79606a0560` | Apache-2.0 | NeDO 官方实现（PyTorch/CUDA）与权重、`render_blender.py` |
| `clothcode` | Aeturnis-Development-Labs-LLC/clothcode | `cf4d9d2ff1ca` | MIT | Blender 5.2 无头布料管线范式：测量门、自动调参、5.2 实测坑 |
| `Flexora` | recode2025/Flexora | `0eeedd6feb40` | 插件 GPL-3.0-or-later；NeDO Apache-2.0 | 基于 NeDO 的撕裂/逐线圈针织/渔网，白丝袜案例 |
| `filament-lab` | guishiw/filament-lab | `b406879e0b7a` | MIT | Three.js 丝袜模拟器：90Hz 弹簧网格、破口梯纹、各向异性着色 |
| `ComfyUI-Wardrobe-Studio` | FencerNodes/ComfyUI-Wardrobe-Studio | `c488b4c99b5c` | MIT | ComfyUI 穿搭/面料色板提示词工具（AI 生图参考） |

未克隆：`Maple498/HiGarment`（约 1.1 GB，仅指针）、`kbzhang0505/UniCond-Garment`（无代码）、`BlenderCN/ClothWeaver`（2018 年旧商业源码，无许可）。
