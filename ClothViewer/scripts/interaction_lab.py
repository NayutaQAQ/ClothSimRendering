"""Reversible, paused-pose interaction for the local viewer_lab scene."""

import math
import time
import traceback
from contextlib import contextmanager

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
from bpy_extras import view3d_utils as view
from interaction_dynamics import DT, Fringe, Ribbon
from interaction_look import full_stocking_preview, stocking_material

HAIR_CHAINS = [
    *[(f"侧发{side}", [f"侧发a{i}.{side}" for i in range(1, 9)]) for side in ("L", "R")],
    ("前发中", [f"Bone_Hair{i:03d}_M" for i in range(1, 4)]),
    *[
        (f"前发{stem}.{side}", [f"Bone_Hair{stem}1_{side}", f"Bone_Hair{stem}2_{side}"])
        for stem in ("00", "01", "02", "03", "05")
        for side in ("L", "R")
    ],
    ("后发", [f"后发{i}" for i in range(1, 9)]),
]
ARM = ("腕.L", "ひじ.L", "手首.L")
ACTIVE = None


class LegSurface:
    """Outermost leg depth along one direction, in the fixed standing pose."""

    size = 161
    step = 0.005

    def __init__(self, tree, axis, sign):
        self.axis = axis
        self.sign = sign
        tangent = 1 - axis
        ray = [0.0, 0.0, 0.0]
        ray[axis] = -sign
        origin = [0.0, 0.0, 0.0]
        origin[axis] = 0.55 * sign
        depth = np.full((self.size, self.size), -0.5)
        for iz, j in np.ndindex(depth.shape):
            origin[tangent] = (j - 80) * self.step
            origin[2] = 0.3 + iz * self.step
            hit = tree.ray_cast(origin, ray, 1.0)[0]
            if hit is not None:
                depth[iz, j] = hit[axis] * sign
        # Rear ribbon ornaments contain long triangles that can cross the leg
        # silhouette between sampled vertices. Widen that contact envelope.
        border = 4 if axis == 1 and sign == 1 else 2
        padded = np.pad(depth, border, constant_values=-0.5)
        kernel = 2 * border + 1
        self.depth = np.lib.stride_tricks.sliding_window_view(padded, (kernel, kernel)).max(axis=(2, 3))

    def separate(self, vertices, delta):
        j = np.rint(vertices[:, 1 - self.axis] / self.step + 80).astype(int).clip(0, self.size - 1)
        iz = np.rint((vertices[:, 2] - 0.3) / self.step).astype(int).clip(0, self.size - 1)
        gap = self.depth[iz, j] + 0.004 - vertices[:, self.axis] * self.sign
        delta[:, self.axis] += self.sign * np.maximum(0.0, gap)


def separate_ribbons(panels):
    """Keep the original layer order on the standing outfit, including trim."""
    left, right = (panels["后飘带." + side] for side in "LR")
    # Compare horizontal slices, including neighbouring slices for sloped faces.
    def envelope(points, values):
        z = np.rint(points[:, 2] * 100).astype(int).clip(0, 149)
        edge = np.full(150, -1.0)
        np.maximum.at(edge, z, values)
        return np.lib.stride_tricks.sliding_window_view(np.pad(edge, 2, constant_values=-1), 5).max(1)

    def smooth_limit(points, amount):
        # Limit the slope so sparse samples don't crease a single row.
        height = np.arange(len(amount)) * 0.01
        ramp = 0.6 * height
        up = np.maximum.accumulate(amount + ramp) - ramp
        down = np.maximum.accumulate((amount - ramp)[::-1])[::-1] + ramp
        return np.interp(points[:, 2], height, np.maximum(up, down))

    overlap = envelope(left, -left[:, 0]) + envelope(right, right[:, 0]) + 0.003
    for side, sign, ribbon in (("L", 1, left), ("R", -1, right)):
        ribbon[:, 0] += sign * smooth_limit(ribbon, np.maximum(0, overlap * 0.5))
        skirt = panels["侧裙摆." + side]
        # A diagonal separator leaves the central bow free of the outer skirt.
        limit = envelope(skirt, skirt[:, 1] - sign * skirt[:, 0])
        rear = smooth_limit(ribbon, envelope(skirt, skirt[:, 1]))
        diagonal = smooth_limit(ribbon, limit) + sign * ribbon[:, 0]
        ribbon[:, 1] = np.maximum(ribbon[:, 1], np.minimum(rear, diagonal) + 0.004)


