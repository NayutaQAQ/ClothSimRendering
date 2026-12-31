"""Import MakeHuman (.mhclo/.obj/.mhmat) CC0 assets into the ClothViewer scene.

MakeHuman OBJ coordinates: decimeters, Y up, Z front, origin near pelvis (z_blender = y_mh*0.1 + 0.836).
"""
import glob
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

Z_OFF = 0.836  # pelvis height of the human.glb model (m)


def detect_units(obj_path):
    """Return (scale, z_off) for a MakeHuman OBJ.

    Most MH assets are in decimetres with the origin at the pelvis; a few community
    exports are already in metres with the origin on the floor.
    """
    mx = 0.0
    with open(obj_path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                mx = max(mx, abs(float(p[1])), abs(float(p[2])), abs(float(p[3])))
    if mx < 3.0:
        return 1.0, 0.0
    return 0.1, Z_OFF


def _find(folder, patterns):
    for pat in patterns:
        hits = sorted(glob.glob(os.path.join(folder, pat)))
        if hits:
            return hits[0]
    return None


def _parse_mhmat(folder):
    data = {}
    hits = glob.glob(os.path.join(folder, "*.mhmat"))
    if not hits:
        return data
    for line in open(hits[0], encoding="utf-8", errors="ignore"):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            data[parts[0]] = parts[1].strip()
    return data


def _img(path, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def make_material(name, folder, is_hair=False, rough_default=None, tint=None):
    mh = _parse_mhmat(folder)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = float(rough_default if rough_default is not None else mh.get("roughnessFactor", 0.45 if is_hair else 0.75))
    if "metallicFactor" in mh:
        try:
            bsdf.inputs["Metallic"].default_value = float(mh["metallicFactor"])
        except Exception:
            pass
    if not is_hair:
        # Soft textile response: a little sheen + matte roughness keeps light fabrics from looking like plastic.
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.35
        if "Sheen Roughness" in bsdf.inputs:
            bsdf.inputs["Sheen Roughness"].default_value = 0.5

    diff = mh.get("diffuseTexture")
    diff_path = os.path.join(folder, diff) if diff else None
    if not diff_path or not os.path.exists(diff_path):
        diff_path = _find(folder, ["*diffuse*.png", "*UV*.png", "*_mask.png", "*diffuse*.jpg", "*.png"])
    if diff_path:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _img(diff_path, "sRGB")
        tex.location = (-520, 260)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if is_hair and tex.image.channels == 4:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if tint is not None:
        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)

    norm = mh.get("normalmapTexture")
    norm_path = os.path.join(folder, norm) if norm else None
    if not norm_path or not os.path.exists(norm_path):
        norm_path = _find(folder, ["*normal*.png", "*_norm*.png", "*Normal*.png", "*normal*.jpg"])
    if norm_path and not is_hair:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = _img(norm_path, "Non-Color")
        ntex.location = (-520, -40)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-220, -40)
        nmap.inputs["Strength"].default_value = 0.6
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if is_hair:
        try:
            mat.surface_render_method = "DITHERED"
        except Exception:
            pass
        mat.use_backface_culling = False
    return mat


def import_mh_asset(obj_path, folder, name, material_name=None, is_hair=False,
                    z_off=None, y_off=0.0, rough_default=None, tint=None):
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=obj_path)
    obj = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
    obj.name = name
    scale, auto_z = detect_units(obj_path)
    if z_off is None:
        z_off = auto_z
    # MakeHuman (x, y_up, z_front) -> Blender (x, -z, y)
    obj.rotation_euler = (math.radians(90), 0.0, 0.0)
    obj.scale = (scale, scale, scale)
    obj.location = (0.0, y_off, z_off)
    for o in bpy.data.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mat = make_material(material_name or f"M_{name}", folder, is_hair=is_hair, rough_default=rough_default, tint=tint)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def bind_to_armature(obj, arm, human=None, is_hair=False):
    if is_hair:
        vg = obj.vertex_groups.get("head") or obj.vertex_groups.new(name="head")
        vg.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    elif human is not None:
        for g in human.vertex_groups:
            if g.name not in obj.vertex_groups:
                obj.vertex_groups.new(name=g.name)
        mod = obj.modifiers.new("DT_Weights", "DATA_TRANSFER")
        mod.object = human
        mod.use_vert_data = True
        mod.data_types_verts = {"VGROUP_WEIGHTS"}
        mod.vert_mapping = "POLYINTERP_NEAREST"
        mod.layers_vgroup_select_src = "ALL"
        mod.layers_vgroup_select_dst = "NAME"
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    am = obj.modifiers.new("Armature", "ARMATURE")
    am.object = arm
    return obj


