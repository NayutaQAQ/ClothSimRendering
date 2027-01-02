"""Import the local Tifa pack (high-res BlenderKit source), rebuild a clean humanoid rig,
regenerate re-silk-addon stockings, and retarget the MakeHuman actions onto the clean rig.

Why rebuild the rig: the source model has a 1268-bone Rigify+MMD hybrid whose deform bones
are split across parallel constraint chains. Remapping its weights to a compact 20-bone
humanoid skeleton makes retargeting, stockings, cloth simulation and character switching
predictable and reproducible.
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

PACK_DIR = ROOT / "ClothViewer" / "characters_disputed" / "tifa_blenderkit"
PACK_MANIFEST = PACK_DIR / "manifest.json"
SRC_BLEND = PACK_DIR / "source_highres.blend"
SRC_COLLECTION = "Character Model Tifa LockHeart"

NAME_MAP = {
    "Body.001": "Tifa_Body",
    "Boots": "Tifa_Boots",
    "Gag Eyes.001": "Tifa_Eyes",
    "Gloves": "Tifa_GlovesTop",
    "Gloves.001": "Tifa_GlovesLow",
    "Hair Outfit 00.001": "Tifa_Hair",
    "HairTie": "Tifa_HairTie",
    "L - Earring": "Tifa_Earring",
    "Skirt & Top": "Tifa_SkirtTop",
    "Sleeves": "Tifa_Sleeves",
    "Tears.001": "Tifa_Tears",
    "Tongue (rigged).001": "Tifa_Tongue",
}

# canonical humanoid skeleton: name, parent, head, tail (Tifa rest pose, T-pose, metres)
SKELETON = [
    ("hips", None, (0.0, 0.015, 0.891), (0.0, 0.005, 1.020)),
    ("spine", "hips", (0.0, 0.005, 1.020), (0.0, 0.008, 1.100)),
    ("chest", "spine", (0.0, 0.008, 1.100), (0.0, 0.012, 1.180)),
    ("upper_chest", "chest", (0.0, 0.012, 1.180), (0.0, 0.015, 1.290)),
    ("neck", "upper_chest", (0.0, 0.015, 1.290), (0.0, 0.015, 1.350)),
    ("head", "neck", (0.0, 0.015, 1.350), (0.0, 0.015, 1.500)),
    ("upperarm_l", "upper_chest", (0.100, 0.020, 1.255), (0.322, 0.040, 1.255)),
    ("lowerarm_l", "upperarm_l", (0.322, 0.040, 1.255), (0.526, 0.027, 1.255)),
    ("hand_l", "lowerarm_l", (0.526, 0.027, 1.255), (0.600, 0.027, 1.255)),
    ("upperarm_r", "upper_chest", (-0.100, 0.020, 1.255), (-0.322, 0.040, 1.255)),
    ("lowerarm_r", "upperarm_r", (-0.322, 0.040, 1.255), (-0.526, 0.027, 1.255)),
    ("hand_r", "lowerarm_r", (-0.526, 0.027, 1.255), (-0.600, 0.027, 1.255)),
    ("thigh_l", "hips", (0.082, 0.039, 0.866), (0.082, 0.018, 0.458)),
    ("calf_l", "thigh_l", (0.082, 0.018, 0.458), (0.082, 0.043, 0.057)),
    ("foot_l", "calf_l", (0.082, 0.043, 0.057), (0.082, -0.049, 0.021)),
    ("toe_l", "foot_l", (0.082, -0.049, 0.021), (0.082, -0.148, 0.021)),
    ("thigh_r", "hips", (-0.082, 0.039, 0.866), (-0.082, 0.018, 0.458)),
    ("calf_r", "thigh_r", (-0.082, 0.018, 0.458), (-0.082, 0.043, 0.057)),
    ("foot_r", "calf_r", (-0.082, 0.043, 0.057), (-0.082, -0.049, 0.021)),
    ("toe_r", "foot_r", (-0.082, -0.049, 0.021), (-0.082, -0.148, 0.021)),
]

# MakeHuman bone -> canonical Tifa bone
BONE_MAP = {
    "Root": "hips",
    "spine_01": "spine",
    "spine_02": "chest",
    "spine_03": "upper_chest",
    "neck_01": "neck",
    "head": "head",
    "upperarm_l": "upperarm_l", "lowerarm_l": "lowerarm_l", "hand_l": "hand_l",
    "upperarm_r": "upperarm_r", "lowerarm_r": "lowerarm_r", "hand_r": "hand_r",
    "thigh_l": "thigh_l", "calf_l": "calf_l", "foot_l": "foot_l", "ball_l": "toe_l",
    "thigh_r": "thigh_r", "calf_r": "calf_r", "foot_r": "foot_r", "ball_r": "toe_r",
}
ORDER = [
    "Root", "spine_01", "spine_02", "spine_03", "neck_01", "head",
    "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r",
]


def _collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _move_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _ensure_rest_pose(arm):
    if arm.animation_data:
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def _point_segment_dist(p, a, b):
    ab = b - a
    denom = ab.length_squared
    t = 0.0 if denom < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / denom))
    return (p - (a + ab * t)).length


def _build_canonical_armature(col):
    data = bpy.data.armatures.new("Tifa.rig")
    arm = bpy.data.objects.new("Tifa.rig", data)
    col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = {}
    for name, parent, head, tail in SKELETON:
        eb = data.edit_bones.new(name)
        eb.head = head
        eb.tail = tail
        if parent:
            eb.parent = ebones[parent]
        ebones[name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.select_set(False)
    arm.hide_render = True
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm


def _map_old_bones(old_arm):
    """Map every old bone (Rigify DEF/ORG/MMD cf chains etc.) to the nearest canonical bone segment."""
    segs = [(name, Vector(head), Vector(tail)) for name, _, head, tail in SKELETON]
    mapping = {}
    for b in old_arm.data.bones:
        p = old_arm.matrix_world @ b.head_local
        mapping[b.name] = min(segs, key=lambda s: _point_segment_dist(p, s[1], s[2]))[0]
    return mapping


def _remap_weights(obj, old_to_new):
    """Collapse the source armature's many vertex groups into canonical bone weights."""
    old_groups = {g.index: old_to_new.get(g.name) for g in obj.vertex_groups}
    new_weights = []
    for v in obj.data.vertices:
        acc = {}
        for ge in v.groups:
            can = old_groups.get(ge.group)
            if can and ge.weight > 0.0:
                acc[can] = acc.get(can, 0.0) + ge.weight
        items = sorted(acc.items(), key=lambda x: -x[1])[:4]
        s = sum(w for _, w in items)
        new_weights.append([(n, w / s) for n, w in items] if s > 1e-9 else [])
    obj.vertex_groups.clear()
    groups = {name: obj.vertex_groups.new(name=name) for name, _, _, _ in SKELETON}
    for i, items in enumerate(new_weights):
        for name, w in items:
            groups[name].add([i], float(w), "REPLACE")
    # drop unused groups to keep objects tidy
    used = set()
    for items in new_weights:
        for name, _ in items:
            used.add(name)
    for name, vg in list(groups.items()):
        if name not in used:
            obj.vertex_groups.remove(vg)