def solve_arm(shoulder, elbow, wrist, goal):
    """Analytic two-link IK; preserve the original elbow plane and twist helpers."""
    u, v = elbow - shoulder, wrist - elbow
    a, b = u.length, v.length
    axis = goal - shoulder
    distance = min(a + b - 1e-6, max(abs(a - b) + 0.025, axis.length))
    direction = axis.normalized() if axis.length > 0.001 else (u + v).normalized()
    pole = u - u.project(u + v)
    pole -= pole.project(direction)
    if pole.length < 1e-5:
        pole = direction.orthogonal()
    along = (a * a - b * b + distance * distance) / (2 * distance)
    bend = direction * along + pole.normalized() * math.sqrt(max(0.0, a * a - along * along))
    return u.rotation_difference(bend), v.rotation_difference(direction * distance - bend)


class Session:
    def __init__(self, scene):
        self.scene = scene
        self.arm = bpy.data.objects["Shore.rig"]
        self.body = bpy.data.objects["Shore_Body"]
        self.pb = self.arm.pose.bones
        anim = self.arm.animation_data
        self.action, self.slot = anim.action, anim.action_slot
        self.frame = scene.frame_current
        hair_bones = [name for _, chain in HAIR_CHAINS for name in chain]
        self.saved = {
            n: self.pb[n].matrix_basis.copy() for n in (*ARM, "センター", "頭", "上半身2", *hair_bones)
        }
        self.rot = {n: self.pb[n].matrix.to_quaternion() for n in self.saved}
        self.base = {n: self.pb[n].head.copy() for n in self.saved}
        self.hair_paths = {
            name: [self.pb[n].head.copy() for n in chain] + [self.pb[chain[-1]].tail.copy()]
            for name, chain in HAIR_CHAINS
        }
        self.legs = bpy.data.objects["Shore_Legs"]
        self.legs_hidden = self.legs.hide_viewport
        self.wall = bpy.data.objects.get("BackWall")
        self.wall_hidden = self.wall.hide_get() if self.wall else False
        self.frozen = []
        self.stock_copy = None
        self.stock_source = None
        self.stock_materials = {}
        self.fine_stock = True
        self.key = self.basis = None
        self.use_hair = self.use_cloth = True
        self.dropped = 0
        self.closed = False
        try:
            self.prepare_cloth()
            self.freeze_lower_body()
            self.legs.hide_viewport = True
            if self.wall:
                self.wall.hide_set(True)
            anim.action = None
            self.reset()
        except Exception:
            self.close()
            raise

    def freeze_lower_body(self):
        # Only the root translates below the waist in this experiment. Reuse exact
        # evaluated meshes instead of recomputing foot subdivision/refit every tick.
        dg = bpy.context.evaluated_depsgraph_get()
        for name in ("Shore_FootClean", "Shore_FootNails", "Shore_Legs_Stockings"):
            src = bpy.data.objects[name]
            if src.hide_get():
                continue
            mesh = bpy.data.meshes.new_from_object(src.evaluated_get(dg), depsgraph=dg)
            obj = bpy.data.objects.new("CV_Lab_" + name, mesh)
            self.scene.collection.objects.link(obj)
            obj.matrix_world = src.matrix_world
            obj.hide_select = True
            self.frozen.append((src, obj, src.hide_render))
            src.hide_viewport = True
            src.hide_render = True
            if name == "Shore_Legs_Stockings" and mesh.materials:
                self.stock_copy = obj
                self.stock_source = mesh.materials[0]
                self.set_stock_engine("CYCLES" if self.scene.render.engine == "CYCLES" else "EEVEE")

    def set_stock_engine(self, engine):
        if self.stock_copy is not None:
            if engine not in self.stock_materials:
                self.stock_materials[engine] = stocking_material(self.stock_source, engine)
            mat = self.stock_materials[engine]
            if engine == "EEVEE" and self.fine_stock:
                if "EEVEE_FINE" not in self.stock_materials:
                    fine = mat.copy()
                    fine.name = "CV_Lab_" + mat.name + "_Fine"
                    fine.use_fake_user = False
                    full_stocking_preview(fine)
                    self.stock_materials["EEVEE_FINE"] = fine
                mat = self.stock_materials["EEVEE_FINE"]
            self.stock_copy.data.materials[0] = mat

    @contextmanager
    def cycles_material(self):
        old = self.stock_copy.active_material if self.stock_copy is not None else None
        try:
            self.set_stock_engine("CYCLES")
            yield
        finally:
            if old is not None:
                self.stock_copy.data.materials[0] = old

    def prepare_cloth(self):
        m = self.body
        if m.data.shape_keys:
            raise RuntimeError("实验需要没有形态键的原始 Shore_Body")
        by_material = {}
        slot_labels = [slot.name for slot in m.material_slots]
        for p in m.data.polygons:
            by_material.setdefault(slot_labels[p.material_index], set()).update(p.vertices)
        group_names = [group.name for group in m.vertex_groups]
        self.coords = np.empty(len(m.data.vertices) * 3, np.float32)
        m.data.vertices.foreach_get("co", self.coords)
        original = self.coords.reshape(-1, 3).copy()
        # Both legs move rigidly with the root in this mode.
        ev = m.evaluated_get(bpy.context.evaluated_depsgraph_get())
        posed = np.empty_like(self.coords)
        ev.data.vertices.foreach_get("co", posed)
        posed = posed.reshape(-1, 3)
        self.posed = posed.copy()
        faces = [
            tuple(p.vertices) for p in m.data.polygons if m.material_slots[p.material_index].name == "腿"
        ]
        tree = BVHTree.FromPolygons(posed, faces)
        surfaces = {(axis, sign): LegSurface(tree, axis, sign) for axis in (0, 1) for sign in (-1, 1)}
        self.cloth = {}
        for side in ("L", "R"):
            tag = 1 if side == "L" else -1
            # The last MMD bone is a tip marker whose tail points upward.
            specs = [
                (
                    f"后飘带.{side}",
                    ("后蝴蝶结", "后蝴蝶结内"),
                    ("飘带",),
                    [f"飘带{i}.{side}" for i in range(1, 10)],
                    (1, 1),
                    dict(),
                ),
                # The two layers at the front share a field so that the surface
                # decoration follows the skirt rather than flapping through it.
                (
                    f"前裙片.{side}",
                    ("腿前", "前带子"),
                    ("前skirt_", "前带子_"),
                    [f"前带子_{i}_2.{side}" for i in range(14)],
                    (1, -1),
                    dict(width=0.15, rows=15, tether=0.14),
                ),
                (
                    f"侧裙摆.{side}",
                    ("裙子侧面",),
                    ("スカート_", "2スカート_"),
                    [f"スカート_{i}_3.{side}" for i in range(6)],
                    (0, tag),
                    dict(width=0.19, axis=1, rows=13, tether=0.19),
                ),
            ]
            for name, materials, prefixes, chain, direction, options in specs:
                indices = set.union(*(by_material[n] for n in materials))
                groups = {
                    idx
                    for idx, bone in enumerate(group_names)
                    if bone.startswith(prefixes) and bone.endswith(f".{side}")
                }
                other = {
                    idx
                    for idx, bone in enumerate(group_names)
                    if bone.startswith(prefixes) and bone.endswith(f".{'R' if side == 'L' else 'L'}")
                }
                ids = np.array(
                    [
                        i
                        for i in sorted(indices)
                        if sum(g.weight for g in m.data.vertices[i].groups if g.group in groups)
                        > sum(g.weight for g in m.data.vertices[i].groups if g.group in other)
                    ],
                    dtype=np.intp,
                )
                path = [self.pb[n].head.copy() for n in chain]
                self.cloth[name] = (ids, original[ids].copy(), path, surfaces[direction], options)
        self.capsules = [
            (np.array(self.pb["足D." + side].head), np.array(self.pb["ひざD." + side].head), 0.092)
            for side in "LR"
        ]
        self.capsules.append((np.array([-0.065, 0.018, 0.954]), np.array([0.065, 0.018, 0.954]), 0.106))
        self.basis = m.shape_key_add(name="Basis", from_mix=False)
        self.key = m.shape_key_add(name="CV_LabRibbon", from_mix=False)
        self.key.value = 1.0

    def reset(self):
        for n, mat in self.saved.items():
            self.pb[n].matrix_basis = mat
        self.shift = Vector()
        self.angle = 0.0
        self.goal = self.base[ARM[-1]].copy()
        self.hair = {name: Fringe(points) for name, points in self.hair_paths.items()}
        self.sheets = {}
        for name, (ids, original, path, surface, options) in self.cloth.items():
            # The side panels attach inside the wide pelvis proxy used for the
            # rear ribbons. Use thigh proxies here, and the sampled leg surface
            # at display resolution, so the two constraints do not fight.
            capsules = self.capsules
            if surface.axis == 0:
                capsules = [(a, b, 0.072) for a, b, _ in capsules[:2]]
            sheet = Ribbon(path, capsules, **options)
            sheet.bind(self.posed[ids])
            self.sheets[name] = (ids, original, sheet, surface)
        self.write_sheets()
        self.position_root()
        self.wake()

    def wake(self):
        self.idle = 0
        self.last = time.perf_counter()
        self.lag = 0.0

    def position_root(self):
        name = "センター"
        self.pb[name].location = self.saved[name].to_translation() + self.rot[name].inverted() @ self.shift
        for src, obj, _ in self.frozen:
            obj.location = src.location + self.shift

    def rotate(self, name, delta):
        q = self.rot[name]
        self.pb[name].rotation_quaternion = self.saved[name].to_quaternion() @ q.inverted() @ delta @ q

    def pose(self):
        self.position_root()
        upper, lower = solve_arm(*(self.base[n] for n in ARM), self.goal)
        self.rotate(ARM[0], upper)
        self.rotate(ARM[1], upper.inverted() @ lower)
        self.rotate("頭", Quaternion((0, 0, 1), self.angle))

    def write_sheets(self):
        coords = self.coords.reshape(-1, 3)
        shift = np.asarray(self.shift)
        panels = {}
        for name, (ids, original, sheet, surface) in self.sheets.items():
            delta = sheet.offsets(shift)
            panels[name] = self.posed[ids] + delta
        separate_ribbons(panels)
        for name, (ids, original, sheet, surface) in self.sheets.items():
            delta = panels[name] - self.posed[ids]
            surface.separate(panels[name], delta)
            coords[ids] = original + delta
        self.key.data.foreach_set("co", self.coords)
        self.body.data.update()

    def step(self):
        turn = Quaternion((0, 0, 1), self.angle)
        if self.use_hair:
            head = self.base["頭"] + self.shift
            spheres = [
                (head + Vector((0, 0, 0.06)), 0.064),
                (head + Vector((0, 0, -0.05)), 0.038),
                (self.base["腕.L"] + self.shift, 0.06),
                (self.base["上半身2"] + self.shift, 0.12),
            ]
            for chain_name, chain in HAIR_CHAINS:
                sim = self.hair[chain_name]
                root = head + turn @ (self.base[chain[0]] - self.base["頭"])
                sim.step(root, turn, spheres)
                prev = turn
                for i, bone in enumerate(chain):
                    delta = sim.edges[i].rotation_difference(sim.x[i + 1] - sim.x[i])
                    self.rotate(bone, prev.inverted() @ delta)
                    prev = delta
        if self.use_cloth:
            for _, _, sheet, _ in self.sheets.values():
                sheet.step(np.asarray(self.shift))
        speed = max(
            max(v.length for sim in self.hair.values() for v in sim.v),
            max(float(np.abs(sheet.v).max()) for _, _, sheet, _ in self.sheets.values()),
        )
        self.idle = self.idle + 1 if speed < 0.004 else 0

    def tick(self):
        now = time.perf_counter()
        self.lag += now - self.last
        self.last = now
        steps = int(self.lag / DT)
        self.lag -= steps * DT
        self.dropped += max(0, steps - 4)
        for _ in range(min(4, steps)):
            self.step()
        if steps and self.use_cloth:
            self.write_sheets()

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.wall:
            self.wall.hide_set(self.wall_hidden)
        self.legs.hide_viewport = self.legs_hidden
        self.legs.hide_set(True)
        for src, obj, hidden in self.frozen:
            src.hide_viewport = False
            src.hide_render = hidden
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for material in self.stock_materials.values():
            if material != self.stock_source:
                bpy.data.materials.remove(material)
        for k in (self.key, self.basis):
            if k is not None:
                self.body.shape_key_remove(k)
        for n, mat in self.saved.items():
            self.pb[n].matrix_basis = mat
        anim = self.arm.animation_data
        anim.action = self.action
        if self.slot:
            anim.action_slot = self.slot
        self.scene.frame_set(self.frame)


