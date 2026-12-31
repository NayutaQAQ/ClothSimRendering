"""玛丽·萝丝·泳装（Marie Rose swimsuit）人物包：本地 rigmodels 公开预览 OBJ 清洗、20 骨归一化、丝袜与动作重定向。

数据来源（仅本地学习，不入库、不对外分发）：
- `preview_N52BXTN2PKNCKOFUQEOJ9NT5I/`：rigmodels 公开预览 OBJ（34k 比基尼/泳装版，独立的一套身体+脸+双马尾+花朵泳装）。
- 原始坐标系与 `marie_pack` 的 PRLB/WZ 相同：x = 前后（-x 为脸前方），y = 上下（脚底 y = -1.25），z = 左右（+z 为角色左侧）。
  实测 N52 身体与 PRLB 身体在同一 raw 帧里几乎重合（脚底 y=-1.25、头顶 y≈0.92、踝/膝/肩/腕中心差 <0.02 raw），
  因此直接复用 `marie_pack.SKELETON`（PRLB raw 帧）与 `marie_pack.raw_to_blender`，无需跨源相似变换。
- N52 的脸皮肤与头发拓扑与 PRLB 同源但尺度相差约 1.4%：用同拓扑 ICP 得精确相似变换
  PRLB = S_N52_TO_PR * N52 + T_N52_TO_PR（N52 脸皮肤→PRLB 脸最近邻中位残差 8.5e-5 raw ≈ 0.05 mm）。
  N52 自带的 `kas_matuge` 睫毛是无 alpha 的纯黑 JPG（渲染成粗黑条）、自带眼球用 `mar_face_base` 贴图偏暗，
  因此把 PRLB 的睫毛（PNG 带 alpha）、眼球（独立高光虹膜材质）和带 alpha 的发片通过逆相似变换映射到 N52 头部坐标系复用；
  N52 自带的黑蝴蝶结/发带（`mar_ribon_base`）保留并与 PRLB 头发一起组成 `MSwim_Hair`。

对象命名统一以 `MSwim` 开头（不能以 `Marie` 开头，否则会与 `CV_Marie` 的可见性前缀匹配冲突）：
  `MSwim.rig` / `MSwim_Body` / `MSwim_Face` / `MSwim_Eyes` / `MSwim_Lashes` / `MSwim_Hair` / `MSwim_Swimsuit` /
  `MSwim_Legs` / `MSwim_Legs_Stockings`；动作前缀 `MSwim_`（idle/wave/walk/recline/lying）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "BlenderLab" / "scripts"))
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import build_scene as bs  # noqa: E402
import tifa_pack  # noqa: E402
import marie_pack  # noqa: E402

PACK_DIR = ROOT / "ClothViewer" / "characters_disputed" / "marie_rose_rigmodels"
SWIM_DIR = PACK_DIR / "preview_N52BXTN2PKNCKOFUQEOJ9NT5I"
PR_DIR = marie_pack.PR_DIR

COL_NAME = "CV_MSwim"
ARM_NAME = "MSwim.rig"
STOCK_NAME = "MSwim_Legs_Stockings"
ACTION_PREFIX = "MSwim_"

BODY_MAT = "mat_6-ss_body_base.jpg"
FACE_MAT = "mat_12-mar_face_base.jpg"
RIBBON_MATS = ("mat_4-mar_ribon_base.jpg", "mat_7-mar_ribon_base.jpg")
SWIM_MATS = ("mat_11-Kok_Bikini_d.jpg", "mat_0-Kok_str_d.jpg", "mat_9-Kok_ribb_d.jpg")
PR_EYE_MATS = {"_4_eyes_2_1_1"}
PR_LASH_MATS = {"_5_alpha1_1_1_1", "_5_alpha3_1_1_1"}
PR_HAIR_MATS = {"_5_hair2_0_6_1_1", "_5_hair4_0_6_1_1", "_5_hair6_0_6_1_1", "_4_base2_0_6_1_1"}

# 同拓扑 ICP：PRLB = S * N52 + T（N52 脸皮肤/头发 -> PRLB raw 帧）
S_N52_TO_PR = 0.9858006406181706
T_N52_TO_PR = np.array([0.0025117421453993566, 0.034413168151292695, -0.00010304364586963743], dtype=np.float64)

# 丝袜壳相对腿部表面的最小外扩间隙（米）；与 RE_Pose_Refit 的 OUTSIDE_SURFACE offset 一致
STOCK_CLEARANCE_M = 0.0015


def prlb_to_blender(P):
    """PRLB raw -> N52 raw -> Blender（逆相似变换）。"""
    P = np.asarray(P, dtype=np.float64)
    return marie_pack.raw_to_blender((P - T_N52_TO_PR) / S_N52_TO_PR)


def _mat_spec_swim(mat_name, folder, mtl_dict):
    """Return (material_key, material_kwargs) for a source material name (N52 own or PRLB borrowed)."""
    if folder == PR_DIR or mat_name.startswith("_") or mat_name.startswith("Model"):
        return marie_pack._mat_spec_for(folder, mtl_dict, mat_name)
    info = mtl_dict.get(mat_name, {})
    mk = info.get("map_Kd", [None])[0]
    tex = (folder / Path(mk).name) if mk else None
    tex_path = str(tex) if tex and tex.exists() else None
    kd = info.get("Kd", [None])[0]
    kdrgb = [float(x) for x in kd.split()[:3]] if kd and not tex_path else None
    key_path = str(tex.resolve()) if tex_path else f"{mat_name}_{kdrgb}"
    if mat_name == BODY_MAT:
        return ("skin_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.58, spec=0.35, sss=0.05))
    if mat_name == FACE_MAT:
        return ("face_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.55, spec=0.4, sss=0.05))
    if mat_name in RIBBON_MATS:
        return ("ribbon_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.5, spec=0.4, sheen=0.1))
    if mat_name == "mat_11-Kok_Bikini_d.jpg":
        return ("swim_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.55, spec=0.45, sheen=0.2))
    if mat_name in ("mat_0-Kok_str_d.jpg", "mat_9-Kok_ribb_d.jpg"):
        return ("strap_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.5, spec=0.4, sheen=0.15))
    return ("cloth_" + key_path, dict(tex_path=tex_path, kdrgb=kdrgb, alpha=False, rough=0.6, spec=0.35, sheen=0.1))


class _AccumSwim(marie_pack._MeshAccum):
    mat_prefix = "M_MSwim"

    def add_faces(self, V, T, faces_subset, xf, folder, mtl_dict):
        for mat_name, tri in faces_subset:
            vi = [tri[j][0] for j in range(3)]
            ti = [tri[j][1] for j in range(3)]
            P = xf(V[vi])
            UV = [tuple(T[idx]) if 0 <= idx < len(T) else (0.0, 0.0) for idx in ti]
            mkey, mkwargs = _mat_spec_swim(mat_name, folder, mtl_dict)
            self.mkwargs[mkey] = mkwargs
            self.pts.append(P)
            self.uvs.append(UV)
            self.keys.append(mkey)


def _n52_eyeball_vids(faces_n52):
    """Connected components of N52 face mesh: return vertex ids of the two eyeball components."""
    tris = [(t[0][0], t[1][0], t[2][0]) for m, t in faces_n52 if m == FACE_MAT]
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in tris:
        ra, rb, rc = find(a), find(b), find(c)
        if rb != ra:
            parent[rb] = ra
        rc = find(c)
        ra = find(a)
        if rc != ra:
            parent[rc] = ra
    comps = {}
    for t in tris:
        comps.setdefault(find(t[0]), set()).update(t)
    # eyeballs: 181-vert front components inside the eye box (x -0.10..-0.05, y 0.99..1.06, |z| 0.02..0.08)
    eye = set()
    for vs in comps.values():
        if len(vs) < 80 or len(vs) > 300:
            continue
        pts = np.array([N52_V[v] for v in vs])
        if pts[:, 1].min() > 0.99 and pts[:, 1].max() < 1.06 and pts[:, 0].max() < -0.05 and np.abs(pts[:, 2]).min() > 0.015:
            eye |= vs
    return eye


N52_V = None  # set in build_marie_swim_into_scene


def _cap_body_openings(body):
    """Fill open rims that would otherwise show the hollow interior: neck hole, foot soles, fingertips."""
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    boundary = [e for e in bm.edges if len(e.link_faces) == 1]
    adj = {}
    for e in boundary:
        a, b = e.verts[0].index, e.verts[1].index
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen = set()
    loops = []
    for start in adj:
        if start in seen:
            continue
        stack = [start]
        comp = []
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.append(x)
            stack.extend(adj.get(x, []))
        loops.append(comp)
    uv_layer = bm.loops.layers.uv.active
    cap_targets = []
    for comp in loops:
        pts = np.array([bm.verts[i].co[:] for i in comp])
        zmin, zmax = pts[:, 2].min(), pts[:, 2].max()
        xmax = np.abs(pts[:, 0]).max()
        is_neck = zmin > 1.25
        is_foot = zmax < 0.14 and 0.20 < xmax < 0.36
        is_fingertip = xmax > 0.40 and 0.70 < zmin and zmax < 0.90
        if is_neck or is_foot or is_fingertip:
            cap_targets.append((comp, "neck" if is_neck else ("foot" if is_foot else "finger")))
    if not cap_targets:
        bm.free()
        return 0
    # average UV of all cap boundary loops (skin region) for the new faces
    uvs = []
    for comp, _ in cap_targets:
        for i in comp:
            v = bm.verts[i]
            for l in v.link_loops:
                if uv_layer is not None:
                    uvs.append(tuple(l[uv_layer].uv))
    avg_uv = (float(np.mean([u[0] for u in uvs])) if uvs else 0.5, float(np.mean([u[1] for u in uvs])) if uvs else 0.5)
    made = 0
    for comp, kind in cap_targets:
        comp_set = set(comp)
        edges = [e for e in boundary if e.verts[0].index in comp_set and e.verts[1].index in comp_set]
        res = bmesh.ops.holes_fill(bm, edges=edges, sides=0)
        new_faces = [f for f in res.get("faces", []) if f.is_valid]
        for f in new_faces:
            f.material_index = 0
            f.smooth = True
            if uv_layer is not None:
                for l in f.loops:
                    l[uv_layer].uv = avg_uv
            # orient: neck cap faces up, foot sole faces down
            n = f.normal
            if (kind == "neck" and n.z < 0) or (kind != "neck" and n.z > 0):
                f.normal_flip()
            made += 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return made


def make_mswim_legs(body, col):
    legs = tifa_pack._weld_copy(body, "MSwim_Legs", col)
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    # 与 marie_pack 相同的腿部裁剪：腰线以上（raw y>0.231）与横向外扩的手臂/手指全部丢弃
    drop = [v for v in bm.verts if v.co.z > 0.88 or abs(v.co.x) > 0.34]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    # 直接沿用 MSwim_Body 的骨骼权重（_weld_copy 已复制顶点组），保证动作中腿部表面与丝袜目标网格逐顶点重合
    tifa_pack._ensure_rest_pose(bpy.data.objects[ARM_NAME])
    return legs


def make_mswim_stockings(legs, col, preset="BLACK_60D"):
    scene = bpy.context.scene
    bs.ensure_addon()
    arm = bpy.data.objects[ARM_NAME]
    tifa_pack._ensure_rest_pose(arm)
    legs.parent = arm
    legs.matrix_parent_inverse = arm.matrix_world.inverted()
    if legs.modifiers.get("Armature") is None:
        am = legs.modifiers.new("Armature", "ARMATURE")
        am.object = arm
    for o in bpy.data.objects:
        o.select_set(False)
    legs.hide_viewport = False
    legs.hide_render = False
    try:
        legs.hide_set(False)
    except Exception:
        pass
    legs.select_set(True)
    bpy.context.view_layer.objects.active = legs
    st = scene.cyrene_silk
    st.preset = preset
    st.engine_mode = "CYCLES"
    st.auto_weld_seams = True
    st.mitten_toe_wrap = True
    st.auto_pose_refit = True
    st.clear_split_normals = True
    before = set(bpy.data.objects)
    res = bpy.ops.cyrene_silk.apply_oneclick(force_duplicate=True)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if res != {"FINISHED"} or not new:
        raise RuntimeError(f"MSwim stocking apply failed: {res}")
    stock = new[0]
    stock.name = STOCK_NAME
    stock.data.name = STOCK_NAME
    tifa_pack._move_to_collection(stock, col)
    stock.parent = arm
    stock.matrix_parent_inverse = arm.matrix_world.inverted()
    for m in stock.modifiers:
        if m.type == "ARMATURE":
            m.object = arm
    legs.hide_render = True
    try:
        legs.hide_set(True)
    except Exception:
        pass
    for o in bpy.data.objects:
        o.select_set(False)
    stock.select_set(True)
    bpy.context.view_layer.objects.active = stock
    bpy.ops.cyrene_silk.set_length(length_mode="PANTYHOSE")
    scene.cyrene_silk.engine_mode = "CYCLES"
    bpy.ops.cyrene_silk.sync_engine()
    bs.set_group_input(stock, "脚尖加固强度", 0.0)
    bs.add_hoop_strain(stock, gain=0.9)
    bs.ensure_stock_clearance(stock, STOCK_CLEARANCE_M)
    stock.hide_render = False
    try:
        stock.hide_set(False)
    except Exception:
        pass
    stock.select_set(False)
    return stock


def build_marie_swim_into_scene(src_arm, pack_dir=PACK_DIR, col_name=COL_NAME, hide_initial=True):
    global N52_V
    if not (SWIM_DIR / "model.obj").exists():
        raise RuntimeError(f"Marie swimsuit source OBJ missing under {pack_dir}")

    V, T, G_f, M = marie_pack._parse_obj(SWIM_DIR / "model.obj")
    Vp, Tp, Gp_f, Mp = marie_pack._parse_obj(PR_DIR / "model.obj")
    N52_V = V

    col = tifa_pack._collection(col_name)
    arm = marie_pack._build_armature(col, ARM_NAME, marie_pack.SKELETON)
    tifa_pack._ensure_rest_pose(arm)
    xf = marie_pack.raw_to_blender

    def _build(name, faces_subset, folder, mtl, srcV, srcT, xf_fn, weld, weight_kwargs=None, rigid_head=False):
        acc = _AccumSwim()
        acc.add_faces(srcV, srcT, faces_subset, xf_fn, folder, mtl)
        obj = acc.build(name, col, weld=weld)
        if rigid_head:
            marie_pack.bind_head_rigid(obj, arm, col)
        else:
            if weight_kwargs:
                marie_pack.assign_capsule_weights(obj, **weight_kwargs)
            marie_pack.bind_obj(obj, arm, col)
        return obj

    # 1) Body (full skin incl. hands/legs/bare feet with toes) + cap neck/sole/fingertip rims
    body = _build("MSwim_Body", [(m, t) for m, t in G_f if m == BODY_MAT], SWIM_DIR, M, V, T, xf, 0.00008,
                  dict(power=2.8, smooth_iters=10))
    caps = _cap_body_openings(body)
    print("MSWIM body rims capped:", caps, flush=True)

    # 2) Face skin (N52 own face texture; N52 embedded eyeballs excluded and replaced by PRLB glossy eyes)
    eye_vids = _n52_eyeball_vids(G_f)
    face_faces = [(m, t) for m, t in G_f if m == FACE_MAT
                  and not all(t[j][0] in eye_vids for j in range(3))]
    face = _build("MSwim_Face", face_faces, SWIM_DIR, M, V, T, xf, 0.00005, rigid_head=True)

    # 3) Eyes + lashes + hair from PRLB mapped into the N52 head frame (alpha PNG lashes/hair, glossy iris material)
    eyes = _build("MSwim_Eyes", [(m, t) for m, t in Gp_f if m in PR_EYE_MATS], PR_DIR, Mp, Vp, Tp, prlb_to_blender,
                  0.00005, rigid_head=True)
    lashes = _build("MSwim_Lashes", [(m, t) for m, t in Gp_f if m in PR_LASH_MATS], PR_DIR, Mp, Vp, Tp,
                    prlb_to_blender, 0.00005, rigid_head=True)
    # Hair: PRLB alpha hair + N52 black ribbons/bows
    acc_h = _AccumSwim()
    acc_h.add_faces(Vp, Tp, [(m, t) for m, t in Gp_f if m in PR_HAIR_MATS], prlb_to_blender, PR_DIR, Mp)
    acc_h.add_faces(V, T, [(m, t) for m, t in G_f if m in RIBBON_MATS], xf, SWIM_DIR, M)
    hair = acc_h.build("MSwim_Hair", col, weld=0.00006)
    marie_pack.bind_head_rigid(hair, arm, col)

    # 4) Swimsuit (floral monokini with cutouts + straps + lace bow), skinned with pose-clearance
    swimsuit = _build("MSwim_Swimsuit", [(m, t) for m, t in G_f if m in SWIM_MATS], SWIM_DIR, M, V, T, xf, 0.00008,
                      dict(power=2.8, smooth_iters=10))
    import asset_lib
    asset_lib.push_out_of_body(swimsuit, body, offset=0.0045, passes=2, max_push=0.02)
    asset_lib.smooth_weights(swimsuit, iters=4, factor=0.5, prune=4)
    # 细分一级（Catmull-Clark）后再做 OUTSIDE_SURFACE 贴合：N52 泳装网格只有 1948 面（1130 顶点），
    # 粗三角形的边跨过臀部/胸部凸面时弦面会陷进身体约 2~3 mm，导致丝袜（身体外 1.5 mm）与皮肤
    # 从泳装里透出成深色/肉色斑块。细分后新增顶点会被 shrinkwrap 推到身体外 3.5 mm，斑块消失。
    sub = swimsuit.modifiers.new("CV_FitSub", "SUBSURF")
    sub.subdivision_type = "CATMULL_CLARK"
    sub.levels = 1
    sub.render_levels = 1
    sw = swimsuit.modifiers.new("CV_PoseClear", "SHRINKWRAP")
    sw.target = body
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE_SURFACE"
    sw.offset = 0.0035

    # 5) Legs -> re-silk stockings
    legs = make_mswim_legs(body, col)
    marie_pack.bind_obj(legs, arm, col)
    stock = make_mswim_stockings(legs, col)

    # 6) Retarget MakeHuman actions (5 poses)
    actions = tifa_pack.retarget_actions(src_arm, arm, action_names=("idle", "wave", "walk", "recline", "lying"),
                                         prefix=ACTION_PREFIX)
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.get("MSwim_idle")
    if bpy.data.actions.get("MSwim_idle"):
        act = bpy.data.actions["MSwim_idle"]
        if getattr(act, "slots", None):
            arm.animation_data.action_slot = act.slots[0]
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

    print("MSWIM PACK BUILT", {o.name: len(o.data.vertices) for o in (body, face, eyes, lashes, hair, swimsuit, stock)}, flush=True)
    return {
        "arm": arm, "collection": col, "body": body, "face": face, "eyes": eyes, "lashes": lashes, "hair": hair,
        "swimsuit": swimsuit, "legs": legs, "stockings": stock, "actions": actions, "objects": objs,
    }