def load_highres_source(pack_dir=PACK_DIR, col_name="CV_Tifa"):
    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    src = pack_dir / "source_highres.blend"
    scene = bpy.context.scene
    before_objs = set(bpy.data.objects)
    with bpy.data.libraries.load(str(src), link=False) as (df, dt):
        dt.collections = [SRC_COLLECTION]
    src_col = dt.collections[0]
    scene.collection.children.link(src_col)
    # remove Rigify widget/handle helper meshes
    for o in list(src_col.objects):
        if o.type == "MESH" and ("handle" in o.name.lower() or o.name.startswith("WGT")):
            bpy.data.objects.remove(o, do_unlink=True)
    old_arm = next(o for o in src_col.objects if o.type == "ARMATURE")
    old_to_new = _map_old_bones(old_arm)
    col = _collection(col_name)
    meshes = []
    for o in list(src_col.objects):
        if o.type != "MESH":
            continue
        new_name = NAME_MAP.get(o.name, o.name)
        o.name = new_name
        o.data.name = new_name
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        _remap_weights(o, old_to_new)
        _move_to_collection(o, col)
        o.hide_render = False
        try:
            o.hide_set(False)
        except Exception:
            pass
        meshes.append(o)
    # remove old armature and collection
    bpy.data.objects.remove(old_arm, do_unlink=True)
    for o in list(src_col.objects):
        src_col.objects.unlink(o)
    bpy.data.collections.remove(src_col)
    # build clean armature and bind meshes
    arm = _build_canonical_armature(col)
    for o in meshes:
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        o.parent = arm
        o.matrix_parent_inverse = arm.matrix_world.inverted()
    return arm, manifest, col, meshes


ATLAS_BY_MESH = {
    "Tifa_Body": "Body.001 Atlas light",
    "Tifa_Eyes": "Body.001 Atlas light",
    "Tifa_Hair": "Hair Outfit 00.001 Atlas light",
    "Tifa_HairTie": "Outfit 00.001 Atlas light",
    "Tifa_SkirtTop": "Outfit 00 split.003 Atlas light",
    "Tifa_Boots": "Outfit 00 split.003 Atlas light",
    "Tifa_GlovesTop": "Outfit 00 split.003 Atlas light",
    "Tifa_GlovesLow": "Outfit 00 split.003 Atlas light",
    "Tifa_Sleeves": "Outfit 00 split.003 Atlas light",
    "Tifa_Earring": "Outfit 00 split split.003 Atlas light",
    "Tifa_Tongue": "Tongue (rigged).001 Atlas light",
}


def _principled_atlas_material(name, image, rough=0.62, sheen=0.25, spec=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-420, 200)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Alpha" in tex.outputs and "Alpha" in bsdf.inputs:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if sheen and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.5
    return mat


