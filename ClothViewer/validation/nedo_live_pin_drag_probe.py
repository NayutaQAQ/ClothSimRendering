"""Run in a dedicated Blender window with viewer.blend; -- auto injects a drag."""
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shorekeeper_bed_backend_compare import prepare, nedo, OUT, ROWS, COLS, TOP, points

AUTO = "auto" in sys.argv
SYNC = "--sync" in sys.argv
clock = time.perf_counter


class BedGrab(bpy.types.Operator):
    bl_idname = "cv.grab_tails"
    bl_label = "拖动后飘带"

    def invoke(self, ctx, event):
        self.area = ctx.area
        self.region = ctx.region
        self.space = ctx.space_data
        self.space.overlay.show_overlays = False
        self.space.shading.type = "RENDERED"
        self.space.shading.use_scene_lights_render = True
        self.space.region_3d.view_perspective = "CAMERA"
        self.space.region_3d.view_camera_zoom = 8
        self.area.header_text_set("左键按住任一后飘带末端向上拖，松手释放。Esc 停止，关闭窗口时不保存。")
        self.session = session
        assert session.initialize(ctx.scene, ctx.evaluated_depsgraph_get()) == 1
        self.entry = session.entries[proxy.name]
        self.pick = self.bound = None
        self.frames, self.draws, self.samples = [], [], []
        self.visible_tip = min(ids[0], key=lambda i: (body.data.vertices[i].co-proxy.data.vertices[tips[0]].co).length)
        self.start = clock()
        self.phase = 0
        self.handler = bpy.types.SpaceView3D.draw_handler_add(self.record_draw, (), "WINDOW", "POST_PIXEL")
        self.timer = ctx.window_manager.event_timer_add(.005, window=ctx.window)
        ctx.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def record_draw(self):
        if bpy.context.area == self.area:
            self.draws.append(clock())

    def location(self, index):
        return location_3d_to_region_2d(self.region, self.space.region_3d, proxy.data.vertices[index].co)

    def bind(self, ctx):
        # NeDO 1.7 soft attachment. Only replace the binding between completed
        # frames, preserving positions, velocities and the original support row.
        if self.pick != self.bound:
            indices = list(pins)
            if self.pick is not None:
                indices.extend(range(self.pick-1, self.pick+2))
            binding = type(self.entry.pin_binding)
            self.entry.pin_binding = binding.build(
                proxy, self.entry.model, np.asarray(indices, np.int32), ctx.evaluated_depsgraph_get())
            self.bound = self.pick

    def automate(self, ctx, now):
        if now-self.start > 35:
            raise RuntimeError("NeDO timeout")
        if self.phase == 0:
            if len(self.frames) < 20 or now-self.start < 4:
                return
            self.origin = self.location(tips[0])
            self.t0 = now
            self.phase = 1
            self.base_z = proxy.data.vertices[tips[0]].co.z
            self.visible_start = float(points(body)[self.visible_tip,2]-TOP)*1000
        t = now-self.t0
        def send(key, value, dy):
            ctx.window.event_simulate(type=key, value=value, x=int(self.origin.x+self.region.x),
                                      y=int(self.origin.y+self.region.y+dy))
        if self.phase == 1:
            send("LEFTMOUSE", "PRESS", 0)
            self.phase = 2
        elif self.phase == 2 and t < 2:
            send("MOUSEMOVE", "NOTHING", min(t, 1.3)*75)
        elif self.phase == 2:
            send("LEFTMOUSE", "RELEASE", 98)
            self.phase = 3
        elif t >= 6:
            draws = np.asarray([f for f in self.draws if f >= self.t0])
            frames = [f for f in self.frames if f >= self.t0]
            report = dict(seconds=t, draws_s=len(draws)/t, simulation_s=len(frames)/t,
                          draw_p95_ms=np.percentile(np.diff(draws),95)*1000,
                          max_draw_ms=np.diff(draws).max()*1000, target_hz=ctx.scene.render.fps,
                          frames=len(frames), timestep_deficit=int(t*ctx.scene.render.fps)-len(frames),
                          visible_start_mm=self.visible_start, start_mm=self.base_z*1000-TOP*1000,
                          physics_max_gap_ms=1000*np.diff(frames).max(), samples=self.samples)
            print("LIVE", {k:v for k,v in report.items() if k!="samples"}, self.samples[-1], flush=True)
            (OUT/("sync.json" if SYNC else "live.json")).write_text(json.dumps(report, indent=2))
            assert self.bound is None and max(s[1] for s in self.samples)-report["start_mm"] > 30
            assert self.samples[-1][1] < max(s[1] for s in self.samples)-20
            assert max(s[4] for s in self.samples) > self.visible_start+30
            assert abs(self.samples[-1][4]-self.visible_start) < 10
            print("LIVE PASS", flush=True)
            return True

    def modal(self, ctx, event):
        try:
            if event.type == "ESC":
                return self.finish(ctx)
            if event.type == "LEFTMOUSE":
                if event.value == "RELEASE":
                    self.pick = None
                elif event.value == "PRESS":
                    if ctx.area != self.area or ctx.region != self.region:
                        return {"PASS_THROUGH"}
                    mouse = Vector((event.mouse_x-self.region.x, event.mouse_y-self.region.y))
                    for tip in tips:
                        xy = self.location(tip)
                        if xy and (xy-mouse).length < 32:
                            self.pick = tip
                            self.y = event.mouse_y
                            for i in range(tip-1,tip+2):
                                target.data.vertices[i].co = proxy.data.vertices[i].co
                            self.z = target.data.vertices[tip].co.z
                            target.data.update()
                            break
                    else:
                        return {"PASS_THROUGH"}
            elif event.type == "MOUSEMOVE" and self.pick is not None:
                height = min(TOP+.20, max(TOP+.008, self.z+(event.mouse_y-self.y)*.0015))
                for i in range(self.pick-1,self.pick+2):
                    target.data.vertices[i].co.z = height
                target.data.update()
            elif event.type == "TIMER":
                now = clock()
                if SYNC:
                    if self.frames and now-self.frames[-1] < 1/30:
                        return {"PASS_THROUGH"}
                    self.bind(ctx)
                    session.step_frame(ctx)
                    status = "FRAME_DONE"
                else:
                    status, _ = session.poll_frame_async(ctx)
                if status == "FRAME_DONE":
                    self.frames.append(now)
                    if self.phase:
                        v = points(body)
                        self.samples.append([now-self.t0, (proxy.data.vertices[tips[0]].co.z-TOP)*1000,
                                             float((v[ids[0]+ids[1],2].min()-TOP)*1000),
                                             self.bound is not None, float(v[self.visible_tip,2]-TOP)*1000])
                if AUTO and self.automate(ctx, now):
                    return self.finish(ctx)
                if not SYNC and status in ("FRAME_DONE", "IDLE"):
                    self.bind(ctx)
                    if not session.begin_frame_async(ctx):
                        raise RuntimeError("NeDO did not start")
                self.area.tag_redraw()
            else:
                return {"PASS_THROUGH"}
            return {"RUNNING_MODAL"}
        except Exception:
            traceback.print_exc()
            return self.finish(ctx)

    def finish(self, ctx):
        ctx.window_manager.event_timer_remove(self.timer)
        bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
        self.area.header_text_set(None)
        session.cancel_async(wait=True)
        session.reset(ctx.scene, restore_meshes=True)
        if AUTO:
            bpy.app.timers.register(quit_window, first_interval=.2)
        return {"FINISHED"}


def quit_window():
    bpy.ops.wm.quit_blender()


def start():
    global body, proxy, ids, pins, tips, target, session
    try:
        ctx = bpy.context
        body, proxy, collider, bed, ids, pins, _, _ = prepare()
        tips = (ROWS*COLS-3, ROWS*COLS*2-3)
        session = nedo(proxy, collider, bed, OUT, "LIVE")
        target = bpy.data.objects.new("Lift", proxy.data.copy())
        ctx.scene.collection.objects.link(target)
        target.hide_render = True
        target.hide_set(True)
        proxy.nedo_obj.pin_mode = "ATTACH"
        proxy.nedo_obj.pin_target_object = target
        ctx.view_layer.update()
        win = ctx.window_manager.windows[0]
        area = next(a for a in win.screen.areas if a.type=="VIEW_3D")
        region = next(r for r in area.regions if r.type=="WINDOW")
        with ctx.temp_override(window=win, area=area, region=region):
            bpy.ops.cv.grab_tails("INVOKE_DEFAULT")
    except Exception:
        traceback.print_exc()
        if AUTO:
            quit_window()


bpy.utils.register_class(BedGrab)
bpy.app.timers.register(start, first_interval=1)
