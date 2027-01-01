"""终末地（Arknights: Endfield）人物包：小刻泳装（KAY）与佩丽卡（PELICA）。

数据来源（仅本地学习，不入库、不对外分发）：
- `ClothViewer/_work/mmd_dl/endfield_kay/小刻-ChampagneTide.pmx`（+ tex/），绿豆qwq 移植的
  小刻·香槟潮汐泳装 MMD 模型（底模 茶叶味香皂），自带 777 骨、40 表情、13 组换装材质滑块。
- `ClothViewer/_work/mmd_dl/endfield_pelica/佩丽卡.pmx`（+ textures/），茶叶味香皂 配布的
  佩丽卡 MMD 模型，自带 679 骨、41 表情、原装黑丝与鞋。

渲染适配（见 `scripts/anime_look.py`）：
- 中文材质名分类：面/肌/素体 -> skin，目 -> eye，目白 -> eye_white，目HL -> eye_overlay，
  睫眉 -> lash，发/尾 -> hair，发影/目影 -> 黑色半透明阴影面片；
- 默认隐藏材质（PMX alpha=0，如佩丽卡的 `表情` 同面叠加面片）直接删除其面片，避免共面
  透明层导致主光线跳过真实脸部；
- 佩丽卡 `口内` 在闭口状态下前凸约 4 mm 会穿出嘴唇，本包中删除其面片（静态展示始终闭口）。

人物包内容：
- 小刻（KAY）：`Kay_Body`（隐藏凉鞋材质 = 4K 赤足）；`Kay_Legs` 复制 `素体·腿足` 面片并保留
  原始 MMD 顶点权重，re-silk 生成 `Kay_Legs_Stockings`。
- 佩丽卡（PELICA）：`Pelica_Body`（删除表情与口内）；`Pelica_Legs` 复制 `丝袜` 面片作为腿面，
  底层改为与身体一致的肤色（供半透明丝袜透肤），re-silk 生成 `Pelica_Legs_Stockings`。
- 两者沿用 MMD 真实父链 + 旋转增量的 5 动作重定向（腿用 D 链，Root -> センター）。
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import bpy
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[2]
CV = ROOT / "ClothViewer"
sys.path.insert(0, str(CV / "scripts"))
import anime_look  # noqa: E402
import resilk_helper  # noqa: E402
import tifa_pack  # noqa: E402

KAY_PMX = CV / "_work" / "mmd_dl" / "endfield_kay" / "小刻-ChampagneTide.pmx"
PELICA_PMX = CV / "_work" / "mmd_dl" / "endfield_pelica" / "佩丽卡.pmx"

STOCK_CLEARANCE_M = 0.0015
KAY_SHOE_MATS = ("衣装·绑带凉鞋A", "衣装·绑带凉鞋B", "衣装·绑带凉鞋C")
KAY_LEG_MATS = ("素体·腿足",)
PELICA_LEG_MATS = ("丝袜",)
PELICA_DROP_MATS = ("口内",)
# 佩丽卡原装腿部只有黑丝贴图，没有裸腿皮肤层；re-silk 半透明丝袜需要底层肤色才自然。
PELICA_SKIN_RGB = (0.835, 0.725, 0.665)

# MakeHuman core bone -> MMD core bone（腿部用真正带权重的 D 链，根节点用センター同时带动上下半身）
MMD_BONE_MAP = {
    "Root": "センター",
    "spine_01": "上半身", "spine_02": "上半身1", "spine_03": "上半身2",
    "neck_01": "首", "head": "頭",
    "upperarm_l": "腕.L", "lowerarm_l": "ひじ.L", "hand_l": "手首.L",
    "upperarm_r": "腕.R", "lowerarm_r": "ひじ.R", "hand_r": "手首.R",
    "thigh_l": "足D.L", "calf_l": "ひざD.L", "foot_l": "足首D.L", "ball_l": "足先EX.L",
    "thigh_r": "足D.R", "calf_r": "ひざD.R", "foot_r": "足首D.R", "ball_r": "足先EX.R",
}
ORDER = tifa_pack.ORDER


# --------------------------------------------------------------------------- mesh helpers
def _base_name(name):
    """Strip Blender's duplicate-material suffix (.001) so shared PMX material names still match."""
    return re.sub(r"\.\d{3}$", "", name or "")