def simplify_tifa_materials(meshes):
    """Replace the Koikatsu/BlenderKit node-group shaders with Cycles-friendly Principled atlas materials."""
    mats = {}
    for o in meshes:
        if o.name in ("Tifa_Tears", "Tifa_Eyes", "Tifa_Tongue"):
            # Body already carries Koikatsu eye/tongue layers; these separate gag/tear overlays are not needed.
            o.hide_render = True
            continue
        img_name = ATLAS_BY_MESH.get(o.name)
        if not img_name:
            continue
        img = bpy.data.images.get(img_name)
        if img is None:
            print("TIFA ATLAS MISSING", o.name, img_name)
            continue
        # make sure the main UV layer is active
        uv = o.data.uv_layers.get("uv_main")
        if uv is not None:
            o.data.uv_layers.active = uv
        rough = 0.50 if o.name in ("Tifa_Hair", "Tifa_Eyes") else 0.66
        sheen = 0.0 if o.name in ("Tifa_Hair", "Tifa_Eyes", "Tifa_Tongue") else 0.25
        key = (img_name, rough, sheen)
        if key not in mats:
            mats[key] = _principled_atlas_material(f"M_Tifa_{len(mats):02d}_{o.name.replace('Tifa_', '')}", img, rough=rough, sheen=sheen)
        o.data.materials.clear()
        o.data.materials.append(mats[key])
        for p in o.data.polygons:
            p.material_index = 0
        o.data.update()


def _welded_components(me, weld=0.00025):
    """Group original polygon indices into connected components using spatial welding of UV-split vertices."""
    nv = len(me.vertices)
    coords = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    keys = {}
    rep = np.arange(nv)
    for i, p in enumerate(coords):
        k = (int(round(p[0] / weld)), int(round(p[1] / weld)), int(round(p[2] / weld)))
        found = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in keys.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if np.linalg.norm(coords[j] - p) < weld:
                            found = int(rep[j])
                            break
                    if found is not None:
                        break
                if found is not None:
                    break
            if found is not None:
                break
        if found is None:
            keys.setdefault(k, []).append(i)
        else:
            rep[i] = found
    parent = np.arange(nv)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in me.edges:
        ra, rb = find(int(rep[e.vertices[0]])), find(int(rep[e.vertices[1]]))
        if ra != rb:
            parent[rb] = ra
    for p in me.polygons:
        r = find(int(rep[p.vertices[0]]))
        for vi in p.vertices:
            rv = find(int(rep[vi]))
            if rv != r:
                parent[rv] = r
    groups = {}
    for p in me.polygons:
        r = int(find(int(rep[p.vertices[0]])))
        groups.setdefault(r, []).append(p.index)
    out = []
    for pidxs in groups.values():
        vset = sorted({vi for pi in pidxs for vi in me.polygons[pi].vertices})
        zs = coords[vset, 2]
        area = sum(me.polygons[pi].area for pi in pidxs)
        out.append({"faces": pidxs, "area": area, "z_min": float(zs.min()), "z_max": float(zs.max()), "z_mean": float(zs.mean())})
    out.sort(key=lambda c: -c["area"])
    return out


