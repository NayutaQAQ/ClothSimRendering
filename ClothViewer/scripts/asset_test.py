"""Preview asset import: blender -b _work/base.blend --python asset_test.py -- topkey hairkey"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import asset_lib  # noqa: E402
import catalog  # noqa: E402

WORK = ROOT / "ClothViewer" / "_work"


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["offshoulder_top", "long01"]
    top_key, hair_key = argv[0], argv[1]
    human = bpy.data.objects["Human"]
    arm = bpy.data.objects["Human.rig"]
    if top_key != "none":
        entry = next(e for e in catalog.CLOTHES if e[0] == top_key)
        info = catalog.resolve(entry)
        top = asset_lib.import_mh_asset(info["obj"], info["folder"], f"Top_{top_key}", is_hair=False, rough_default=info["rough"], tint=info["tint"])
        asset_lib.fit_and_bind(top, arm, human, is_hair=False)
        xs = [v.co.x for v in top.data.vertices]; ys = [v.co.y for v in top.data.vertices]; zs = [v.co.z for v in top.data.vertices]
        print("TOP BBOX", top_key, round(min(xs), 3), round(max(xs), 3), round(min(ys), 3), round(max(ys), 3), round(min(zs), 3), round(max(zs), 3))
    if hair_key != "none":
        entry = next(e for e in catalog.HAIRS if e[0] == hair_key)
        info = catalog.resolve(entry)
        hair = asset_lib.import_mh_asset(info["obj"], info["folder"], f"Hair_{hair_key}", is_hair=True, rough_default=info["rough"])
        asset_lib.bind_to_armature(hair, arm, is_hair=True)
        xs = [v.co.x for v in hair.data.vertices]; ys = [v.co.y for v in hair.data.vertices]; zs = [v.co.z for v in hair.data.vertices]
        print("HAIR BBOX", hair_key, round(min(xs), 3), round(max(xs), 3), round(min(ys), 3), round(max(ys), 3), round(min(zs), 3), round(max(zs), 3))
    scene = bpy.context.scene
    scene.render.resolution_x = 480
    scene.render.resolution_y = 640
    scene.cycles.samples = 16
    cam = scene.camera
    for shot, (loc, tgt, lens) in {
        "full": ((0.0, -3.55, 0.98), (0.0, 0.0, 0.86), 70.0),
        "bust": ((0.25, -1.25, 1.42), (0.0, 0.0, 1.42), 85.0),
    }.items():
        cam.location = loc
        cam.data.lens = lens
        look_at(cam, tgt)
        scene.render.filepath = str(WORK / f"asset_{top_key}_{hair_key}_{shot}.png")
        bpy.ops.render.render(write_still=True)
    print("ASSET DONE", top_key, hair_key)


if __name__ == "__main__":
    main()
