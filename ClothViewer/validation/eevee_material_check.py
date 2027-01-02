"""Compare the old lab material, native Eevee variants, and Cycles on the same pose."""

from pathlib import Path
import sys
import bpy
from mathutils import Vector

root = Path(bpy.data.filepath).parent
sys.path.insert(0, str(root / "scripts"))
import interaction_lab as lab

out = root / "_work" / "interaction" / "eevee_material"
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
assert scene.cv.character == "SHORE" and scene.cv.pose == "idle"
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 560
scene.render.resolution_y = 840
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.eevee.taa_render_samples = 32
scene.cycles.samples = 32
scene.cycles.use_denoising = True
cam = scene.camera
cam.location = (0.32, -2.40, 1.08)
cam.rotation_euler = (Vector((0, 0, 0.89)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 42
bpy.context.view_layer.update()


def render(name):
    scene.render.filepath = str(out / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("EEVEE_RENDER", name, scene.render.engine, flush=True)


session = lab.Session(scene)
try:
    sock = session.stock_copy
    full = sock.active_material
    session.fine_stock = False
    session.set_stock_engine("EEVEE")
    native = sock.active_material
    with session.cycles_material():
        previous = sock.active_material.copy()
    previous.surface_render_method = "BLENDED"
    previous.use_transparency_overlap = False
    previous.use_backface_culling = True
    sock.data.materials[0] = previous
    render("lab_old")
    sock.data.materials[0] = native
    render("lab_native")
    sock.data.materials[0] = full
    render("lab_full")
    scene.render.engine = "CYCLES"
    with session.cycles_material():
        render("lab_cycles")
finally:
    session.close()