def split_tifa_skirt(skirt_top=None, arm=None, body=None, col=None, subdivide_cuts=1, weld_dist=0.00012):
    """Split the outer skirt component out of `Tifa_SkirtTop` into a dedicated cloth garment `Tifa_Skirt`.

    The bodice, yellow waist belt, buckles and suspender straps stay on `Tifa_SkirtTop` (armature-driven).
    `Tifa_Skirt` keeps the original atlas UVs/material, gets smooth body-transferred bone weights for
    non-sim playback, and gets a binary `Support` waistband pin group hidden under the belt.
    """
    src = skirt_top or bpy.data.objects.get("Tifa_SkirtTop")
    if src is None:
        raise RuntimeError("Tifa_SkirtTop not found; cannot split skirt")
    if bpy.data.objects.get("Tifa_Skirt") is not None:
        return bpy.data.objects["Tifa_Skirt"]
    if arm is None:
        arm = bpy.data.objects.get("Tifa.rig")
    if body is None:
        body = bpy.data.objects.get("Tifa_Body")
    if col is None:
        col = src.users_collection[0] if src.users_collection else bpy.context.scene.collection

    me = src.data
    me.calc_loop_triangles()
    comps = _welded_components(me)
    candidates = [c for c in comps if c["z_min"] < 0.80 and c["area"] > 0.05]
    if not candidates:
        raise RuntimeError(f"Skirt component not found among {len(comps)} components")
    skirt_comp = max(candidates, key=lambda c: c["area"])
    keep_indices = set(skirt_comp["faces"])

    # 1) Build Tifa_Skirt from the skirt faces in a bmesh (preserves UV loops & material indices)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep_indices], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld_dist)
    if subdivide_cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=int(subdivide_cuts), use_grid_fill=True)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    new_me = bpy.data.meshes.new("Tifa_Skirt")
    bm.to_mesh(new_me)
    bm.free()
    for m in me.materials:
        new_me.materials.append(m)
    if new_me.uv_layers and src.data.uv_layers.active:
        new_me.uv_layers.active.name = src.data.uv_layers.active.name
    for p in new_me.polygons:
        p.use_smooth = True
    new_me.update()

    skirt = bpy.data.objects.new("Tifa_Skirt", new_me)
    col.objects.link(skirt)
    skirt.parent = arm
    skirt.matrix_parent_inverse = arm.matrix_world.inverted() @ src.matrix_world.copy()
    skirt.vertex_groups.clear()

    # 2) Remove skirt faces from the source mesh so only bodice + belt + straps remain
    bm_src = bmesh.new()
    bm_src.from_mesh(me)
    bmesh.ops.delete(bm_src, geom=[f for f in bm_src.faces if f.index in keep_indices], context="FACES")
    bmesh.ops.delete(bm_src, geom=[v for v in bm_src.verts if not v.link_faces], context="VERTS")
    bm_src.to_mesh(me)
    bm_src.free()
    me.update()

    # 3) Armature for pure-skinned playback (non-sim weights are spatial capsule weights set below)
    if skirt.modifiers.get("Armature") is None and arm is not None:
        mod = skirt.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    skirt.parent = arm
    skirt.matrix_parent_inverse = arm.matrix_world.inverted()

    # 4) Clean simulation-ready quad skirt matching outer envelope + waistband Support pins
    build_clean_skirt_from_envelope(skirt, body=body, n_theta=72, n_ring=18, pin_width=0.022, margin=0.004,
                                    skeleton=SKELETON, garment_key="tifa_skirt")
    data_now = skirt.data
    vg = skirt.vertex_groups.get("Support")
    pin_cnt = sum(1 for v in data_now.vertices if any(g.group == vg.index and g.weight > 0.5 for g in v.groups)) if vg else 0
    z_top_now = float(max(v.co.z for v in data_now.vertices))
    skirt["cv_garment_key"] = "tifa_skirt"
    skirt["cv_pin_z_top"] = z_top_now
    skirt["cv_skirt_source_faces"] = len(keep_indices)
    print("TIFA SKIRT SPLIT:", len(data_now.vertices), "verts", len(data_now.polygons), "quads, pinned", pin_cnt,
          "source_faces", len(keep_indices), "bodice_left", len(me.polygons))
    return skirt


def assign_spatial_weights(obj, skeleton, power=2.8, smooth_iters=8, hip_bias=1.0):
    """Position-only capsule weights (identical on 1 mm-apart pleat layers) + mesh smoothing."""
    import marie_pack
    bnames = [s[0] for s in skeleton]
    return marie_pack.assign_capsule_weights(obj, power=power, k_near=6, smooth_iters=smooth_iters,
                                            hip_bias=hip_bias, skeleton=skeleton, bone_names=bnames)


