"""「人物 × 服装 × 动作」布料烘焙与 .pc2 缓存管理。

缓存以逻辑三元组 (character, garment_key, pose_key) 为索引，落盘在 ClothViewer/cloth_cache/：
  - index.json 记录每组的烘焙后端（NeDO 或传统 Cloth 回退）、帧区间、点数、耗时、质量指标与 pc2 文件名；
  - 每份缓存是一个标准 POINTCACHE2 (.pc2) 文件，通过 MESH_CACHE 修改器以 OVERWRITE 方式回放；
  - 未命中缓存或关闭缓存开关时，衣物自动回到纯 Armature（含原防穿模 Shrinkwrap）状态，不会卡在坏姿态。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import bpy

import cloth_backends as cb

ROOT = Path(__file__).resolve().parents[2]
VIEWER_DIR = ROOT / "ClothViewer"
CACHE_DIR = VIEWER_DIR / "cloth_cache"
INDEX_PATH = CACHE_DIR / "index.json"
CACHE_VERSION = 2

# 上衣类与连衣裙/套装类分开设置固定点与面料
DRESS_LIKE = {"sequin_top", "shift_dress", "elegant_suit"}
MAKEHUMAN_TOPS = [
    ("offshoulder_top", "白色一字肩长袖"),
    ("lace_up_blouse", "白色系带衬衫"),
    ("spaghetti_top", "白色细吊带背心"),
    ("tank_top_02", "白色罗纹背心"),
    ("v_neck_top", "白色V领短袖"),
    ("sleeveless_shirt", "白色无袖衬衫"),
    ("sequin_top", "亮片抹胸短裙"),
    ("shift_dress", "黑色无袖直筒短裙"),
    ("elegant_suit", "条纹衬衫+半裙套装"),
]

CHAR_LABELS = {"MAKEHUMAN": "默认模特", "TIFA": "蒂法", "MARIE": "玛丽·萝丝",
               "MARIE_SWIM": "玛丽·萝丝·泳装", "MBIKINI": "玛丽·萝丝·比基尼", "SHORE": "守岸人",
               "KAY": "小刻·泳装", "PELICA": "佩丽卡", "MOMIJI": "红叶·比基尼"}


def garment_choices(scene, character=None):
    char = character or getattr(scene.cv, "character", "MAKEHUMAN")
    if char == "MOMIJI":
        return [("none", "比基尼与丝袜随骨架变形", "无布料烘焙")]
    if char == "MARIE_SWIM":
        return [("none", "泳装为紧身贴合（无垂坠布料）", "紧身泳装走蒙皮+贴合防穿模，腿部丝袜为 re-silk 单壳实时形变")]
    if char == "MBIKINI":
        return [("none", "比基尼为紧身贴合（无垂坠布料）", "比基尼走蒙皮+贴合防穿模，腿部丝袜为 re-silk 单壳实时形变")]
    if char == "SHORE":
        return [("none", "原服装走蒙皮（无布料烘焙）", "裸足由泊松曲面重建，腿部丝袜为 re-silk 单壳实时形变")]
    if char == "KAY":
        return [("none", "泳装/薄纱走蒙皮（无布料烘焙）", "终末地小刻泳装；凉鞋已隐藏为赤足，腿部丝袜为 re-silk 单壳实时形变")]
    if char == "PELICA":
        return [("none", "原服装走蒙皮（无布料烘焙）", "终末地佩丽卡；腿部丝袜为 re-silk 单壳实时形变")]
    items = [("none", "关闭布料（纯蒙皮贴合）", "使用原蒙皮+贴合防穿模")]
    if char == "TIFA":
        items.append(("tifa_skirt", "蒂法短裙（裙摆垂坠+自碰撞）", "仅裙摆参与布料模拟，腰带与上衣保持蒙皮"))
    elif char == "MARIE":
        items.append(("marie_skirt", "玛丽·萝丝百褶短裙（裙摆垂坠+自碰撞）", "红格百褶裙摆参与垂坠与自碰撞，腰线以上保持蒙皮"))
    elif char == "MAKEHUMAN":
        for key, label in MAKEHUMAN_TOPS:
            tag = "连衣裙/裙装" if key in DRESS_LIKE else "上衣"
            items.append((key, f"{label}（{tag}）", f"烘焙 {label}"))
    return items


def garment_object(character, garment_key):
    if garment_key == "tifa_skirt":
        return bpy.data.objects.get("Tifa_Skirt")
    if garment_key == "marie_skirt":
        return bpy.data.objects.get("Marie_Skirt")
    if character == "MAKEHUMAN":
        return bpy.data.objects.get(f"Top_{garment_key}")
    return None


def all_managed_garment_objects():
    objs = []
    for nm in ("Tifa_Skirt", "Marie_Skirt"):
        sk = bpy.data.objects.get(nm)
        if sk is not None:
            objs.append(sk)
    for key, _ in MAKEHUMAN_TOPS:
        o = bpy.data.objects.get(f"Top_{key}")
        if o is not None:
            objs.append(o)
    return objs


def action_name_for(character, pose_key):
    if character == "TIFA":
        return f"Tifa_{pose_key}"
    if character == "MARIE":
        return f"Marie_{pose_key}"
    if character == "MARIE_SWIM":
        return f"MSwim_{pose_key}"
    if character == "MBIKINI":
        return f"MBikini_{pose_key}"
    if character == "SHORE":
        return f"Shore_{pose_key}"
    if character == "KAY":
        return f"Kay_{pose_key}"
    if character == "PELICA":
        return f"Pelica_{pose_key}"
    if character == "MOMIJI":
        return f"Momiji_{pose_key}"
    return pose_key


def frame_range_for_action(pose_key, character):
    act = bpy.data.actions.get(action_name_for(character, pose_key))
    if act is None:
        return 1, 60
    f0 = max(1, int(round(act.frame_range[0])))
    f1 = max(f0 + 1, int(round(act.frame_range[1])))
    return f0, f1


def body_collider(character):
    if character == "TIFA":
        return bpy.data.objects.get("Tifa_Body")
    if character == "MARIE":
        return bpy.data.objects.get("Marie_Body")
    if character == "MARIE_SWIM":
        return bpy.data.objects.get("MSwim_Body")
    if character == "MBIKINI":
        return bpy.data.objects.get("MBikini_Body")
    if character == "SHORE":
        return bpy.data.objects.get("Shore_Body")
    if character == "KAY":
        return bpy.data.objects.get("Kay_Body")
    if character == "PELICA":
        return bpy.data.objects.get("Pelica_Body")
    if character == "MOMIJI":
        return bpy.data.objects.get("Momiji_Body")
    return bpy.data.objects.get("Human")


def colliders_for(character, pose_key):
    cols = []
    body = body_collider(character)
    if body is not None:
        cols.append(body)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.get("cv_prop") == pose_key and o not in cols:
            cols.append(o)
    return cols


def ensure_pin_group(character, garment_key, obj):
    """Create/rebuild binary `Support` vertex group (1.0 = fixed to body, 0.0 = free cloth)."""
    if obj is None:
        raise ValueError("Garment object is None")
    nv = len(obj.data.vertices)
    if nv == 0:
        raise ValueError(f"{obj.name} has no vertices")
    zs = [v.co.z for v in obj.data.vertices]
    z_min, z_max = min(zs), max(zs)
    vg = obj.vertex_groups.get("Support") or obj.vertex_groups.new(name="Support")
    all_idx = list(range(nv))
    vg.remove(all_idx)
    pinned = []
    if garment_key == "tifa_skirt":
        # 顶边 2.2 cm 落在黄色腰带遮盖区内，可见裙摆全部自由
        z_cut = z_max - 0.022
        pinned = [i for i in range(nv) if zs[i] >= z_cut]
    elif garment_key == "marie_skirt":
        # 腰带下沿上方 1.8 cm 固定（被腰线/皮带遮盖）
        z_cut = z_max - 0.018
        pinned = [i for i in range(nv) if zs[i] >= z_cut]
        if len(pinned) < 12:
            z_cut = z_max - 0.03
            pinned = [i for i in range(nv) if zs[i] >= z_cut]
    elif garment_key in DRESS_LIKE:
        # 连衣裙在腰线（约 0.985 m）以上贴身固定，裙摆部分参与垂坠与自碰撞
        z_cut = 0.985
        pinned = [i for i in range(nv) if zs[i] >= z_cut]
        if len(pinned) < nv * 0.15:
            z_cut = z_min + 0.45 * (z_max - z_min)
            pinned = [i for i in range(nv) if zs[i] >= z_cut]
    else:
        # 普通上衣固定肩颈领口一圈（顶部 6.5 cm）
        z_cut = z_max - 0.065
        pinned = [i for i in range(nv) if zs[i] >= z_cut]
        if len(pinned) < 12:
            z_cut = z_max - 0.10
            pinned = [i for i in range(nv) if zs[i] >= z_cut]
    if pinned:
        vg.add(pinned, 1.0, "REPLACE")
    return len(pinned)


def sim_settings_for(character, garment_key):
    if garment_key == "tifa_skirt":
        # 纯蒙皮起点（self=0）+ 目标姿态原位沉降 24 帧 + 刚性主骨固定 + 自碰撞 DAT（关 JointBodyDAT）
        return {"cloth_preset": "COTTON", "quality": "BALANCED", "preserve_rest_angles": True,
                "body_friction": 0.35, "self_friction": 0.20, "edge_ke": 0.0012, "density": 0.22,
                "body_contact_radius": 0.004, "cloth_contact_radius": 0.0025, "query_radius": 0.012,
                "preroll_frames": 0, "settle_frames": 24, "joint_body_dat": False, "damping_rate": 2.0,
                "initial_fit_mode": "none", "nedo_time_budget": 75.0, "legacy_bending": 0.8, "legacy_mass": 0.22}
    if garment_key == "marie_skirt":
        return {"cloth_preset": "COTTON", "quality": "BALANCED", "preserve_rest_angles": True,
                "body_friction": 0.35, "self_friction": 0.20, "edge_ke": 0.0012, "density": 0.22,
                "body_contact_radius": 0.004, "cloth_contact_radius": 0.0025, "query_radius": 0.012,
                "preroll_frames": 0, "settle_frames": 24, "joint_body_dat": False, "damping_rate": 2.0,
                "initial_fit_mode": "none", "nedo_time_budget": 75.0, "legacy_bending": 0.9, "legacy_mass": 0.22}
    if garment_key == "sequin_top":
        return {"cloth_preset": "SILK", "quality": "BALANCED", "preserve_rest_angles": True,
                "body_friction": 0.35, "self_friction": 0.30, "legacy_bending": 0.6, "legacy_mass": 0.2}
    if garment_key in DRESS_LIKE:
        return {"cloth_preset": "COTTON", "quality": "BALANCED", "preserve_rest_angles": True,
                "body_friction": 0.40, "self_friction": 0.30, "edge_ke": 0.0007, "density": 0.24,
                "legacy_bending": 1.0, "legacy_mass": 0.25}
    return {"cloth_preset": "COTTON_JERSEY", "quality": "BALANCED", "preserve_rest_angles": False,
            "body_friction": 0.45, "self_friction": 0.35, "legacy_bending": 0.8, "legacy_mass": 0.2}


# ---------------------------------------------------------------------------
# Manifest I/O
# ---------------------------------------------------------------------------

def make_key(character, garment_key, pose_key):
    return f"{character}|{garment_key}|{pose_key}"


def load_index():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if not INDEX_PATH.exists():
        return {"version": CACHE_VERSION, "entries": {}}
    try:
        data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        if not isinstance(data.get("entries"), dict):
            data["entries"] = {}
        data["version"] = CACHE_VERSION
        return data
    except Exception:
        return {"version": CACHE_VERSION, "entries": {}}


def save_index(index):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = INDEX_PATH.with_suffix(f".json.tmp{os.getpid()}")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, INDEX_PATH)


def pc2_abs_path(entry):
    name = entry.get("pc2_name")
    if name:
        base = Path(bpy.data.filepath).parent if bpy.data.filepath else VIEWER_DIR
        p = base / "cloth_cache" / name
        if p.exists():
            return p
    return CACHE_DIR / entry.get("pc2_name", "")


def get_valid_entry(scene, character=None, garment_key=None, pose_key=None):
    cv = scene.cv
    character = character or cv.character
    garment_key = garment_key or getattr(cv, "cloth_garment", "none")
    pose_key = pose_key or cv.pose
    if garment_key in ("", "none"):
        return None
    index = load_index()
    entry = index["entries"].get(make_key(character, garment_key, pose_key))
    if not entry:
        return None
    obj = garment_object(character, garment_key)
    if obj is None:
        return None
    p = pc2_abs_path(entry)
    if not p.exists():
        return None
    try:
        meta = cb.read_pc2_header(p)
    except Exception:
        return None
    if meta["num_points"] != len(obj.data.vertices):
        return None
    if meta["num_samples"] != entry.get("frames"):
        return None
    entry = dict(entry)
    entry["pc2_abs"] = str(p)
    return entry


# ---------------------------------------------------------------------------
# Apply / disable cached playback (non-destructive)
# ---------------------------------------------------------------------------

def _set_obj_hidden(obj, hide):
    obj.hide_render = hide
    try:
        obj.hide_set(hide)
    except Exception:
        pass


def disable_all_caches(scene):
    for obj in all_managed_garment_objects():
        if obj.modifiers.get(cb.CACHE_MOD_NAME) is not None:
            cb.set_cache_playback_mode(obj, False)
            cb.detach_cache_modifier(obj)


def apply_cloth_cache(scene):
    """Sync cloth cache playback with current cv.(character, garment, pose, cloth_use_cache)."""
    disable_all_caches(scene)
    cv = scene.cv
    cg = getattr(cv, "cloth_garment", "none")
    if not getattr(cv, "cloth_use_cache", True) or cg in ("", "none"):
        return {"state": "off"}

    entry = get_valid_entry(scene, garment_key=cg)
    if entry is None:
        return {"state": "missing"}

    obj = garment_object(cv.character, cg)
    if obj is None:
        return {"state": "missing"}
    # make sure the cached garment is the one visible
    if cv.character == "MAKEHUMAN":
        for k, _ in MAKEHUMAN_TOPS:
            t = bpy.data.objects.get(f"Top_{k}")
            if t is not None:
                _set_obj_hidden(t, k != cg)
    _set_obj_hidden(obj, False)
    # Tifa skirt sits under the yellow belt on Tifa_SkirtTop; keep bodice visible too
    if cv.character == "TIFA":
        st = bpy.data.objects.get("Tifa_SkirtTop")
        if st is not None:
            _set_obj_hidden(st, False)
    elif cv.character == "MARIE":
        mt = bpy.data.objects.get("Marie_Top")
        if mt is not None:
            _set_obj_hidden(mt, False)

    cb.attach_cache_modifier(obj, entry["pc2_abs"], entry["start"])
    cb.set_cache_playback_mode(obj, True)
    # clamp current frame into cache range
    f = max(int(entry["start"]), min(int(entry["end"]), scene.frame_current))
    scene.frame_set(f)
    return {"state": "applied", "entry": entry}


def status_lines(scene):
    cv = scene.cv
    cg = getattr(cv, "cloth_garment", "none")
    if cg in ("", "none"):
        return ["未选择布料服装（当前全部纯蒙皮贴合）"]
    entry = get_valid_entry(scene)
    out = []
    if entry is None:
        out.append("当前动作缓存：未烘焙")
        out.append("点「烘焙当前组合」生成垂坠与自碰撞")
    else:
        backend = "NeDO" if entry.get("used") == "NEDO" else "传统Cloth(回退)"
        secs = entry.get("total_seconds", entry.get("seconds", 0))
        out.append(f"缓存：{backend} · {entry.get('frames', '?')}帧 · {secs:.1f}s")
        m = entry.get("metrics", {})
        b = entry.get("baseline_metrics", {})
        out.append(f"自相交：{b.get('max_self_pairs', '-')}→{m.get('max_self_pairs', '-')}对")
        out.append(f"入体点：{b.get('max_inside', '-')}→{m.get('max_inside', '-')} · 拉伸p95≤{m.get('stretch_p95', '-')}")
        gate = entry.get("quality_gate_passed")
        if gate is True:
            out.append("质量门：通过")
        elif gate is False:
            out.append("质量门：未全过，已取两后端较优结果")
    if not getattr(cv, "cloth_use_cache", True):
        out.append("缓存开关：关（当前为纯蒙皮显示）")
    elif entry is not None:
        out.append("缓存开关：开（切换动作自动调用）")
    return out


# ---------------------------------------------------------------------------
# Bake orchestration
# ---------------------------------------------------------------------------

def prepare_scene_for_bake(scene, character, garment_key, pose_key, pose_sync=None):
    """Set action, timeline range, props and garment visibility for baking one combination."""
    if pose_sync is not None:
        pose_sync(scene, pose_key)
    else:
        arm_name = {"TIFA": "Tifa.rig", "MARIE": "Marie.rig", "MARIE_SWIM": "MSwim.rig",
                    "MBIKINI": "MBikini.rig", "SHORE": "Shore.rig",
                    "KAY": "Kay.rig", "PELICA": "Pelica.rig", "MOMIJI": "Momiji.rig"}.get(character, "Human.rig")
        arm = bpy.data.objects.get(arm_name)
        act = bpy.data.actions.get(action_name_for(character, pose_key))
        if arm is not None and act is not None:
            if arm.animation_data is None:
                arm.animation_data_create()
            arm.animation_data.action = act
            if getattr(arm.animation_data, "action_slot", None) is None and getattr(act, "slots", None):
                arm.animation_data.action_slot = act.slots[0]
            f0, f1 = int(round(act.frame_range[0])), max(int(round(act.frame_range[0])) + 1, int(round(act.frame_range[1])))
            f0 = max(1, f0)
            scene.frame_start, scene.frame_end = f0, f1
            scene.frame_set(f0)
        for o in scene.objects:
            if "cv_prop" in o:
                show = (o["cv_prop"] == pose_key)
                o.hide_render = not show
                try:
                    o.hide_set(not show)
                except Exception:
                    pass

    if character == "MAKEHUMAN":
        for k, _ in MAKEHUMAN_TOPS:
            t = bpy.data.objects.get(f"Top_{k}")
            if t is not None:
                _set_obj_hidden(t, k != garment_key)
    elif character == "TIFA":
        t = bpy.data.objects.get("Tifa_Skirt")
        if t is not None and garment_key == "tifa_skirt":
            _set_obj_hidden(t, False)
    elif character == "MARIE":
        t = bpy.data.objects.get("Marie_Skirt")
        if t is not None and garment_key == "marie_skirt":
            _set_obj_hidden(t, False)
    elif character == "MARIE_SWIM":
        pass


def bake_current(scene, force=True, pose_sync=None, progress=None, **overrides):
    """Bake current (character, garment, pose) and persist into cloth_cache/index.json."""
    cv = scene.cv
    character = cv.character
    garment_key = cv.cloth_garment
    if garment_key in ("", "none"):
        if character == "TIFA":
            garment_key = "tifa_skirt"
        elif character == "MARIE":
            garment_key = "marie_skirt"
        elif character == "MARIE_SWIM":
            raise RuntimeError("玛丽·萝丝·泳装为紧身泳装，没有垂坠布料可烘焙；腿部丝袜由 re-silk 单壳实时形变")
        else:
            garment_key = cv.top if cv.top != "NONE" else "shift_dress"
        if cv.cloth_garment != garment_key:
            cv.cloth_garment = garment_key
    pose_key = cv.pose
    obj = garment_object(character, garment_key)
    if obj is None:
        raise RuntimeError(f"找不到布料服装对象（{character}/{garment_key}）。请确认人物包已构建。")

    existing = get_valid_entry(scene, character, garment_key, pose_key)
    if not cv.cloth_use_cache:
        cv.cloth_use_cache = True
    if existing is not None and not force:
        res = apply_cloth_cache(scene)
        return {"cached_hit": True, "entry": existing, "state": res.get("state")}

    # disable all caches and restore pure armature on target garment before bake
    disable_all_caches(scene)
    prepare_scene_for_bake(scene, character, garment_key, pose_key, pose_sync=pose_sync)
    disable_all_caches(scene)

    pin_count = ensure_pin_group(character, garment_key, obj)
    cols = colliders_for(character, pose_key)
    if not cols:
        raise RuntimeError(f"找不到碰撞体（{character} 身体网格缺失）")

    f0, f1 = scene.frame_start, scene.frame_end
    settings = sim_settings_for(character, garment_key)
    settings.update(overrides)

    # signature records settings so user can see which params produced this cache
    sig_src = json.dumps({"v": CACHE_VERSION, "char": character, "garment": garment_key, "pose": pose_key,
                          "settings": settings, "range": [f0, f1]}, sort_keys=True)
    sig = hashlib.sha256(sig_src.encode("utf-8")).hexdigest()[:10]
    safe_base = f"{character.lower()}__{garment_key}__{pose_key}__{sig}.pc2"
    out_pc2 = CACHE_DIR / safe_base

    scene["cv_cloth_busy"] = f"正在烘焙 {CHAR_LABELS.get(character, character)} × {garment_key} × {pose_key} ({f0}-{f1})"
    t0 = time.perf_counter()
    try:
        result = cb.bake_to_pc2(
            scene, obj, cols, f0, f1, out_pc2, pin_group="Support",
            metrics_samples=12, **settings,
        )
    finally:
        scene["cv_cloth_busy"] = ""

    # remove stale old pc2 file if signature changed (keep cache dir tidy)
    index = load_index()
    k = make_key(character, garment_key, pose_key)
    old = index["entries"].get(k)
    if old and old.get("pc2_name") != out_pc2.name:
        old_p = CACHE_DIR / old["pc2_name"]
        try:
            if old_p.exists():
                old_p.unlink()
        except Exception:
            pass

    m = result["metrics"]
    compact = {k: m.get(k) for k in (
        "sampled_frames", "max_self_pairs", "sum_self_pairs", "max_inside",
        "max_penetration_mm", "max_stretch", "max_stretch_main", "stretch_p95", "stretch_p99", "stretch_p999")}
    b0 = result.get("baseline_metrics", {})
    b_compact = {k: b0.get(k) for k in ("max_self_pairs", "max_inside", "max_penetration_mm", "max_stretch")}
    entry = {
        "key": k, "character": character, "garment": garment_key, "pose": pose_key,
        "garment_object": obj.name, "pin_group": "Support", "pin_count": pin_count,
        "colliders": [c.name for c in cols],
        "start": f0, "end": f1, "frames": result["frames"], "fps": result.get("fps", 24),
        "point_count": result["point_count"],
        "preferred": result.get("preferred", "NEDO"), "used": result["used"],
        "fallback_reason": result.get("fallback_reason"),
        "nedo_failed_metrics": result.get("nedo_failed_metrics"),
        "seconds": result["seconds"], "total_seconds": result.get("total_seconds", result["seconds"]),
        "pc2_name": out_pc2.name, "pc2_bytes": result["pc2_bytes"],
        "settings": settings, "signature": sig, "metrics": compact, "baseline_metrics": b_compact,
        "quality_gate_passed": result.get("quality_gate_passed"),
        "selection_note": result.get("selection_note"),
        "initial_fit": result.get("initial_fit"),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    index["entries"][k] = entry
    save_index(index)

    if cv.cloth_garment != garment_key:
        cv.cloth_garment = garment_key
    if not cv.cloth_use_cache:
        cv.cloth_use_cache = True
    applied = apply_cloth_cache(scene)
    result["entry"] = entry
    result["applied_state"] = applied.get("state")
    return result


def delete_current_cache(scene):
    cv = scene.cv
    k = make_key(cv.character, cv.cloth_garment, cv.pose)
    index = load_index()
    entry = index["entries"].pop(k, None)
    disable_all_caches(scene)
    if entry is not None:
        p = CACHE_DIR / entry["pc2_name"]
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
        save_index(index)
        return True
    return False
