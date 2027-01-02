"""Dedicated viewer.blend process only. Compare both tails in a single solve."""
import json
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


def prepare():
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
                    TOP + .011 + .16*np.maximum(t-.13, 0))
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
                    faces.extend([quad[:3], [quad[0], quad[2], quad[3]]])
        posed = np.column_stack(layout(u, w))
        # Linear depth scaling preserves the order of the two decorative layers.
        posed[:, 2] += .06*(z - (.14 - .4*u))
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


def nedo(proxy, collider, bed, directory, quality):
    scene = bpy.context.scene
    mod = cb.setup_nedo(scene, proxy, collider, cache_dir=directory, quality=quality)
    proxy.nedo_obj.pin_target_object = None
    bed.nedo_obj.role = "COLLIDER"
    scene.nedo_scene.sync_timeline = False
    scene.nedo_scene.enable_joint_body_dat = False
    scene.nedo_scene.body_contact_radius = .008
    return mod.bridge.get_session()


def bake(kind, proxy, collider, bed):
    scene = bpy.context.scene
    path = OUT / (kind+".pc2")
    t0 = time.perf_counter()
    if kind == "nedo":
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            session = nedo(proxy, collider, bed, folder, "BALANCED")
            result = cb.bake_nedo(scene, [proxy], 1, END, folder)
            cache, = result["cache_files"]
            _, data = cb.read_pc2(cache)
            session.reset(scene, restore_meshes=True)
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
    return elapsed, data


def main(kind):
    scene = bpy.context.scene
    body, proxy, collider, bed, ids, pins, original, bow_edges = prepare()
    if kind == "fit":
        scene.render.filepath = str(OUT/"fit.png")
        bpy.ops.render.render(write_still=True)
        return
    assert kind in ("nedo", "cloth")
    seconds, cache = bake(kind, proxy, collider, bed)
    sides = [set(side) for side in ids]
    faces = [[tuple(p.vertices) for p in body.data.polygons if side.issuperset(p.vertices)] for side in sides]
    edges = np.array([e.vertices[:] for e in body.data.edges])
    seams = edges[np.isin(edges, ids[0]+ids[1]).sum(axis=1)==1]
    def lengths(v):
        return np.linalg.norm(v[seams[:,0]]-v[seams[:,1]], axis=1)
    skin = cb._bvh_from_eval(collider, bpy.context.evaluated_depsgraph_get())[0]
    body.data.calc_loop_triangles()
    trim = [set(t.vertices) for t in body.data.loop_triangles
            if body.material_slots[t.material_index].name in {"后蝴蝶结", "后蝴蝶结内"}]
    triangles = [tuple(f) for f in trim]
    def self_pairs(v):
        tree = BVHTree.FromPolygons(v, triangles, all_triangles=True)
        return sum(i < j and trim[i].isdisjoint(trim[j]) for i,j in tree.overlap(tree))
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
        trees = [BVHTree.FromPolygons(v, f) for f in faces]
        records.append(dict(frame=frame, pair=len(trees[0].overlap(trees[1])),
            body=sum(len(t.overlap(skin)) for t in trees),
            trim_self=self_pairs(v),
            bow_extension_mm=float((np.linalg.norm(v[a]-v[b],axis=1)-rest_lengths).max()*1000),
            seam_mm=float((lengths(v)-lengths(original)).max(initial=0)*1000),
            clearance_mm=float((v[ids[0]+ids[1],2].min()-TOP)*1000),
            tips_mm=[float((p[i,2]-TOP)*1000) for i in (ROWS*COLS-3,-3)],
            pin_mm=float(np.linalg.norm(p[pins]-cache[0,pins],axis=1).max()*1000)))
    metrics = cb.evaluate_frames(scene, proxy, bed, 1, END, rest)
    report = dict(backend=kind, seconds=seconds, original_self=self_pairs(original), proxy=metrics, visible=records)
    (OUT/(kind+".json")).write_text(json.dumps(report, indent=2), encoding="utf8")
    print("RESULT", kind, seconds, metrics["max_self_pairs"], metrics["stretch_p95"],
          records[0], records[-1], flush=True)
    scene.render.filepath = str(OUT/(kind+".png"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(sys.argv[-1])
