"""Run in background with viewer.blend opened; only save the lab copy."""

from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
scene = bpy.context.scene
assert bpy.app.background and bpy.data.objects.get("Shore.rig")
scene.cv.character = "SHORE"
scene.cv.pose = "idle"
scene.render.engine = "BLENDER_EEVEE"
scene.cyrene_silk.engine_mode = "AUTO"
scene.eevee.taa_samples = 32
scene.eevee.taa_render_samples = 64
scene.eevee.use_taa_reprojection = True
bpy.context.view_layer.update()
stock = bpy.data.objects["Shore_Legs_Stockings"]
with bpy.context.temp_override(
    object=stock,
    active_object=stock,
    selected_objects=[stock],
    selected_editable_objects=[stock],
):
    result = bpy.ops.cyrene_silk.sync_engine()
assert result == {"FINISHED"}
text = bpy.data.texts["viewer_ui.py"]
text.clear()
text.write((root / "scripts/viewer_ui.py").read_text(encoding="utf-8"))
text.use_module = True
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "viewer_lab.blend"), copy=True)
