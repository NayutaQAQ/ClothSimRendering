"""Update the embedded viewer_ui.py text block inside viewer.blend from the script source."""
from pathlib import Path

import bpy

src = (Path(__file__).resolve().parent / "viewer_ui.py").read_text(encoding="utf-8")
txt = bpy.data.texts.get("viewer_ui.py") or bpy.data.texts.new("viewer_ui.py")
txt.clear()
txt.write(src)
txt.use_module = True
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_mainfile()
print("UI TEXT UPDATED", len(src))
