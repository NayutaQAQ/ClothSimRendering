"""Update embedded viewer_ui.py text and saved UI state (Rendered shading, overlays off, camera view, sidebar open)."""
from pathlib import Path

import bpy

src = (Path(__file__).resolve().parent / "viewer_ui.py").read_text(encoding="utf-8")
txt = bpy.data.texts.get("viewer_ui.py") or bpy.data.texts.new("viewer_ui.py")
txt.clear()
txt.write(src)
txt.use_module = True

for scr in bpy.data.screens:
    for area in scr.areas:
        if area.type != "VIEW_3D":
            continue
        sp = area.spaces.active
        try:
            sp.shading.type = "RENDERED"
            sp.shading.use_scene_lights = True
            sp.shading.use_scene_world = True
        except Exception as e:
            print("SHADING ERR", e)
        try:
            sp.overlay.show_overlays = False
        except Exception as e:
            print("OVERLAY ERR", e)
        try:
            sp.show_region_ui = True
        except Exception:
            pass
        try:
            if sp.region_3d:
                sp.region_3d.view_perspective = "CAMERA"
        except Exception as e:
            print("R3D ERR", e)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_mainfile()
print("VIEWER UI STATE PATCHED")
