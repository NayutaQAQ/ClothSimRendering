"""Blender 5.3 headless: import MakeHuman human.glb, apply re-silk-addon stockings, light and render.

Usage:
  blender --background --python scripts/build_scene.py -- --preset BLACK_60D --pose idle --frame 20 \
      --length PANTYHOSE --engine CYCLES --samples 96 --res 1080x1440 --shots full,legs --tag black60d
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "ClothLab" / "ArtSource"
HUMAN_GLB = ART / "human.glb"
SKIN_TEX = ART / "skin_young_caucasian_female.jpg"
OUT_DIR = ROOT / "BlenderLab" / "out"
ADDON_MODULE = "bl_ext.user_default.cyrene_silk_oneclick"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="BLACK_60D")
    p.add_argument("--length", default="PANTYHOSE", choices=["KNEE", "THIGH", "PANTYHOSE"])
    p.add_argument("--pose", default="idle")
    p.add_argument("--frame", type=int, default=20)
    p.add_argument("--engine", default="CYCLES", choices=["CYCLES", "EEVEE"])
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--res", default="1080x1440")
    p.add_argument("--shots", default="full,legs")
    p.add_argument("--tag", default="test")
    p.add_argument("--save-blend", action="store_true")
    p.add_argument("--no-render", action="store_true")
    p.add_argument("--denier", type=float, default=0.0)
    p.add_argument("--wet", default="")
    p.add_argument("--hoop-gain", type=float, default=0.9, help="leg-thickness hoop tension gain added to knee_stretch")
    p.add_argument("--toe", type=float, default=0.0, help="脚尖加固强度 (0 disables the toe-zone shading step at the ankle)")
    p.add_argument("--stretch", type=float, default=0.0, help="override 物理拉伸透肤强度 (0 keeps preset)")
    return p.parse_args(argv)


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def ensure_addon():
    if ADDON_MODULE not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module=ADDON_MODULE)


def clean_human_mesh(obj):
    """Drop MakeHuman modelling helper cages/markers; keep skin islands and face parts."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = set()
    keep = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        seen.add(v.index)
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        comps.append(comp)
    # Skin islands of this MakeHuman glb: body 4170, head 3203, hands 1817x2, feet 1224x2.
    # The 2392-vert suit cage (z 0.111-1.446) and 740-vert helper are modelling aids, not skin.
    skin_sizes = {4170, 3203, 1817, 1224}
    for comp in comps:
        n = len(comp)
        zs = [v.co.z for v in comp]
        xs = [abs(v.co.x) for v in comp]
        ys = [v.co.y for v in comp]
        skin = n in skin_sizes
        face = n >= 40 and min(zs) > 1.40 and max(xs) < 0.06 and max(ys) < -0.03
        if skin or face:
            keep.update(v.index for v in comp)
    drop = [v for v in bm.verts if v.index not in keep]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    for attr in [a for a in me.color_attributes]:
        me.color_attributes.remove(attr)
    return len(comps), len(keep)


