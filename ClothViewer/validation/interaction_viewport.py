import bpy
import time
import math
import json
import traceback
import sys
from pathlib import Path
from mathutils import Quaternion
import numpy as np

out = Path(bpy.data.filepath).parent / "_work" / "interaction"
clock = time.perf_counter
frames = []


def draw():
    if bpy.context.area == area:
        frames.append(clock())


def run():
    global area
    w = bpy.context.window_manager.windows[0]
    area = next(a for a in w.screen.areas if a.type == "VIEW_3D")
    sp = area.spaces.active
    r = sp.region_3d
    sp.show_region_ui = False
    import interaction_lab as lab

    lab.stop()
    s = w.scene
    s.cv.character = "SHORE"
    s.cv.pose = "idle"
    r.view_perspective = "PERSP"
    r.view_location = (0, 0, 0.92)
    r.view_distance = 3.55
    base = Quaternion((1, 0, 0), math.pi / 2)
    r.view_rotation = base
    reg = next(i for i in area.regions if i.type == "WINDOW")
    handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_PIXEL")
    print("LAB viewport", reg.width, reg.height, flush=True)
    for mode in sys.argv[sys.argv.index("--") + 1 :]:
        s.render.engine = "BLENDER_EEVEE" if mode == "C" else "CYCLES"
        sp.shading.type = "MATERIAL" if mode == "B" else "RENDERED"
        sp.shading.use_scene_world = True
        sp.shading.use_scene_lights = True
        print("LAB warm", mode, flush=True)
        yield 9
        for i in range(3):
            frames.clear()
            start = clock()
            while (t := clock() - start) < 10:
                r.view_rotation = Quaternion((0, 0, 1), math.pi * math.sin(math.pi * t / 10)) @ base
                r.view_distance = 3.55 - 1.7 * math.sin(math.pi * t / 10) ** 2
                area.tag_redraw()
                yield 0.005
            count = len(frames)
            stop = clock()
            diff = np.diff(frames) * 1000
            print(
                "LAB stats",
                mode,
                i,
                count / (stop - start),
                np.percentile(diff, 95) if len(diff) else None,
                flush=True,
            )
            print(mode, sp.shading.type, s.render.engine, r.view_matrix[2][:], flush=True)
            yield 2.5
            (out / f"{mode}{i}.json").write_text(
                json.dumps(dict(start=start, stop=stop, frames=frames, viewport=[reg.width, reg.height]))
            )
            if i == 2:
                with bpy.context.temp_override(window=w, area=area, region=reg):
                    bpy.ops.screen.screenshot(filepath=str(out / f"{mode}.png"))
    bpy.types.SpaceView3D.draw_handler_remove(handle, "WINDOW")
    print("LAB done", flush=True)


gen = run()


def tick():
    try:
        return float(next(gen))
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(tick, first_interval=4)