LABELS = {"手首.L": "手腕", "頭": "转头", "センター": "平移"}


def handles(context, session):
    for name in LABELS:
        p = session.pb[name].head.copy()
        if name == "頭":
            p.z += 0.19
        xy = view.location_3d_to_region_2d(context.region, context.region_data, p)
        if xy is not None:
            yield name, xy, p


def draw_controls(op):
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    c = bpy.context
    if c.area != op.area or c.region != op.region:
        return
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    for name, pos, _ in handles(c, op.sim):
        x, y = pos
        for radius, color in [
            (14, (0.03, 0.06, 0.12, 1)),
            (11, (1, 0.55, 0.08, 1) if name == op.drag else (0.09, 0.86, 0.98, 1)),
            (6, (0.03, 0.10, 0.18, 1)),
        ]:
            points = [
                (x + radius * math.cos(i * math.pi / 16), y + radius * math.sin(i * math.pi / 16))
                for i in range(32)
            ]
            batch = batch_for_shader(
                shader, "TRIS", {"pos": points}, indices=[(0, i, i + 1) for i in range(1, 31)]
            )
            shader.bind()
            shader.uniform_float("color", color)
            batch.draw(shader)
        blf.size(0, 15)
        for k in (0, 1):
            blf.color(0, k, k, k, 1)
            blf.position(0, x + 18, y - 6 + k, 0)
            blf.draw(0, LABELS[name])


