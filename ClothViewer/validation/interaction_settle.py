import bpy
import interaction_lab as lab
import time
import traceback
from mathutils import Quaternion
from pathlib import Path

out = Path(bpy.data.filepath).parent / "_work/interaction"


def run():
    op = lab.ACTIVE
    w = op.win
    area = op.area
    reg = op.region
    sp = area.spaces.active
    r = sp.region_3d
    for mode in ("eevee", "material", "cycles"):
        with bpy.context.temp_override(window=w, area=area, region=reg):
            bpy.ops.cv.lab_option(mode=mode)
        yield 5
        for rep in range(3):
            t = time.perf_counter()
            while (d := time.perf_counter() - t) < 1.5:
                r.view_rotation = Quaternion((0, 0, 1), 0.85 - 0.5 * d) @ Quaternion((1, 0, 0), 1.53)
                r.view_distance = 3.25 - 0.8 * d
                area.tag_redraw()
                yield 0.012
            r.view_rotation = Quaternion((0, 0, 1), 0.1) @ Quaternion((1, 0, 0), 1.53)
            r.view_distance = 2.05
            area.tag_redraw()
            stop = time.perf_counter()
            for ms in (45, 160, 450, 1250, 2300):
                yield max(0.01, ms / 1000 + stop - time.perf_counter())
                with bpy.context.temp_override(window=w, area=area, region=reg):
                    print(mode, rep, ms, round(1000 * (time.perf_counter() - stop)), flush=True)
                    bpy.ops.screen.screenshot(filepath=str(out / f"settle_{mode}_{rep}_{ms}.png"))


g = run()


def tick():
    try:
        return float(next(g))
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    lab.stop()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(tick, first_interval=6.0)
