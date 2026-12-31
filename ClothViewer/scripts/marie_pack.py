"""玛丽·萝丝（Marie Rose）人物包：本地 OBJ + MTL 清洗、对齐、20 骨归一化、丝袜与动作重定向。

数据来源（仅本地学习，不入库、不对外分发）：
- 身体/脸部/眼睛/双马尾发型/睫毛：rigmodels 公开预览 OBJ（DOA5 比基尼版完整素体拓扑）
  `src_PRLBFSXW0J8U9IR4XWQ1AJQII`（模型页 PRLBFSXW0J8U9IR4XWQ1AJQII）。
- 经典校服（白衬衫、红格百褶裙、鞋靴、袖套/项圈）：rigmodels 公开预览 OBJ
  `src_WZ50DMJFBH9L0UVLVF0V73VH5`（模型页 WZ50DMJFBH9L0UVLVF0V73VH5）。
两套 OBJ 共享完全一致的 DOA5 脸部拓扑，通过相似变换精确对齐：
  P_pr = S_WZ_TO_PR * P_wz + T_WZ_TO_PR （在 13301 个共同顶点上最大残差 6.7e-6 原始单位）。
原始坐标系：x = 前后（-x 为脸前方），y = 上下（脚底 y = -1.25），z = 左右（+z 为角色左侧）。
统一映射到 Blender（角色朝 -Y，+X 为左侧，脚底 Z=0，头顶约 1.47 m）：
  X = z * S_BL, Y = (x - 0.03) * S_BL, Z = (y + 1.25) * S_BL（行列式为正，不镜像）。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "BlenderLab" / "scripts"))
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import build_scene as bs  # noqa: E402
import tifa_pack  # noqa: E402

PACK_DIR = ROOT / "ClothViewer" / "characters_disputed" / "marie_rose_rigmodels"
WZ_DIR = PACK_DIR / "src_WZ50DMJFBH9L0UVLVF0V73VH5"
PR_DIR = PACK_DIR / "src_PRLBFSXW0J8U9IR4XWQ1AJQII"

S_WZ_TO_PR = 1.0332531502159041
T_WZ_TO_PR = np.array([0.05766394655086154, 0.025433231450245675, 1.505093006498072e-09], dtype=np.float64)
S_BL = 1.47 / 2.475  # 脚底 -1.25 到颅顶 1.225 = 2.475 原始单位 -> 1.47 m

COL_NAME = "CV_Marie"
ARM_NAME = "Marie.rig"
STOCK_NAME = "Marie_Legs_Stockings"


def raw_to_blender(P):
    P = np.asarray(P, dtype=np.float64)
    x = P[..., 2] * S_BL
    y = (P[..., 0] - 0.03) * S_BL
    z = (P[..., 1] + 1.25) * S_BL
    return np.stack([x, y, z], axis=-1)


def wz_to_blender(P):
    P = np.asarray(P, dtype=np.float64)
    return raw_to_blender(S_WZ_TO_PR * P + T_WZ_TO_PR)


# 20-bone canonical skeleton measured from PRLB body cross-section rings (raw coordinates)
SKELETON_RAW = [
    ("hips", None, (0.03, 0.08, 0.0), (0.03, 0.20, 0.0)),
    ("spine", "hips", (0.03, 0.20, 0.0), (0.035, 0.33, 0.0)),
    ("chest", "spine", (0.035, 0.33, 0.0), (0.04, 0.49, 0.0)),
    ("upper_chest", "chest", (0.04, 0.49, 0.0), (0.06, 0.85, 0.0)),
    ("neck", "upper_chest", (0.06, 0.85, 0.0), (0.065, 0.95, 0.0)),
    ("head", "neck", (0.065, 0.95, 0.0), (0.04, 1.23, 0.0)),
    ("upperarm_l", "upper_chest", (0.06, 0.785, 0.185), (0.055, 0.54, 0.418)),
    ("lowerarm_l", "upperarm_l", (0.055, 0.54, 0.418), (0.047, 0.312, 0.64)),
    ("hand_l", "lowerarm_l", (0.047, 0.312, 0.64), (0.044, 0.205, 0.75)),
    ("upperarm_r", "upper_chest", (0.06, 0.785, -0.185), (0.055, 0.54, -0.418)),
    ("lowerarm_r", "upperarm_r", (0.055, 0.54, -0.418), (0.047, 0.312, -0.64)),
    ("hand_r", "lowerarm_r", (0.047, 0.312, -0.64), (0.044, 0.205, -0.75)),
    ("thigh_l", "hips", (0.03, 0.06, 0.142), (0.045, -0.53, 0.30)),
    ("calf_l", "thigh_l", (0.045, -0.53, 0.30), (0.04, -1.12, 0.445)),
    ("foot_l", "calf_l", (0.04, -1.12, 0.445), (-0.15, -1.225, 0.49)),
    ("toe_l", "foot_l", (-0.15, -1.225, 0.49), (-0.21, -1.235, 0.50)),
    ("thigh_r", "hips", (0.03, 0.06, -0.142), (0.045, -0.53, -0.30)),
    ("calf_r", "thigh_r", (0.045, -0.53, -0.30), (0.04, -1.12, -0.445)),
    ("foot_r", "calf_r", (0.04, -1.12, -0.445), (-0.15, -1.225, -0.49)),
    ("toe_r", "foot_r", (-0.15, -1.225, -0.49), (-0.21, -1.235, -0.50)),
]
SKELETON = [(n, p, tuple(raw_to_blender(h)), tuple(raw_to_blender(t))) for n, p, h, t in SKELETON_RAW]
BONE_NAMES = [s[0] for s in SKELETON]


# ---------------------------------------------------------------------------
# OBJ / MTL parsing (pure Python; exact per-face material and per-corner UVs)
# ---------------------------------------------------------------------------

def _parse_mtl(path):
    mtls = {}
    cur = None
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("newmtl "):
            cur = s.split(None, 1)[1].strip()
            mtls[cur] = {}
        elif cur and s:
            parts = s.split(None, 1)
            if len(parts) == 2:
                mtls[cur].setdefault(parts[0], []).append(parts[1])
    return mtls


def _parse_obj(path):
    verts, uvs, faces = [], [], []
    cur = "NONE"
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                uvs.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("usemtl "):
                cur = line.split(None, 1)[1].strip()
            elif line.startswith("f "):
                toks = []
                for tok in line.split()[1:]:
                    a = tok.split("/")
                    vi = int(a[0]) - 1
                    ti = int(a[1]) - 1 if len(a) > 1 and a[1] else -1
                    toks.append((vi, ti))
                for k in range(1, len(toks) - 1):
                    faces.append((cur, (toks[0], toks[k], toks[k + 1])))
    return np.array(verts, dtype=np.float64), np.array(uvs, dtype=np.float64), faces, _parse_mtl(Path(path).parent / "model.mtl")


# ---------------------------------------------------------------------------
# Materials & mesh assembly
# ---------------------------------------------------------------------------

def _make_material(key, tex_path=None, kdrgb=None, alpha=False, rough=0.6, spec=0.4, sheen=0.0, sss=0.0,
                   name_prefix="M_Marie"):
    import hashlib
    tag = hashlib.md5(key.encode("utf-8")).hexdigest()[:8]
    prefix = key.split("_", 1)[0]
    base = Path(tex_path).stem[:18] if tex_path else prefix
    base = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in base)
    name = f"{name_prefix}_{base}_{tag}"
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = float(rough)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = float(spec)
    if sheen and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = float(sheen)
        bsdf.inputs["Sheen Roughness"].default_value = 0.5
    if sss and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = float(sss)
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.008
    if tex_path is not None and Path(tex_path).exists():
        img = bpy.data.images.load(str(Path(tex_path).resolve()), check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (-420, 180)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            try:
                mat.surface_render_method = "DITHERED"
            except Exception:
                pass
            mat.use_backface_culling = False
    elif kdrgb is not None:
        bsdf.inputs["Base Color"].default_value = (float(kdrgb[0]), float(kdrgb[1]), float(kdrgb[2]), 1.0)
    return mat


def _mat_spec_for(folder, mtl_dict, mat_name):
    """Return (material_key, material_kwargs) for a source material name."""
    info = mtl_dict.get(mat_name, {})
    mk = info.get("map_Kd", [None])[0]
    tex = (folder / Path(mk).name) if mk else None
    kd = info.get("Kd", [None])[0]
    kdrgb = [float(x) for x in kd.split()[:3]] if kd and not tex else None
    key_path = str(tex.resolve()) if tex and tex.exists() else f"{mat_name}_{kdrgb}"
    # Style tuning by semantic category
    if mat_name.startswith("_5_hair"):
        return ("hair_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=True, rough=0.42, spec=0.55, sheen=0.15))
    if "_base2" in mat_name:
        return ("acc_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.50, spec=0.45))
    if "_alpha" in mat_name:
        return ("lash_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=True, rough=0.55, spec=0.35))
    if "_eyes" in mat_name or mat_name.startswith("Modeleyes"):
        return ("eye_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.22, spec=0.65))
    if "_face" in mat_name or "Modelface" in mat_name:
        return ("face_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.55, spec=0.4, sss=0.05))
    if "_body" in mat_name or "Modelbody" in mat_name:
        return ("skin_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.58, spec=0.35, sss=0.05))
    if "Modelsuit7" in mat_name:
        return ("skirt_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.68, spec=0.3, sheen=0.25))
    if "Modelsuit5" in mat_name or "Modelsuit8" in mat_name:
        return ("shoe_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.42, spec=0.45))
    return ("cloth_" + key_path, dict(tex_path=str(tex) if tex and tex.exists() else None, kdrgb=kdrgb, alpha=False, rough=0.62, spec=0.35, sheen=0.15))


class _MeshAccum:
    def __init__(self):
        self.pts = []       # per kept tri: 3x3 float coords
        self.uvs = []       # per kept tri: 3x2 float uvs
        self.keys = []      # per kept tri: material key
        self.mkwargs = {}   # key -> kwargs

    def add_faces(self, V, T, faces_subset, xf, folder, mtl_dict):
        for mat_name, tri in faces_subset:
            vi = [tri[j][0] for j in range(3)]
            ti = [tri[j][1] for j in range(3)]
            P = xf(V[vi])
            UV = [tuple(T[idx]) if 0 <= idx < len(T) else (0.0, 0.0) for idx in ti]
            mkey, mkwargs = _mat_spec_for(folder, mtl_dict, mat_name)
            self.mkwargs[mkey] = mkwargs
            self.pts.append(P)
            self.uvs.append(UV)
            self.keys.append(mkey)

    def build(self, name, col, weld=0.00008, triangulate_ngons=True):
        P_all = np.array(self.pts, dtype=np.float64).reshape(-1, 3)
        # spatial hash welding (preserves per-corner UVs in face list)
        inv = 1.0 / max(weld, 1e-6)
        grid = {}
        reps = np.empty(len(P_all), dtype=np.int64)
        uniq_pts = []
        for i, p in enumerate(P_all):
            kx, ky, kz = int(math.floor(p[0] * inv)), int(math.floor(p[1] * inv)), int(math.floor(p[2] * inv))
            found = -1
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        bucket = grid.get((kx + dx, ky + dy, kz + dz))
                        if not bucket:
                            continue
                        for j in bucket:
                            q = P_all[j]
                            if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2 < weld * weld:
                                found = reps[j]
                                break
                        if found >= 0:
                            break
                if found >= 0:
                    break
            if found < 0:
                found = len(uniq_pts)
                uniq_pts.append(p.tolist())
                grid.setdefault((kx, ky, kz), []).append(i)
            reps[i] = found

        faces_idx = []
        loop_uv = []
        poly_mat = []
        mat_keys_order = []
        mat_index_map = {}

        ntri = len(self.pts)
        flat_uvs = np.array(self.uvs, dtype=np.float32).reshape(-1, 2)  # (ntri*3, 2)
        for ti in range(ntri):
            i0, i1, i2 = int(reps[3 * ti]), int(reps[3 * ti + 1]), int(reps[3 * ti + 2])
            if i0 == i1 or i1 == i2 or i0 == i2:
                continue
            mk = self.keys[ti]
            if mk not in mat_index_map:
                mat_index_map[mk] = len(mat_keys_order)
                mat_keys_order.append(mk)
            faces_idx.append((i0, i1, i2))
            loop_uv.extend(flat_uvs[3 * ti:3 * ti + 3].ravel().tolist())
            poly_mat.append(mat_index_map[mk])

        me = bpy.data.meshes.new(name)
        me.from_pydata(uniq_pts, [], faces_idx)
        me.update()
        if loop_uv:
            uv_layer = me.uv_layers.new(name="UVMap")
            uv_layer.data.foreach_set("uv", loop_uv)
        for mk in mat_keys_order:
            me.materials.append(_make_material(mk, name_prefix=getattr(self, "mat_prefix", "M_Marie"), **self.mkwargs[mk]))
        if poly_mat:
            me.polygons.foreach_set("material_index", poly_mat)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()

        obj = bpy.data.objects.new(name, me)
        col.objects.link(obj)
        return obj


# ---------------------------------------------------------------------------
# Skeleton, capsule weights, binding
# ---------------------------------------------------------------------------

def _build_armature(col, name=ARM_NAME, skeleton=SKELETON):
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    col.objects.link(arm)
    for o in bpy.data.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = {}
    for bname, parent, head, tail in skeleton:
        eb = data.edit_bones.new(bname)
        eb.head = head
        eb.tail = tail
        if parent:
            eb.parent = ebones[parent]
        ebones[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.select_set(False)
    arm.hide_render = True
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm


def _seg_dist_batch(P, A, B):
    """P: (N,3), A/B: (K,3) segment endpoints -> distances (N,K)."""
    AB = B - A  # (K,3)
    denom = np.maximum((AB * AB).sum(axis=1), 1e-12)[None, :]  # (1,K)
    AP = P[:, None, :] - A[None, :, :]  # (N,K,3)
    t = np.clip((AP * AB[None, :, :]).sum(axis=2) / denom, 0.0, 1.0)
    proj = A[None, :, :] + t[:, :, None] * AB[None, :, :]
    return np.linalg.norm(P[:, None, :] - proj, axis=2)


def assign_capsule_weights(obj, power=3.0, k_near=6, smooth_iters=8, hip_bias=0.0, skeleton=None, bone_names=None):
    """Deterministic capsule-distance bone weights + mesh adjacency smoothing (no bone-heat solver needed).

    Pure function of 3D position before smoothing, so pleat layers 1 mm apart get identical weights.
    """
    skel = skeleton or SKELETON
    bnames = bone_names or [s[0] for s in skel]
    me = obj.data
    nv = len(me.vertices)
    P = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", P)
    P = P.reshape(nv, 3)
    A = np.array([s[2] for s in skel], dtype=np.float64)
    B = np.array([s[3] for s in skel], dtype=np.float64)
    D = _seg_dist_batch(P, A, B)
    nb = len(skel)
    W = np.zeros((nv, nb), dtype=np.float64)
    kn = min(k_near, nb)
    idx = np.argsort(D, axis=1)[:, :kn]
    rows = np.repeat(np.arange(nv), kn)
    cols = idx.ravel()
    dsel = D[rows, cols]
    wsel = 1.0 / np.power(dsel + 0.012, power)
    W[rows, cols] = wsel
    if hip_bias > 0 and "hips" in bnames:
        W[:, bnames.index("hips")] *= float(hip_bias)

    edges = np.array([tuple(e.vertices) for e in me.edges], dtype=np.int64)
    if len(edges) and smooth_iters > 0:
        deg = np.zeros(nv)
        np.add.at(deg, edges[:, 0], 1.0)
        np.add.at(deg, edges[:, 1], 1.0)
        deg[deg == 0] = 1.0
        Wn = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)
        for _ in range(smooth_iters):
            acc = np.zeros_like(Wn)
            np.add.at(acc, edges[:, 0], Wn[edges[:, 1]])
            np.add.at(acc, edges[:, 1], Wn[edges[:, 0]])
            Wn = 0.45 * Wn + 0.55 * (acc / deg[:, None])
        # prune to top 4 bones
        top = np.argsort(-Wn, axis=1)[:, 4:]
        r_all = np.repeat(np.arange(nv), top.shape[1])
        Wn[r_all, top.ravel()] = 0.0
        Wn /= np.maximum(Wn.sum(axis=1, keepdims=True), 1e-12)
        W = Wn
    else:
        W /= np.maximum(W.sum(axis=1, keepdims=True), 1e-12)

    obj.vertex_groups.clear()
    used_cols = np.nonzero(W.max(axis=0) > 1e-4)[0]
    groups = {int(c): obj.vertex_groups.new(name=bnames[int(c)]) for c in used_cols}
    for int_c in used_cols:
        col = int(int_c)
        vg = groups[col]
        wi = W[:, col]
        nz = np.nonzero(wi > 1e-4)[0]
        # group by rounded weight to speed up assignment
        buckets = {}
        for i in nz:
            buckets.setdefault(round(float(wi[i]), 4), []).append(int(i))
        for w_r, vids in buckets.items():
            vg.add(vids, float(w_r), "REPLACE")
    return obj


def bind_obj(obj, arm, col=None):
    if col is not None:
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    if obj.modifiers.get("Armature") is None:
        am = obj.modifiers.new("Armature", "ARMATURE")
        am.object = arm
    obj.hide_render = False
    try:
        obj.hide_set(False)
    except Exception:
        pass
    return obj


def bind_head_rigid(obj, arm, col):
    obj.vertex_groups.clear()
    vg = obj.vertex_groups.new(name="head")
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    return bind_obj(obj, arm, col)


# ---------------------------------------------------------------------------
# Stockings via re-silk-addon
# ---------------------------------------------------------------------------

def make_marie_legs(body, col):
    legs = tifa_pack._weld_copy(body, "Marie_Legs", col)
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    # Cut below hip top; exclude hanging fingers (finger tips reach |X|~0.40, Z~0.82)
    drop = [v for v in bm.verts if v.co.z > 0.88 or abs(v.co.x) > 0.34]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    # 直接沿用 Marie_Body 的骨骼权重（_weld_copy 已复制顶点组），动作中腿部表面与丝袜目标网格逐顶点重合
    tifa_pack._ensure_rest_pose(bpy.data.objects[ARM_NAME])
    # bind after weights assigned
    return legs


def make_marie_stockings(legs, col, preset="BLACK_60D"):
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
        raise RuntimeError(f"Marie stocking apply failed: {res}")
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
    bs.ensure_stock_clearance(stock, 0.0015)
    stock.hide_render = False
    try:
        stock.hide_set(False)
    except Exception:
        pass
    stock.select_set(False)
    return stock


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_marie_into_scene(src_arm, pack_dir=PACK_DIR, col_name=COL_NAME, hide_initial=True):
    if not (WZ_DIR / "model.obj").exists() or not (PR_DIR / "model.obj").exists():
        raise RuntimeError(f"Marie source OBJs missing under {pack_dir}")

    Vw, Tw, Gw_f, Mw = _parse_obj(WZ_DIR / "model.obj")
    Vp, Tp, Gp_f, Mp = _parse_obj(PR_DIR / "model.obj")

    col = tifa_pack._collection(col_name)
    arm = _build_armature(col, ARM_NAME, SKELETON)
    tifa_pack._ensure_rest_pose(arm)

    xf_wz = wz_to_blender
    xf_pr = raw_to_blender

    # 1) Body (full skin incl legs)
    acc = _MeshAccum()
    acc.add_faces(Vp, Tp, [(m, t) for m, t in Gp_f if m == "_4_body_1_0_0"], xf_pr, PR_DIR, Mp)
    body = acc.build("Marie_Body", col, weld=0.00008)
    assign_capsule_weights(body, power=2.8, smooth_iters=10)
    bind_obj(body, arm, col)

    # 2) Face, eyes, lashes
    acc = _MeshAccum()
    acc.add_faces(Vp, Tp, [(m, t) for m, t in Gp_f if m == "_4_face_0_6_1_1"], xf_pr, PR_DIR, Mp)
    face = acc.build("Marie_Face", col, weld=0.00005)
    bind_head_rigid(face, arm, col)

    acc = _MeshAccum()
    acc.add_faces(Vp, Tp, [(m, t) for m, t in Gp_f if m == "_4_eyes_2_1_1"], xf_pr, PR_DIR, Mp)
    eyes = acc.build("Marie_Eyes", col, weld=0.00005)
    bind_head_rigid(eyes, arm, col)

    acc = _MeshAccum()
    lash_faces = [(m, t) for m, t in Gp_f if m in ("_5_alpha1_1_1_1", "_5_alpha3_1_1_1")]
    acc.add_faces(Vp, Tp, lash_faces, xf_pr, PR_DIR, Mp)
    lashes = acc.build("Marie_Lashes", col, weld=0.00005)
    bind_head_rigid(lashes, arm, col)

    # 3) Hair (twin tails + bangs + base + scrunchies)
    acc = _MeshAccum()
    hair_mats = {"_5_hair2_0_6_1_1", "_5_hair4_0_6_1_1", "_5_hair6_0_6_1_1", "_4_base2_0_6_1_1"}
    acc.add_faces(Vp, Tp, [(m, t) for m, t in Gp_f if m in hair_mats], xf_pr, PR_DIR, Mp)
    hair = acc.build("Marie_Hair", col, weld=0.00006)
    bind_head_rigid(hair, arm, col)

    # 4) Top: white blouse (above skirt waistband) + dark sleeves + choker + collar/sleeve trim
    def blouse_keep(t):
        return float(Vw[[c[0] for c in t], 1].mean()) >= 0.335

    def sleeve_choker_keep(t):
        pts = Vw[[c[0] for c in t]]  # WZ raw -> convert to PRLB raw first
        ppr = S_WZ_TO_PR * pts + T_WZ_TO_PR
        ym = float(ppr[:, 1].mean())
        az = float(np.abs(ppr[:, 2]).mean())
        if ym > 0.80:
            return True  # choker
        return 0.22 < ym < 0.75 and az > 0.28  # detached sleeves / wrist cuffs

    def trim_keep(t):
        pts = Vw[[c[0] for c in t]]
        ppr = S_WZ_TO_PR * pts + T_WZ_TO_PR
        ym = float(ppr[:, 1].mean())
        az = float(np.abs(ppr[:, 2]).mean())
        if 0.80 < ym < 0.88 and az < 0.07:
            return True
        return 0.60 < ym < 0.68 and 0.32 < az < 0.42

    top_faces = []
    for m, t in Gw_f:
        if m == "Modelsuit1_Material006" and blouse_keep(t):
            top_faces.append((m, t))
        elif m == "Modelsuit9_Material017" and sleeve_choker_keep(t):
            top_faces.append((m, t))
        elif m == "Modelsuit8_Material016" and trim_keep(t):
            top_faces.append((m, t))
    acc = _MeshAccum()
    acc.add_faces(Vw, Tw, top_faces, xf_wz, WZ_DIR, Mw)
    top = acc.build("Marie_Top", col, weld=0.00008)
    import asset_lib
    assign_capsule_weights(top, power=2.8, smooth_iters=10)
    bind_obj(top, arm, col)
    asset_lib.push_out_of_body(top, body, offset=0.003, passes=2, max_push=0.02)
    asset_lib.smooth_weights(top, iters=4, factor=0.5, prune=4)
    sw = top.modifiers.new("CV_PoseClear", "SHRINKWRAP")
    sw.target = body
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE_SURFACE"
    sw.offset = 0.002

    # 5) Skirt: red plaid pleated skirt -> dedicated cloth garment
    skirt_faces = [(m, t) for m, t in Gw_f if m == "Modelsuit7_Material014"]
    acc = _MeshAccum()
    acc.add_faces(Vw, Tw, skirt_faces, xf_wz, WZ_DIR, Mw)
    skirt = acc.build("Marie_Skirt", col, weld=0.00008)
    bind_obj(skirt, arm, col)
    # rebuild as clean regular quad skirt matching red plaid skirt outer envelope (cloth-sim friendly)
    tifa_pack.build_clean_skirt_from_envelope(
        skirt, body=body, n_theta=72, n_ring=18, pin_width=0.018, margin=0.004,
        skeleton=SKELETON, garment_key="marie_skirt")

    # 6) Shoes (foot-region boots + buckles; leg stocking shells deliberately omitted so re-silk stockings own legs)
    shoe_faces = []
    for m, t in Gw_f:
        if m == "Modelsuit5_Material011" and wz_y_pr(Vw, t) < -0.85:
            shoe_faces.append((m, t))
        elif m == "Modelsuit8_Material016" and wz_y_pr(Vw, t) < -0.90:
            shoe_faces.append((m, t))
    acc = _MeshAccum()
    acc.add_faces(Vw, Tw, shoe_faces, xf_wz, WZ_DIR, Mw)
    shoes = acc.build("Marie_Shoes", col, weld=0.00008)
    assign_capsule_weights(shoes, power=3.0, smooth_iters=6)
    bind_obj(shoes, arm, col)
    asset_lib.push_out_of_body(shoes, body, offset=0.003, passes=2, max_push=0.012)

    # 7) Legs -> re-silk stockings
    legs = make_marie_legs(body, col)
    bind_obj(legs, arm, col)
    stock = make_marie_stockings(legs, col)

    # 8) Retarget MakeHuman actions (5 poses)
    actions = tifa_pack.retarget_actions(src_arm, arm, action_names=("idle", "wave", "walk", "recline", "lying"), prefix="Marie_")
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.get("Marie_idle")
    if bpy.data.actions.get("Marie_idle"):
        act = bpy.data.actions["Marie_idle"]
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

    print("MARIE PACK BUILT", {o.name: len(o.data.vertices) for o in (body, face, hair, top, skirt, shoes, stock)}, flush=True)
    return {
        "arm": arm, "collection": col, "body": body, "face": face, "hair": hair, "top": top,
        "skirt": skirt, "shoes": shoes, "legs": legs, "stockings": stock, "actions": actions, "objects": objs,
    }


def wz_y_pr(Vw_local, t):
    p = Vw_local[[c[0] for c in t]]
    ppr = S_WZ_TO_PR * p + T_WZ_TO_PR
    return float(ppr[:, 1].mean())