def _delete_faces_by_materials(obj, mat_names):
    """Delete polygons whose material slot base name is in `mat_names` (drops loose verts)."""
    import bmesh

    me = obj.data
    want = {_base_name(n) for n in mat_names}
    slots = {i for i, m in enumerate(me.materials) if m is not None and _base_name(m.name) in want}
    if not slots:
        return 0
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    drop = [f for f in bm.faces if f.material_index in slots]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(me)
        me.update()
    bm.free()
    return len(drop)


def _copy_faces_object(src, name, mat_names, col):
    """Copy `src` and keep only polygons whose material is in `mat_names` (weights kept intact)."""
    obj = src.copy()
    obj.data = src.data.copy()
    obj.name = name
    obj.data.name = name
    obj.parent = src.parent
    obj.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    obj.matrix_world = src.matrix_world.copy()
    col.objects.link(obj)
    keep = {_base_name(n) for n in mat_names}
    drop_names = {m.name for m in obj.data.materials if m is not None and _base_name(m.name) not in keep}
    _delete_faces_by_materials(obj, drop_names)
    obj.hide_render = False
    try:
        obj.hide_set(False)
    except Exception:
        pass
    return obj


def _recolor_as_skin(mat, rgb):
    """Replace a material with a flat anime skin look (used for Pelica's stocking-only leg mesh)."""
    if mat is None or mat.node_tree is None:
        return
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.16
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def _finish_stocking_surface(stock):
    mods = stock.modifiers
    smooth = mods.get("CV_StockingTargetSmooth")
    if smooth:
        mods.move(mods.find(smooth.name), len(mods) - 1)


def _close_stocking_foot_holes(stock, zmax=0.10):
    """Close the open boundaries left at the foot sole / toe underside by re-silk.

    For these PMX feet the generated shell stops at the foot boundary, leaving a
    ~40 cm^2 opening under each sole (plus small toe loops). Black 60D hides it
    (interior backfaces look dark) but white / sheer presets and raised-sole
    poses show the bare foot skin underneath. Fill boundary loops below `zmax`
    (the waist / thigh opening stays open) using the existing boundary verts so
    deform weights are preserved, then triangulate and shade smooth.
    holes_fill skips a few pinched toe loops, so fall back to an explicit
    ordered-loop ngon for those.
    """
    import bmesh

    def foot_boundary(bm):
        return [e for e in bm.edges
                if len(e.link_faces) == 1
                and e.verts[0].co.z < zmax and e.verts[1].co.z < zmax]

    def fill_fallback(bm, edges):
        # group remaining boundary edges into connected loops
        es = set(edges)
        seen = set()
        created = []
        for start in edges:
            if start in seen:
                continue
            comp = []
            stack = [start]
            seen.add(start)
            while stack:
                e = stack.pop()
                comp.append(e)
                for v in e.verts:
                    for o2 in v.link_edges:
                        if o2 in es and o2 not in seen:
                            seen.add(o2)
                            stack.append(o2)
            if len(comp) < 3:
                continue
            adj = {}
            for e in comp:
                a, b = e.verts
                adj.setdefault(a, []).append(b)
                adj.setdefault(b, []).append(a)
            if any(len(ns) != 2 for ns in adj.values()):
                continue
            start_v = comp[0].verts[0]
            order = [start_v]
            prev, cur = None, start_v
            ok = True
            for _ in range(len(comp)):
                ns = adj[cur]
                nxt = ns[0] if ns[0] != prev else ns[1]
                if nxt is start_v:
                    break
                order.append(nxt)
                prev, cur = cur, nxt
            if len(order) != len(comp) or len(set(order)) != len(order):
                ok = False
            if not ok:
                continue
            try:
                f = bm.faces.new(order)
                created.append(f)
            except ValueError:
                pass
        return created

    me = stock.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    total_faces = 0
    area = 0.0
    for _ in range(4):
        bnd = foot_boundary(bm)
        if not bnd:
            break
        res = bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
        created = [f for f in res.get("faces", []) if f.is_valid]
        if not created:
            created = fill_fallback(bm, bnd)
        if not created:
            break
        for f in created:
            f.material_index = 0
            f.smooth = True
            area += f.calc_area()
        total_faces += len(created)
        bmesh.ops.triangulate(bm, faces=created)
    left = foot_boundary(bm)
    if total_faces:
        bm.to_mesh(me)
        me.update()
    bm.free()
    print("ENDFIELD stock holes filled", stock.name, "faces", total_faces, "area_cm2", round(area * 1e4, 2),
          "remaining_foot_boundary", len(left), flush=True)
    return total_faces


