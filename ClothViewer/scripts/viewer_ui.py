"""ClothViewer in-Blender UI (embedded in viewer.blend as a registered text module).

Adds a 3D-View sidebar panel "丝袜展示台" (press N) with:
- stocking preset / length / wet preset / leg-tension slider
- poses: idle, wave, walk, 半躺翘二郎腿, 躺着抬腿露脚底 (with props)
- hairstyles, tops
- camera presets, turntable, render current view
"""
import contextlib
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

# Embedded in viewer.blend: make sibling scripts importable so cloth_cache / cloth_backends load.
_SCRIPT_DIR = None
if bpy.data.filepath:
    cand = Path(bpy.data.filepath).resolve().parent / "scripts"
    if cand.is_dir():
        _SCRIPT_DIR = str(cand)
if _SCRIPT_DIR is None and "__file__" in globals():
    cand = Path(__file__).resolve().parent
    if cand.is_dir():
        _SCRIPT_DIR = str(cand)
if _SCRIPT_DIR and _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import cloth_cache  # noqa: E402

lab = None
if Path(bpy.data.filepath).name == "viewer_lab.blend" and not bpy.app.background:
    import interaction_lab as lab

_UI_GUARD = [False]


@contextlib.contextmanager
def _callback_guard():
    prev = _UI_GUARD[0]
    _UI_GUARD[0] = True
    try:
        yield
    finally:
        _UI_GUARD[0] = prev