def build_clean_skirt_from_envelope(skirt, body=None, n_theta=72, n_ring=18, pin_width=0.022, margin=0.004,
                                    skeleton=None, garment_key="tifa_skirt", flare_extra=0.0):
    """Replace tightly pre-pleated game skirt geometry with a clean regular quad skirt matching its outer envelope.

    Game skirts bake box-pleat walls 0.9 mm apart plus stacked layers that are meant for baked bone skinning,
    not from-scratch cloth physics (self-contact crumples pre-touching pleat stacks). A regular quad skirt
    matching the outer silhouette lets NeDO / Cloth form real folds and self-collide cleanly from physics.
    Preserves object name/parent/Armature modifier and original material + atlas UV rectangle.
    """
    from mathutils.bvhtree import BVHTree

    me_old = skirt.data
    co_old = np.array([v.co[:] for v in me_old.vertices], dtype=np.float64)
    z_bot, z_top = float(co_old[:, 2].min()), float(co_old[:, 2].max())
    cx = float(np.median(co_old[:, 0]))
    cy = float(np.median(co_old[:, 1]))

    # UV orientation: correlate original z with per-vertex mean UV v
    uvs_old = np.array([l.uv[:] for l in me_old.uv_layers.active.data]) if me_old.uv_layers.active else np.zeros((0, 2))
    loop_v = np.empty(len(me_old.loops), dtype=np.int64) if me_old.uv_layers.active else np.zeros(0, dtype=np.int64)
    if me_old.uv_layers.active:
        me_old.loops.foreach_get("vertex_index", loop_v)
        v_uv = {}
        for li, vi in enumerate(loop_v):
            v_uv.setdefault(int(vi), []).append(uvs_old[li])
        mean_uv = np.array([np.mean(v_uv[i], axis=0) for i in range(len(co_old))])
        u_lo, u_hi = float(mean_uv[:, 0].min()), float(mean_uv[:, 0].max())
        v_lo, v_hi = float(mean_uv[:, 1].min()), float(mean_uv[:, 1].max())
        z_hi_uv_is_top = float(np.corrcoef(co_old[:, 2], mean_uv[:, 1])[0, 1]) >= 0.0
    else:
        u_lo, u_hi, v_lo, v_hi, z_hi_uv_is_top = 0.0, 1.0, 0.0, 1.0, True

    # Angle 0 at back (+Y in Blender -> seam at back)
    base_ang = math.pi * 0.5
    angs = base_ang + np.arange(n_theta) * (2.0 * math.pi / n_theta)
    zs = np.linspace(z_top, z_bot, n_ring)  # row 0 = waist top, row n_ring-1 = hem bottom
    z_half = (z_top - z_bot) / max(n_ring - 1, 1) * 0.75

    v_old_ang = np.arctan2(co_old[:, 1] - cy, co_old[:, 0] - cx)
    R = np.zeros((n_theta, n_ring), dtype=np.float64)
    for j in range(n_theta):
        dvec = np.array([math.cos(angs[j]), math.sin(angs[j])])
        # angular window +-7 degrees (wrap-safe)
        da = np.arctan2(np.sin(v_old_ang - angs[j]), np.cos(v_old_ang - angs[j]))
        ang_ok = np.abs(da) < math.radians(8.0)
        for k in range(n_ring):
            m = ang_ok & (np.abs(co_old[:, 2] - zs[k]) <= z_half)
            if m.sum() < 4:
                m = (np.abs(co_old[:, 2] - zs[k]) <= z_half * 1.8)
            rel = co_old[m, :2] - np.array([cx, cy])
            proj = rel @ dvec
            R[j, k] = float(np.percentile(proj, 97.0)) + margin if len(proj) else 0.12

    # circular angular smoothing (2 passes) and vertical smoothing (1 pass)
    ker = np.array([0.25, 0.5, 0.25])
    for _ in range(2):
        R = (ker[0] * np.roll(R, 1, axis=0) + ker[1] * R + ker[2] * np.roll(R, -1, axis=0))
    for k in range(1, n_ring - 1):
        R[:, k] = 0.25 * R[:, k - 1] + 0.5 * R[:, k] + 0.25 * R[:, k + 1]
    if flare_extra > 0:
        for k in range(n_ring):
            t = k / max(n_ring - 1, 1)
            R[:, k] += flare_extra * (t ** 1.15)

    # Build clean quad ring mesh (welded seam j=0 == j=n_theta, proper UV seam via loop UVs)
    verts = []
    for k in range(n_ring):
        for j in range(n_theta):
            verts.append((cx + R[j, k] * math.cos(angs[j]), cy + R[j, k] * math.sin(angs[j]), float(zs[k])))
    quads = []
    loop_uvs = []
    for k in range(n_ring - 1):
        v_top_v = (v_hi if z_hi_uv_is_top else v_lo)
        v_bot_v = (v_lo if z_hi_uv_is_top else v_hi)
        vt0 = v_top_v + (v_bot_v - v_top_v) * (k / (n_ring - 1))
        vt1 = v_top_v + (v_bot_v - v_top_v) * ((k + 1) / (n_ring - 1))
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            a = k * n_theta + j
            b = k * n_theta + jn
            c = (k + 1) * n_theta + jn
            d = (k + 1) * n_theta + j
            # winding: viewed from outside, CCW. Test cross product and flip if pointing inward
            pa, pb, pd = np.array(verts[a]), np.array(verts[b]), np.array(verts[d])
            nor = np.cross(pb - pa, pd - pa)
            outv = np.array([pa[0] - cx, pa[1] - cy, 0.0])
            if np.dot(nor, outv) < 0:
                a2, b2, c2, d2 = a, d, c, b
            else:
                a2, b2, c2, d2 = a, b, c, d
            quads.append((a2, b2, c2, d2))
            uj0 = u_lo + (u_hi - u_lo) * (j / n_theta)
            uj1 = u_lo + (u_hi - u_lo) * ((j + 1) / n_theta)
            uv_quad = [(uj0, vt0), (uj1, vt0), (uj1, vt1), (uj0, vt1)]
            if (a2, b2, c2, d2) == (a, d, c, b):
                # loop order changed: reorder UVs to match vertex order a, d, c, b
                # original verts were a(uj0,vt0), b(uj1,vt0), c(uj1,vt1), d(uj0,vt1)
                uv_map = {a: (uj0, vt0), b: (uj1, vt0), c: (uj1, vt1), d: (uj0, vt1)}
                loop_uvs.extend(uv_map[a2] + uv_map[b2] + uv_map[c2] + uv_map[d2])
            else:
                loop_uvs.extend(uv_quad[0] + uv_quad[1] + uv_quad[2] + uv_quad[3])

    # Exact inside-body ray exit correction ONLY for points truly inside body (odd ray intersections)
    if body is not None:
        bm_b = bmesh.new()
        bm_b.from_mesh(body.data)
        bm_b.to_mesh(body.data)
        bm_b.free()
        me_b = body.data
        me_b.calc_loop_triangles()
        mw_b = np.array(body.matrix_world)
        vb = np.array([v.co[:] for v in me_b.vertices]) @ mw_b[:3, :3].T + mw_b[:3, 3]
        tb = [tuple(t.vertices) for t in me_b.loop_triangles]
        b_bvh = BVHTree.FromPolygons([tuple(p) for p in vb], tb, all_triangles=True)
        n_in = 0
        for i, p in enumerate(verts):
            p_vec = Vector(p)
            # ray direction radially outward in XY from body axis
            d_out = Vector((p[0] - cx, p[1] - cy, 0.0)).normalized()
            if d_out.length < 1e-6:
                continue
            origin = p_vec - d_out * 0.0
            hits = []
            cur = origin.copy()
            for _ in range(16):
                loc, nor, idx, dist = b_bvh.ray_cast(cur, d_out)
                if loc is None:
                    break
                hits.append(loc)
                cur = loc + d_out * 0.0002
            if len(hits) % 2 == 1 and hits:
                # inside body: move to outermost exit + outward normal margin
                n_vec = b_bvh.find_nearest(hits[-1])[1] or d_out
                if n_vec.dot(d_out) < 0:
                    n_vec = -n_vec
                new_p = hits[-1] + n_vec.normalized() * margin
                verts[i] = (float(new_p.x), float(new_p.y), float(new_p.z))
                n_in += 1
        print("CLEAN SKIRT BODY RAY EXIT pushed truly-inside verts:", n_in)

    mats = [m for m in me_old.materials]
    new_me = bpy.data.meshes.new(skirt.name)
    new_me.from_pydata(verts, [], quads)
    new_me.update()
    uv_layer = new_me.uv_layers.new(name="UVMap")
    uv_layer.data.foreach_set("uv", loop_uvs)
    for m in mats:
        new_me.materials.append(m)
    new_me.polygons.foreach_set("use_smooth", [True] * len(new_me.polygons))
    new_me.update()

    old_name = skirt.name
    old_me = skirt.data
    skirt.data = new_me
    new_me.name = old_name
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    for m in list(skirt.modifiers):
        if m.type != "ARMATURE":
            skirt.modifiers.remove(m)
    skel = skeleton or SKELETON
    assign_spatial_weights(skirt, skel, power=2.8, smooth_iters=8, hip_bias=2.5)
    vg = skirt.vertex_groups.get("Support") or skirt.vertex_groups.new(name="Support")
    vg.remove(list(range(len(verts))))
    pin_idx = [i for i, v in enumerate(verts) if v[2] >= z_top - pin_width]
    vg.add(pin_idx, 1.0, "REPLACE")
    skirt["cv_garment_key"] = garment_key
    print("CLEAN SKIRT ENVELOPE built:", len(verts), "verts", len(quads), "quads, pins:", len(pin_idx),
          "z range:", round(z_bot, 3), round(z_top, 3), flush=True)
    return skirt