def _add_body_clear(stock, body, offset=0.0010):
    """Keep the stocking shell outside the original body surface in every pose.

    re-silk's toe cap / hip ring regions are excluded from RE_Pose_Refit, and a
    smoothed (subdivided) target sits inside a low-poly leg mesh. Both make body
    skin poke through the shell (toe/sole patches on Kay, pale streaks on Pelica).
    OUTSIDE_SURFACE only moves vertices that end up inside the body.
    """
    mod = stock.modifiers.new("CV_BodyClear", "SHRINKWRAP")
    mod.target = body
    mod.wrap_method = "NEAREST_SURFACEPOINT"
    mod.wrap_mode = "OUTSIDE_SURFACE"
    mod.offset = offset
    return mod


# --------------------------------------------------------------------------- MMD ops
def _import_pmx(pmx_path):
    if "bl_ext.user_default.mmd_tools" not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mmd_tools")
    before = set(bpy.data.objects)
    bpy.ops.mmd_tools.import_model(filepath=str(pmx_path), scale=0.08,
                                   types={"MESH", "ARMATURE", "MORPHS"},
                                   clean_model=True, rename_bones=True)
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    mesh = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    for o in new:
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)
    return arm, mesh


def _clear_constraints(arm):
    for pb in arm.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    if arm.animation_data:
        arm.animation_data.action = None


