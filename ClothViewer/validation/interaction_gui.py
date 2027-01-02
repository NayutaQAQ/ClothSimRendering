"""Run with --enable-event-simulate in a dedicated foreground lab window."""

import bpy
import traceback
import math
import time
import json
import numpy as np
from pathlib import Path
import interaction_lab as lab

out = Path(bpy.data.filepath).parent / "_work/interaction"
clock = time.perf_counter
frames = []
pending = []
latency = []


def draw():
    if lab.ACTIVE and bpy.context.area == lab.ACTIVE.area:
        frames.append(clock())
        if pending:
            name, stamp, pose = pending[0]
            if lab.ACTIVE.sim.pb[name].matrix != pose:
                latency.append(1000 * (clock() - stamp))
                pending.clear()


def run():
    w = bpy.context.window_manager.windows[0]
    op = lab.ACTIVE
    s = op.sim
    print("START", s.idle, s.dropped, flush=True)
    handler = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_PIXEL")

    def shot(name):
        with bpy.context.temp_override(window=w, area=op.area, region=op.region):
            bpy.ops.screen.screenshot(filepath=str(out / f"{name}.png"))

    def event(key, value, x, y):
        w.event_simulate(type=key, value=value, x=int(x + op.region.x), y=int(y + op.region.y))

    shot("lab")
    for i, name in enumerate(["手首.L", "頭", "センター"]):
        with bpy.context.temp_override(window=w, area=op.area, region=op.region):
            x, y = next(xy for n, xy, p in lab.handles(bpy.context, s) if n == name)
        event("MOUSEMOVE", "NOTHING", x, y)
        yield 0.08
        event("LEFTMOUSE", "PRESS", x, y)
        yield 0.08
        print("PICK", name, op.drag, x, y, flush=True)
        assert op.drag == name
        pending.clear()
        latency.clear()
        frames.clear()
        start = clock()
        drop = s.dropped
        duration = 10
        while (t := clock() - start) < duration:
            dx = 65 * math.sin(3 * t)
            dy = 80 * (1 - math.cos(2 * t)) if i == 0 else 0
            if not pending:
                pending.append((name, clock(), s.pb[name].matrix.copy()))
            event("MOUSEMOVE", "NOTHING", x + dx, y + dy)
            yield 0.015
        event("LEFTMOUSE", "RELEASE", x + dx, y + dy)
        end = clock()
        d = np.diff(frames) * 1000
        print(
            "STATS",
            name,
            len(frames) / (end - start),
            np.percentile(d, 95),
            max(d),
            s.dropped - drop,
            s.shift,
            s.angle,
            s.goal,
            flush=True,
        )
        print("EVENT_TO_DRAW", len(latency), np.percentile(latency, 95), flush=True)
        (out / f"input{i}.json").write_text(
            json.dumps(dict(start=start, stop=end, frames=frames, latency=latency))
        )
        yield 0.6
        shot(f"input{i}")
        if i == 1:
            lab.setup_view(op.area.spaces.active, True)
            yield 0.5
    s.reset()
    yield 1
    lab.stop()
    yield 0.2
    for _ in range(4):
        lab.start()
        yield 0.25
        assert lab.ACTIVE
        lab.stop()
        yield 0.15
    lab.start()
    yield 0.3
    w.scene.cv.pose = "wave"
    yield 0.5
    print("EXIT", lab.ACTIVE, s.arm.animation_data.action.name, flush=True)
    assert not lab.ACTIVE and s.arm.animation_data.action.name == "Shore_wave"
    w.scene.cv.pose = "idle"
    yield 0.2
    lab.start()
    yield 0.3
    w.scene.cv.character = "MOMIJI"
    yield 0.4
    assert not lab.ACTIVE and not bpy.data.objects["Shore_Body"].visible_get()
    w.scene.cv.character = "SHORE"
    yield 0.4
    lab.start()
    yield 0.4
    w.scene.cv.preset = "WHITE_15D"
    yield 0.5
    assert not lab.ACTIVE
    bpy.types.SpaceView3D.draw_handler_remove(handler, "WINDOW")
    print("PASS", flush=True)


gen = run()


def tick():
    try:
        return float(next(gen))
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    lab.stop()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(tick, first_interval=7.0)
