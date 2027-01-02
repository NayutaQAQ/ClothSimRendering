"""Check the visible cloth/leg meshes and relative hair motion over 300 steps."""

import json
import math
from pathlib import Path
import sys
import time

import bpy
from mathutils import Quaternion, Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
import interaction_lab as lab

scene = bpy.context.scene
assert scene.cv.character == "SHORE" and scene.cv.pose == "idle"
bpy.context.view_layer.update()
stress = "--stress" in sys.argv


def measure(a):
    m = a.body.data
    names = [s.name for s in a.body.material_slots]
    faces = [tuple(p.vertices) for p in m.polygons]
    legs = [f for f, p in zip(faces, m.polygons) if names[p.material_index] == "腿"]
    cloth_faces = {}
    for name, (ids, _, _, _) in a.sheets.items():
        driven = set(ids)
        cloth_faces[name] = [f for f in faces if all(i in driven for i in f)]
        assert cloth_faces[name]
    assert legs and len(a.hair) == 14 and len(cloth_faces) == 6

    def compact(polygons):
        used = sorted({i for face in polygons for i in face})
        local = {i: j for j, i in enumerate(used)}
        return used, [tuple(local[i] for i in face) for face in polygons]

    leg_ids, leg_faces = compact(legs)
    parts = {name: compact(faces) for name, faces in cloth_faces.items()}
    coords = np.empty(len(m.vertices) * 3, np.float32)
    t0 = time.perf_counter()
    steps = []
    pair_gaps = {}
    for i in range(300):
        x = math.sin(i * math.pi / 30) if i < 120 else 0
        if stress and i < 120:
            phase = i * math.pi / 30
            a.shift = Vector((0.18 * x, 0.10 * math.sin(1.7 * phase), 0.06 * math.sin(0.5 * phase) ** 2))
            a.angle = 0.62 * math.sin(1.3 * phase)
        else:
            a.shift = Vector((0.1 * x, 0, 0))
            a.angle = 0.35 * x
        a.goal = a.base["手首.L"] + Vector((0, 0.15, 0.1))
        a.pose()
        a.step()
        a.write_sheets()
        bpy.context.view_layer.update()
        error = (a.pb["手首.L"].head - a.goal - a.shift).length
        ev = a.body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        ev.data.vertices.foreach_get("co", coords)
        vertices = coords.reshape(-1, 3) - np.array(a.shift)
        if i == 0:
            surface = BVHTree.FromPolygons(vertices[leg_ids], leg_faces)
        cloth_points = {
            name: sheet.x.copy()
            for name, (_, _, sheet, _) in a.sheets.items()
        }
        trees = {}
        for name, points in cloth_points.items():
            tree = KDTree(len(points))
            for index, point in enumerate(points):
                tree.insert(Vector(point), index)
            tree.balance()
            trees[name] = tree
        for left_index, left in enumerate(cloth_points):
            for right in list(cloth_points)[left_index + 1 :]:
                closest = min(
                    trees[right].find(Vector(point))[2]
                    for point in cloth_points[left]
                )
                key = (left, right)
                pair_gaps[key] = min(pair_gaps.get(key, float("inf")), closest)
        turn = Quaternion((0, 0, 1), -a.angle)
        head = a.base["頭"] + a.shift
        steps.append(
            {
                "wrist_error": error,
                "hair": {name: list(turn @ (a.pb[bones[-1]].tail - head)) for name, bones in lab.HAIR_CHAINS},
                "cloth": {
                    name: {
                        "p95": float(np.percentile(sheet.strains(), 95)),
                        "max": float(sheet.strains().max()),
                        "group_max": [
                            float(np.max(np.linalg.norm(sheet.x[left] - sheet.x[right], axis=1) / rest))
                            for left, right, rest, _ in sheet.groups
                        ],
                        "depth": sheet.depth,
                        "contacts": sheet.contacts,
                        "leg_pairs": len(
                            surface.overlap(BVHTree.FromPolygons(vertices[parts[name][0]], parts[name][1]))
                        ),
                    }
                    for name, (_, _, sheet, _) in a.sheets.items()
                },
            }
        )
    print("GEOMETRY_SECONDS", round(time.perf_counter() - t0, 2))
    for name, sim in a.hair.items():
        tip = np.array([s["hair"][name] for s in steps])
        span = np.ptp(tip, axis=0).max()
        drift = np.ptp(tip[-30:], axis=0).max()
        print(
            "HAIR", name, len(sim.edges), "span_mm", round(span * 1000, 3), "drift_mm", round(drift * 1000, 3)
        )
        assert np.isfinite(tip).all() and span > 0.003 and drift < 0.002
    for (left, right), gap in sorted(pair_gaps.items(), key=lambda item: item[1])[:8]:
        print("CLOTH_PAIR_GAP_MM", left, right, round(gap * 1000, 2))
    for name, (ids, _, sheet, _) in a.sheets.items():
        stats = [s["cloth"][name] for s in steps]
        print(
            "CLOTH",
            name,
            len(sheet.x),
            len(ids),
            len(cloth_faces[name]),
            {k: round(max(s[k] for s in stats), 5) for k in stats[0] if isinstance(stats[0][k], (int, float))},
            "intersecting_steps",
            sum(s["leg_pairs"] > 0 for s in stats),
            flush=True,
        )
        for group_index in range(len(sheet.groups)):
            print(
                "CLOTH_GROUP_MAX",
                name,
                group_index,
                round(max(s["group_max"][group_index] for s in stats), 5),
            )
    filename = "motion_expanded_stress.json" if stress else "motion_expanded.json"
    (root / "_work/interaction" / filename).write_text(json.dumps(steps), encoding="utf-8")
    assert max(s["wrist_error"] for s in steps) < 0.01
    for name in cloth_faces:
        stats = [s["cloth"][name] for s in steps]
        assert all(
            np.isfinite([value for value in s.values() if isinstance(value, (int, float))]).all()
            and np.isfinite(s["group_max"]).all()
            for s in stats
        )
        assert max(s["leg_pairs"] for s in stats) == 0, f"{name} intersects leg triangles"
        assert max(s["p95"] for s in stats) <= 1.1, f"{name} exceeds structural strain target"


for i in range(5):
    session = lab.Session(scene)
    try:
        if i == 0:
            measure(session)
    finally:
        session.close()
        bpy.context.view_layer.update()
    assert not session.body.data.shape_keys
    assert session.arm.animation_data.action.name == "Shore_idle"
    assert not any(obj.name.startswith("CV_Lab_") for obj in scene.objects)
print("RESTORE PASS")
