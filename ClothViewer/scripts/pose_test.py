"""Quick pose preview: blender -b _work/base.blend --python pose_test.py -- recline"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import pose_lib as pl  # noqa: E402
import cv_props  # noqa: E402

WORK = ROOT / "ClothViewer" / "_work"

CAMS = {
    "recline": {
        "front": ((1.05, -2.15, 1.05), (0.0, 0.12, 0.55), 62),
        "side": ((2.2, 0.25, 0.85), (0.0, 0.2, 0.55), 62),
        "legs": ((0.45, -1.25, 0.62), (0.0, -0.12, 0.5), 72),
        "feet": ((0.55, -0.85, 0.5), (0.02, -0.32, 0.45), 85),
    },
    "lying": {
        "front": ((0.0, -1.85, 0.62), (0.0, 0.5, 0.38), 55),
        "side": ((2.1, 0.55, 0.55), (0.0, 0.6, 0.35), 62),
        "soles": ((0.15, -1.05, 0.82), (0.0, -0.2, 0.68), 80),
        "top": ((0.0, 0.55, 2.3), (0.0, 0.55, 0.2), 55),
    },
}


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["recline"]
    name = argv[0]
    arm = bpy.data.objects["Human.rig"]
    if arm.animation_data:
        arm.animation_data.action = None
    if name == "recline":
        pl.apply_ops(arm, pl.RECLINE_OPS)
        cv_props.make_chaise()
    elif name == "lying":
        pl.apply_ops(arm, pl.LYING_OPS)
        cv_props.make_mat()
    scene = bpy.context.scene
    scene.render.resolution_x = 480
    scene.render.resolution_y = 640
    scene.cycles.samples = 16
    cam = scene.camera
    for shot, (loc, tgt, lens) in CAMS[name].items():
        cam.location = loc
        cam.data.lens = lens
        look_at(cam, tgt)
        scene.render.filepath = str(WORK / f"pose_{name}_{shot}.png")
        bpy.ops.render.render(write_still=True)
    print("POSE DONE", name)


if __name__ == "__main__":
    main()