def clean_skirt_for_cloth(skirt, body=None, min_edge=0.00055, body_clearance=0.0):
    """Weld sub-millimeter seam duplicate vertices without deforming the tailored skirt surface.

    Only merges coincident UV-split vertices (<0.55 mm apart); does NOT dissolve structural edges or
    push surface vertices (pushing 97% of fitted skirt verts crumpled rest pose in earlier experiments).
    Optional `body_clearance` (>0) only nudges vertices strictly inside body skin by <=1.2 cm.
    """
    me = skirt.data
    bm = bmesh.new()
    bm.from_mesh(me)
    before_n = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=min_edge)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.update()

    pushed = 0
    if body is not None and body_clearance > 0:
        import asset_lib
        pushed = asset_lib.push_out_of_body(skirt, body, offset=body_clearance, passes=1, max_push=0.012)

    coords = np.array([v.co[:] for v in me.vertices])
    el = np.array([tuple(e.vertices) for e in me.edges], dtype=np.int64)
    lens = np.linalg.norm(coords[el[:, 0]] - coords[el[:, 1]], axis=1)
    print("SKIRT CLEAN:", before_n, "->", len(me.vertices), "verts", len(me.polygons), "polys pushed", pushed,
          "edge min/p5/p50(mm)", round(float(lens.min()) * 1000, 2), round(float(np.percentile(lens, 5)) * 1000, 2),
          round(float(np.median(lens)) * 1000, 2))
    return skirt


def _weld_copy(src, name, col):
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = name
    dup.data.name = name
    col.objects.link(dup)
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00008)
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()
    for p in dup.data.polygons:
        p.use_smooth = True
    return dup


def make_tifa_legs(body, col, waist_z=0.925):
    legs = _weld_copy(body, "Tifa_Legs", col)
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    drop = [v for v in bm.verts if v.co.z > waist_z or abs(v.co.x) > 0.28]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    legs.hide_render = True
    try:
        legs.hide_set(True)
    except Exception:
        pass
    return legs


def make_tifa_stockings(legs, col, preset="BLACK_60D"):
    scene = bpy.context.scene
    bs.ensure_addon()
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
        raise RuntimeError(f"Tifa stocking apply failed: {res}")
    stock = new[0]
    stock.name = "Tifa_Legs_Stockings"
    stock.data.name = "Tifa_Legs_Stockings"
    _move_to_collection(stock, col)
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
    return stock


