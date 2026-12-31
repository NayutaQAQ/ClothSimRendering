# characters_disputed —— 有版权争议/同人二创人物包

本目录专门存放**存在版权或授权争议**的本地人物包，和 `characters_local/` 分开管理：

- 来自受版权保护游戏/动漫角色的同人模型、游戏提取模型或未明确授权的二创模型（例如蒂法、玛丽·萝丝、伊芙等角色的非官方模型）；
- 仅限你本人在本地学习、研究、渲染测试使用；
- **不得提交到 Git、不得上传网盘/社区、不得分享给他人、不得用于商业用途或公开传播**；
- 使用前请自行确认来源与当地法律；如需公开成果，请改用 `characters_local/` 中的合法授权模型或原创角色。

目录内容默认被 `.gitignore` 忽略，每个人物一个子目录，格式见 `../CHARACTER_PACKS.md`。

```text
characters_disputed/
  tifa_blenderkit/
    manifest.json
    SOURCE.md              # 记录来源 URL、作者、下载日期、许可/争议说明
    source_highres.blend   # 或 model.glb / model.fbx + textures/
  marie_rose_rigmodels/    # 玛丽·萝丝：rigmodels 公开预览 OBJ 两套合并（详见其 SOURCE.md）
    manifest.json
    SOURCE.md
    src_WZ50DMJFBH9L0UVLVF0V73VH5/
    src_PRLBFSXW0J8U9IR4XWQ1AJQII/
```

目前面板「人物」已接入本目录中的 **蒂法**（`tifa_blenderkit`）与 **玛丽·萝丝**（`marie_rose_rigmodels`）。两者的布料烘焙缓存统一存放在 `ClothViewer/cloth_cache/`（`.pc2` 与 `index.json` 仅本地使用，被 `.gitignore` 忽略），不在人物目录里重复保存。

面板「人物」目前已接入本目录中的 **蒂法**、**玛丽·萝丝**（校服/泳装/比基尼三个变体）与 **守岸人（泊松重建裸足版）**。比基尼变体与 `marie_rose_rigmodels` 共用 `SOURCE.md`；守岸人包位于 `anime_packs/shorekeeper/`（含 `SOURCE.md` 与 `manifest.json`，PMX 本体位于 `ClothViewer/_work/mmd_dl/shorekeeper/`，同属本地忽略目录）。所有人物包支持 5 个动作与全套 re-silk 丝袜方案，布料烘焙缓存统一存放在 `ClothViewer/cloth_cache/`。
