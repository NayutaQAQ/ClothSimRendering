"""Run in a dedicated Blender window with viewer.blend; -- auto injects a drag."""
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.view3d_utils import (location_3d_to_region_2d, region_2d_to_location_3d,
                                   region_2d_to_origin_3d, region_2d_to_vector_3d)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shorekeeper_bed_backend_compare import (
    prepare, nedo, encoder_status, VisibleContact, OUT, ROWS, COLS, TOP, points,
)

AUTO = "auto" in sys.argv
SYNC = "--sync" in sys.argv
DEVICE = "CUDA" if "--cuda" in sys.argv else "CPU"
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
        self.area.header_text_set("左键按住可见后飘带拖动，松手释放。中键换视角，Esc 停止。")
        self.session = session
        assert session.initialize(ctx.scene, ctx.evaluated_depsgraph_get()) == 1
        self.entry = session.entries[proxy.name]
        self.pick = self.bound = None
        perm = self.entry.model.vertex_perm
        self.to_model = np.argsort(perm) if perm is not None else np.arange(len(proxy.data.vertices))
        self.support = set(pins)
        self.frames, self.draws = [], []
        self.trials = []
        self.trial_shapes = []
        self.case = None
        self.first_press = None
        self.rest_support = points(proxy)[pins]
        selections = list(map(set, ids))
        self.picked_faces = {p.index: side for p in body.data.polygons
                             for side, selection in enumerate(selections)
                             if selection.issuperset(p.vertices)}
        self.proxy_faces = [[], []]
        for polygon in proxy.data.polygons:
            verts = tuple(polygon.vertices)
            self.proxy_faces[verts[0]//(ROWS*COLS)].append(verts)
        self.start = clock()
        self.next_step = self.start
        if AUTO:
            self.handler = bpy.types.SpaceView3D.draw_handler_add(self.record_draw, (), "WINDOW", "POST_PIXEL")
        self.timer = ctx.window_manager.event_timer_add(.005, window=ctx.window)
        ctx.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def record_draw(self):
        if AUTO and bpy.context.area == self.area:
            self.draws.append(clock())

    def hit(self, ctx, mouse):
        rv = self.space.region_3d
        origin = region_2d_to_origin_3d(self.region, rv, mouse)
        direction = region_2d_to_vector_3d(self.region, rv, mouse)
        dg = ctx.evaluated_depsgraph_get()
        hit, location, _, face = body.evaluated_get(dg).ray_cast(origin, direction)
        side = self.picked_faces.get(face)
        if not hit or side is None:
            return None
        inverse = bed.matrix_world.inverted()
        blocked, *_ = bed.evaluated_get(dg).ray_cast(
            inverse @ origin, inverse.to_3x3() @ direction, distance=(location-origin).length)
        return None if blocked else (location, face, side)

    def grab(self, ctx, mouse):
        hit = self.hit(ctx, mouse)
        if hit is None:
            return False
        location, face, side = hit
        verts = [v.co.copy() for v in proxy.data.vertices]
        faces = self.proxy_faces[side]
        _, _, triangle, _ = BVHTree.FromPolygons(verts, faces, all_triangles=True).find_nearest(location)
        patch = tuple(i for i in faces[triangle] if i not in self.support)
        if not patch:
            return False
        self.pick = patch
        self.anchor = location
        self.delta = Vector((0, 0, 0))
        self.pick_side, self.pick_face = side, face
        if self.case is not None:
            self.case["picked"] = list(patch)
            self.case["visible_vertex"] = min(body.data.polygons[face].vertices,
                                              key=lambda i: (Vector(self.case_xyz[i])-location).length)
            self.case["visual_baseline"] = self.case_xyz[self.case["visible_vertex"]].tolist()
        return True

    def bind(self, ctx):
        # Use the Blender-to-solver permutation for both support and grab points.
        # Only mutate attachments once the async solver has finished its frame.
        changed = self.pick != self.bound
        if self.pick is not None:
            if changed:
                self.offsets = {i: proxy.data.vertices[i].co.copy() for i in self.pick}
            delta = self.delta.copy()
            delta.z = max(delta.z, TOP+.008-min(v.z for v in self.offsets.values()))
            for i, initial in self.offsets.items():
                target.data.vertices[i].co = initial+delta
            target.data.update()
            ctx.view_layer.update()
        if changed:
            indices = list(pins)+list(self.pick or ())
            self.entry.pin_binding = type(self.entry.pin_binding).build(
                proxy, self.entry.model, self.to_model[indices].astype(np.int32),
                ctx.evaluated_depsgraph_get())
            self.bound = self.pick

    def automate(self, ctx, now):
        if now-self.start > 65:
            raise RuntimeError("NeDO timeout")
        if self.case is None:
            if len(self.frames) < 20 or now-self.start < 4:
                return
            if len(self.trials) == 4:
                return self.write_result(ctx, now)
            side, row = ((0, ROWS-1), (1, ROWS-1), (0, 11), (1, 11))[len(self.trials)]
            self.case_xyz = points(body)
            center = proxy.data.vertices[side*ROWS*COLS+row*COLS+COLS//2].co
            # Choose a visible triangle near the test point, then inject real
            # Blender events. Picking itself still uses the normal ray path.
            centroids = [Vector(self.case_xyz[list(body.data.polygons[f].vertices)].mean(axis=0))
                         for f, s in self.picked_faces.items() if s == side]
            for centroid in sorted(centroids, key=lambda p: (p-center).length_squared)[:80]:
                xy = location_3d_to_region_2d(self.region, self.space.region_3d, centroid)
                if xy is None:
                    continue
                mouse = Vector((round(xy.x), round(xy.y)))
                hit = self.hit(ctx, mouse)
                if hit and hit[2] == side and (hit[0]-center).length < .05:
                    self.origin = mouse
                    break
            else:
                raise RuntimeError(f"No visible test point on side {side}, row {row}")
            self.t0 = now
            if self.first_press is None:
                self.first_press = now
            self.case = dict(side=side, row=row, phase=1, samples=[])
            self.peak_z = -float("inf")
            self.shapes = {"initial": self.case_xyz}
            self.send(ctx, "LEFTMOUSE", "PRESS", 0)
        else:
            t = now-self.t0
            if self.case["phase"] == 1 and t < 1.5:
                self.send(ctx, "MOUSEMOVE", "NOTHING", min(t, 1))
            elif self.case["phase"] == 1:
                self.send(ctx, "LEFTMOUSE", "RELEASE", 1)
                self.case["phase"] = 2
            elif t >= 4:
                self.trials.append(self.case)
                self.trial_shapes.append(self.shapes)
                self.case = None

    def send(self, ctx, key, value, fraction):
        side = self.case["side"]
        ctx.window.event_simulate(type=key, value=value,
                                  x=int(self.origin.x+self.region.x+(-1 if side else 1)*40*fraction),
                                  y=int(self.origin.y+self.region.y+85*fraction))

    def write_result(self, ctx, now):
        elapsed = now-self.first_press
        draws = np.asarray([t for t in self.draws if t >= self.first_press])
        frames = np.asarray([t for t in self.frames if t >= self.first_press])
        contact = VisibleContact(body, collider, ids)
        for case, shapes in zip(self.trials, self.trial_shapes):
            patch = case.get("picked", [])
            samples = case["samples"]
            ok = bool(patch and samples and not samples[-1]["held"] and
                      all(i//(ROWS*COLS) == case["side"] and
                          abs((i//COLS)%ROWS-case["row"]) <= 4 for i in patch))
            if ok:
                init = np.asarray(case["visual_baseline"])
                peak = max(s["visible"][2] for s in samples)
                case["lift_mm"] = float((peak-init[2])*1000)
                case["drop_mm"] = (peak-samples[-1]["visible"][2])*1000
                case["drag_xy_mm"] = float(max((np.linalg.norm(np.asarray(s["visible"][:2])-init[:2])
                                                 for s in samples if s["held"]), default=0)*1000)
                case["support_motion_mm"] = max(s["support_motion_mm"] for s in samples)
                ok = (case["lift_mm"] > 20 and case["drop_mm"] > 15 and case["drag_xy_mm"] > 15
                      and case["support_motion_mm"] < 1)
            case["contact_samples"] = {name: contact.measure(v) for name, v in shapes.items()}
            case["passed"] = bool(ok)
        report = dict(seconds=elapsed, draws_s=len(draws)/elapsed, simulation_s=len(frames)/elapsed,
                      draw_p95_ms=float(np.percentile(np.diff(draws),95)*1000),
                      physics_max_gap_ms=float(np.diff(frames).max()*1000),
                      target_hz=ctx.scene.render.fps, frames=len(frames), encoders=encoder_status(session),
                      timestep_deficit=int(elapsed*ctx.scene.render.fps)-len(frames), trials=self.trials)
        label = f"grab_{DEVICE.lower()}_{'sync' if SYNC else 'async'}"
        (OUT/(label+".json")).write_text(json.dumps(report, indent=2), encoding="utf8")
        print("LIVE", {k:v for k,v in report.items() if k!="trials"},
              [{k:v for k,v in c.items() if k!="samples"} for c in self.trials], flush=True)
        if DEVICE == "CUDA" and any(d["encoder"] != "CUDA" for d in report["encoders"]):
            raise RuntimeError("CUDA ran with CPU fallback")
        if all(c["passed"] for c in self.trials):
            print("LIVE PASS", flush=True)
        else:
            raise RuntimeError("At least one grab was missed or did not lift and drop")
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
                    if self.pick is not None or not self.grab(ctx, mouse):
                        return {"PASS_THROUGH"}
            elif event.type == "MOUSEMOVE" and self.pick is not None:
                mouse = (event.mouse_x-self.region.x, event.mouse_y-self.region.y)
                delta = region_2d_to_location_3d(
                    self.region, self.space.region_3d, mouse, self.anchor)-self.anchor
                self.delta = delta if delta.length <= .25 else delta.normalized()*.25
            elif event.type == "TIMER":
                now = clock()
                if SYNC:
                    if now < self.next_step:
                        return {"PASS_THROUGH"}
                    self.next_step = now+1/30
                    self.bind(ctx)
                    session.step_frame(ctx)
                    status = "FRAME_DONE"
                else:
                    status, _ = session.poll_frame_async(ctx)
                if status == "FRAME_DONE":
                    if AUTO:
                        self.frames.append(clock())
                    if self.case is not None and "picked" in self.case:
                        v = points(body)
                        watched = v[self.case["visible_vertex"]]
                        if watched[2] > self.peak_z:
                            self.peak_z = watched[2]
                            self.shapes["peak"] = v
                        self.shapes["last"] = v
                        support = np.array([proxy.data.vertices[i].co[:] for i in pins])
                        self.case["samples"].append(dict(
                            t=now-self.t0, held=self.bound is not None,
                            clearance_mm=float((v[ids[0]+ids[1],2].min()-TOP)*1000),
                            support_motion_mm=float(np.linalg.norm(support-self.rest_support,axis=1).max()*1000),
                            visible=watched.tolist()))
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
        if AUTO:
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
    global body, proxy, collider, bed, ids, pins, target, session
    try:
        ctx = bpy.context
        body, proxy, collider, bed, ids, pins, _, _ = prepare()
        camera = ctx.scene.camera
        camera.location = (0, -.68, 2.15)
        camera.rotation_euler = (Vector((0, .35, .15))-camera.location).to_track_quat("-Z", "Y").to_euler()
        session = nedo(proxy, collider, bed, OUT, "LIVE", DEVICE)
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
