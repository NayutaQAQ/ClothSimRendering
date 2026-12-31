import bpy

OUT = r"D:\code\ClothSimRendering\ClothViewer\_gui_probe.png"


def shot():
    try:
        win = bpy.context.window_manager.windows[0]
        sc = win.screen
        for area in sc.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                print("GUI STATE shading=", sp.shading.type, "overlay=", sp.overlay.show_overlays,
                      "ui=", sp.show_region_ui, "persp=", sp.region_3d.view_perspective if sp.region_3d else None)
        with bpy.context.temp_override(window=win, screen=sc):
            bpy.ops.screen.screenshot(filepath=OUT)
        print("SHOT OK")
    except Exception as e:
        print("SHOT ERR", e)
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(shot, first_interval=10.0)
