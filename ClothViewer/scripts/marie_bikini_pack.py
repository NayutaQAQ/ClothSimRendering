"""玛丽·萝丝·比基尼（Marie Rose bikini）人物包：第三个 rigmodels 预览模型独立接入。

数据来源（仅本地学习，不入库、不对外分发）：
- `src_PRLBFSXW0J8U9IR4XWQ1AJQII/`（候选清单 `inspect_marie_candidates.py` 中的第三个，
  `PRLB_bikini_29k`）：自带完整素体、脸、虹膜、带 alpha 睫毛、长直双马尾与白色比基尼。
- 与 `marie_pack` 共用同一 raw 坐标帧和 20 骨 `SKELETON`（该骨架即按 PRLB 身体截面测得），
  因此直接复用 `marie_pack.raw_to_blender` / `assign_capsule_weights` / `bind_head_rigid`。
- 不使用 `marie_pack` 的 WZ50 校服部件；比基尼使用自身贴图，并做贴身外扩与 OUTSIDE_SURFACE
  防穿模，使 re-silk 丝袜壳（腿面外 1.5 mm）不会从比基尼里透出。

对象命名以 `MBikini` 开头（与 `Marie` / `MSwim` 前缀互不干扰）：
  `MBikini.rig / MBikini_Body / MBikini_Face / MBikini_Eyes / MBikini_Lashes / MBikini_Hair /
  MBikini_Bikini / MBikini_Legs / MBikini_Legs_Stockings`；动作前缀 `MBikini_`。
"""
from __future__ import annotations

import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import asset_lib  # noqa: E402
import marie_pack  # noqa: E402
import marie_swim_pack  # noqa: E402
import resilk_helper  # noqa: E402
import tifa_pack  # noqa: E402

PACK_DIR = marie_pack.PACK_DIR
PR_DIR = marie_pack.PR_DIR

COL_NAME = "CV_MBikini"
ARM_NAME = "MBikini.rig"
STOCK_NAME = "MBikini_Legs_Stockings"
ACTION_PREFIX = "MBikini_"

BODY_MAT = "_4_body_1_0_0"
FACE_MAT = "_4_face_0_6_1_1"
EYE_MATS = {"_4_eyes_2_1_1"}
LASH_MATS = {"_5_alpha1_1_1_1", "_5_alpha3_1_1_1", "_5_alpha5_1_1_1"}
HAIR_MATS = {"_5_hair2_0_6_1_1", "_5_hair4_0_6_1_1", "_5_hair6_0_6_1_1", "_4_base2_0_6_1_1"}
BIKINI_MAT = "_4_bikini_1_0_0"
STOCK_CLEARANCE_M = 0.0015


def _mat_spec_bikini(folder, mtl_dict, mat_name):
    if mat_name != BIKINI_MAT:
        return marie_pack._mat_spec_for(folder, mtl_dict, mat_name)
    info = mtl_dict.get(mat_name, {})
    mk = info.get("map_Kd", [None])[0]
    tex = (folder / Path(mk).name) if mk else None
    tex_path = str(tex) if tex and tex.exists() else None
    kd = info.get("Kd", [None])[0]
    kdrgb = [float(x) for x in kd.split()[:3]] if kd and not tex_path else None
    key_path = str(tex.resolve()) if tex_path else f"{mat_name}_{kdrgb}"
    return ("bikini_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False,
                                       rough=0.55, spec=0.42, sheen=0.15))


class _AccumBikini(marie_pack._MeshAccum):
    mat_prefix = "M_MBikini"

    def add_faces(self, V, T, faces_subset, xf, folder, mtl_dict):
        for mat_name, tri in faces_subset:
            vi = [tri[j][0] for j in range(3)]
            ti = [tri[j][1] for j in range(3)]
            P = xf(V[vi])
            UV = [tuple(T[idx]) if 0 <= idx < len(T) else (0.0, 0.0) for idx in ti]
            mkey, mkwargs = _mat_spec_bikini(folder, mtl_dict, mat_name)
            self.mkwargs[mkey] = mkwargs
            self.pts.append(P)
            self.uvs.append(UV)
            self.keys.append(mkey)


def make_mbikini_legs(body, col):
    """Lower-body target for re-silk: below waist, excluding outstretched arms/hands."""
    legs = tifa_pack._weld_copy(body, "MBikini_Legs", col)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    drop = [v for v in bm.verts if v.co.z > 0.88 or abs(v.co.x) > 0.34]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    tifa_pack._ensure_rest_pose(bpy.data.objects[ARM_NAME])
    return legs


def _shape_leg_weights(obj, arm):
    """Localize knee flexion and anchor the waist to the pelvis in rest space."""
    def ramp(x):
        t = min(1., max(0., x))
        return t * t * (3 - 2 * t)

    for v in obj.data.vertices:
        x, y, z = v.co
        if not 0.22 < z < 0.94 or abs(x) > 0.34:
            continue
        side = "l" if x > 0 else "r"
        thigh, calf = "thigh_" + side, "calf_" + side
        bone = arm.data.bones[thigh]
        # Measure along the splayed leg, not along the global vertical.
        up = (bone.head_local - bone.tail_local).normalized()
        above_knee = (v.co - bone.tail_local).dot(up)
        knee = ramp((above_knee + 0.085) / 0.17)
        # Leave the rear of the pelvis more firmly attached to the trunk.
        hip = ramp((z - bone.head_local.z + 0.10 + 0.30 * y) / 0.16)
        hip = 1 - (1 - hip) * ramp(abs(x) / 0.055)
        target = {calf: 1 - knee, thigh: knee * (1 - hip), "hips": knee * hip}
        mix = ramp((z - 0.22) / 0.09) * ramp((0.94 - z) / 0.095)
        groups = obj.vertex_groups
        old = {groups[g.group].name: g.weight for g in v.groups}
        for name in old.keys() | target.keys():
            w = (1 - mix) * old.get(name, 0.) + mix * target.get(name, 0.)
            if w > 1e-5:
                group = groups.get(name) or groups.new(name=name)
                group.add([v.index], w, "REPLACE")
            elif name in old:
                groups[name].remove([v.index])