def build_skin_material():
    mat = bpy.data.materials.new("Skin_CC0")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    # Body/legs/hands: CC0 MakeHuman skin (same UV layout as the model's suit atlas, without the grid).
    # Head/face (z >= 1.40): keep the glb's original atlas, which paints the face + hair for this head.
    tex_body = nt.nodes.new("ShaderNodeTexImage")
    tex_body.image = bpy.data.images.load(str(SKIN_TEX))
    tex_body.location = (-620, 300)
    tex_head = nt.nodes.new("ShaderNodeTexImage")
    tex_head.image = bpy.data.images.get("young_caucasian_female_special_suit")
    tex_head.location = (-620, 0)
    coord = nt.nodes.new("ShaderNodeNewGeometry")
    coord.location = (-900, 160)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-720, 160)
    nt.links.new(coord.outputs["Position"], sep.inputs["Vector"])
    mask = nt.nodes.new("ShaderNodeMapRange")
    mask.interpolation_type = "SMOOTHSTEP"
    mask.inputs["From Min"].default_value = 1.395
    mask.inputs["From Max"].default_value = 1.425
    mask.location = (-520, 160)
    nt.links.new(sep.outputs["Z"], mask.inputs["Value"])
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.location = (-260, 200)
    nt.links.new(mask.outputs["Result"], mixc.inputs[0])
    nt.links.new(tex_body.outputs["Color"], mixc.inputs[6])
    nt.links.new(tex_head.outputs["Color"], mixc.inputs[7])
    nt.links.new(mixc.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.46
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.008
    return mat


def make_legs_copy(human, waist_z=0.985):
    """Duplicate the body and keep only the lower half (feet..waist) for re-silk-addon.

    The addon normalises stocking_h over the target mesh height; a whole-body target makes
    PANTYHOSE (0.96) cover up to the neck, so stockings are applied to a legs-only copy.
    """
    legs = human.copy()
    legs.data = human.data.copy()
    legs.name = "Human_Legs"
    for coll in human.users_collection:
        coll.objects.link(legs)
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    # keep legs+feet only: below waist and not the hands (|x| > 0.30 hangs at z 0.87-1.0 in A-pose)
    drop = [v for v in bm.verts if v.co.z > waist_z or abs(v.co.x) > 0.30]
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    return legs


def add_hoop_strain(stock, gain=0.9, n_bins=64):
    """Thickness-driven hoop tension: thicker leg sections stretch the knit more -> more sheer.

    Computes a per-vertex 0..1 field from the local leg circumference (thinnest = 0, thickest = 1)
    and adds gain * field into the addon's `knee_stretch` attribute through a Geometry Nodes
    modifier placed after the addon's strain driver, so the existing sheer/Beer-Lambert chain reacts.
    """
    me = stock.data
    zs = [v.co.z for v in me.vertices]
    zmin, zmax = min(zs), max(zs)
    step = (zmax - zmin) / n_bins
    # circumference proxy per z-bin and side (left/right leg), from centroid-relative mean radius
    circ = {}
    for side in (-1, 1):
        for b in range(n_bins):
            z0 = zmin + b * step
            pts = [v.co for v in me.vertices if z0 <= v.co.z < z0 + step and (v.co.x * side) > 0]
            if len(pts) < 4:
                circ[(side, b)] = None
                continue
            cx = sum(p.x for p in pts) / len(pts)
            cy = sum(p.y for p in pts) / len(pts)
            r = sum(((p.x - cx) ** 2 + (p.y - cy) ** 2) ** 0.5 for p in pts) / len(pts)
            circ[(side, b)] = 2.0 * 3.14159265 * r
    # fill gaps + smooth along z
    for side in (-1, 1):
        vals = [circ[(side, b)] for b in range(n_bins)]
        last = next((v for v in vals if v), 0.3)
        for b in range(n_bins):
            if vals[b] is None:
                vals[b] = last
            last = vals[b]
        for _ in range(3):
            sm = vals[:]
            for b in range(1, n_bins - 1):
                sm[b] = (vals[b - 1] + 2 * vals[b] + vals[b + 1]) / 4.0
            vals = sm
        for b in range(n_bins):
            circ[(side, b)] = vals[b]
    all_c = [v for v in circ.values() if v]
    cmin, cmax = min(all_c), max(all_c)
    span = max(1e-5, cmax - cmin)
    vals = []
    for v in me.vertices:
        b = min(n_bins - 1, max(0, int((v.co.z - zmin) / step)))
        side = 1 if v.co.x > 0 else -1
        vals.append(max(0.0, min(1.0, (circ[(side, b)] - cmin) / span)))
    attr = me.attributes.get("hoop_strain") or me.attributes.new("hoop_strain", "FLOAT", "POINT")
    attr.data.foreach_set("value", vals)

    ng = bpy.data.node_groups.new("RE_HoopTension", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gin = ng.nodes.new("NodeGroupInput")
    gout = ng.nodes.new("NodeGroupOutput")
    ks = ng.nodes.new("GeometryNodeInputNamedAttribute")
    ks.data_type = "FLOAT"
    ks.inputs["Name"].default_value = "knee_stretch"
    hs = ng.nodes.new("GeometryNodeInputNamedAttribute")
    hs.data_type = "FLOAT"
    hs.inputs["Name"].default_value = "hoop_strain"
    mul = ng.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = gain
    add = ng.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    clamp = ng.nodes.new("ShaderNodeClamp")
    clamp.inputs["Min"].default_value = 0.0
    clamp.inputs["Max"].default_value = 1.0
    store = ng.nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "knee_stretch"
    ks_out = [o for o in ks.outputs if o.enabled][0]
    hs_out = [o for o in hs.outputs if o.enabled][0]
    store_val = [i for i in store.inputs if i.name == "Value"][0]
    ng.links.new(hs_out, mul.inputs[0])
    ng.links.new(ks_out, add.inputs[0])
    ng.links.new(mul.outputs[0], add.inputs[1])
    ng.links.new(add.outputs[0], clamp.inputs["Value"])
    ng.links.new(gin.outputs[0], store.inputs["Geometry"])
    ng.links.new(clamp.outputs[0], store_val)
    ng.links.new(store.outputs[0], gout.inputs[0])
    mod = stock.modifiers.new("RE_HoopTension", "NODES")
    mod.node_group = ng
    return mod


def set_group_input(obj, name, value):
    mat = obj.active_material
    if not mat:
        return False
    for n in mat.node_tree.nodes:
        if n.type == "GROUP" and name in n.inputs:
            n.inputs[name].default_value = value
            return True
    return False


def ensure_stock_clearance(stock, offset=0.0015):
    """Keep the re-silk stocking shell at least `offset` metres outside the source-leg surface.

    The addon's RE_Pose_Refit shrinkwrap (OUTSIDE_SURFACE, target = legs copy) ships with offset 0.0,
    so wherever the visible body surface deforms even slightly differently from the legs copy (or the
    legs copy has a tiny fit error), body skin pokes through the stocking shell as skin-coloured patches.
    Setting a small positive offset lifts any such vertex back outside in every pose.
    """
    if stock is None:
        return False
    mod = stock.modifiers.get("RE_Pose_Refit")
    if mod is None or mod.type != "SHRINKWRAP":
        return False
    mod.offset = float(offset)
    return True


def assign_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.material_index = 0


def setup_pose(arm, action_name, frame):
    act = bpy.data.actions.get(action_name)
    if act is None:
        raise RuntimeError(f"action not found: {action_name}; have {[a.name for a in bpy.data.actions]}")
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    if getattr(arm.animation_data, "action_slot", None) is None and getattr(act, "slots", None):
        arm.animation_data.action_slot = act.slots[0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def make_area_light(name, loc, target, size, energy, color, size_y=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "RECTANGLE" if size_y else "SQUARE"
    data.size = size
    if size_y:
        data.size_y = size_y
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    look_at(obj, target)
    return obj


def setup_studio():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.010, 0.012, 0.018, 1.0)
    bg.inputs["Strength"].default_value = 0.15
    scene.world = world

    # floor + back wall
    def plane(name, loc, rot, size, color, rough):
        bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = name
        m = bpy.data.materials.new(name + "_Mat")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Roughness"].default_value = rough
        o.data.materials.append(m)
        return o

    plane("Floor", (0, 0, 0), (0, 0, 0), 10.0, (0.11, 0.11, 0.12), 0.50)
    plane("BackWall", (0, 1.6, 2.0), (1.5707963, 0, 0), 10.0, (0.06, 0.065, 0.08), 0.65)

    make_area_light("Key", (-1.7, -2.3, 2.3), (0, 0, 0.95), 1.3, 170.0, (1.0, 0.95, 0.90))
    make_area_light("Fill", (1.9, -1.9, 1.25), (0, 0, 0.85), 1.6, 40.0, (0.80, 0.88, 1.0))
    make_area_light("Rim", (1.3, 1.45, 2.05), (0, 0, 1.0), 0.7, 220.0, (1.0, 0.90, 0.82), size_y=1.8)
    make_area_light("Top", (0.0, -0.3, 2.7), (0, 0, 1.1), 1.0, 28.0, (1.0, 0.97, 0.94))


def setup_camera():
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 70.0
    cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new("StudioCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def setup_render(engine, samples, res):
    scene = bpy.context.scene
    w, h = [int(x) for x in res.lower().split("x")]
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    if engine == "CYCLES":
        scene.render.engine = "CYCLES"
        cy = scene.cycles
        prefs = bpy.context.preferences.addons["cycles"].preferences
        chosen = None
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    chosen = dev_type
                    break
            except Exception:
                continue
        cy.device = "GPU" if chosen else "CPU"
        cy.samples = samples
        cy.use_denoising = True
        try:
            cy.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        cy.max_bounces = 8
        cy.diffuse_bounces = 3
        cy.glossy_bounces = 4
        cy.transmission_bounces = 8
        cy.transparent_max_bounces = 16
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.02
        return f"CYCLES/{chosen or 'CPU'}"
    scene.render.engine = "BLENDER_EEVEE"
    try:
        scene.eevee.taa_render_samples = samples
    except Exception:
        pass
    return "EEVEE"


SHOTS = {
    # name: (camera location, look target, lens)
    "full": ((0.0, -3.55, 0.98), (0.0, 0.0, 0.86), 70.0),
    "legs": ((0.0, -1.95, 0.50), (0.0, 0.0, 0.42), 80.0),
    "legs_side": ((1.05, -1.62, 0.55), (0.0, 0.0, 0.42), 80.0),
    "legs_back": ((-0.40, 1.95, 0.52), (0.0, 0.0, 0.42), 80.0),
    "feet": ((0.0, -1.15, 0.20), (0.0, 0.0, 0.14), 85.0),
    "bust": ((0.25, -1.25, 1.42), (0.0, 0.0, 1.42), 85.0),
}


def main():
    args = parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ensure_addon()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"

    # 1. import and clean model
    bpy.ops.import_scene.gltf(filepath=str(HUMAN_GLB))
    ico = bpy.data.objects.get("Icosphere")
    if ico:
        bpy.data.objects.remove(ico, do_unlink=True)
    human = bpy.data.objects["Human"]
    arm = bpy.data.objects["Human.rig"]
    n_isl, n_keep = clean_human_mesh(human)
    assign_material(human, build_skin_material())
    legs = make_legs_copy(human)
    for o in bpy.data.objects:
        o.select_set(False)
    legs.select_set(True)
    bpy.context.view_layer.objects.active = legs

    # 2. addon: apply stockings as a duplicate shell of the legs-only copy
    device = setup_render(args.engine, args.samples, args.res)
    st = scene.cyrene_silk
    st.preset = args.preset
    st.engine_mode = "CYCLES" if args.engine == "CYCLES" else "EEVEE"
    st.auto_weld_seams = True
    st.mitten_toe_wrap = True
    st.auto_pose_refit = True
    st.clear_split_normals = True
    before = set(bpy.data.objects)
    t_apply = time.time()
    res = bpy.ops.cyrene_silk.apply_oneclick(force_duplicate=True)
    apply_s = time.time() - t_apply
    new_objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if res != {"FINISHED"} or not new_objs:
        raise RuntimeError(f"apply_oneclick failed: {res}")
    stock = new_objs[0]
    legs.hide_render = True
    legs.hide_set(True)
    for o in bpy.data.objects:
        o.select_set(False)
    stock.select_set(True)
    bpy.context.view_layer.objects.active = stock
    bpy.ops.cyrene_silk.set_length(length_mode=args.length)
    if args.denier > 0:
        bpy.ops.cyrene_silk.set_denier(denier=args.denier)
    if args.wet:
        bpy.ops.cyrene_silk.apply_wet_preset(preset=args.wet)
    scene.cyrene_silk.engine_mode = "CYCLES" if args.engine == "CYCLES" else "EEVEE"
    bpy.ops.cyrene_silk.sync_engine()
    set_group_input(stock, "脚尖加固强度", args.toe)
    if args.stretch > 0:
        set_group_input(stock, "物理拉伸透肤强度 (全腿)", args.stretch)
    if args.hoop_gain > 0:
        add_hoop_strain(stock, gain=args.hoop_gain)

    # 3. pose
    setup_pose(arm, args.pose, args.frame)

    # 4. studio + render settings
    setup_studio()
    cam = setup_camera()

    info = {
        "tag": args.tag,
        "preset": args.preset,
        "length": args.length,
        "pose": args.pose,
        "frame": args.frame,
        "engine": device,
        "samples": args.samples,
        "resolution": args.res,
        "human_verts": len(human.data.vertices),
        "human_polys": len(human.data.polygons),
        "legs_source_verts": len(legs.data.vertices),
        "islands_total": n_isl,
        "islands_kept_verts": n_keep,
        "stocking_object": stock.name,
        "stocking_verts": len(stock.data.vertices),
        "stocking_polys": len(stock.data.polygons),
        "stocking_material": stock.active_material.name if stock.active_material else None,
        "stocking_modifiers": [f"{m.type}:{m.name}" for m in stock.modifiers],
        "hoop_gain": args.hoop_gain,
        "toe": args.toe,
        "apply_seconds": round(apply_s, 2),
        "shots": {},
    }

    # 5. render shots
    if not args.no_render:
        for shot in [s.strip() for s in args.shots.split(",") if s.strip()]:
            loc, target, lens = SHOTS[shot]
            cam.location = loc
            cam.data.lens = lens
            look_at(cam, target)
            out_png = OUT_DIR / f"{args.tag}_{shot}.png"
            scene.render.filepath = str(out_png)
            t_r = time.time()
            bpy.ops.render.render(write_still=True)
            info["shots"][shot] = {"file": str(out_png), "seconds": round(time.time() - t_r, 2)}
        # reset camera to full for saved blend
        loc, target, lens = SHOTS["full"]
        cam.location = loc
        cam.data.lens = lens
        look_at(cam, target)

    if args.save_blend:
        blend_path = OUT_DIR / f"{args.tag}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        info["blend"] = str(blend_path)

    info["total_seconds"] = round(time.time() - t0, 2)
    summary_path = OUT_DIR / f"{args.tag}_summary.json"
    summary_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY " + json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