def smooth_weights(obj, iters=6, factor=0.5, prune=4):
    """Diffuse skin weights over the garment mesh so loose panels do not follow one bone rigidly."""
    if iters <= 0 or not obj.vertex_groups:
        return
    nv = len(obj.data.vertices)
    ng = len(obj.vertex_groups)
    W = np.zeros((nv, ng), dtype=np.float64)
    for v in obj.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    edges = np.array([tuple(e.vertices) for e in obj.data.edges], dtype=np.int64)
    if edges.size:
        deg = np.zeros(nv)
        np.add.at(deg, edges[:, 0], 1.0)
        np.add.at(deg, edges[:, 1], 1.0)
        deg[deg == 0] = 1.0
        for _ in range(iters):
            acc = np.zeros_like(W)
            np.add.at(acc, edges[:, 0], W[edges[:, 1]])
            np.add.at(acc, edges[:, 1], W[edges[:, 0]])
            W = (1.0 - factor) * W + factor * (acc / deg[:, None])
    W = np.maximum(W, 0.0)
    if prune and ng > prune:
        idx = np.argsort(-W, axis=1)[:, prune:]
        rows = np.repeat(np.arange(nv), idx.shape[1])
        W[rows, idx.ravel()] = 0.0
    s = W.sum(axis=1, keepdims=True)
    s[s < 1e-9] = 1.0
    W = W / s
    all_idx = list(range(nv))
    for gi, vg in enumerate(obj.vertex_groups):
        vg.remove(all_idx)
        col = W[:, gi]
        for i in np.nonzero(col > 1e-4)[0]:
            vg.add([int(i)], float(col[i]), "REPLACE")


def push_out_of_body(obj, human, offset=0.003, passes=2, max_push=0.03):
    """Bake a rest-pose fit: lift garment vertices that sit inside the body to surface + offset."""
    me = human.data
    me.calc_loop_triangles()
    verts = [v.co.copy() for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    bvh = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    moved = 0
    for _ in range(passes):
        n = 0
        for v in obj.data.vertices:
            p = v.co
            loc, nor, idx, dist = bvh.find_nearest(p)
            if loc is None:
                continue
            signed = (p - loc).dot(nor)
            if signed < offset and (offset - signed) < max_push:
                v.co = loc + nor * offset
                n += 1
        obj.data.update()
        moved += n
        if n == 0:
            break
    return moved


def fit_and_bind(obj, arm, human, is_hair=False, smooth_iters=3, offset=0.003, pose_clear=0.002):
    """Bind an imported garment to the rig, bake a rest-pose fit, and keep it outside the body in every pose.

    Three automatic stages (no manual vertex tweaking):
    1. transfer skin weights from the body and diffuse them a little across the garment;
    2. push rest-pose vertices that sit inside the body out to surface + offset;
    3. add a post-armature Shrinkwrap in OUTSIDE_SURFACE mode, which only moves vertices that
       end up inside the posed body back out to surface + pose_clear.
    """
    bind_to_armature(obj, arm, human=None if is_hair else human, is_hair=is_hair)
    if not is_hair and human is not None:
        smooth_weights(obj, iters=smooth_iters)
        moved = push_out_of_body(obj, human, offset=offset)
        sw = obj.modifiers.new("CV_PoseClear", "SHRINKWRAP")
        sw.target = human
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.wrap_mode = "OUTSIDE_SURFACE"
        sw.offset = pose_clear
        print("FIT", obj.name, "pushed", moved, "offset_mm", round(offset * 1000, 1),
              "pose_clear_mm", round(pose_clear * 1000, 1))
    return obj