def stop():
    global ACTIVE
    if ACTIVE is not None:
        op, ACTIVE = ACTIVE, None
        op.wm.event_timer_remove(op.timer)
        bpy.types.SpaceView3D.draw_handler_remove(op.draw_handle, "WINDOW")
        op.sim.close()
        if op.area in op.win.screen.areas[:]:
            if op.area.type == "VIEW_3D":
                op.area.spaces.active.show_gizmo_navigate = op.old_navigate
            op.area.tag_redraw()
        if op.playing and not op.win.screen.is_animation_playing:
            bpy.ops.screen.animation_play()


@contextmanager
def cycles_stocking(scene):
    if ACTIVE:
        with ACTIVE.sim.cycles_material():
            yield
    elif scene.cv.character == "SHORE":
        stock = bpy.data.objects["Shore_Legs_Stockings"]
        source = stock.active_material
        mat = stocking_material(source, "CYCLES")
        try:
            stock.active_material = mat
            yield
        finally:
            stock.active_material = source
            if mat != source:
                bpy.data.materials.remove(mat)
    else:
        yield


class CV_OT_interact(bpy.types.Operator):
    bl_idname = "cv.interact"
    bl_label = "守岸人实时交互"
    drag = None

    def execute(self, c):
        global ACTIVE
        if ACTIVE:
            stop()
            return {"FINISHED"}
        if c.scene.cv.character != "SHORE" or c.scene.cv.pose != "idle":
            self.report({"WARNING"}, "请先选择守岸人、站立待机")
            return {"CANCELLED"}
        self.win, self.wm, self.area = c.window, c.window_manager, c.area
        self.region = next(r for r in c.area.regions if r.type == "WINDOW")
        self.playing = c.screen.is_animation_playing
        if self.playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        c.view_layer.update()
        self.sim = Session(c.scene)
        self.old_navigate = c.space_data.show_gizmo_navigate
        c.space_data.show_gizmo_navigate = False
        self.timer = self.wm.event_timer_add(0.012, window=c.window)
        self.draw_handle = bpy.types.SpaceView3D.draw_handler_add(
            draw_controls, (self,), "WINDOW", "POST_PIXEL"
        )
        self.wm.modal_handler_add(self)
        ACTIVE = self
        return {"RUNNING_MODAL"}

    def modal(self, c, e):
        if ACTIVE is not self:
            return {"FINISHED"}
        try:
            return self.handle(c, e)
        except Exception:
            traceback.print_exc()
            stop()
            return {"CANCELLED"}

    def handle(self, c, e):
        s = self.sim
        if (
            c.scene != s.scene
            or c.scene.cv.character != "SHORE"
            or c.scene.cv.pose != "idle"
            or c.scene.frame_current != s.frame
            or self.area not in self.win.screen.areas[:]
            or self.area.type != "VIEW_3D"
            or c.screen.is_animation_playing
        ):
            stop()
            return {"FINISHED"}
        if e.type == "TIMER":
            if s.idle < 24:
                s.tick()
                self.area.tag_redraw()
            return {"PASS_THROUGH"}
        if e.type == "ESC" and e.value == "PRESS":
            if not self.drag:
                stop()
                return {"FINISHED"}
            s.goal, s.angle, s.shift = self.before
            self.drag = None
            s.pose()
            s.wake()
            return {"RUNNING_MODAL"}
        if e.type not in {"LEFTMOUSE", "MOUSEMOVE"}:
            return {"PASS_THROUGH"}
        mouse = Vector((e.mouse_x - self.region.x, e.mouse_y - self.region.y))
        with c.temp_override(window=self.win, area=self.area, region=self.region):
            if not self.drag:
                if e.type != "LEFTMOUSE" or e.value != "PRESS":
                    return {"PASS_THROUGH"}
                for name, xy, p in handles(c, s):
                    if (xy - mouse).length < 20:
                        self.drag, self.origin, self.start = name, p, mouse
                        self.before = s.goal.copy(), s.angle, s.shift.copy()
                        s.wake()
                        return {"RUNNING_MODAL"}
                return {"PASS_THROUGH"}
            if e.type == "LEFTMOUSE" and e.value == "RELEASE":
                self.drag = None
                self.area.tag_redraw()
                return {"RUNNING_MODAL"}

            def point(xy):
                return view.region_2d_to_location_3d(self.region, c.region_data, xy, self.origin)

            offset = point(mouse) - point(self.start)
            if self.drag == "手首.L":
                s.goal = self.origin - self.before[2] + offset
            elif self.drag == "頭":
                s.angle = max(-0.85, min(0.85, self.before[1] + (mouse.x - self.start.x) * 0.006))
            else:
                shift = self.before[2] + offset
                shift.z = max(0.0, min(0.15, shift.z))
                s.shift = shift.normalized() * min(0.35, shift.length)
            if s.idle >= 24:
                s.wake()
            s.idle = 0
            s.pose()
            return {"RUNNING_MODAL"}

    def cancel(self, c):
        if ACTIVE is self:
            stop()


