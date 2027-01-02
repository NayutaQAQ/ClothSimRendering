"""Validate the lab pose against evaluated meshes, without saving a .blend."""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
import interaction_lab as lab

scene = bpy.context.scene
assert scene.cv.character == "SHORE" and scene.cv.pose == "idle"
bpy.context.view_layer.update()


def measure(a):
    m = a.body.data
    ids = set(a.ids)
    ribbon = [tuple(p.vertices) for p in m.polygons if all(i in ids for i in p.vertices)]
    legs = [tuple(p.vertices) for p in m.polygons if a.body.material_slots[p.material_index].name == "腿"]
    print("Faces", len(legs), len(ribbon), "Driven", len(ids), flush=True)
    assert legs and ribbon
    coords = np.empty(len(m.vertices) * 3, np.float32)
    data = []
    for i in range(300):
        x = math.sin(i * math.pi / 30) if i < 120 else 0
        a.shift = Vector((0.1 * x, 0, 0))
        a.angle = 0.35 * x
        a.goal = a.base["手首.L"] + Vector((0, 0.15, 0.1))
        a.pose()
        a.step()
        a.write_sheet()
        bpy.context.view_layer.update()
        error = (a.pb["手首.L"].head - a.goal - a.shift).length
        ev = a.body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        ev.data.vertices.foreach_get("co", coords)
        vertices = coords.reshape(-1, 3) - np.array(a.shift)
        if i == 0:
            surface = BVHTree.FromPolygons(vertices, legs)
        pairs = surface.overlap(BVHTree.FromPolygons(vertices, ribbon))
        sh = a.sheet
        lengths = sh.strains()
        data.append(
            [
                i,
                *a.hair.x[-1],
                *(sh.x[-3] - np.array(a.shift)),
                np.percentile(lengths, 95),
                lengths.max(),
                sh.depth,
                sh.contacts,
                len(pairs),
                error,
            ]
        )
    data = np.array(data)
    print(
        "MAX",
        data.max(axis=0),
        "intersecting frames",
        np.count_nonzero(data[:, 11]),
        "final motion",
        np.ptp(data[-30:, 1:7], axis=0),
        flush=True,
    )
    np.savetxt(
        root / "_work/interaction/motion.csv",
        data,
        delimiter=",",
        header="step,hx,hy,hz,rx,ry,rz,p95,max,depth,corrections,leg_pairs,wrist_error",
    )
    assert data[:, 11].max() == 0, "visible ribbon intersects leg triangles"
    assert np.isfinite(data).all() and data[:, 12].max() < 0.01
    assert data[:, 7].max() <= 1.1 and data[:, 10].max() > 0
    assert np.linalg.norm(np.ptp(data[-30:, 1:4], axis=0)) < 0.002
    assert np.ptp(data[:, 4]) > 0.03


for j in range(5):
    a = lab.Session(scene)
    try:
        if j == 0:
            measure(a)
    finally:
        a.close()
        bpy.context.view_layer.update()
    assert not a.body.data.shape_keys and a.arm.animation_data.action.name == "Shore_idle"
    assert not any(o.name.startswith("CV_Lab_") for o in scene.objects)
print("RESTORE PASS")
