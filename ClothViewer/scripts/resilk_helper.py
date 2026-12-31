"""Shared re-silk stocking shell builder for local character packs (MBikini / Shore)."""
from __future__ import annotations

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "BlenderLab" / "scripts"))
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import build_scene as bs  # noqa: E402
import tifa_pack  # noqa: E402


def make_stockings(legs, col, arm, stock_name, preset="BLACK_60D", clearance=0.0015,
                   hoop_gain=0.9, toe_reinforce=0.0):
    """Build a re-silk shell over `legs`, keeping vertex weights/armature identical to the leg copy."""
    scene = bpy.context.scene
    bs.ensure_addon()
    tifa_pack._ensure_rest_pose(arm)
    legs.parent = arm
    legs.matrix_parent_inverse = arm.matrix_world.inverted()
    if legs.modifiers.get("Armature") is None:
        am = legs.modifiers.new("Armature", "ARMATURE")
        am.object = arm
    for o in bpy.data.objects:
        o.select_set(False)
    legs.hide_viewport = False
    legs.hide_render = False
    try:
        legs.hide_set(False)
    except Exception:
        pass
    legs.select_set(True)
    bpy.context.view_layer.objects.active = legs
    st = scene.cyrene_silk
    st.preset = preset
    st.engine_mode = "CYCLES"
    st.auto_weld_seams = True
    st.mitten_toe_wrap = True
    st.auto_pose_refit = True
    st.clear_split_normals = True
    before = set(bpy.data.objects)
    res = bpy.ops.cyrene_silk.apply_oneclick(force_duplicate=True)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if res != {"FINISHED"} or not new:
        raise RuntimeError(f"re-silk stocking apply failed: {res}")
    stock = new[0]
    stock.name = stock_name
    stock.data.name = stock_name
    tifa_pack._move_to_collection(stock, col)
    stock.parent = arm
    stock.matrix_parent_inverse = arm.matrix_world.inverted()
    for m in stock.modifiers:
        if m.type == "ARMATURE":
            m.object = arm
    legs.hide_render = True
    try:
        legs.hide_set(True)
    except Exception:
        pass
    for o in bpy.data.objects:
        o.select_set(False)
    stock.select_set(True)
    bpy.context.view_layer.objects.active = stock
    bpy.ops.cyrene_silk.set_length(length_mode="PANTYHOSE")
    scene.cyrene_silk.engine_mode = "CYCLES"
    bpy.ops.cyrene_silk.sync_engine()
    bs.set_group_input(stock, "脚尖加固强度", toe_reinforce)
    bs.add_hoop_strain(stock, gain=hoop_gain)
    bs.ensure_stock_clearance(stock, clearance)
    stock.hide_render = False
    try:
        stock.hide_set(False)
    except Exception:
        pass
    stock.select_set(False)
    return stock