class CV_OT_lab_option(bpy.types.Operator):
    bl_idname = "cv.lab_option"
    bl_label = "交互实验设置"
    mode: bpy.props.StringProperty()

    def execute(self, c):
        if self.mode == "reset":
            if ACTIVE:
                ACTIVE.drag = None
                ACTIVE.sim.reset()
        elif self.mode == "back" or self.mode == "front":
            setup_view(c.space_data, self.mode == "back")
        elif self.mode == "stock_detail":
            if ACTIVE:
                sim = ACTIVE.sim
                sim.fine_stock = not sim.fine_stock
                if c.scene.render.engine == "BLENDER_EEVEE":
                    sim.set_stock_engine("EEVEE")
        else:
            c.scene.render.engine = "CYCLES" if self.mode == "cycles" else "BLENDER_EEVEE"
            if ACTIVE:
                ACTIVE.sim.set_stock_engine("CYCLES" if self.mode == "cycles" else "EEVEE")
            sp = c.space_data
            sp.shading.type = "MATERIAL" if self.mode == "material" else "RENDERED"
            sp.shading.use_scene_lights = sp.shading.use_scene_world = True
        return {"FINISHED"}


def setup_view(sp, back=False):
    r = sp.region_3d
    r.view_perspective = "PERSP"
    r.view_location = (0, 0, 0.92)
    r.view_distance = 3.25
    r.view_rotation = Quaternion((0, 0, 1), 2.65 if back else 0.22) @ Quaternion((1, 0, 0), 1.53)