# --------------------------------------------------------------------------- retarget
def _retarget_actions(src_arm, dst_arm, prefix, action_names=("idle", "wave", "walk", "recline", "lying")):
    """Direction-independent rotation-delta retarget with true MMD parent-chain accumulation."""
    scene = bpy.context.scene
    if dst_arm.animation_data is None:
        dst_arm.animation_data_create()
    created = {}
    mw_dst = dst_arm.matrix_world.copy()
    mw_dst_inv = mw_dst.inverted()
    for aname in action_names:
        act_src = bpy.data.actions.get(aname)
        if act_src is None:
            print("ENDFIELD RETARGET missing source action", aname, flush=True)
            continue
        f0, f1 = max(1, int(round(act_src.frame_range[0]))), int(round(act_src.frame_range[1]))
        frames = list(range(f0, f1 + 1))
        dst_arm.animation_data.action = None
        src_arm.animation_data.action = act_src
        if getattr(act_src, "slots", None):
            src_arm.animation_data.action_slot = act_src.slots[0]
        mw_src = src_arm.matrix_world.copy()
        hips_rest = 0.5 * (mw_src @ src_arm.data.bones["thigh_l"].head_local
                           + mw_src @ src_arm.data.bones["thigh_r"].head_local)
        samples = {}
        for f in frames:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            s = {}
            for name in ORDER:
                pb = src_arm.pose.bones.get(name)
                if pb is None:
                    continue
                M_pose = mw_src @ pb.matrix
                M_rest = mw_src @ src_arm.data.bones[name].matrix_local
                s[name] = M_pose @ M_rest.inverted()
            hips_cur = 0.5 * (mw_src @ src_arm.pose.bones["thigh_l"].head
                              + mw_src @ src_arm.pose.bones["thigh_r"].head)
            s["_hips_delta"] = hips_cur - hips_rest
            samples[f] = s
        tifa_pack._ensure_rest_pose(dst_arm)
        act = bpy.data.actions.new(prefix + aname)
        dst_arm.animation_data.action = act
        if getattr(act, "slots", None):
            act_slots = act.slots
            slot = act_slots.new(id_type="OBJECT", name=dst_arm.name) if not act_slots else act_slots[0]
            dst_arm.animation_data.action_slot = slot
        b_rest = {}
        rel_rest = {}
        for tname in MMD_BONE_MAP.values():
            b = dst_arm.data.bones.get(tname)
            if b is None:
                continue
            b_rest[tname] = b.matrix_local.copy()
            if b.parent is not None:
                rel_rest[tname] = b.parent.matrix_local.inverted() @ b.matrix_local

        def posed_parent(tname, pose_mats):
            b = dst_arm.data.bones[tname]
            chain = []
            while b.parent is not None and b.parent.name not in pose_mats:
                chain.append(b.parent.matrix_local.inverted() @ b.matrix_local)
                b = b.parent
            anc = b.parent.name if b.parent is not None else None
            p_rel = Matrix.Identity(4)
            for r in reversed(chain[1:]):
                p_rel = p_rel @ r
            parent_pose = (pose_mats[anc] @ p_rel) if anc is not None else Matrix.Identity(4)
            r_t = chain[0] if chain else (b.parent.matrix_local.inverted() @ b_rest[tname])
            return parent_pose, r_t

        prev_q = {}
        for f in frames:
            scene.frame_set(f)
            s = samples[f]
            q_root = s["Root"].to_quaternion()
            pose_mats = {}
            for name in ORDER:
                tname = MMD_BONE_MAP[name]
                if name not in s or tname not in b_rest:
                    continue
                B = b_rest[tname]
                if name == "Root":
                    # 用 MakeHuman 髋部中心位移定位センター，再叠加 Root 全局旋转，
                    # 避免两套骨架根点高度差被躺/半躺的大角度旋转放大成漂移。
                    c_target = B.to_translation() + (mw_dst_inv.to_3x3() @ s["_hips_delta"])
                    q_root_arm = (mw_dst_inv.to_quaternion() @ q_root).normalized()
                    A_pose = Matrix.Translation(c_target) @ (q_root_arm @ B.to_quaternion()).to_matrix().to_4x4()
                    M_basis = B.inverted() @ A_pose
                else:
                    # 沿 MMD 实际父链累计上位骨已摆姿态，使腿/手臂随髋部与躯干整体运动
                    parent_pose, r_t = posed_parent(tname, pose_mats)
                    head_arm = (parent_pose @ r_t).to_translation()
                    q_delta = s[name].to_quaternion()
                    A_pose = Matrix.Translation(head_arm) @ (q_delta @ B.to_quaternion()).to_matrix().to_4x4()
                    M_basis = (parent_pose @ r_t).inverted() @ A_pose
                pose_mats[tname] = A_pose
                pb = dst_arm.pose.bones.get(tname)
                loc, q, _scl = M_basis.decompose()
                q.normalize()
                if tname in prev_q and q.dot(prev_q[tname]) < 0:
                    q.negate()
                prev_q[tname] = q.copy()
                pb.rotation_mode = "QUATERNION"
                pb.location = loc
                pb.rotation_quaternion = q
                pb.keyframe_insert(data_path="location", frame=f, group=tname)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=tname)
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "LINEAR"
        except Exception:
            pass
        act.use_fake_user = True
        created[aname] = (act.name, f0, f1)
        print("ENDFIELD RETARGET", aname, "->", act.name, f0, f1, flush=True)
    return created


