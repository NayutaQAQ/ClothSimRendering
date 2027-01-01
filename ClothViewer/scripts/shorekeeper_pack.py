"""守岸人（Shorekeeper）裸足人物包：PMX + 泊松重建裸足 + MMD 权重迁移 + 5 动作 + re-silk 丝袜。

数据来源（仅本地学习，不入库、不对外分发）：
- `ClothViewer/_work/mmd_dl/shorekeeper/鸣潮_守岸人1.09(双层裙子).pmx`（含 tex/ 贴图）
- `characters_disputed/anime_packs/shorekeeper/hide_sandals_clean.json`：隐藏 76 个凉鞋连通块
- 裸足重建：`scripts/barefoot_rebuild.py`（Phong 采样 + open3d Screened Poisson + 贴缝加权整平
  + 解析袖口贴合 + sRGB→线性顶点色 + 原趾甲投影贴合），与离线渲染 `run_shoesoff.py shorekeeper` 同源。

与查看器的衔接：
- 导入 PMX 后按 `anime_look` 重建 Cycles 二次元材质，并前移 MI_Eye / hi / hi2 眼层（避免共面 z-fight）；
- 在网格副本上执行裸足重建，得到 `Shore_FootClean`（裸足）与 `Shore_FootNails`（蓝紫趾甲）；
- 从原始 PMX 的 MMD 顶点组按最近点/反距离权重迁移到主体、裸足、趾甲、眼层，保留完整 MMD 骨骼层级
  （裙摆、飘带、头发辅助骨自动跟随）；
- 清除 MMD IK 约束后，把 MakeHuman 的 5 个动作以「旋转增量」重定向到 20 根核心 MMD 骨：
  腿部映射到实际驱动腿部皮肤的 D 链（`足D/ひざD/足首D/足先EX`），躯干根节点映射到 `センター`；
- 由主体 `腿` 面 + 2 mm 均匀重采样裸足合并出 `Shore_Legs`，用 re-silk 生成 `Shore_Legs_Stockings`
  （避免 QEM 减面的长条三角面在黑丝下形成斜向坑洼）。

对象统一以 `Shore` 开头；骨架对象名 `Shore.rig`，动作前缀 `Shore_`。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

ROOT = Path(__file__).resolve().parents[2]
CV = ROOT / "ClothViewer"
sys.path.insert(0, str(CV / "scripts"))
import anime_look  # noqa: E402
import barefoot_rebuild  # noqa: E402
import eye_patch  # noqa: E402
import resilk_helper  # noqa: E402
import tifa_pack  # noqa: E402

PACK_DIR = CV / "characters_disputed" / "anime_packs" / "shorekeeper"
PMX_PATH = CV / "_work" / "mmd_dl" / "shorekeeper" / "鸣潮_守岸人1.09(双层裙子).pmx"
HIDE_SPEC = PACK_DIR / "hide_sandals_clean.json"

COL_NAME = "CV_Shore"
ARM_NAME = "Shore.rig"
STOCK_NAME = "Shore_Legs_Stockings"
ACTION_PREFIX = "Shore_"
JOIN_Z = 0.205
STOCK_CLEARANCE_M = 0.0015

EYE_EXTRACT = {"MI_Eye": -0.0014, "MI_Eye hi": -0.0020, "MI_Eye hi2": -0.0022}

# MakeHuman core bone -> MMD core bone (腿部使用真正带权重的 D 链, 根节点用センター以同时带动上下半身)
SHORE_BONE_MAP = {
    "Root": "センター",
    "spine_01": "上半身", "spine_02": "上半身3", "spine_03": "上半身2",
    "neck_01": "首", "head": "頭",
    "upperarm_l": "腕.L", "lowerarm_l": "ひじ.L", "hand_l": "手首.L",
    "upperarm_r": "腕.R", "lowerarm_r": "ひじ.R", "hand_r": "手首.R",
    "thigh_l": "足D.L", "calf_l": "ひざD.L", "foot_l": "足首D.L", "ball_l": "足先EX.L",
    "thigh_r": "足D.R", "calf_r": "ひざD.R", "foot_r": "足首D.R", "ball_r": "足先EX.R",
}
ORDER = tifa_pack.ORDER


_WEIGHT_CACHE = {}


def _transfer_weights(raw_obj, raw_pos, target, arm, k=1, exact_distance=0.0, blend_ankles=False):
    """Transfer original MMD weights by nearest / IDW source vertices.

    When ``exact_distance`` is positive, vertices that coincide with an original
    source vertex keep the exact k=1 weights; only newly sampled geometry uses
    the requested IDW neighborhood. This preserves the original lower-leg
    weights while reducing nearest-vertex sampling noise on the resampled feet.
    """
    key = raw_obj.as_pointer()
    cached = _WEIGHT_CACHE.get(key)
    if cached is None:
        bone_names = set(arm.data.bones.keys())
        vg_names = {g.index: g.name for g in raw_obj.vertex_groups}
        raw_weights = []
        for v in raw_obj.data.vertices:
            ws = [(vg_names[g.group], float(g.weight)) for g in v.groups
                  if g.weight > 1e-4 and g.group in vg_names and vg_names[g.group] in bone_names]
            raw_weights.append(ws)
        kd = kdtree.KDTree(len(raw_pos))
        for i, p in enumerate(raw_pos):
            kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
        kd.balance()
        cached = _WEIGHT_CACHE[key] = (raw_weights, kd)
    raw_weights, kd = cached

    pivots = [("ひざD." + side, "足首D." + side, arm.data.bones["足首D." + side].head_local.z)
              for side in ("L", "R")] if blend_ankles else []
    acc = {}
    nvert = len(target.data.vertices)
    for vi, v in enumerate(target.data.vertices):
        p = v.co
        nearest = kd.find((float(p.x), float(p.y), float(p.z)))
        use_k = 1 if exact_distance > 0.0 and nearest[2] <= exact_distance else k
        hits = kd.find_n((float(p.x), float(p.y), float(p.z)), use_k) if use_k > 1 else [nearest]
        vw = {}
        if use_k == 1:
            hit = hits[0]
            if hit[1] is None:
                continue
            for gname, w in raw_weights[hit[1]]:
                vw[gname] = w
        else:
            inv = [(1.0 / (max(float(d), 0.0) + 1e-5) ** 2, int(idx)) for _co, idx, d in hits if idx is not None]
            s = sum(w for w, _ in inv)
            if s <= 0:
                continue
            for w0, idx in inv:
                w = w0 / s
                for gname, gw in raw_weights[idx]:
                    vw[gname] = vw.get(gname, 0.0) + gw * w
        if pivots:
            _blend_ankle(vw, p.z, pivots)
        for gname, w in vw.items():
            if w <= 1e-5:
                continue
            bucket = acc.get(gname)
            if bucket is None:
                bucket = acc[gname] = {}
            bucket[vi] = w
    for gname, bucket in acc.items():
        vg = target.vertex_groups.get(gname) or target.vertex_groups.new(name=gname)
        for vi, w in bucket.items():
            vg.add([vi], float(w), "REPLACE")
    target.parent = arm
    target.matrix_parent_inverse = arm.matrix_world.inverted()
    if target.modifiers.get("Armature") is None:
        mod = target.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    return nvert


def _blend_ankle(weights, z, pivots):
    """Use the same continuous shin/foot blend on both resampled surfaces."""
    for shin, foot, pivot in pivots:
        dz = z - pivot
        if not -0.057 < dz < 0.078:
            continue
        old = weights.get(shin, 0.)
        total = old + weights.get(foot, 0.)
        if not total:
            continue
        # Match the source crossover 8 mm above the pivot and fade back
        # into the original weights before the toes and calf seam.
        t = min(1., max(0., (dz + 0.047) / 0.110))
        fade = min(1., (dz + 0.057) / 0.010, (0.078 - dz) / 0.015)
        w = old + fade * (total * t * t * (3 - 2 * t) - old)
        weights[shin], weights[foot] = w, total - w


def _disable_stocking_damage_artifacts(stock):
    """Keep the clean Shorekeeper preset free of tear/cutout overlays.

    The re-silk preset stores ``撕裂进度`` (tear progress) independently from
    ``破损总强度`` (damage amount). A preset can therefore still draw dark,
    crack-like SDF lines when damage is zero if tear progress remains at its
    default value. The ankle screenshots showed exactly that pattern. Set all
    damage-related controls to their neutral values on this character only.
    """
    for mat in stock.data.materials:
        if mat is None or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "GROUP" or node.name != "Group":
                continue
            neutral = {
                "破损总强度": 0.0,
                "随机战损密度": 0.0,
                "撕裂进度": 0.0,
                "横向残丝量": 0.0,
                "勾丝暗线强度": 0.0,
                "抽丝延伸长度": 0.0,
                "抽丝梯纹透肉": 0.0,
                "破口大小": 0.0,
                "卷边增厚强度": 0.0,
            }
            for name, value in neutral.items():
                socket = node.inputs.get(name)
                if socket is not None:
                    socket.default_value = value
            print("SHORE_STOCKING damage overlays disabled", flush=True)


def _finish_stocking_surface(stock):
    # re-silk duplicates the target's subdivision modifier. The strain
    # driver compares deformed edges to the rest mesh recorded at the top
    # of the stack. Subdividing in between changes the edges being compared
    # and paints false compression spots into sheer materials.
    mods = stock.modifiers
    smooth = mods.get("CV_StockingTargetSmooth")
    if smooth:
        mods.move(mods.find(smooth.name), len(mods) - 1)


def _fit_stocking_foot(stock, foot=None):
    """Finish the joined cuff and closed toe cap in the posed surface stack."""
    refit = stock.modifiers["RE_Pose_Refit"]
    cap = stock.vertex_groups[refit.vertex_group]
    # The original inverted mask keeps the fabric out of the toe gaps.
    # Extend that exclusion at the cuff without modifying the addon's cap.
    exclusions = stock.vertex_groups.new(name="CV_RefitExclusions")
    cuff = stock.vertex_groups.new(name="CV_CalfJoin")
    toe = stock.vertex_groups.new(name="CV_ToeBox")
    for v in stock.data.vertices:
        x, y, z = v.co
        # The resampled foot extends 2 mm past the calf cut. Advance the
        # planar calf rim along its taper so the bridge cannot double back.
        if abs(z - JOIN_Z) < 1e-6:
            v.co.z += 0.007
            v.co.x += (x - np.copysign(0.090, x)) * 0.024
            v.co.y += (y - 0.067) * 0.024 + 0.0005
        w = max(0., min(1., (z - JOIN_Z + 0.047) / 0.032, (JOIN_Z + 0.073 - z) / 0.040))
        if w:
            cuff.add([v.index], w, "REPLACE")
        cap_weight = next((g.weight for g in v.groups if g.group == cap.index), 0.)
        if w or cap_weight:
            exclusions.add([v.index], max(w, cap_weight), "REPLACE")
        t = min(1., (0.015 - y) / 0.035, (0.077 - z) / 0.027)
        if t > 0:
            toe.add([v.index], t, "REPLACE")
    stock.data.update()
    refit.vertex_group = exclusions.name
    refit.invert_vertex_group = True

    def relax(group):
        mod = stock.modifiers.new(group.name + "Smooth", "CORRECTIVE_SMOOTH")
        mod.vertex_group = group.name
        mod.use_only_smooth = True
        mod.smooth_type = "LENGTH_WEIGHTED"
        mod.iterations = 12
        mod.factor = 0.75

    def offset(group, distance):
        mod = stock.modifiers.new(group.name + "Clearance", "DISPLACE")
        mod.vertex_group = group.name
        mod.mid_level = 0.
        mod.strength = distance

    # Relax concave toe folds before offsetting along their normals. On
    # the bridge restore the excluded refit offset first, then fair the rim.
    relax(toe)
    offset(toe, 0.0012)
    offset(cuff, STOCK_CLEARANCE_M + 0.00015)
    relax(cuff)
    # The mitten toe cap is excluded from RE_Pose_Refit (to keep fabric out of
    # the toe gaps), so small Poisson variations in the rebuilt bare foot can
    # leave part of the cap up to ~1 mm inside the visible toes. Push only the
    # toe-box vertices back outside the bare foot; other regions are untouched.
    foot = foot or bpy.data.objects.get("Shore_FootClean")
    if foot is not None:
        clear = stock.modifiers.new("CV_ToeClear", "SHRINKWRAP")
        clear.target = foot
        clear.wrap_method = "NEAREST_SURFACEPOINT"
        clear.wrap_mode = "OUTSIDE_SURFACE"
        clear.offset = 0.0008
        clear.vertex_group = toe.name


def _bridge_stocking_ankle_seams(stock):
    """Bridge the two open ankle rings left by the foot/calf join.

    re-silk can leave separate 15 cm boundary loops where the resampled foot
    meets the original calf. In posed views those open rings expose the dark
    interior as crack-like stripes. Pair the two small loops on each side and
    bridge them; the large 0.9 m cuff loop is deliberately left untouched.
    """
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(stock.data)
    boundary = [e for e in bm.edges if len(e.link_faces) == 1]
    seen = set()
    comps = []
    for first in boundary:
        if first in seen:
            continue
        stack = [first]
        seen.add(first)
        edges = []
        verts = set()
        while stack:
            edge = stack.pop()
            edges.append(edge)
            verts.update(edge.verts)
            for vert in edge.verts:
                for other in vert.link_edges:
                    if other in boundary and other not in seen:
                        seen.add(other)
                        stack.append(other)
        if len(edges) < 8:
            continue
        center = sum((v.co for v in verts), Vector()) / len(verts)
        perimeter = sum(e.calc_length() for e in edges)
        if perimeter < 0.30:
            comps.append((edges, center, perimeter))
    pairs = []
    for sign in (-1, 1):
        side = [c for c in comps if (c[1].x < 0) == (sign < 0)]
        side.sort(key=lambda c: c[1].z)
        if len(side) == 2:
            pairs.append(side)
    bridged = 0
    for a, b in pairs:
        bmesh.ops.bridge_loops(bm, edges=a[0] + b[0])
        bridged += 1
    if bridged:
        bm.to_mesh(stock.data)
        stock.data.update()
    bm.free()
    print(f"SHORE_STOCKING ankle seams bridged={bridged}", flush=True)


def _retarget_shore_actions(src_arm, dst_arm, action_names=("idle", "wave", "walk", "recline", "lying"),
                           prefix=ACTION_PREFIX):
    """Direction-independent rotation-delta retarget (MMD D-chain bones point opposite to MakeHuman legs)."""
    scene = bpy.context.scene
    if dst_arm.animation_data is None:
        dst_arm.animation_data_create()
    created = {}
    mw_dst = dst_arm.matrix_world.copy()
    mw_dst_inv = mw_dst.inverted()
    for aname in action_names:
        act_src = bpy.data.actions.get(aname)
        if act_src is None:
            continue
        f0, f1 = max(1, int(round(act_src.frame_range[0]))), int(round(act_src.frame_range[1]))
        frames = list(range(f0, f1 + 1))
        dst_arm.animation_data.action = None
        src_arm.animation_data.action = act_src
        if getattr(act_src, "slots", None):
            src_arm.animation_data.action_slot = act_src.slots[0]
        mw_src = src_arm.matrix_world.copy()
        hips_rest = 0.5 * (mw_src @ src_arm.data.bones["thigh_l"].head_local
                          + mw_src @ src_arm.data.bones["thigh_r"].head_local)
        samples = {}
        for f in frames:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            s = {}
            for name in ORDER:
                pb = src_arm.pose.bones.get(name)
                if pb is None:
                    continue
                M_pose = mw_src @ pb.matrix
                M_rest = mw_src @ src_arm.data.bones[name].matrix_local
                s[name] = M_pose @ M_rest.inverted()
            hips_cur = 0.5 * (mw_src @ src_arm.pose.bones["thigh_l"].head
                             + mw_src @ src_arm.pose.bones["thigh_r"].head)
            s["_hips_delta"] = hips_cur - hips_rest
            samples[f] = s
        tifa_pack._ensure_rest_pose(dst_arm)
        act = bpy.data.actions.new(prefix + aname)
        dst_arm.animation_data.action = act
        if getattr(act, "slots", None):
            act_slots = act.slots
            slot = act_slots.new(id_type="OBJECT", name=dst_arm.name) if not act_slots else act_slots[0]
            dst_arm.animation_data.action_slot = slot
        b_rest = {}
        rel_rest = {}
        parent_name = {}
        for tname in SHORE_BONE_MAP.values():
            b = dst_arm.data.bones.get(tname)
            if b is None:
                continue
            b_rest[tname] = b.matrix_local.copy()
            if b.parent is not None:
                rel_rest[tname] = b.parent.matrix_local.inverted() @ b.matrix_local
                parent_name[tname] = b.parent.name
        def posed_parent(tname, pose_mats):
            """Parent posed matrix + rest-relative matrix of `tname` up through unmapped MMD bones."""
            b = dst_arm.data.bones[tname]
            chain = []
            while b.parent is not None and b.parent.name not in pose_mats:
                chain.append(b.parent.matrix_local.inverted() @ b.matrix_local)
                b = b.parent
            anc = b.parent.name if b.parent is not None else None
            p_rel = Matrix.Identity(4)
            for r in reversed(chain[1:]):
                p_rel = p_rel @ r
            parent_pose = (pose_mats[anc] @ p_rel) if anc is not None else Matrix.Identity(4)
            r_t = chain[0] if chain else (b.parent.matrix_local.inverted() @ b_rest[tname])
            return parent_pose, r_t

        prev_q = {}
        for f in frames:
            scene.frame_set(f)
            s = samples[f]
            q_root = s["Root"].to_quaternion()
            pose_mats = {}
            for name in ORDER:
                tname = SHORE_BONE_MAP[name]
                if name not in s or tname not in b_rest:
                    continue
                B = b_rest[tname]
                if name == "Root":
                    # 用 MakeHuman 髋部中心位移定位守岸人センター，再施加 Root 全局旋转，
                    # 避免两套骨架根点高度差（~0.94 m）被躺/半躺的大角度旋转放大成漂移。
                    c_target = B.to_translation() + (mw_dst_inv.to_3x3() @ s["_hips_delta"])
                    q_root_arm = (mw_dst_inv.to_quaternion() @ q_root).normalized()
                    A_pose = Matrix.Translation(c_target) @ (q_root_arm @ B.to_quaternion()).to_matrix().to_4x4()
                    M_basis = B.inverted() @ A_pose
                else:
                    # 沿 MMD 实际父链（含腰キャンセル等未映射中间骨）累计上位骨的已摆姿态，
                    # 使腿/手臂在躺、半躺时精确跟随髋部与躯干而不发生整体漂移。
                    parent_pose, r_t = posed_parent(tname, pose_mats)
                    head_arm = (parent_pose @ r_t).to_translation()
                    q_delta = s[name].to_quaternion()
                    A_pose = Matrix.Translation(head_arm) @ (q_delta @ B.to_quaternion()).to_matrix().to_4x4()
                    M_basis = (parent_pose @ r_t).inverted() @ A_pose
                pose_mats[tname] = A_pose
                pb = dst_arm.pose.bones.get(tname)
                loc, q, _scl = M_basis.decompose()
                q.normalize()
                if tname in prev_q and q.dot(prev_q[tname]) < 0:
                    q.negate()
                prev_q[tname] = q.copy()
                pb.rotation_mode = "QUATERNION"
                pb.location = loc
                pb.rotation_quaternion = q
                pb.keyframe_insert(data_path="location", frame=f, group=tname)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=tname)
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "LINEAR"
        except Exception:
            pass
        act.use_fake_user = True
        created[aname] = (act.name, f0, f1)
        print("RETARGET", aname, "->", act.name, f0, f1, flush=True)
    return created


def build_shore_into_scene(src_arm, pack_dir=PACK_DIR, col_name=COL_NAME, hide_initial=True):
    if not PMX_PATH.exists() or not HIDE_SPEC.exists():
        raise RuntimeError(f"Shorekeeper PMX or hide spec missing: {PMX_PATH} / {HIDE_SPEC}")
    if "bl_ext.user_default.mmd_tools" not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mmd_tools")
    before = set(bpy.data.objects)
    bpy.ops.mmd_tools.import_model(filepath=str(PMX_PATH), scale=0.08,
                                   types={"MESH", "ARMATURE", "MORPHS"},
                                   clean_model=True, rename_bones=True)
    bpy.context.view_layer.update()
    new_objs = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new_objs if o.type == "ARMATURE")
    raw = max((o for o in new_objs if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    for o in new_objs:
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    col = tifa_pack._collection(col_name)
    arm.name = ARM_NAME
    arm.data.name = ARM_NAME + "_data"
    tifa_pack._move_to_collection(arm, col)

    anime_look.rebuild_materials(verbose=False)
    eye_objs = [bpy.data.objects.get(n) for n in eye_patch.apply_eye_patch(EYE_EXTRACT, meshes=[raw])]
    eye_objs = [o for o in eye_objs if o is not None]

    # Work copy receives hide-islands + Poisson bare-foot rebuild; raw copy stays for exact MMD weight lookup
    work = raw.copy()
    work.data = raw.data.copy()
    work.name = "Shore_Work"
    bpy.context.scene.collection.objects.link(work)
    eye_patch.hide_islands(str(HIDE_SPEC), meshes=[work])
    t0 = time.time()
    foot_obj, nail_obj = barefoot_rebuild.build_clean_foot(work, str(HIDE_SPEC),
                                                          join_z=JOIN_Z, verbose=True)
    print("SHORE_STEP poisson", round(time.time() - t0, 1), "s", flush=True)
    t0 = time.time()
    foot_obj.name = "Shore_FootClean"
    foot_obj.data.name = "Shore_FootClean"
    nail_obj.name = "Shore_FootNails"
    nail_obj.data.name = "Shore_FootNails"
    work.name = "Shore_Body"

    dg = bpy.context.evaluated_depsgraph_get()
    raw_eval = bpy.data.meshes.new_from_object(raw.evaluated_get(dg))
    raw_pos = np.array([tuple(raw.matrix_world @ v.co) for v in raw_eval.vertices], dtype=np.float64)
    bpy.data.meshes.remove(raw_eval)

    # Remove MMD IK / look-at constraints so retargeted core bones drive the pose directly
    for pb in arm.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    if arm.animation_data:
        arm.animation_data.action = None

    _transfer_weights(raw, raw_pos, work, arm, k=1)
    _transfer_weights(raw, raw_pos, foot_obj, arm, blend_ankles=True)
    _transfer_weights(raw, raw_pos, nail_obj, arm, k=1)
    for o in eye_objs:
        o.name = "Shore_Eye_" + o.name[len("eyepatch_"):]
        _transfer_weights(raw, raw_pos, o, arm, k=1)
        tifa_pack._move_to_collection(o, col)

    print("SHORE_STEP weights", round(time.time() - t0, 1), "s", flush=True)
    t0 = time.time()
    # Keep raw PMX mesh alive until the stocking target weights are transferred too
    raw.hide_render = True
    try:
        raw.hide_set(True)
    except Exception:
        pass
    for m in list(work.data.materials):
        if m and m.name.startswith("HIDE_ISL_T"):
            pass
    tifa_pack._move_to_collection(work, col)
    tifa_pack._move_to_collection(foot_obj, col)
    tifa_pack._move_to_collection(nail_obj, col)

    # Legs target for re-silk: original lower leg skin + uniformly resampled smooth barefoot.
    # QEM COLLAPSE decimation produced 23-41 mm chords across the ankle/instep that showed up as
    # hard diagonal grooves under sheer black stockings; uniform 2 mm Poisson resampling keeps
    # every edge short and follows the true smooth surface while staying fast for re-silk.
    legs = barefoot_rebuild.make_stocking_target(foot_obj, work, JOIN_Z)
    legs.name = "Shore_Legs"
    legs.data.name = "Shore_Legs"
    tifa_pack._move_to_collection(legs, col)
    # The target combines untouched original calf vertices and newly resampled
    # foot vertices. Keep exact source matches unchanged; use a local 4-neighbor
    # inverse-distance blend only on newly sampled geometry to avoid broad
    # Laplacian smoothing across the MMD ankle-bone transition.
    _transfer_weights(raw, raw_pos, legs, arm, k=4, exact_distance=1e-6, blend_ankles=True)
    # RE_Pose_Refit projects the stocking shell onto this target after posing.
    # The original calf is intentionally kept at its source topology for
    # weighting, but its large triangles create stepped normals when the leg
    # bends. Smooth only the evaluated projection surface (Armature -> Subsurf)
    # so the shell follows a continuous calf without changing the source
    # weights or visible body mesh.
    target_smooth = legs.modifiers.new("CV_StockingTargetSmooth", "SUBSURF")
    target_smooth.subdivision_type = "CATMULL_CLARK"
    target_smooth.levels = 1
    target_smooth.render_levels = 1
    # A single subdivision pass suffices. Limit-surface evaluation on this
    # triangulated foot builds a very large patch table on every scene load.
    target_smooth.use_limit_surface = False
    stock = resilk_helper.make_stockings(legs, col, arm, STOCK_NAME,
                                         clearance=STOCK_CLEARANCE_M)
    _bridge_stocking_ankle_seams(stock)
    _finish_stocking_surface(stock)
    _fit_stocking_foot(stock, foot_obj)
    _disable_stocking_damage_artifacts(stock)
    bpy.data.objects.remove(raw, do_unlink=True)
    print("SHORE_STEP resilk", round(time.time() - t0, 1), "s", flush=True)
    t0 = time.time()

    actions = _retarget_shore_actions(src_arm, arm)
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.get("Shore_idle")
    if bpy.data.actions.get("Shore_idle") and getattr(bpy.data.actions["Shore_idle"], "slots", None):
        arm.animation_data.action_slot = bpy.data.actions["Shore_idle"].slots[0]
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

    print("SHORE PACK BUILT", {o.name: len(o.data.vertices) for o in objs if o.type == "MESH"}, flush=True)
    return {
        "arm": arm, "collection": col, "body": work, "foot": foot_obj, "nails": nail_obj,
        "legs": legs, "stockings": stock, "actions": actions, "objects": objs,
    }
