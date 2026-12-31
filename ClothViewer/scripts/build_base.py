"""Build the reusable ClothViewer base scene (body + stockings + studio) -> _work/base.blend"""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "BlenderLab" / "scripts"))
import build_scene as bs  # noqa: E402

WORK = ROOT / "ClothViewer" / "_work"
WORK.mkdir(parents=True, exist_ok=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bs.ensure_addon()
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(bs.HUMAN_GLB))
    ico = bpy.data.objects.get("Icosphere")
    if ico:
        bpy.data.objects.remove(ico, do_unlink=True)
    human = bpy.data.objects["Human"]
    arm = bpy.data.objects["Human.rig"]
    bs.clean_human_mesh(human)
    bs.assign_material(human, bs.build_skin_material())
    legs = bs.make_legs_copy(human)
    for o in bpy.data.objects:
        o.select_set(False)
    legs.select_set(True)
    bpy.context.view_layer.objects.active = legs
    bs.setup_render("CYCLES", 64, "1080x1440")
    st = scene.cyrene_silk
    st.preset = "BLACK_60D"
    st.engine_mode = "CYCLES"
    st.auto_weld_seams = True
    st.mitten_toe_wrap = True
    st.auto_pose_refit = True
    st.clear_split_normals = True
    bpy.ops.cyrene_silk.apply_oneclick(force_duplicate=True)
    stock = [o for o in bpy.data.objects if o.name.startswith("Human_Legs_Stockings")][0]
    legs.hide_render = True
    legs.hide_set(True)
    for o in bpy.data.objects:
        o.select_set(False)
    stock.select_set(True)
    bpy.context.view_layer.objects.active = stock
    bpy.ops.cyrene_silk.set_length(length_mode="PANTYHOSE")
    scene.cyrene_silk.engine_mode = "CYCLES"
    bpy.ops.cyrene_silk.sync_engine()
    bs.set_group_input(stock, "脚尖加固强度", 0.0)
    bs.add_hoop_strain(stock, gain=0.9)
    bs.setup_studio()
    cam = bs.setup_camera()
    bs.setup_pose(arm, "idle", 20)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "base.blend"))
    print("BASE SAVED", len(stock.data.vertices))


if __name__ == "__main__":
    main()