def _finish_leg_surfaces(body, stock):
    # Keep the refit target at rest-mesh resolution. Subdividing it too
    # would shrink the projected shell a second time around the flexed hip.
    for obj in (body, stock):
        surface = obj.modifiers.new("CV_PosedSurface", "SUBSURF")
        surface.levels = surface.render_levels = 1
        surface.use_limit_surface = False


def lift_lying_pose_clear_of_mat(action):
    """The corrected pelvis rests at 15 mm; the mat top is at 65 mm.

    The hips local Y channel translates along world Z. Offset the entire
    curve so the original breathing motion and tangents are preserved.
    """
    clearance = 0.050
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    if fc.data_path != 'pose.bones["hips"].location' or fc.array_index != 1:
                        continue
                    for key in fc.keyframe_points:
                        key.co.y += clearance
                        key.handle_left.y += clearance
                        key.handle_right.y += clearance
    action.update_tag()


def build_mbikini_into_scene(src_arm, pack_dir=PACK_DIR, col_name=COL_NAME, hide_initial=True):
    if not (PR_DIR / "model.obj").exists():
        raise RuntimeError(f"Marie bikini source OBJ missing under {pack_dir}")

    V, T, G_f, M = marie_pack._parse_obj(PR_DIR / "model.obj")
    col = tifa_pack._collection(col_name)
    arm = marie_pack._build_armature(col, ARM_NAME, marie_pack.SKELETON)
    tifa_pack._ensure_rest_pose(arm)
    xf = marie_pack.raw_to_blender

    def _build(name, faces_subset, weight_kwargs=None, rigid_head=False, weld=0.00006):
        acc = _AccumBikini()
        acc.add_faces(V, T, faces_subset, xf, PR_DIR, M)
        obj = acc.build(name, col, weld=weld)
        if rigid_head:
            marie_pack.bind_head_rigid(obj, arm, col)
        else:
            if weight_kwargs:
                marie_pack.assign_capsule_weights(obj, **weight_kwargs)
            marie_pack.bind_obj(obj, arm, col)
        return obj

    body = _build("MBikini_Body", [(m, t) for m, t in G_f if m == BODY_MAT],
                  dict(power=2.8, smooth_iters=10), weld=0.00008)
    caps = marie_swim_pack._cap_body_openings(body)
    face = _build("MBikini_Face", [(m, t) for m, t in G_f if m == FACE_MAT], rigid_head=True, weld=0.00005)
    eyes = _build("MBikini_Eyes", [(m, t) for m, t in G_f if m in EYE_MATS], rigid_head=True, weld=0.00005)
    lashes = _build("MBikini_Lashes", [(m, t) for m, t in G_f if m in LASH_MATS], rigid_head=True, weld=0.00005)
    hair = _build("MBikini_Hair", [(m, t) for m, t in G_f if m in HAIR_MATS], rigid_head=True, weld=0.00006)

    bikini = _build("MBikini_Bikini", [(m, t) for m, t in G_f if m == BIKINI_MAT],
                    dict(power=2.8, smooth_iters=10), weld=0.00008)
    asset_lib.push_out_of_body(bikini, body, offset=0.0035, passes=2, max_push=0.015)
    asset_lib.smooth_weights(bikini, iters=4, factor=0.5, prune=4)
    for obj in (body, bikini):
        _shape_leg_weights(obj, arm)
    sw = bikini.modifiers.new("CV_PoseClear", "SHRINKWRAP")
    sw.target = body
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE_SURFACE"
    sw.offset = 0.0025

    legs = make_mbikini_legs(body, col)
    marie_pack.bind_obj(legs, arm, col)
    stock = resilk_helper.make_stockings(legs, col, arm, STOCK_NAME,
                                         clearance=STOCK_CLEARANCE_M)
    _finish_leg_surfaces(body, stock)

    actions = tifa_pack.retarget_actions(src_arm, arm, action_names=("idle", "wave", "walk", "recline", "lying"),
                                         prefix=ACTION_PREFIX, preserve_leg_twist=True)
    lying_action = bpy.data.actions.get(ACTION_PREFIX + "lying")
    if lying_action:
        lift_lying_pose_clear_of_mat(lying_action)
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.get("MBikini_idle")
    if bpy.data.actions.get("MBikini_idle") and getattr(bpy.data.actions["MBikini_idle"], "slots", None):
        arm.animation_data.action_slot = bpy.data.actions["MBikini_idle"].slots[0]
    bpy.context.scene.frame_set(1)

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

    print("MBIKINI PACK BUILT", {"rims_capped": caps,
                                 "verts": {o.name: len(o.data.vertices) for o in
                                           (body, face, eyes, lashes, hair, bikini, stock)}}, flush=True)
    return {
        "arm": arm, "collection": col, "body": body, "face": face, "eyes": eyes,
        "lashes": lashes, "hair": hair, "bikini": bikini, "legs": legs,
        "stockings": stock, "actions": actions, "objects": objs,
    }
