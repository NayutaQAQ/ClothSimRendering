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
<!-- kb:auto:end -->

## 查询深度

- `quick`：本页 + `index.md`
- `standard`：加读相关领域页、概念页、论文卡
- `deep`：wiki 不足时才读 `raw/` 或外部来源