class CV_PT_interaction(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "丝袜展示台"
    bl_label = "守岸人 · 实时交互"
    bl_order = -1

    def draw(self, c):
        row = self.layout.row(align=True)
        for label, mode in [("材质预览", "material"), ("EEVEE", "eevee"), ("Cycles", "cycles")]:
            row.operator("cv.lab_option", text=label).mode = mode
        row = self.layout.row(align=True)
        row.operator("cv.lab_option", text="正面").mode = "front"
        row.operator("cv.lab_option", text="侧后看飘带").mode = "back"
        if c.scene.cv.character != "SHORE" or c.scene.cv.pose != "idle":
            self.layout.label(text="请选择守岸人 · 站立待机")
            return
        row = self.layout.row(align=True)
        row.operator("cv.interact", text="退出交互" if ACTIVE else "开启交互", depress=bool(ACTIVE))
        row.operator("cv.lab_option", text="复位").mode = "reset"
        if ACTIVE:
            row = self.layout.row(align=True)
            row.label(text=f"{len(ACTIVE.sim.hair)} 束头发 · {len(ACTIVE.sim.sheets)} 块衣料")
            row.operator(
                "cv.lab_option", text="精细袜面", depress=ACTIVE.sim.fine_stock
            ).mode = "stock_detail"
        self.layout.label(text="左键拖蓝点 · 中键绕看 · Esc 取消")


def register():
    for cls in (CV_OT_interact, CV_OT_lab_option, CV_PT_interaction):
        bpy.utils.register_class(cls)
    bpy.app.handlers.save_pre.append(before_save)
    bpy.app.handlers.load_pre.append(before_save)


def before_save(*_):
    stop()


def start():
    win = bpy.context.window_manager.windows[0]
    for area in win.screen.areas:
        if (
            area.type == "VIEW_3D"
            and not ACTIVE
            and win.scene.cv.character == "SHORE"
            and win.scene.cv.pose == "idle"
        ):
            region = next(r for r in area.regions if r.type == "WINDOW")
            next(r for r in area.regions if r.type == "UI").active_panel_category = "丝袜展示台"
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.cv.interact()
            break
