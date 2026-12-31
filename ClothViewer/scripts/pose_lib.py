"""World-space pose helpers for the MakeHuman glTF rig (armature at origin, front = -Y, up = +Z, left = +X)."""
import math

import bpy
from mathutils import Matrix, Vector

AXES = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def wrot(arm, bone, axis, deg):
    """Rotate a pose bone around its own head in armature/world space."""
    pb = arm.pose.bones[bone]
    bpy.context.view_layer.update()
    M = pb.matrix.copy()
    piv = M.translation.copy()
    R = Matrix.Rotation(math.radians(deg), 4, AXES[axis])
    pb.matrix = Matrix.Translation(piv) @ R @ Matrix.Translation(-piv) @ M
    bpy.context.view_layer.update()


def wmove(arm, bone, delta):
    pb = arm.pose.bones[bone]
    bpy.context.view_layer.update()
    pb.matrix = Matrix.Translation(Vector(delta)) @ pb.matrix.copy()
    bpy.context.view_layer.update()


def apply_ops(arm, ops):
    reset_pose(arm)
    for op in ops:
        if op[0] == "ROT":
            wrot(arm, op[1], op[2], op[3])
        elif op[0] == "MOVE":
            wmove(arm, op[1], op[2])
        else:
            raise ValueError(op)


# ---- pose definitions: (static ops, micro-motion function(phase 0..1) -> extra ops) ----

RECLINE_OPS = [
    ("ROT", "Root", "X", -58),
    # lift the whole body 6.5 cm so hips sit on the cushion instead of sinking into it
    ("MOVE", "Root", (0.0, -0.62, 0.065)),
    # left leg (bottom): thigh forward horizontal, shin hanging down
    ("ROT", "thigh_l", "X", -30),
    ("ROT", "calf_l", "X", 38),
    ("ROT", "foot_l", "X", -18),
    # right leg (top, crossed): knee lifted well above the left knee; shin and foot clear the left leg
    ("ROT", "thigh_r", "X", -62),
    ("ROT", "thigh_r", "Z", 22),
    ("ROT", "calf_r", "X", 60),
    ("ROT", "calf_r", "Z", 6),
    ("ROT", "foot_r", "X", -15),
    # arms lowered to the seat beside the hips without sinking into the cushion or backrest
    ("ROT", "upperarm_l", "Y", 30),
    ("ROT", "lowerarm_l", "X", 20),
    ("ROT", "upperarm_r", "Y", -30),
    ("ROT", "lowerarm_r", "X", 20),
]


def recline_micro(phase):
    s = math.sin(phase * 2 * math.pi)
    return [
        ("ROT", "spine_02", "X", 1.1 * s),
        ("ROT", "spine_03", "X", 0.9 * s),
        ("ROT", "foot_r", "X", 4.0 * s),
        ("ROT", "foot_r", "Z", 2.5 * s),
        ("ROT", "foot_l", "X", 2.0 * s),
        ("ROT", "head", "Z", 1.5 * s),
    ]


LYING_OPS = [
    ("ROT", "Root", "X", -90),
    # shift the whole body 0.50 m forward (-Y) so the head, pillow and mat stay clear of the back wall (y=1.6)
    ("MOVE", "Root", (0.0, -0.50, 0.12)),
    # left leg straight up, sole toward camera
    ("ROT", "thigh_l", "X", -80),
    ("ROT", "calf_l", "X", 4),
    ("ROT", "foot_l", "X", 30),
    # right leg slightly bent
    ("ROT", "thigh_r", "X", -68),
    ("ROT", "calf_r", "X", 32),
    ("ROT", "foot_r", "X", 28),
    # arms resting on the mat beside the body
    ("ROT", "upperarm_l", "Z", -14),
    ("ROT", "upperarm_r", "Z", 14),
]


def lying_micro(phase):
    s = math.sin(phase * 2 * math.pi)
    return [
        ("ROT", "spine_02", "X", 0.9 * s),
        ("ROT", "spine_03", "X", 0.7 * s),
        ("ROT", "thigh_l", "X", 1.8 * s),
        ("ROT", "thigh_r", "X", 1.2 * s),
        ("ROT", "foot_l", "X", 5.0 * s),
        ("ROT", "foot_r", "X", 4.0 * s),
        ("ROT", "foot_l", "Z", 3.0 * s),
        ("ROT", "head", "Z", 1.2 * s),
    ]


def keyframe_pose(arm, action_name, ops, micro, frames=96, fps=24):
    """Create an Action holding the static pose plus a subtle looping micro-motion."""
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = None
    scene = bpy.context.scene
    scene.render.fps = fps
    # 1) sample pose basis matrices per frame with no action attached (so updates are not overridden)
    samples = {}
    for f in range(1, frames + 1):
        phase = (f - 1) / float(frames)
        reset_pose(arm)
        apply_ops(arm, ops)
        if micro:
            apply_ops_extra(arm, micro(phase))
        samples[f] = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm.pose.bones}
    # 2) write keyframes into a fresh action
    act = bpy.data.actions.new(action_name)
    arm.animation_data.action = act
    if getattr(act, "slots", None):
        slot = act.slots.new(id_type="OBJECT", name=arm.name) if not act.slots else act.slots[0]
        arm.animation_data.action_slot = slot
    for f in range(1, frames + 1):
        scene.frame_set(f)
        for pb in arm.pose.bones:
            loc, quat = samples[f][pb.name]
            pb.location = loc
            pb.rotation_quaternion = quat
            pb.keyframe_insert(data_path="location", frame=f, group=pb.name)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=pb.name)
    scene.frame_start = 1
    scene.frame_end = frames
    scene.frame_set(1)
    return act


def apply_ops_extra(arm, ops):
    """Apply extra rotations on top of an existing pose (without resetting)."""
    for op in ops:
        if op[0] == "ROT":
            wrot(arm, op[1], op[2], op[3])
        elif op[0] == "MOVE":
            wmove(arm, op[1], op[2])