# --------------------------------------------------------------------------- builders
def _build_pack(pmx_path, col_name, arm_name, body_name, legs_name, stock_name,
                action_prefix, leg_mats, drop_mats, recolor_skin,
                src_arm, hide_initial=True, verbose=True):
    if not pmx_path.exists():
        raise RuntimeError(f"Endfield PMX missing: {pmx_path}")
    t0 = time.time()
    arm, mesh = _import_pmx(pmx_path)
    col = tifa_pack._collection(col_name)
    arm.name = arm_name
    arm.data.name = arm_name + "_data"
    tifa_pack._move_to_collection(arm, col)

    anime_look.rebuild_materials(verbose=False)

    if drop_mats:
        n = _delete_faces_by_materials(mesh, drop_mats)
        print("ENDFIELD dropped", drop_mats, "faces", n, flush=True)
    if recolor_skin:
        for mat in mesh.data.materials:
            if mat is not None and _base_name(mat.name) in {_base_name(n) for n in leg_mats}:
                _recolor_as_skin(mat, PELICA_SKIN_RGB)
                print("ENDFIELD recolored leg base material", mat.name, flush=True)

    mesh.name = body_name
    mesh.data.name = body_name
    tifa_pack._move_to_collection(mesh, col)
    mesh.hide_render = False
    try:
        mesh.hide_set(False)
    except Exception:
        pass
    # remove MMD IK/look-at constraints so retargeted core bones drive everything directly
    _clear_constraints(arm)

    legs = _copy_faces_object(mesh, legs_name, leg_mats, col)
    # mmd_tools 的蒙皮修改器名为 mmd_armature（可能开启 Preserve Volume 双四元数蒙皮），
    # resilk_helper 只会复用名为 "Armature" 的修改器，否则会再补一个默认线性蒙皮的
    # Armature 造成两套变形叠加。这里保留原修改器设置并改名为 Armature。
    arms = [m for m in legs.modifiers if m.type == "ARMATURE"]
    if arms:
        if arms[0].name != "Armature":
            arms[0].name = "Armature"
        arms[0].object = arm
        for extra in arms[1:]:
            legs.modifiers.remove(extra)
    else:
        am = legs.modifiers.new("Armature", "ARMATURE")
        am.object = arm
    print("ENDFIELD legs", legs_name, len(legs.data.vertices), "verts", len(legs.data.polygons), "polys",
          "deform_preserve_volume", getattr(arms[0] if arms else am, "use_deform_preserve_volume", None),
          "body_mod", [m.name for m in mesh.modifiers], flush=True)

    t1 = time.time()
    stock = resilk_helper.make_stockings(legs, col, arm, stock_name, clearance=STOCK_CLEARANCE_M)
    _close_stocking_foot_holes(stock)
    _finish_stocking_surface(stock)
    _add_body_clear(stock, mesh)
    print("ENDFIELD resilk", stock_name, len(stock.data.vertices), "verts", round(time.time() - t1, 1), "s", flush=True)

    actions = _retarget_actions(src_arm, arm, action_prefix)
    if arm.animation_data is None:
        arm.animation_data_create()
    idle = bpy.data.actions.get(action_prefix + "idle")
    arm.animation_data.action = idle
    if idle and getattr(idle, "slots", None):
        arm.animation_data.action_slot = idle.slots[0]
    bpy.context.scene.frame_set(1)

    objs = [o for o in col.objects if o.type in ("MESH", "ARMATURE")]
    if hide_initial:
        for o in objs:
            o.hide_render = True
            try:
                o.hide_set(True)
            except Exception:
                pass
        col.hide_render = True
        col.hide_viewport = True

    print("ENDFIELD PACK BUILT", arm_name, {o.name: len(o.data.vertices) for o in objs if o.type == "MESH"},
          "total", round(time.time() - t0, 1), "s", flush=True)
    return {
        "arm": arm, "collection": col, "body": mesh, "legs": legs, "stockings": stock,
        "actions": actions, "objects": objs,
    }


def build_kay_into_scene(src_arm, hide_initial=True):
    """小刻·香槟潮汐泳装：隐藏绑带凉鞋（保留 4K 赤足），su体腿部复制为丝袜目标。"""
    pack = _build_pack(
        KAY_PMX, "CV_Kay", "Kay.rig", "Kay_Body", "Kay_Legs", "Kay_Legs_Stockings", "Kay_",
        leg_mats=KAY_LEG_MATS, drop_mats=KAY_SHOE_MATS, recolor_skin=False,
        src_arm=src_arm, hide_initial=hide_initial)
    return pack


def build_pelica_into_scene(src_arm, hide_initial=True):
    """佩丽卡：删除口内（闭口），复制原黑丝腿面作为丝袜目标并把底层改成肤色。"""
    pack = _build_pack(
        PELICA_PMX, "CV_Pelica", "Pelica.rig", "Pelica_Body", "Pelica_Legs", "Pelica_Legs_Stockings", "Pelica_",
        leg_mats=PELICA_LEG_MATS, drop_mats=PELICA_DROP_MATS, recolor_skin=True,
        src_arm=src_arm, hide_initial=hide_initial)
    return pack