STOCK_PREFIX = "Human_Legs_Stockings"
CAMS = {
    "full": ((0.0, -3.55, 0.98), (0.0, 0.0, 0.86), 70.0),
    "legs": ((0.0, -1.95, 0.50), (0.0, 0.0, 0.42), 80.0),
    "feet": ((0.0, -1.15, 0.20), (0.0, 0.0, 0.14), 85.0),
    "side": ((2.35, -1.55, 0.95), (0.0, 0.0, 0.82), 70.0),
    "back": ((-0.5, 3.4, 0.98), (0.0, 0.0, 0.86), 70.0),
    "top": ((0.0, -0.6, 3.6), (0.0, 0.0, 0.80), 60.0),
    "recline_front": ((1.05, -2.15, 1.05), (0.0, 0.12, 0.55), 62.0),
    "recline_side": ((2.2, 0.25, 0.85), (0.0, 0.20, 0.55), 62.0),
    "recline_legs": ((0.45, -1.25, 0.62), (0.0, -0.12, 0.50), 72.0),
    "lying_front": ((0.0, -2.35, 0.62), (0.0, 0.00, 0.38), 55.0),
    "lying_side": ((2.1, 0.05, 0.55), (0.0, 0.10, 0.35), 62.0),
    "lying_soles": ((0.15, -1.55, 0.82), (0.0, -0.70, 0.68), 80.0),
    "lying_top": ((0.0, 0.05, 2.3), (0.0, 0.05, 0.20), 55.0),
}
MOMIJI_CAMS = {
    "recline_front": ((2.20, -0.75, 1.07), (0.0, 0.10, 0.55), 42.0),
    "lying_side": ((2.15, -0.47, 1.00), (0.0, 0.15, 0.57), 38.0),
}
POSE_CAM = {"recline": "recline_front", "lying": "lying_front"}
TIFA_CAMS = {
    "full": ((0.0, -3.30, 0.92), (0.0, 0.0, 0.79), 70.0),
    "legs": ((0.0, -1.85, 0.46), (0.0, 0.0, 0.39), 80.0),
    "feet": ((0.0, -1.08, 0.18), (0.0, 0.0, 0.12), 85.0),
    "side": ((2.20, -1.50, 0.88), (0.0, 0.0, 0.76), 70.0),
    "back": ((-0.45, 3.20, 0.92), (0.0, 0.0, 0.79), 70.0),
    "top": ((0.0, -0.55, 3.35), (0.0, 0.0, 0.74), 60.0),
}
CHAR_ITEMS = [
    ("MAKEHUMAN", "默认模特（MakeHuman）", ""),
    ("TIFA", "蒂法（本地人物包）", ""),
    ("MBIKINI", "玛丽·萝丝·比基尼（本地人物包）", ""),
    ("SHORE", "守岸人·裸足（本地人物包）", ""),
    ("KAY", "小刻·泳装（本地人物包）", ""),
    ("PELICA", "佩丽卡（本地人物包）", ""),
    ("MOMIJI", "红叶·比基尼", ""),
]
# Blender stores enum values as integers; keep IDs stable across saved scenes.
CHAR_ITEMS = [(*item, number) for item, number in zip(CHAR_ITEMS, (0, 1, 4, 5, 6, 7, 8))]
TIFA_HIDDEN = {"Tifa_Legs", "Tifa.rig", "Tifa_Eyes", "Tifa_Tears", "Tifa_Tongue"}
MARIE_HIDDEN = {"Marie_Legs", "Marie.rig"}
MSWIM_HIDDEN = {"MSwim_Legs", "MSwim.rig"}
MBIKINI_HIDDEN = {"MBikini_Legs", "MBikini.rig"}
SHORE_HIDDEN = {"Shore_Legs", "Shore.rig"}
KAY_HIDDEN = {"Kay_Legs", "Kay.rig"}
PELICA_HIDDEN = {"Pelica_Legs", "Pelica.rig"}
SHORE_CAMS = {
    "full": ((0.0, -4.20, 1.10), (0.0, 0.0, 0.90), 70.0),
    "legs": ((0.0, -2.45, 0.62), (0.0, 0.0, 0.48), 80.0),
    "feet": ((0.0, -1.45, 0.24), (0.0, 0.0, 0.14), 85.0),
    "side": ((2.65, -1.75, 1.05), (0.0, 0.0, 0.88), 70.0),
    "back": ((-0.5, 4.00, 1.10), (0.0, 0.0, 0.90), 70.0),
    "top": ((0.0, -0.65, 4.10), (0.0, 0.0, 0.85), 60.0),
}
LOCAL_CHAR_PREFIXES = ("TIFA", "MARIE", "MARIE_SWIM", "MBIKINI", "SHORE", "KAY", "PELICA", "MOMIJI")
PRESET_ITEMS = [
    ("BLACK_60D", "黑丝 60D", ""),
    ("WHITE_15D", "白丝 15D", ""),
    ("WHITE_60D", "白丝 60D", ""),
    ("MATTE_FLESH", "哑光肉丝", ""),
    ("FISHNET", "渔网袜", ""),
    ("PEARL_BLACK", "珠光黑丝", ""),
    ("PEARL_FLESH", "珠光肉丝", ""),
    ("OIL_BLACK", "马油黑丝", ""),
    ("OIL_FLESH", "马油肉丝", ""),
    # 追加在末尾：前 9 项索引与旧 viewer.blend 保存值保持稳定
    ("BLACK_30D", "黑丝 30D", ""),
    ("BLACK_45D", "黑丝 45D", ""),
    ("WHITE_30D", "白丝 30D", ""),
    ("WHITE_45D", "白丝 45D", ""),
]
# 插件只认内置基础预设枚举，丹尼尔（Denier，纤维粗细单位）另行写入共享的着色器节点。
# 项目预设 -> (插件基础预设, 默认丹尼尔)；None 表示该基础预设没有丹尼尔输入（如渔网）。
PRESET_MAP = {
    "BLACK_60D": ("BLACK_60D", 60.0),
    "WHITE_15D": ("WHITE_15D", 15.0),
    "WHITE_60D": ("WHITE_60D", 60.0),
    "MATTE_FLESH": ("MATTE_FLESH", 20.0),
    "FISHNET": ("FISHNET", None),
    "PEARL_BLACK": ("PEARL_BLACK", 30.0),
    "PEARL_FLESH": ("PEARL_FLESH", 17.0),
    "OIL_BLACK": ("OIL_BLACK", 24.0),
    "OIL_FLESH": ("OIL_FLESH", 15.0),
    # 30D/45D 沿用对应基础预设的材质参数，仅改丹尼尔厚度
    "BLACK_30D": ("BLACK_60D", 30.0),
    "BLACK_45D": ("BLACK_60D", 45.0),
    "WHITE_30D": ("WHITE_15D", 30.0),
    "WHITE_45D": ("WHITE_15D", 45.0),
}
DENIER_INPUT = "丹尼尔厚度 (D)"
LENGTH_ITEMS = [("PANTYHOSE", "连裤袜", ""), ("THIGH", "过膝袜", ""), ("KNEE", "及膝袜", "")]
WET_ITEMS = [("NONE", "干燥", ""), ("WADE", "涉水", ""), ("RAIN", "雨淋", ""), ("SPLASH", "水花", "")]
POSE_ITEMS = [
    ("idle", "站立待机", ""),
    ("wave", "挥手", ""),
    ("walk", "走路", ""),
    ("recline", "半躺翘二郎腿", ""),
    ("lying", "躺着抬腿露脚底", ""),
]
TOP_ITEMS = [
    ("offshoulder_top", "白色一字肩长袖", ""),
    ("lace_up_blouse", "白色系带衬衫", ""),
    ("spaghetti_top", "白色细吊带背心", ""),
    ("tank_top_02", "白色罗纹背心", ""),
    ("v_neck_top", "白色V领短袖", ""),
    ("sleeveless_shirt", "白色无袖衬衫", ""),
    ("sequin_top", "亮片抹胸短裙", ""),
    ("shift_dress", "黑色无袖直筒短裙", ""),
    ("elegant_suit", "条纹衬衫+半裙套装", ""),
]


