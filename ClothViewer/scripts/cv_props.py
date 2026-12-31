"""Simple studio props for ClothViewer poses: a chaise for reclining and a mat for lying."""
import bpy


def _mat(name, color, rough=0.85, sheen=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


def _rounded_box(name, loc, size, mat, rot=(0, 0, 0), bevel=0.03, seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = o.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = seg
    mod.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return o


def make_chaise():
    """Low chaise for the semi-reclining crossed-legs pose (hips at ~(0, 0.09, 0.47))."""
    objs = []
    fabric = _mat("Chaise_Fabric", (0.055, 0.075, 0.115), rough=0.82, sheen=0.35)
    frame = _mat("Chaise_Frame", (0.025, 0.025, 0.028), rough=0.45, sheen=0.0)
    # base frame
    objs.append(_rounded_box("Chaise_Base", (0.0, 0.14, 0.22), (1.08, 0.86, 0.30), frame, bevel=0.02))
    # seat cushion (top ~0.42)
    objs.append(_rounded_box("Chaise_Seat", (0.0, 0.10, 0.375), (1.12, 0.80, 0.10), fabric, bevel=0.035))
    # backrest cushion, tilted along the reclined torso direction (0, 0.848, 0.53)
    objs.append(_rounded_box("Chaise_Back", (0.0, 0.50, 0.585), (1.12, 0.13, 0.80), fabric,
                             rot=(-1.0123, 0.0, 0.0), bevel=0.04))
    # low armrests
    objs.append(_rounded_box("Chaise_ArmL", (0.585, 0.12, 0.47), (0.10, 0.74, 0.16), fabric, bevel=0.03))
    objs.append(_rounded_box("Chaise_ArmR", (-0.585, 0.12, 0.47), (0.10, 0.74, 0.16), fabric, bevel=0.03))
    for o in objs:
        o["cv_prop"] = "recline"
    return objs


def make_mat():
    """Soft floor mat for the lying legs-up pose (mat top at z=0.065), kept 0.25 m clear of the back wall."""
    objs = []
    fabric = _mat("Mat_Fabric", (0.30, 0.27, 0.24), rough=0.9, sheen=0.3)
    objs.append(_rounded_box("Mat", (0.0, 0.30, 0.032), (1.15, 2.10, 0.065), fabric, bevel=0.025))
    # small pillow under head
    pillow = _mat("Mat_Pillow", (0.42, 0.39, 0.35), rough=0.9, sheen=0.3)
    objs.append(_rounded_box("Pillow", (0.0, 1.02, 0.095), (0.52, 0.34, 0.11), pillow, bevel=0.045, seg=5))
    for o in objs:
        o["cv_prop"] = "lying"
    return objs
