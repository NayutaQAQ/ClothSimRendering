---
title: 丝袜的应变—厚度—透光—光泽耦合
page_type: concept
domains: [cloth-and-appearance]
aliases: [丝袜材质, stocking optics, sheer hosiery, 透肤, 应变透光, 菲涅尔, Beer-Lambert, 丹尼尔]
evidence_level: literature-synthesis
sources: [src-resilk-addon, src-stocking-tension, src-koikatsu-stockings-shader, src-filament-lab, src-knit-stretch-optics-2026]
status: current
local_evidence: run:run-20261229-01 (verified)
created: 2026-12-29
updated: 2026-12-29
---

# 丝袜的应变—厚度—透光—光泽耦合

## 定义

丝袜外观的主链路：拉伸或视角变化改变光线穿过的纤维光程（光学厚度），进而改变不透明度与颜色吸收、让皮肤底色透出；再叠加掠射角菲涅尔反光、纤维各向异性高光与 sheen。它与普通布料的区别在于贴身、极薄、半透明，应变与光学必须直接耦合。

## 多来源共识

- 三个独立实现都以「厚度/光程」作为透明度主变量，并把掠射视角当作光程变长的来源（见机制公式）。
- 拉伸 → 变薄 → 更透、更亮：stocking-tension 用 `mix(1, 0.30, stretchP)` 降 alpha、降粗糙度并加暖色透射；re-silk-addon 用 `1 − STRETCH·knee_stretch` 降光学深度，Beer-Lambert 路径指数下降使颜色向暖肤偏移。
- 正对视线最透，掠射角更实更暗且带冷色边光：stocking-tension 把菲涅尔边光与透射项加在光照之后的 `totalEmissiveRadiance`，避免被漫反射 BRDF 二次衰减。
- 尼龙/化纤高光：折射率约 1.52–1.53；Koikatsu 用 GGX + 菲涅尔 + Kajiya-Kay 各向异性 + sheen + SH 环境光；re-silk-addon 用 Principled IOR 1.53 + Sheen + 各向异性 + Coat（马油/珠光预设）。
- 多层叠加自动二次吸收：Koikatsu 记录双腿交叠或内层再叠一层会自然变深；re-silk-addon 用 Alpha 混合 + shadow ray 处理。

## 分歧与边界

- 应变来源不同：re-silk-addon 用几何节点按当前面面积与静止面面积之比算 `knee_stretch`，并用主曲率 `kappa_concave` 驱动凹陷堆积与受压褶皱；stocking-tension 用 Verlet 约束伸长；Koikatsu 无应变，只有手动厚度参数与贴图。蒙皮驱动的贴合网格只有几何应变，不是物理张力。
- 厚度→不透明度的函数不同：指数吸收（Koikatsu、re-silk-addon）vs 线性变薄（stocking-tension）；Koikatsu 另加 `Solidness`、`MaxOpacity` 防止轮廓变纯黑。
- 公式均为工程近似：丹尼尔 D 只线性进入光学深度（re-silk-addon 为 `D/24`），未标定到实测透光率或 BRDF；真实丝袜的厚度—透光—高光曲线仍需布样实测（见 [颜色反射估计拉伸](../papers/cloth/knit-stretch-optics-2026.md)）。

## 机制

- 光程与吸收（Koikatsu `StockingsPBR`）：`cosv = max(N·V, GrazingClamp)`；`thickness = ThicknessBase + saturate(pow(1−cosv, EdgePower)·ThicknessGain)`；`T = exp(−Density·thickness)`；`alpha = min(1 − T + OpacityBias, MaxOpacity)`，再 `lerp(alpha, 1, Solidness)` 并乘 Alpha/贴图 alpha。
- 光学深度（re-silk-addon）：`denier_tau = D/24`；`stretch_tau = clamp(1 − STRETCH·knee_stretch, 0.08, 1)`；`tau = denier_tau × zone_tau × stretch_tau × toe_tau`；掠射增厚 `rim = (1−N·V)^2.3`，按底色亮度 0.20–0.55 门控后 `tau *= 1 + rim·boost`。
- 颜色吸收（re-silk-addon）：`C_out = C_in^path_exp`，`path_exp = clamp(1.45·(1−N·V)^1.35·clamp(tau/1.10, 0.40, 2.10) + 1.02 − 0.28·knee, 0.72, 2.85)`。
- 实时近似（stocking-tension）：`thin = 1 − 0.55·strain`；`alpha *= 0.80·mix(1, 0.30, stretchP)·(1 + squeezeN·0.28)`；`roughness −= 0.34·stretchP`、`+= 0.12·squeezeN`；`fres = pow(1 − N·V, 2.6)`；`emissive += rimColor(0.52,0.60,0.80)·fres·0.75·mix(0.35,1,thin) + transColor(0.58,0.31,0.27)·stretch·(1 − 0.55·fres)·0.34·0.80`。

## 可迁移点

- Blender 着色器用 `Facing`/`Geometry.Normal·Incoming` 得到 `(1−N·V)^p`，用命名属性 `knee_stretch`/`kappa_concave` 驱动光学深度与粗糙度；几何节点用 `rest_area` → 面积比 → `Blur Attribute` → `Store Named Attribute` 生成应变。
- 以 Principled BSDF（IOR 1.53、Sheen、Anisotropic、Coat、Alpha）搭建 EEVEE/Cycles 双分支；透明材质需处理阴影射线与排序。
- Blender 5.3.1 实测：re-silk-addon 的 `stocking_h` 按目标网格高度归一化，整身网格直接套 PANTYHOSE（0.96）会覆盖到脸；应先把腿脚复制成独立网格再套用，腿副本保留作 `RE_Pose_Refit` 贴合目标（`run-20261229-01`）。

## 来源

- [re-silk-addon 源码要点](../../../raw/cloth-research/resilk-addon-source.md)
- [stocking-tension 源码要点](../../../raw/cloth-research/stocking-tension-source.md)
- [Koikatsu-StockingsShader 要点](../../../raw/cloth-research/koikatsu-stockings-shader-source.md)
- [filament-lab 要点](../../../raw/cloth-research/filament-lab-source.md)

## 相关页面

- [湿润织物外观](wet-fabric-appearance.md)
- [针织与纱线级外观](yarn-knit-rendering.md)
- [Blender 布料求解器选项](blender-cloth-solvers.md)
- [针织弹性](../papers/cloth/knit-elasticity-2018.md)、[拉伸与颜色反射](../papers/cloth/knit-stretch-optics-2026.md)