def _char(scene):
    return getattr(scene.cv, "character", "MOMIJI")


def _is_tifa(scene):
    return _char(scene) == "TIFA"


def _stock(scene=None):
    scene = scene or bpy.context.scene
    ch = _char(scene)
    if ch in LOCAL_CHAR_PREFIXES:
        nm = {"TIFA": "Tifa_Legs_Stockings", "MARIE": "Marie_Legs_Stockings",
              "MARIE_SWIM": "MSwim_Legs_Stockings", "MBIKINI": "MBikini_Legs_Stockings",
              "SHORE": "Shore_Legs_Stockings", "KAY": "Kay_Legs_Stockings",
              "PELICA": "Pelica_Legs_Stockings", "MOMIJI": "Momiji_Legs_Stockings"}[ch]
        o = bpy.data.objects.get(nm)
        if o:
            return o
    for o in bpy.data.objects:
        if o.name.startswith(STOCK_PREFIX):
            return o
    return None


def _active_arm(scene=None):
    scene = scene or bpy.context.scene
    nm = {"TIFA": "Tifa.rig", "MARIE": "Marie.rig", "MARIE_SWIM": "MSwim.rig",
          "MBIKINI": "MBikini.rig", "SHORE": "Shore.rig",
          "KAY": "Kay.rig", "PELICA": "Pelica.rig", "MOMIJI": "Momiji.rig"}.get(_char(scene), "Human.rig")
    return bpy.data.objects.get(nm)


def _pose_action_name(scene, pose):
    prefix = {"TIFA": "Tifa_", "MARIE": "Marie_", "MARIE_SWIM": "MSwim_",
              "MBIKINI": "MBikini_", "SHORE": "Shore_",
              "KAY": "Kay_", "PELICA": "Pelica_", "MOMIJI": "Momiji_"}.get(_char(scene), "")
    return prefix + pose


def _hide_obj(o, hide):
    o.hide_render = hide
    try:
        o.hide_set(hide)
    except Exception:
        pass


def _apply_character_visibility(scene):
    ch = _char(scene)
    is_tifa = ch == "TIFA"
    is_marie = ch == "MARIE"
    is_mswim = ch == "MARIE_SWIM"
    is_mbik = ch == "MBIKINI"
    is_shore = ch == "SHORE"
    is_kay = ch == "KAY"
    is_pelica = ch == "PELICA"
    for cname, active in (("CV_Tifa", is_tifa), ("CV_Marie", is_marie), ("CV_MSwim", is_mswim),
                          ("CV_MBikini", is_mbik), ("CV_Shore", is_shore),
                          ("CV_Kay", is_kay), ("CV_Pelica", is_pelica), ("CV_Momiji", ch == "MOMIJI")):
        col = bpy.data.collections.get(cname)
        if col:
            col.hide_render = not active
            col.hide_viewport = not active
    for o in bpy.data.objects:
        if o.name.startswith("Tifa") or o.name == "Tifa.rig":
            _hide_obj(o, (not is_tifa) or (o.name in TIFA_HIDDEN))
        elif o.name.startswith("Marie") or o.name == "Marie.rig":
            _hide_obj(o, (not is_marie) or (o.name in MARIE_HIDDEN))
        elif o.name.startswith("MSwim"):
            _hide_obj(o, (not is_mswim) or (o.name in MSWIM_HIDDEN))
        elif o.name.startswith("MBikini"):
            _hide_obj(o, (not is_mbik) or (o.name in MBIKINI_HIDDEN))
        elif o.name.startswith("Shore"):
            _hide_obj(o, (not is_shore) or (o.name in SHORE_HIDDEN))
        elif o.name.startswith("Kay"):
            _hide_obj(o, (not is_kay) or (o.name in KAY_HIDDEN))
        elif o.name.startswith("Momiji"):
            _hide_obj(o, ch != "MOMIJI" or o.name in {"Momiji.rig", "Momiji_Legs"})
        elif o.name.startswith("Pelica"):
            _hide_obj(o, (not is_pelica) or (o.name in PELICA_HIDDEN))
        elif o.name in ("Human", "Human.rig", "Human_Legs", "Human_Legs_Stockings"):
            _hide_obj(o, ch != "MAKEHUMAN")
    # MakeHuman hair/tops are only valid for the MakeHuman character
    if ch != "MAKEHUMAN":
        for o in bpy.data.objects:
            if o.name.startswith(("Hair_", "Top_")):
                _hide_obj(o, True)
    else:
        try:
            on_hair(scene, None)
            on_top(scene, None)
        except Exception:
            pass


