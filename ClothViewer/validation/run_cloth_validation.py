"""Small-scale cloth validation: flared skirt on the walking MakeHuman character.

Run: ClothViewer/BlenderPortable/blender.exe --background ClothViewer/viewer.blend \
        --python ClothViewer/validation/run_cloth_validation.py
Outputs JSON + renders under ClothViewer/validation/out/.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import cloth_backends as cb  # noqa: E402

OUT = ROOT / "ClothViewer" / "validation" / "out"
OUT.mkdir(parents=True, exist_ok=True)
START, END = 1, 24
FPS = 24


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def set_walk_action(arm):
    act = bpy.data.actions.get("walk")
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    if getattr(arm.animation_data, "action_slot", None) is None and getattr(act, "slots", None):
        arm.animation_data.action_slot = act.slots[0]
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = START, END
    scene.render.fps = FPS
    scene.frame_set(START)


def make_skirt(name="CV_TestSkirt", segs=56, rings=14, z_top=0.955, z_hem=0.56):
    """Flared, softly pleated skirt fitted around the walk pose at frame 1; top ring is pinned."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = []
    cy = -0.035
    for r in range(rings):
        t = r / (rings - 1)
        z = z_top + (z_hem - z_top) * t
        rx = 0.175 + (0.355 - 0.175) * (t ** 0.85)
        ry = 0.135 + (0.335 - 0.135) * (t ** 0.85)
        pleat = 0.022 * t * t
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            k = 1.0 + pleat / max(rx, 0.05) * math.sin(9.0 * a)
            x = rx * math.cos(a) * k
            y = cy + ry * math.sin(a) * k
            ring.append(bm.verts.new((x, y, z)))
        verts.append(ring)
    for r in range(rings - 1):
        for s in range(segs):
            a, b = verts[r][s], verts[r][(s + 1) % segs]
            c, d = verts[r + 1][(s + 1) % segs], verts[r + 1][s]
            bm.faces.new((a, b, c, d))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for p in mesh.polygons:
        p.use_smooth = True
    vg = obj.vertex_groups.new(name="Support")
    vg.add(list(range(segs)), 1.0, "REPLACE")
    # light soft fabric material
    mat = bpy.data.materials.new("CV_TestSkirt_Fabric")
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.78, 0.56, 0.60, 1.0)
    b.inputs["Roughness"].default_value = 0.62
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.4
    mesh.materials.append(mat)
    return obj


def setup_scene():
    scene = bpy.context.scene
    arm = bpy.data.objects["Human.rig"]
    set_walk_action(arm)
    for o in bpy.data.objects:
        if o.name.startswith(("Top_", "Hair_")):
            o.hide_render = True
            try:
                o.hide_set(True)
            except Exception:
                pass
    collider = bpy.data.objects["Human_Legs"]
    collider.hide_viewport = False
    collider.hide_render = True
    try:
        collider.hide_set(False)
    except Exception:
        pass
    # camera + render
    cam = scene.camera
    cam.location = (1.55, -2.25, 1.02)
    cam.data.lens = 62.0
    look_at(cam, (0.0, -0.02, 0.72))
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 560
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    # brighter backdrop for validation readability
    scene.view_settings.exposure = 0.35
    return scene, collider


def render_frames(prefix, frames):
    scene = bpy.context.scene
    paths = []
    for f in frames:
        scene.frame_set(f)
        path = OUT / f"{prefix}_f{f:02d}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        paths.append(str(path))
    return paths


def main():
    scene, collider = setup_scene()
    skirt = make_skirt()
    # initial clearance check at frame 1
    pre = cb.measure_frame(scene, skirt, collider, START, cb.rest_edge_lengths(skirt))
    print("INITIAL", json.dumps(pre))

    report = {"frames": [START, END], "fps": FPS, "garment": "CV_TestSkirt", "initial": pre}

    # 1) NeDO primary
    cache_dir = OUT / "nedo_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    nedo = None
    if cb.nedo_available():
        try:
            cb.setup_nedo(scene, skirt, collider, cache_dir=cache_dir)
            b = cb.bake_nedo(scene, [skirt], START, END, cache_dir=cache_dir)
            edges_rest = cb.rest_edge_lengths(skirt)
            metrics = cb.evaluate_frames(scene, skirt, collider, START, END, edges_rest)
            nedo = {**b, "metrics": metrics}
            print("NEDO", json.dumps({k: v for k, v in nedo.items() if k != "metrics"}))
            print("NEDO_METRICS", json.dumps({k: v for k, v in metrics.items() if k != "frames"}))
            nedo["renders"] = render_frames("nedo", [1, 12, 24])
            report["nedo"] = nedo
        except Exception as e:
            import traceback
            traceback.print_exc()
            report["nedo_error"] = f"{type(e).__name__}: {e}"
    else:
        report["nedo_error"] = "nedo_sim unavailable"
    cb.clear_nedo(scene, [skirt], collider)
    scene.frame_set(START)

    # 2) legacy Blender Cloth fallback (also run standalone to compare quality/time)
    try:
        cb.setup_legacy(scene, skirt, collider, start=START, end=END)
        b = cb.bake_legacy(scene, [skirt], START, END)
        edges_rest = cb.rest_edge_lengths(skirt)
        metrics = cb.evaluate_frames(scene, skirt, collider, START, END, edges_rest)
        cloth = {**b, "metrics": metrics}
        print("CLOTH", json.dumps({k: v for k, v in cloth.items() if k != "metrics"}))
        print("CLOTH_METRICS", json.dumps({k: v for k, v in metrics.items() if k != "frames"}))
        cloth["renders"] = render_frames("cloth", [1, 12, 24])
        report["cloth"] = cloth
    except Exception as e:
        import traceback
        traceback.print_exc()
        report["cloth_error"] = f"{type(e).__name__}: {e}"

    (OUT / "validation_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("VALIDATION_SAVED", str(OUT / "validation_report.json"))


if __name__ == "__main__":
    main()
