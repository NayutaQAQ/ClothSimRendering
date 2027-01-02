"""红叶比基尼（DOA Momiji / momiji_alt_rigmodels）人物包接入。

数据来源（仅本地学习，不入库、不对外分发）：
  `characters_disputed/anime_packs/momiji_alt_rigmodels/`（rigmodels.com 免费素材）
  FBX 自带 230 骨人形骨架（228 顶点组蒙皮）与 12 个材质、完整贴图，身高约 1.64 m。

对象命名以 `Momiji` 开头：
  `Momiji.rig / Momiji_Body / Momiji_Legs / Momiji_Legs_Stockings`；动作前缀 `Momiji_`。
复用 `tifa_pack.retarget_actions` 的参数化骨骼映射，把 MakeHuman 的 5 个动作重定向到
红叶自带骨架；丝袜壳由 `resilk_helper.make_stockings` 生成。
"""
from __future__ import annotations

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import tifa_pack  # noqa: E402
import resilk_helper  # noqa: E402

PACK_DIR = ROOT / "ClothViewer" / "characters_disputed" / "anime_packs" / "momiji_alt_rigmodels"
FBX_FILE = PACK_DIR / "5I8ZSCXE73QF17Q6MYTH7YX0C.fbx"

COL_NAME = "CV_Momiji"
ARM_NAME = "Momiji.rig"
BODY_NAME = "Momiji_Body"
LEGS_NAME = "Momiji_Legs"
STOCK_NAME = "Momiji_Legs_Stockings"
ACTION_PREFIX = "Momiji_"

# MakeHuman 源骨 -> 红叶 FBX 骨；顺序与 tifa_pack.ORDER 一致，缺失项（head）自动跳过。
BONE_MAP = {
    "Root": "root hips",
    "spine_01": "spine lower",
    "spine_02": "spine upper",
    "spine_03": "head neck lower",
    "neck_01": "head neck upper",
    # 红叶骨架没有独立头骨：头随 head neck upper 运动
    "upperarm_l": "arm left shoulder 2",
    "lowerarm_l": "arm left elbow",
    "hand_l": "arm left wrist",
    "upperarm_r": "arm right shoulder 2",
    "lowerarm_r": "arm right elbow",
    "hand_r": "arm right wrist",
    "thigh_l": "leg left thigh",
    "calf_l": "leg left knee",
    "foot_l": "leg left ankle",
    "ball_l": "leg left toes",
    "thigh_r": "leg right thigh",
    "calf_r": "leg right knee",
    "foot_r": "leg right ankle",
    "ball_r": "leg right toes",
}
# 辅助父骨（只参与父链位置累积，不单独插关键帧）
EXTRA_PARENTS = {
    "pelvis": "Root",
    "arm left shoulder 1": "spine_02",
    "arm right shoulder 1": "spine_02",
}


def _import_fbx(col):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(FBX_FILE))
    created = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in created if o.type == "MESH"]
    arms = [o for o in created if o.type == "ARMATURE"]
    if not meshes or not arms:
        raise RuntimeError("Momiji FBX 缺少网格或骨架")
    body = max(meshes, key=lambda o: len(o.data.vertices))
    arm = arms[0]
    for o in created:
        if o not in (body, arm):
            bpy.data.objects.remove(o, do_unlink=True)
    body.name = BODY_NAME
    body.data.name = BODY_NAME
    arm.name = ARM_NAME
    arm.data.name = ARM_NAME
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.object = arm
    tifa_pack._move_to_collection(body, col)
    tifa_pack._move_to_collection(arm, col)
    # FBX 导入的头发/睫毛 alpha 材质用 DITHERED 会有明显颗粒，改为混合并避免投暗影
    for mat in body.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        a = bsdf.inputs.get("Alpha")
        if a is not None and a.is_linked:
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
            nt = mat.node_tree
            lp = nt.nodes.new("ShaderNodeLightPath")
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            mx = nt.nodes.new("ShaderNodeMixShader")
            out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            if out is not None:
                for ln in list(out.inputs["Surface"].links):
                    nt.links.remove(ln)
                nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs["Fac"])
                nt.links.new(bsdf.outputs["BSDF"], mx.inputs[1])
                nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
                nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return body, arm


def make_momiji_legs(body, col):
    legs = tifa_pack._weld_copy(body, LEGS_NAME, col)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    drop = [v for v in bm.verts if v.co.z > 0.96 or abs(v.co.x) > 0.36]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) < 3], context="FACES")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    for p in legs.data.polygons:
        p.use_smooth = True
    return legs


def build_momiji_into_scene(src_arm, hide_initial=True):
    col = tifa_pack._collection(COL_NAME)
    body, arm = _import_fbx(col)
    legs = make_momiji_legs(body, col)
    stock = resilk_helper.make_stockings(legs, col, arm, STOCK_NAME)
    actions = tifa_pack.retarget_actions(
        src_arm, arm, prefix=ACTION_PREFIX, bone_map=BONE_MAP,
        order=tifa_pack.ORDER, extra_parents=EXTRA_PARENTS)
    objs = [o for o in col.objects if o.type in ("MESH", "ARMATURE")]
    if hide_initial:
        for o in objs:
            o.hide_render = True
            try:
                o.hide_set(True)
            except Exception:
                pass
        col.hide_render = True
        col.hide_viewport = True
    return {"arm": arm, "collection": col, "body": body, "legs": legs,
            "stockings": stock, "actions": actions, "objects": objs}
