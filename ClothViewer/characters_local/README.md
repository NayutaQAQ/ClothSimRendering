# characters_local —— 本地合法来源人物包

本目录只存放**本地合法来源**的人物模型包，供个人学习使用：

- 你自己购买/拥有且许可允许个人使用、提取或修改的模型；
- 明确标注允许个人学习使用、且不涉及第三方版权争议的原创/CC0/CC-BY 模型；
- 你自己制作或委托制作的人物包。

目录内容默认被 `.gitignore` 忽略：**不要提交到 Git、不要上传、不要对外分享或重新发布**。

每个人物一个子目录，至少包含 `manifest.json`；格式见 `../CHARACTER_PACKS.md`。

```text
characters_local/
  <character_id>/
    manifest.json
    character.blend        # 或 model.glb / model.fbx + textures/
    cloth_cache/           # 可选，布料模拟缓存
    thumb.png              # 可选
```