def _apply_pose_from_source(src_arm, dst_arm):
    """Direction-matching retarget: root uses full affine delta, other bones aim at source pose direction."""
    for name in ORDER:
        tname = BONE_MAP[name]
        pb_s = src_arm.pose.bones.get(name)
        pb_t = dst_arm.pose.bones.get(tname)
        if pb_s is None or pb_t is None:
            continue
        bpy.context.view_layer.update()
        M_s_pose = src_arm.matrix_world @ pb_s.matrix
        M_s_rest = src_arm.matrix_world @ src_arm.data.bones[name].matrix_local
        D = M_s_pose @ M_s_rest.inverted()
        if name == "Root":
            M_t_rest = dst_arm.matrix_world @ dst_arm.data.bones[tname].matrix_local
            M_t_pose = D @ M_t_rest
        else:
            h_s = src_arm.matrix_world @ pb_s.head
            t_s = src_arm.matrix_world @ pb_s.tail
            d_s = (t_s - h_s).normalized()
            b_t = dst_arm.data.bones[tname]
            h_t_rest = dst_arm.matrix_world @ b_t.head_local
            t_t_rest = dst_arm.matrix_world @ b_t.tail_local
            d_t_rest = (t_t_rest - h_t_rest).normalized()
            q_rest = (dst_arm.matrix_world @ b_t.matrix_local).to_quaternion()
            q_align = d_t_rest.rotation_difference(d_s)
            q_des = q_align @ q_rest
            head = dst_arm.matrix_world @ pb_t.head
            M_t_pose = Matrix.Translation(head) @ q_des.to_matrix().to_4x4()
        pb_t.matrix = dst_arm.matrix_world.inverted() @ M_t_pose
        bpy.context.view_layer.update()


