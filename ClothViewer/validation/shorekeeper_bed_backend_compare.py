"""Dedicated viewer.blend process only. Compare both tails in a single solve."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cloth_backends as cb

OUT = ROOT / "_work/bed_pair"
TOP = .122
ROWS, COLS = 22, 5
END = 48


def points(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    xyz = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    return xyz


def create(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def prepare(depth_scale=.06, clearance=.011, fit_layers=False, quads=False, smooth_steps=0):
    scene = bpy.context.scene
    scene.cv.character = "SHORE"
    scene.cv.pose = "lying"
    scene.frame_set(1)
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, END
    arm = bpy.data.objects["Shore.rig"]
    assert arm.animation_data.action.name == "Shore_lying"
    arm.animation_data.action = None
    for bone in arm.pose.bones:
        if bone.name.startswith(("腕.", "ひじ.", "手首.")):
            bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    head = arm.pose.bones["頭"]
    head.matrix = Matrix.Translation((0, 0, .048)) @ head.matrix
    bpy.context.view_layer.update()
    for obj in scene.objects:
        if obj.get("cv_prop") or obj.name in ("Floor", "BackWall"):
            obj.hide_set(True)
            obj.hide_render = True
    src = bpy.data.objects["Shore_Body"]
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(src.evaluated_get(dg), depsgraph=dg)
    body = bpy.data.objects.new("Posed", mesh)
    scene.collection.objects.link(body)
    assert src.matrix_world == Matrix.Identity(4)
    xyz = np.array([v.co[:] for v in mesh.vertices])
    assert len(xyz) == len(src.data.vertices)
    src.hide_viewport = src.hide_render = True
    names = [s.name for s in src.material_slots]
    skin = {"腿", "MI_Down", "胸口", "face", "MI_Hair", "衣服"}
    skin_faces, bow = [], set()
    for p in mesh.polygons:
        mat = names[p.material_index]
        if mat in skin:
            skin_faces.append(tuple(p.vertices))
        if mat in {"后蝴蝶结", "后蝴蝶结内"}:
            bow.update(p.vertices)
    used = sorted({v for face in skin_faces for v in face})
    lookup = dict(zip(used, range(len(used))))
    collider = create("SupportBody", xyz[used], [[lookup[v] for v in f] for f in skin_faces])
    collider.display_type = "WIRE"
    collider.hide_render = True
    print("BED body clearance mm", (xyz[used, 2].min() - TOP)*1000, flush=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, .25, TOP-.05))
    bed = bpy.context.object
    bed.name = "Bed"
    bed.dimensions = (1.6, 2.15, .1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mat = bpy.data.materials.new("Linen")
    mat.diffuse_color = (.12, .15, .20, 1)
    bed.data.materials.append(mat)

    # Dress the frozen pose before binding: lay the two tails out sideways,
    # retaining their sculpted trim, UVs and original polygon connectivity.
    groups = [g.name for g in src.vertex_groups]
    ids, verts, faces, pins = [], [], [], []
    edges = np.array([e.vertices[:] for e in mesh.edges])
    original = xyz.copy()
    for side, sign in (("L", 1), ("R", -1)):
        selected = [i for i in sorted(bow) if any(
            groups[g.group].startswith("飘带") and groups[g.group].endswith("." + side) and g.weight > 0
            for g in src.data.vertices[i].groups)]
        assert len(selected) > 1000
        ids.append(selected)
        seam = edges[np.isin(edges, selected).sum(axis=1)==1].ravel()
        patch = selected + sorted(set(seam)-set(selected))
        x, y, z = original[patch].T.copy()
        u = .48 - y
        w = sign*x - .09
        def layout(t, offset):
            return (sign*(.09 + .8*t + .6*offset), .48 - .6*t + .8*offset,
                    TOP + clearance + .16*np.maximum(t-.13, 0))
        height = np.linspace(u.min(), u.max(), ROWS)
        widths = []
        for t in height:
            strip = w[np.abs(u-t) <= .04]
            widths.append((strip.min()-.004, strip.max()+.004))
        for row, (t, bounds) in enumerate(zip(height, widths)):
            for j, offset in enumerate(np.linspace(*bounds, COLS)):
                k = len(verts)
                verts.append(layout(t, offset))
                if row == 0:
                    pins.append(k)
                if row and j:
                    quad = [k-COLS-1, k-1, k, k-COLS]
                    faces.extend([quad] if quads else [quad[:3], [quad[0], quad[2], quad[3]]])
        posed = np.column_stack(layout(u, w))
        depth = z - (.14 - .4*u)
        if fit_layers:
            # Place the shared contact sheet under the innermost face, rather
            # than blindly flattening both materials onto its center. Use the
            # same depth reference for both so their order is preserved.
            bottom = np.array([depth[np.abs(u-t) <= .04].min() for t in height])
            depth -= np.interp(u, height, bottom)
            # Blend back into the unmodified bow at the attachment.
            blend = np.clip((u-height[0])/.12, 0, 1)
            blend = blend**2*(3-2*blend)
            posed[:, 2] += (1-blend)*.06*(z-(.14-.4*u)) + blend*depth_scale*depth
        else:
            posed[:, 2] += depth_scale*depth
        xyz[patch] = posed
    assert set(ids[0]).isdisjoint(ids[1])
    seams = edges[np.isin(edges, ids[0]+ids[1]).sum(axis=1)==1]
    def span(v):
        return np.linalg.norm(v[seams[:,0]]-v[seams[:,1]], axis=1)
    bow_edges = edges[np.isin(edges, list(bow)).all(axis=1)]
    def extension(v):
        a,b = bow_edges.T
        return np.linalg.norm(v[a]-v[b],axis=1)-np.linalg.norm(original[a]-original[b],axis=1)
    print("BED fitting",len(seams), (span(xyz)-span(original)).max(initial=0),extension(xyz).max())
    mesh.vertices.foreach_set("co", xyz.astype(np.float32).ravel())
    mesh.update()
    proxy = create("TwinTails", verts, faces)
    proxy.vertex_groups.new(name="Support").add(pins, 1, "REPLACE")
    proxy.hide_render = True
    proxy.display_type = "WIRE"
    group = body.vertex_groups.new(name="Tails")
    group.add(ids[0]+ids[1], 1, "REPLACE")
    deform = body.modifiers.new("Follow fabric", "SURFACE_DEFORM")
    deform.target = proxy
    deform.vertex_group = group.name
    deform.use_sparse_bind = True
    bpy.context.view_layer.update()
    with bpy.context.temp_override(object=body, active_object=body):
        bpy.ops.object.surfacedeform_bind(modifier=deform.name)
    assert deform.is_bound
    if smooth_steps:
        smooth = body.modifiers.new("Preserve trim shape", "CORRECTIVE_SMOOTH")
        smooth.rest_source = "BIND"
        smooth.vertex_group = group.name
        smooth.use_pin_boundary = True
        smooth.iterations = smooth_steps
        with bpy.context.temp_override(object=body, active_object=body):
            bpy.ops.object.correctivesmooth_bind(modifier=smooth.name)
        assert smooth.is_bind
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 8
    scene.render.resolution_x, scene.render.resolution_y = 840, 540
    scene.render.resolution_percentage = 100
    cam = scene.camera
    cam.location = (1.25, -1.25, 1.6)
    cam.rotation_euler = (Vector((0, .36, .22))-cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 45
    OUT.mkdir(exist_ok=True, parents=True)
    return body, proxy, collider, bed, ids, pins, original, bow_edges


def nedo(proxy, collider, bed, directory, quality, device="CPU"):
    if device == "CUDA":
        if folder := os.environ.get("CV_NEDO_TORCH_DIR"):
            sys.path.insert(0, str(Path(folder).resolve()))
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA requires a working CUDA PyTorch in Blender Python")
        print("CUDA", torch.__version__, torch.cuda.get_device_name(), flush=True)
    scene = bpy.context.scene
    mod = cb.setup_nedo(scene, proxy, collider, cache_dir=directory, quality=quality)
    proxy.nedo_obj.pin_target_object = None
    bed.nedo_obj.role = "COLLIDER"
    scene.nedo_scene.sync_timeline = False
    scene.nedo_scene.enable_joint_body_dat = False
    scene.nedo_scene.body_contact_radius = .008
    scene.nedo_scene.backend = device
    return mod.bridge.get_session()


def encoder_status(session):
    solvers = [entry.solver for entry in session.entries.values()]
    return [{"backend": s.backend_name, "encoder": getattr(s._encoder, "name", None),
             "warning": s.device_warning} for s in solvers]


def export_scene(proxy, collider, bed, pins, path):
    def triangles(obj):
        obj.data.calc_loop_triangles()
        return [tuple(t.vertices) for t in obj.data.loop_triangles]
    np.savez_compressed(path, rest=points(proxy), cloth_faces=triangles(proxy), pins=pins,
                        collider=points(collider), collider_faces=triangles(collider),
                        bed_center=list(bed.location), bed_size=list(bed.dimensions),
                        frames=END, fps=bpy.context.scene.render.fps)


class VisibleContact:
    """Measure intersections on the rendered mesh, excluding shared vertices."""

    def __init__(self, body, collider, ids):
        sides = list(map(set, ids))
        self.faces = [[tuple(p.vertices) for p in body.data.polygons if side.issuperset(p.vertices)]
                      for side in sides]
        self.skin = cb._bvh_from_eval(collider, bpy.context.evaluated_depsgraph_get())[0]
        body.data.calc_loop_triangles()
        trim_data = [(tuple(t.vertices), body.material_slots[t.material_index].name)
                     for t in body.data.loop_triangles
                     if body.material_slots[t.material_index].name in {"后蝴蝶结", "后蝴蝶结内"}]
        self.triangles = [f for f, _ in trim_data]
        self.trim = list(map(set, self.triangles))
        self.layers = [name for _, name in trim_data]
        moved = sides[0] | sides[1]
        self.moving = [not f.isdisjoint(moved) for f in self.trim]
        self.tail_ids = ids[0]+ids[1]

    def self_pairs(self, v):
        tree = BVHTree.FromPolygons(v, self.triangles, all_triangles=True)
        counts = dict(cross_layer=0, same_layer=0, fixed=0)
        for i,j in tree.overlap(tree):
            if i < j and self.trim[i].isdisjoint(self.trim[j]):
                key = ("fixed" if not (self.moving[i] or self.moving[j]) else
                       "same_layer" if self.layers[i] == self.layers[j] else "cross_layer")
                counts[key] += 1
        return counts

    def measure(self, v):
        trees = [BVHTree.FromPolygons(v, f) for f in self.faces]
        overlap = self.self_pairs(v)
        return dict(pair=len(trees[0].overlap(trees[1])),
                    body=sum(len(t.overlap(self.skin)) for t in trees),
                    trim_self=sum(overlap.values()), trim_breakdown=overlap,
                    clearance_mm=float((v[self.tail_ids, 2].min()-TOP)*1000))


def bake(kind, proxy, collider, bed, path, device):
    scene = bpy.context.scene
    devices = []
    t0 = time.perf_counter()
    if kind == "nedo":
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            session = nedo(proxy, collider, bed, folder, "BALANCED", device)
            ctx = bpy.context
            job = session.begin_bake(ctx, 1, END, mode="POINT_CACHE")
            if job is None:
                raise RuntimeError("NeDO did not start baking")
            steps = []
            try:
                for frame in range(1, END+1):
                    start_step = time.perf_counter()
                    session.step_bake_frame(ctx, job, frame)
                    steps.append(time.perf_counter()-start_step)
                devices = encoder_status(session)
            except Exception:
                session.finish_bake(ctx, job, keep_output=False)
                raise
            session.finish_bake(ctx, job)
            cache, = Path(folder).glob("*.pc2")
            _, data = cb.read_pc2(cache)
            cb.detach_cache_modifier(proxy)
            for obj in (bed, collider, proxy):
                obj.nedo_obj.role = "NONE"
    else:
        bed.modifiers.new("Contact", "COLLISION")
        bed.collision.thickness_outer = .003
        bed.collision.cloth_friction = 5
        mod = cb.setup_legacy(scene, proxy, collider, end=END)
        mod.settings.mass = .01
        mod.settings.bending_stiffness = .15
        mod.settings.quality = 10
        mod.collision_settings.distance_min = .005
        mod.collision_settings.collision_quality = 5
        data = []
        for frame in range(1, END+1):
            scene.frame_set(frame)
            data.append(points(proxy))
        data = np.asarray(data)
        proxy.modifiers.remove(mod)
    elapsed = time.perf_counter()-t0
    assert data.shape == (END, ROWS*COLS*2, 3)
    cb.write_pc2(path, data, 1)
    cb.attach_cache_modifier(proxy, path, 1)
    return elapsed, data, devices, steps if kind == "nedo" else []


def main(kind, depth_scale=.06, clearance=.011, label=None, device="CPU", render=True,
         fit_layers=False, quads=False, smooth_steps=0):
    scene = bpy.context.scene
    body, proxy, collider, bed, ids, pins, original, bow_edges = prepare(
        depth_scale, clearance, fit_layers, quads, smooth_steps)
    if kind == "fit":
        scene.render.filepath = str(OUT/"fit.png")
        bpy.ops.render.render(write_still=True)
        return
    label = label or kind
    if kind == "export":
        export_scene(proxy, collider, bed, pins, OUT/(label+".npz"))
        return
    if kind == "newton":
        with np.load(OUT/(label+"_frames.npz"), allow_pickle=False) as report:
            if not np.allclose(points(proxy), report["rest"], atol=1e-6):
                raise ValueError("Newton replay does not match the Blender rest mesh")
            cache, seconds, devices, steps = report["frames"], float(report["seconds"]), [], []
            if cache.shape != (END, len(proxy.data.vertices), 3) or not np.isfinite(cache).all():
                raise ValueError("Invalid Newton simulation frames")
        path = OUT/(label+".pc2")
        cb.write_pc2(path, cache, 1)
        cb.attach_cache_modifier(proxy, path, 1)
    else:
        seconds, cache, devices, steps = bake(kind, proxy, collider, bed, OUT/(label+".pc2"), device)
    contact = VisibleContact(body, collider, ids)
    edges = np.array([e.vertices[:] for e in body.data.edges])
    seams = edges[np.isin(edges, ids[0]+ids[1]).sum(axis=1)==1]
    def lengths(v):
        return np.linalg.norm(v[seams[:,0]]-v[seams[:,1]], axis=1)
    a,b = bow_edges.T
    rest_lengths = np.linalg.norm(original[a]-original[b],axis=1)
    rest = cb.rest_edge_lengths(proxy)
    records = []
    for frame in range(1, END+1):
        scene.frame_set(frame)
        p = points(proxy)
        assert np.allclose(p, cache[frame-1], atol=1e-5), frame
        v = points(body)
        assert np.isfinite(v).all()
        records.append(dict(frame=frame, **contact.measure(v),
            bow_extension_mm=float((np.linalg.norm(v[a]-v[b],axis=1)-rest_lengths).max()*1000),
            seam_mm=float((lengths(v)-lengths(original)).max(initial=0)*1000),
            tips_mm=[float((p[i,2]-TOP)*1000) for i in (ROWS*COLS-3,-3)],
            pin_mm=float(np.linalg.norm(p[pins]-cache[0,pins],axis=1).max()*1000)))
    metrics = cb.evaluate_frames(scene, proxy, bed, 1, END, rest)
    original_overlap = contact.self_pairs(original)
    report = dict(backend=kind, device=device, encoders=devices, seconds=seconds,
                  depth_scale=depth_scale, clearance=clearance,
                  fit_layers=fit_layers, quads=quads, nedo_step_ms=[t*1000 for t in steps],
                  smooth_steps=smooth_steps,
                  original_self=sum(original_overlap.values()), original_breakdown=original_overlap,
                  proxy=metrics, visible=records)
    (OUT/(label+".json")).write_text(json.dumps(report, indent=2), encoding="utf8")
    if device == "CUDA" and (not devices or any(d["encoder"] != "CUDA" for d in devices)):
        raise RuntimeError(f"CUDA was requested but not used: {devices}")
    print("RESULT", kind, seconds, metrics["max_self_pairs"], metrics["stretch_p95"],
          records[0], records[-1], flush=True)
    if render:
        scene.render.filepath = str(OUT/(label+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", choices=("fit", "nedo", "cloth", "export", "newton"))
    parser.add_argument("--depth-scale", type=float, default=.06)
    parser.add_argument("--clearance", type=float, default=.011)
    parser.add_argument("--label")
    parser.add_argument("--device", choices=("CPU", "CUDA"), default="CPU")
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--fit-layers", action="store_true")
    parser.add_argument("--quads", action="store_true")
    parser.add_argument("--smooth-steps", type=int, default=0)
    options = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(options.backend, options.depth_scale, options.clearance, options.label,
         options.device, not options.no_render, options.fit_layers, options.quads, options.smooth_steps)