def _override(obj):
    return bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj],
                                     selected_editable_objects=[obj])


def _set_group_input(obj, name, value):
    mat = obj.active_material
    if not mat:
        return
    for n in mat.node_tree.nodes:
        if n.type == "GROUP" and name in n.inputs:
            n.inputs[name].default_value = value


def _ensure_stock_clearance(stock, offset=0.0015):
    """Keep the re-silk shell at least `offset` metres outside the leg surface (matches build_scene helper)."""
    if not stock:
        return
    mod = stock.modifiers.get("RE_Pose_Refit")
    if mod is not None and mod.type == "SHRINKWRAP":
        mod.offset = float(offset)


def _refresh_overrides():
    stock = _stock()
    if not stock:
        return
    _set_group_input(stock, "脚尖加固强度", 0.0)
    _ensure_stock_clearance(stock)


def _stock_shader_node(obj):
    """Return the re-silk shader group node of the stocking's active material."""
    mat = obj.active_material if obj else None
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "GROUP" and n.inputs:
            if DENIER_INPUT in n.inputs:
                return n
    return None


def _apply_denier(stock, denier):
    """Write denier through the addon operator (also syncs toe piping material)."""
    if _stock_shader_node(stock) is None:
        return False
    value = max(5.0, min(200.0, float(denier)))
    try:
        with _override(stock):
            res = bpy.ops.cyrene_silk.set_denier(denier=value)
        if "FINISHED" in res:
            return True
    except Exception as e:
        print("CV set_denier operator error:", e)
    node = _stock_shader_node(stock)
    if node is not None:
        node.inputs[DENIER_INPUT].default_value = value
        return True
    return False


def _preset_base_denier(preset_key):
    return PRESET_MAP.get(preset_key, (preset_key, None))


def _apply_wet():
    scene = bpy.context.scene
    stock = _stock(scene)
    if not stock:
        return
    wet = scene.cv.wet
    base, _ = _preset_base_denier(scene.cv.preset)
    with _override(stock):
        if wet == "NONE":
            bpy.ops.cyrene_silk.switch_preset(preset=base)
        else:
            bpy.ops.cyrene_silk.apply_wet_preset(preset=wet)
    if wet == "NONE":
        # 共享材质切换基础预设不会重置节点输入，这里显式写回当前丹尼尔
        _apply_denier(stock, scene.cv.denier)
    _refresh_overrides()