def retarget_actions(src_arm, dst_arm, action_names=("idle", "wave", "walk", "recline", "lying"),
                     prefix="Tifa_", preserve_leg_twist=False, bone_map=None, order=None,
                     extra_parents=None, pose_adjust=None, rotation_deltas=False,
                     align_leg_actions=None):
    """Retarget MakeHuman actions onto any humanoid rig.

    bone_map / order default to the canonical Tifa skeleton; other packs (e.g. Momiji's FBX
    rig) pass their own mapping. extra_parents maps additional destination bones to a source
    bone used only for their pose transform (no keyframes), so the parent chain stays intact
    when a rig inserts helper bones such as pelvis / clavicle.
    rotation_deltas retains the rest orientation for unmapped alignment axes. pose_adjust
    can edit the destination transform before it propagates down the chain.
    """
    scene = bpy.context.scene
    bmap = bone_map if bone_map is not None else BONE_MAP
    order = order if order is not None else ORDER
    extra_parents = extra_parents or {}
    if dst_arm.animation_data is None:
        dst_arm.animation_data_create()
    created = {}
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
        # sample source joint directions + root affine delta (only source rig needs pose sampling)
        for pb in dst_arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        samples = {}
        for f in frames:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            s = {}
            src_names = set(order) | set(extra_parents.values())
            for name in src_names:
                pb = src_arm.pose.bones.get(name)
                if pb is None:
                    continue
                h = src_arm.matrix_world @ pb.head
                t = src_arm.matrix_world @ pb.tail
                M_pose = src_arm.matrix_world @ pb.matrix
                M_rest = src_arm.matrix_world @ src_arm.data.bones[name].matrix_local
                s[name] = {"dir": (t - h).normalized(), "D": M_pose @ M_rest.inverted()}
            samples[f] = s
        dst_arm.animation_data.action = None
        _ensure_rest_pose(dst_arm)
        act = bpy.data.actions.new(prefix + aname)
        dst_arm.animation_data.action = act
        if getattr(act, "slots", None):
            slot = act.slots.new(id_type="OBJECT", name=dst_arm.name) if not act.slots else act.slots[0]
            dst_arm.animation_data.action_slot = slot
        # Exact armature-space math -> set pb.matrix_basis directly (pb.matrix setter uses stale parent cache
        # when depsgraph update is skipped, corrupting location). No per-bone view_layer.update() needed.
        b_rest = {}
        rel_rest_map = {}
        parent_name = {}
        all_targets = {t for t in (set(bmap.values()) | set(extra_parents.keys())) if t}
        for tname in all_targets:
            b_t = dst_arm.data.bones.get(tname)
            if b_t is None:
                continue
            b_rest[tname] = b_t.matrix_local.copy()
            if b_t.parent is not None:
                rel_rest_map[tname] = b_t.parent.matrix_local.inverted() @ b_t.matrix_local
                parent_name[tname] = b_t.parent.name
        mw_dst = dst_arm.matrix_world.copy()
        mw_dst_inv = mw_dst.inverted()
        prev_q_key = {}
        # precompute constant rest directions/quats in armature space
        rest_dir = {}
        rest_q = {}
        for tname, B in b_rest.items():
            # Blender bone local Y axis is bone head->tail direction
            rest_dir[tname] = (B.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
            rest_q[tname] = B.to_quaternion()
        leg_basis = {}
        if preserve_leg_twist:
            # Align the two rest stances once. A shortest arc directly to
            # an elevated leg is ambiguous near 180 degrees and loses roll.
            src_to_dst = (mw_dst_inv @ src_arm.matrix_world).to_3x3()
            for name, tname in bmap.items():
                if name.startswith(("thigh_", "calf_", "foot_", "ball_")) and tname in rest_dir:
                    bone = src_arm.data.bones.get(name)
                    if bone:
                        direction = (src_to_dst @ (bone.tail_local - bone.head_local)).normalized()
                        leg_basis[name] = rest_dir[tname].rotation_difference(direction) @ rest_q[tname]
        for f in frames:
            scene.frame_set(f)
            s = samples[f]
            pose_arm_mats = {}
            basis_mats = {}
            seq = [(name, bmap.get(name), True) for name in order if bmap.get(name)]
            for tname in extra_parents:
                pn = parent_name.get(tname)
                idx = next((i for i, e in enumerate(seq) if e[1] == pn), -1)
                seq.insert(idx + 1 if idx >= 0 else 0, (None, tname, False))
            for name, tname, keyed in seq:
                pb_t = dst_arm.pose.bones.get(tname)
                if pb_t is None or tname not in b_rest:
                    continue
                B = b_rest[tname]
                pn = parent_name.get(tname)
                if not keyed:
                    # Helper parent bone: inherit its parent's pose rigidly (identity basis).
                    if pn is not None and pn in pose_arm_mats:
                        A_pose = pose_arm_mats[pn] @ rel_rest_map[tname]
                    else:
                        A_pose = B
                    pose_arm_mats[tname] = A_pose
                    continue
                if name not in s:
                    continue
                if name == "Root":
                    # source world affine delta -> armature-local delta
                    D_world = s[name]["D"]
                    D_arm = mw_dst_inv @ D_world @ mw_dst
                    A_pose = D_arm @ B
                else:
                    # s[name]["dir"] is world direction of source bone -> armature local direction
                    d_s_arm = (mw_dst_inv.to_3x3() @ s[name]["dir"]).normalized()
                    align_leg = name in leg_basis and (align_leg_actions is None or aname in align_leg_actions)
                    if rotation_deltas and not align_leg:
                        delta = mw_dst_inv @ s[name]["D"] @ mw_dst
                        q_des = delta.to_quaternion() @ rest_q[tname]
                    elif align_leg:
                        delta = mw_dst_inv @ s[name]["D"] @ mw_dst
                        q_des = delta.to_quaternion() @ leg_basis[name]
                    else:
                        q_des = rest_dir[tname].rotation_difference(d_s_arm) @ rest_q[tname]
                    q_des.normalize()
                    pn = parent_name.get(tname)
                    if pn is not None and pn in pose_arm_mats:
                        head_arm = (pose_arm_mats[pn] @ rel_rest_map[tname]).to_translation()
                    else:
                        head_arm = B.to_translation()
                    A_pose = Matrix.Translation(head_arm) @ q_des.to_matrix().to_4x4()
                if pose_adjust:
                    A_pose = pose_adjust(aname, name, A_pose)
                pose_arm_mats[tname] = A_pose
                pn = parent_name.get(tname)
                if pn is not None and pn in pose_arm_mats:
                    local_parent_pose = pose_arm_mats[pn] @ rel_rest_map[tname]
                    M_basis = local_parent_pose.inverted() @ A_pose
                else:
                    M_basis = B.inverted() @ A_pose
                if keyed:
                    basis_mats[pb_t.name] = M_basis.copy()
            for bname, mb in basis_mats.items():
                pb = dst_arm.pose.bones.get(bname)
                if pb is None:
                    continue
                loc, q, _ = mb.decompose()
                q.normalize()
                if bname in prev_q_key and q.dot(prev_q_key[bname]) < 0:
                    q.negate()
                prev_q_key[bname] = q.copy()
                pb.rotation_mode = "QUATERNION"
                pb.location = loc
                pb.rotation_quaternion = q
                pb.keyframe_insert(data_path="location", frame=f, group=pb.name)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=pb.name)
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
        print("RETARGET", aname, "->", act.name, f0, f1)
    return created


def build_tifa_into_scene(src_arm, pack_dir=PACK_DIR, col_name="CV_Tifa", hide_initial=True):
    arm, manifest, col, meshes = load_highres_source(pack_dir, col_name)
    simplify_tifa_materials(meshes)
    body = bpy.data.objects["Tifa_Body"]
    skirt = split_tifa_skirt(bpy.data.objects["Tifa_SkirtTop"], arm=arm, body=body, col=col, subdivide_cuts=1)
    legs = make_tifa_legs(body, col)
    stock = make_tifa_stockings(legs, col)
    actions = retarget_actions(src_arm, arm)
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
    return {"arm": arm, "manifest": manifest, "collection": col, "legs": legs, "stockings": stock, "skirt": skirt, "actions": actions, "objects": objs}