def on_preset(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    stock = _stock(scene)
    if not stock:
        return
    base, denier = _preset_base_denier(scene.cv.preset)
    try:
        with _override(stock):
            bpy.ops.cyrene_silk.switch_preset(preset=base)
        if denier is not None:
            with _callback_guard():
                scene.cv.denier = float(denier)
            _apply_denier(stock, denier)
        _refresh_overrides()
        if scene.cv.wet != "NONE":
            _apply_wet()
    except Exception as e:
        print("CV preset error:", e)


def on_denier(self, _ctx):
    if lab:
        lab.stop()
    if _UI_GUARD[0]:
        return
    scene = self.id_data
    stock = _stock(scene)
    if not stock:
        return
    try:
        _apply_denier(stock, scene.cv.denier)
    except Exception as e:
        print("CV denier error:", e)


def on_length(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    stock = _stock(scene)
    if not stock:
        return
    try:
        with _override(stock):
            bpy.ops.cyrene_silk.set_length(length_mode=scene.cv.length)
        _ensure_stock_clearance(stock)
    except Exception as e:
        print("CV length error:", e)


def on_wet(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    try:
        _apply_wet()
    except Exception as e:
        print("CV wet error:", e)


def on_hoop(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    stock = _stock(scene)
    if not stock:
        return
    mod = stock.modifiers.get("RE_HoopTension")
    if mod and mod.node_group:
        for n in mod.node_group.nodes:
            if n.type == "MATH" and n.operation == "MULTIPLY" and len(n.inputs) > 1:
                n.inputs[1].default_value = scene.cv.hoop_gain


def on_pose(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    arm = _active_arm(scene)
    pose = scene.cv.pose
    if arm:
        if arm.animation_data is None:
            arm.animation_data_create()
        act = bpy.data.actions.get(_pose_action_name(scene, pose))
        if act:
            arm.animation_data.action = act
            if getattr(arm.animation_data, "action_slot", None) is None and getattr(act, "slots", None):
                arm.animation_data.action_slot = act.slots[0]
            f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
            scene.frame_start = max(1, f0)
            scene.frame_end = max(2, f1)
            scene.frame_set(scene.frame_start)
    for o in bpy.data.objects:
        if "cv_prop" in o:
            show = (o["cv_prop"] == pose)
            o.hide_render = not show
            try:
                o.hide_set(not show)
            except Exception:
                pass
    cam_key = "lying_side" if _char(scene) == "MOMIJI" and pose == "lying" else POSE_CAM.get(pose, "full")
    if cam_key in CAMS:
        scene.cv.cam = cam_key
        try:
            on_cam(scene, _ctx)
        except Exception:
            pass
    try:
        cloth_cache.apply_cloth_cache(scene)
    except Exception as e:
        print("CV cloth apply error:", e)


def on_hair(self, _ctx):
    scene = self.id_data
    if _char(scene) != "MAKEHUMAN":
        for o in bpy.data.objects:
            if o.name.startswith("Hair_"):
                _hide_obj(o, True)
        return
    key = scene.cv.hair
    for o in bpy.data.objects:
        if o.name.startswith("Hair_"):
            _hide_obj(o, o.name != f"Hair_{key}")


def on_top(self, _ctx):
    scene = self.id_data
    if _char(scene) != "MAKEHUMAN":
        for o in bpy.data.objects:
            if o.name.startswith("Top_"):
                _hide_obj(o, True)
        return
    key = scene.cv.top
    for o in bpy.data.objects:
        if o.name.startswith("Top_"):
            _hide_obj(o, o.name != f"Top_{key}")
    if not _UI_GUARD[0]:
        cv = scene.cv
        cg = getattr(cv, "cloth_garment", "none")
        if cg != "none" and cg != key and key in {k for k, _ in cloth_cache.MAKEHUMAN_TOPS}:
            with _callback_guard():
                cv.cloth_garment = key
                cloth_cache.apply_cloth_cache(scene)


def _cloth_garment_items(self, context):
    scene = context.scene if context is not None and getattr(context, "scene", None) is not None else bpy.context.scene
    char = getattr(self, "character", "MOMIJI")
    return cloth_cache.garment_choices(scene, char)


def on_cloth_garment(self, _ctx):
    scene = self.id_data
    if _UI_GUARD[0]:
        return
    cv = scene.cv
    with _callback_guard():
        if cv.cloth_garment != "none" and cv.character == "MAKEHUMAN":
            valid_tops = {k for k, _ in cloth_cache.MAKEHUMAN_TOPS}
            if cv.cloth_garment in valid_tops and cv.top != cv.cloth_garment:
                cv.top = cv.cloth_garment
        try:
            cloth_cache.apply_cloth_cache(scene)
        except Exception as e:
            print("CV cloth garment error:", e)


def on_cloth_cache_toggle(self, _ctx):
    scene = self.id_data
    if _UI_GUARD[0]:
        return
    try:
        cloth_cache.apply_cloth_cache(scene)
    except Exception as e:
        print("CV cloth toggle error:", e)


def on_character(self, _ctx):
    if lab:
        lab.stop()
    scene = self.id_data
    cv = scene.cv
    with _callback_guard():
        _apply_character_visibility(scene)
        # Dynamic EnumProperty carries internal int index across characters; always reset explicitly.
        default_g = {"TIFA": "tifa_skirt", "MARIE": "marie_skirt"}.get(cv.character, "none")
        cv.cloth_garment = default_g
        try:
            on_pose(scene, _ctx)
        except Exception as e:
            print("CV character error:", e)


def _look_at(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def on_cam(self, _ctx):
    scene = self.id_data
    cam = scene.camera
    if not cam:
        return
    key = scene.cv.cam
    if key not in CAMS:
        return
    ch = _char(scene)
    if ch == "MOMIJI" and key in MOMIJI_CAMS:
        cams = MOMIJI_CAMS
    elif ch == "SHORE" and key in SHORE_CAMS:
        cams = SHORE_CAMS
    elif ch in ("TIFA", "MARIE", "MARIE_SWIM", "MBIKINI") and key in TIFA_CAMS:
        cams = TIFA_CAMS
    else:
        cams = CAMS
    loc, tgt, lens = cams[key]
    cam.location = loc
    cam.data.lens = lens
    _look_at(cam, tgt)
    scene["cv_cam_target"] = list(tgt)
    try:
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "VIEW_3D" and area.spaces.active.region_3d:
                    area.spaces.active.region_3d.view_perspective = "CAMERA"
    except Exception:
        pass


class CV_PG(bpy.types.PropertyGroup):
    character: bpy.props.EnumProperty(name="人物", items=CHAR_ITEMS, default="MOMIJI", update=on_character)
    preset: bpy.props.EnumProperty(name="丝袜预设", items=PRESET_ITEMS, default="BLACK_60D", update=on_preset)
    denier: bpy.props.FloatProperty(name="丹尼尔 (D)", default=60.0, min=5.0, max=200.0,
                                    soft_min=5.0, soft_max=120.0, step=1.0, precision=0,
                                    description="丝袜纤维粗细（丹尼尔）：数值越大越厚实不透；切换丝袜预设时套用该预设默认值，可再手动覆盖",
                                    update=on_denier)
    length: bpy.props.EnumProperty(name="袜长", items=LENGTH_ITEMS, default="PANTYHOSE", update=on_length)
    wet: bpy.props.EnumProperty(name="湿润", items=WET_ITEMS, default="NONE", update=on_wet)
    hoop_gain: bpy.props.FloatProperty(name="腿部张力透肤", default=0.9, min=0.0, max=1.5, soft_min=0.0, soft_max=1.2,
                                       update=on_hoop)
    pose: bpy.props.EnumProperty(name="动作", items=POSE_ITEMS, default="recline", update=on_pose)
    hair: bpy.props.EnumProperty(name="发型", items=[("NONE", "无", "")] + [(k, k, "") for k in ("long01", "ponytail01", "blunt_bob", "twintails")],
                                 default="long01", update=on_hair)
    top: bpy.props.EnumProperty(name="上衣", items=[("NONE", "无", "")] + TOP_ITEMS,
                                default="offshoulder_top", update=on_top)
    cam: bpy.props.EnumProperty(name="机位", items=[(k, k, "") for k in CAMS], default="recline_front", update=on_cam)
    cloth_garment: bpy.props.EnumProperty(name="布料服装", items=_cloth_garment_items, update=on_cloth_garment)
    cloth_use_cache: bpy.props.BoolProperty(name="启用布料缓存", default=True, update=on_cloth_cache_toggle)


class CV_OT_cloth_bake(bpy.types.Operator):
    bl_idname = "cv.cloth_bake"
    bl_label = "烘焙当前组合（人物×服装×动作）"
    bl_description = "优先用 NeDO 烘焙垂坠与自碰撞（不可用时自动回退传统 Cloth），写入磁盘 .pc2 缓存并启用"

    force: bpy.props.BoolProperty(name="强制重烘", default=True)

    def execute(self, context):
        scene = context.scene
        can_cursor = context.window is not None and not bpy.app.background
        try:
            if can_cursor:
                context.window.cursor_modal_set("WAIT")
            scene["cv_cloth_status_msg"] = ""
            res = cloth_cache.bake_current(scene, force=bool(self.force), pose_sync=lambda s, p: on_pose(s, None))
            entry = res.get("entry", {})
            m = entry.get("metrics", {})
            used = "NeDO" if entry.get("used") == "NEDO" else "传统Cloth(自动回退)"
            b = entry.get("baseline_metrics", {})
            gate_s = "过门" if entry.get("quality_gate_passed") else "取较优(未全过门)"
            msg = (f"{used} {entry.get('frames', '?')}帧 {entry.get('total_seconds', 0):.1f}s {gate_s} "
                   f"自交{b.get('max_self_pairs', '-')}→{m.get('max_self_pairs', '-')} "
                   f"入体{b.get('max_inside', '-')}→{m.get('max_inside', '-')} p95={m.get('stretch_p95', '-')}")
            scene["cv_cloth_status_msg"] = msg
            self.report({"INFO"}, msg)
            return {"FINISHED"}
        except Exception as e:
            import traceback
            traceback.print_exc()
            msg = f"布料烘焙失败: {type(e).__name__}: {e}"
            scene["cv_cloth_status_msg"] = msg
            self.report({"ERROR"}, msg)
            return {"CANCELLED"}
        finally:
            scene["cv_cloth_busy"] = ""
            if can_cursor:
                try:
                    context.window.cursor_modal_restore()
                except Exception:
                    pass


class CV_OT_cloth_clear(bpy.types.Operator):
    bl_idname = "cv.cloth_clear"
    bl_label = "删除当前缓存"
    bl_description = "删除当前「人物×服装×动作」的 .pc2 缓存文件，并恢复纯蒙皮显示"

    def execute(self, context):
        scene = context.scene
        ok = cloth_cache.delete_current_cache(scene)
        self.report({"INFO"}, "已删除当前缓存" if ok else "当前组合没有已保存的缓存")
        return {"FINISHED"}


class CV_OT_turntable(bpy.types.Operator):
    bl_idname = "cv.turntable"
    bl_label = "转台环绕（再按停止）"

    _timer = None
    _angle = 0.0

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"}:
            self.cancel(context)
            return {"CANCELLED"}
        if event.type == "TIMER":
            cam = context.scene.camera
            tgt = Vector(context.scene.get("cv_cam_target", (0, 0, 0.86)))
            off = cam.location - tgt
            a = math.radians(0.6)
            ca, sa = math.cos(a), math.sin(a)
            cam.location = tgt + Vector((off.x * ca - off.y * sa, off.x * sa + off.y * ca, off.z))
            _look_at(cam, tgt)
        return {"PASS_THROUGH"}

    def execute(self, context):
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.03, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        if self._timer:
            context.window_manager.event_timer_remove(self._timer)


class CV_OT_render(bpy.types.Operator):
    bl_idname = "cv.render_shot"
    bl_label = "渲染当前视角"

    def execute(self, context):
        scene = context.scene
        root = os.path.dirname(bpy.data.filepath)
        out_dir = os.path.join(root, "renders")
        os.makedirs(out_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        path = os.path.join(out_dir, f"cv_{scene.cv.preset}_{scene.cv.pose}_{stamp}.png")
        old_engine = scene.render.engine
        old_samples = scene.cycles.samples
        old_path = scene.render.filepath
        try:
            scene.render.engine = "CYCLES"
            scene.cycles.samples = 64
            scene.render.filepath = path
            material = lab.cycles_stocking(scene) if lab else contextlib.nullcontext()
            with material:
                bpy.ops.render.render(write_still=True)
        finally:
            scene.cycles.samples = old_samples
            scene.render.engine = old_engine
            scene.render.filepath = old_path
            if lab and lab.ACTIVE:
                lab.ACTIVE.sim.wake()
        self.report({"INFO"}, f"已保存: {path}")
        return {"FINISHED"}


class CV_OT_sidebar(bpy.types.Operator):
    bl_idname = "cv.sidebar"
    bl_label = "显示/隐藏丝袜展示台面板"

    def execute(self, context):
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.show_region_ui = not sp.show_region_ui
                for region in area.regions:
                    if region.type == "UI":
                        try:
                            region.active_panel_category = "丝袜展示台"
                        except Exception:
                            pass
        return {"FINISHED"}


class CV_PT_panel(bpy.types.Panel):
    bl_label = "ClothViewer 丝袜展示台"
    bl_idname = "CV_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "丝袜展示台"

    def draw(self, context):
        layout = self.layout
        cv = context.scene.cv
        box = layout.box()
        box.label(text="人物", icon="ARMATURE_DATA")
        box.prop(cv, "character", text="切换")
        box = layout.box()
        box.label(text="丝袜", icon="MATERIAL")
        box.prop(cv, "preset", text="类型")
        den_row = box.row(align=True)
        den_row.enabled = cv.preset != "FISHNET"
        den_row.prop(cv, "denier", text="丹尼尔", slider=True)
        box.prop(cv, "length", text="袜长")
        box.prop(cv, "wet", text="湿润")
        box.prop(cv, "hoop_gain", text="腿部张力透肤", slider=True)
        box = layout.box()
        box.label(text="动作", icon="ARMATURE_DATA")
        col = box.column(align=True)
        for key, label, _ in POSE_ITEMS:
            op = col.operator("cv.set_pose", text=label, depress=(cv.pose == key))
            op.pose = key
        box = layout.box()
        box.label(text="造型", icon="OUTLINER_OB_GROUP_INSTANCE")
        if cv.character == "TIFA":
            box.label(text="蒂法：使用人物包自带发型与服装")
        elif cv.character == "MARIE":
            box.label(text="玛丽·萝丝：双马尾+白衬衫+红格裙")
        elif cv.character == "MARIE_SWIM":
            box.label(text="玛丽·萝丝·泳装：双马尾+花朵泳装")
        elif cv.character == "MBIKINI":
            box.label(text="玛丽·萝丝·比基尼：长直双马尾+白色比基尼")
        elif cv.character == "SHORE":
            box.label(text="守岸人：泊松重建裸足+蓝紫趾甲")
        elif cv.character == "KAY":
            box.label(text="小刻·泳装：草帽+薄纱披肩+香槟泳装+赤足")
        elif cv.character == "MOMIJI":
            box.label(text="红叶·比基尼：原装骨架，袜口最高至大腿")
        elif cv.character == "PELICA":
            box.label(text="佩丽卡：白色大衣+连衣裙+原装鞋")
        else:
            box.prop(cv, "hair", text="发型")
            box.prop(cv, "top", text="上衣")
        box = layout.box()
        box.label(text="布料烘焙与缓存（人物×服装×动作）", icon="MOD_CLOTH")
        box.prop(cv, "cloth_garment", text="服装")
        if getattr(cv, "cloth_garment", "none") != "none":
            row = box.row(align=True)
            row.scale_y = 1.25
            op = row.operator("cv.cloth_bake", text="烘焙当前组合", icon="PLAY")
            op.force = False
            op2 = row.operator("cv.cloth_bake", text="强制重烘")
            op2.force = True
            row2 = box.row(align=True)
            row2.prop(cv, "cloth_use_cache", text="启用布料缓存", toggle=True)
            row2.operator("cv.cloth_clear", text="删缓存", icon="TRASH")
            for line in cloth_cache.status_lines(context.scene):
                box.label(text=line)
        busy = context.scene.get("cv_cloth_busy", "")
        if busy:
            box.label(text=busy, icon="TIME")
        msg = context.scene.get("cv_cloth_status_msg", "")
        if msg:
            box.label(text=msg[:52])
            if len(msg) > 52:
                box.label(text=msg[52:104])

        box = layout.box()
        box.label(text="视角", icon="CAMERA_DATA")
        box.prop(cv, "cam", text="机位")
        row = box.row(align=True)
        row.operator("cv.turntable", text="转台开/停")
        row.operator("cv.render_shot", text="渲染当前视角")
        box.label(text="中键旋转 · Shift+中键平移 · 滚轮缩放 · N 收起面板")
        box.label(text="若画面变灰：右上角着色模式选「渲染」或按 Z 再按 R")


class CV_OT_set_pose(bpy.types.Operator):
    bl_idname = "cv.set_pose"
    bl_label = "切换动作"

    pose: bpy.props.StringProperty(default="idle")

    def execute(self, context):
        context.scene.cv.pose = self.pose
        return {"FINISHED"}


def _topbar_menu(self, context):
    self.layout.separator()
    self.layout.operator("cv.sidebar", text="丝袜展示台面板")


_classes = (CV_PG, CV_OT_turntable, CV_OT_render, CV_OT_sidebar, CV_OT_set_pose, CV_OT_cloth_bake, CV_OT_cloth_clear, CV_PT_panel)


def register():
    if lab:
        lab.register()
    for c in _classes:
        try:
            bpy.utils.register_class(c)
        except Exception:
            pass
    try:
        bpy.types.Scene.cv = bpy.props.PointerProperty(type=CV_PG)
    except Exception:
        pass
    try:
        bpy.types.TOPBAR_MT_editor_menus.append(_topbar_menu)
    except Exception:
        pass
    bpy.app.timers.register(_open_sidebar_once, first_interval=0.8)


def _open_sidebar_once():
    try:
        wm = bpy.context.window_manager or (bpy.data.window_managers[0] if bpy.data.window_managers else None)
        if wm is not None:
            for win in wm.windows:
                for area in win.screen.areas:
                    if area.type != "VIEW_3D":
                        continue
                    sp = area.spaces.active
                    sp.show_region_ui = True
                    try:
                        sp.shading.type = "RENDERED"
                        sp.shading.use_scene_lights = True
                        sp.shading.use_scene_world = True
                    except Exception as e:
                        print("CV ui shading:", e)
                    try:
                        sp.overlay.show_overlays = False
                    except Exception:
                        pass
                    try:
                        if sp.region_3d:
                            if lab:
                                lab.setup_view(sp)
                            else:
                                sp.region_3d.view_perspective = "CAMERA"
                    except Exception:
                        pass
                    try:
                        scene = bpy.context.scene
                        scene.cycles.preview_samples = 24
                        scene.cycles.use_preview_denoising = True
                    except Exception:
                        pass
                    for region in area.regions:
                        if region.type == "UI":
                            try:
                                region.active_panel_category = "丝袜展示台"
                            except Exception:
                                pass
            print("CV ui state applied")
    except Exception as e:
        print("CV ui state error:", e)
    if lab and not bpy.app.background:
        bpy.app.timers.register(lab.start, first_interval=0.4)
    return None


def unregister():
    for c in reversed(_classes):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    try:
        del bpy.types.Scene.cv
    except Exception:
        pass
    try:
        bpy.types.TOPBAR_MT_editor_menus.remove(_topbar_menu)
    except Exception:
        pass


if __name__ == "__main__":
    register()
