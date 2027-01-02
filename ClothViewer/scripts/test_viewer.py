"""Headless functional test of viewer.blend UI logic + cloth cache switching.

Run: blender -b viewer.blend --python-exit-code 1 --python scripts/test_viewer.py
Does NOT save viewer.blend or modify real on-disk pre-baked caches.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "ClothViewer" / "_work"
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import cloth_backends as cb  # noqa: E402
import cloth_cache as cc  # noqa: E402


def active_action_name(arm):
    return arm.animation_data.action.name if (arm.animation_data and arm.animation_data.action) else None


def mesh_points_world(obj):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(dg)
    em = eo.to_mesh()
    buf = np.empty(len(em.vertices) * 3, dtype=np.float32)
    em.vertices.foreach_get("co", buf)
    eo.to_mesh_clear()
    arr = buf.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    return arr @ mw[:3, :3].T + mw[:3, 3]


def posed_surface_tree(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.data
    return BVHTree.FromPolygons([evaluated.matrix_world @ v.co for v in mesh.vertices],
                                [tuple(p.vertices) for p in mesh.polygons])


def check_ankle_surface(stock, arm, pose):
    """Catch folds and false strain from comparing different mesh topologies."""
    mesh = stock.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    points = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    normals = np.empty_like(points)
    edges = np.empty((len(mesh.edges), 2), dtype=np.int32)
    mesh.vertices.foreach_get("co", points.ravel())
    mesh.vertices.foreach_get("normal", normals.ravel())
    mesh.edges.foreach_get("vertices", edges.ravel())
    strain = np.empty(len(points), dtype=np.float32)
    mesh.attributes["knee_stretch"].data.foreach_get("value", strain)
    if pose == "idle":
        # The foot/calf bridge sits above the ankle bone, outside the
        # 58 mm region checked below. Folded bridge faces produce a bright rim.
        band = np.abs(points[:, 2] - 0.205) < 0.012
        i, j = edges[band[edges].all(axis=1)].T
        dots = np.sum(normals[i] * normals[j], axis=1)
        assert np.percentile(dots, 1) > np.cos(np.deg2rad(15)), "Folded calf seam"
    for side in ("L", "R"):
        center = stock.matrix_world.inverted() @ arm.matrix_world @ arm.pose.bones["足首D." + side].head
        mask = np.linalg.norm(points - np.array(center), axis=1) < 0.058
        i, j = edges[mask[edges].all(axis=1)].T
        dots = np.sum(normals[i] * normals[j], axis=1)
        assert np.percentile(dots, 1) > np.cos(np.deg2rad(10)), f"Ankle fold {pose} {side}"
        # False compression spots used to produce ~0.30 jumps between
        # neighbors, vs ~0.06 with strain computed on matching edges.
        jumps = np.abs(strain[i] - strain[j])
        assert np.percentile(jumps, 99) < 0.15, f"Patchy ankle strain {pose} {side}"


def main():
    scene = bpy.context.scene
    print("ADDONS:", [a.module for a in bpy.context.preferences.addons if "cyrene" in a.module])
    assert hasattr(scene, "cv"), "scene.cv missing"
    cv = scene.cv

    # Hidden legacy entries retain their collections and actions.
    items = cv.bl_rna.properties["character"].enum_items
    assert not ({"MARIE", "MARIE_SWIM"} & set(items.keys()))
    for collection in ("CV_Marie", "CV_MSwim"):
        if bpy.data.collections.get(collection):
            assert bpy.data.collections[collection].hide_render, collection

    arm = bpy.data.objects.get("Momiji.rig")
    assert cv.character == ("MOMIJI" if arm else "MAKEHUMAN")
    assert cv.pose == "recline"
    if arm:
        assert active_action_name(arm) == "Momiji_recline"
        shell = bpy.data.objects["Momiji_Legs_Stockings"]
        body = bpy.data.objects["Momiji_Body"]
        target = bpy.data.objects["Momiji_Legs"]
        assert not shell.hide_render and not body.hide_render and target.hide_render
        assert [o.name for o in scene.objects if "Legs_Stockings" in o.name and not o.hide_render] == [shell.name]
        assert shell.modifiers["RE_Pose_Refit"].target == target
        assert shell.modifiers["RE_Pose_Refit"].invert_vertex_group
        assert shell.vertex_groups.get("RE_Mitten_Cap")
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(arm) == f"Momiji_{pose}"
            if pose in {"recline", "lying"}:
                for frame in (1, 19, 37, 55):
                    scene.frame_set(frame)
                    depsgraph = bpy.context.evaluated_depsgraph_get()
                    body_surface = posed_surface_tree(body, depsgraph)
                    shell_surface = posed_surface_tree(shell, depsgraph)
                    assert not body_surface.overlap(shell_surface), (pose, frame, "stocking intersects body")
                    for prop in (o for o in scene.objects if o.get("cv_prop") == pose):
                        prop_surface = posed_surface_tree(prop, depsgraph)
                        assert not (prop_surface.overlap(body_surface) or prop_surface.overlap(shell_surface)), (
                            pose, frame, prop.name)
        print("MOMIJI defaults, visibility, actions and enclosed toes OK")

    # 1) MakeHuman stockings & pose basics
    cv.character = "MAKEHUMAN"
    cv.preset = "BLACK_60D"
    cv.wet = "NONE"
    cv.length = "PANTYHOSE"
    stock_h = bpy.data.objects["Human_Legs_Stockings"]
    cv.preset = "OIL_BLACK"
    assert "马油" in stock_h.active_material.name or "Oil" in stock_h.active_material.name or stock_h.active_material.name != "M_黑丝_60D_Cycles", stock_h.active_material.name
    cv.length = "THIGH"
    cv.wet = "WADE"
    print("MAKEHUMAN OIL+THIGH+WADE ->", stock_h.active_material.name)
    cv.wet = "NONE"
    cv.length = "PANTYHOSE"
    cv.preset = "BLACK_60D"
    assert bpy.data.objects["Human"].hide_render is False
    cv.pose = "recline"
    assert active_action_name(bpy.data.objects["Human.rig"]) == "recline"
    cv.pose = "idle"
    print("MAKEHUMAN basic OK")

    # 1b) Project-level denier map (30D/45D presets) + manual denier slider
    def shader_denier(obj):
        mat = obj.active_material
        for n in mat.node_tree.nodes:
            if n.type == "GROUP" and "丹尼尔厚度 (D)" in n.inputs:
                return float(n.inputs["丹尼尔厚度 (D)"].default_value)
        return None

    st_d = bpy.data.objects["Human_Legs_Stockings"]
    cv.preset = "BLACK_60D"
    assert st_d.active_material.name == "M_黑丝_60D_Cycles", st_d.active_material.name
    assert abs(cv.denier - 60.0) < 1e-4 and abs(shader_denier(st_d) - 60.0) < 1e-4
    cv.preset = "BLACK_30D"
    assert st_d.active_material.name == "M_黑丝_60D_Cycles", st_d.active_material.name
    assert abs(cv.denier - 30.0) < 1e-4 and abs(shader_denier(st_d) - 30.0) < 1e-4, \
        f"BLACK_30D denier: cv={cv.denier} mat={shader_denier(st_d)}"
    cv.preset = "BLACK_45D"
    assert st_d.active_material.name == "M_黑丝_60D_Cycles"
    assert abs(cv.denier - 45.0) < 1e-4 and abs(shader_denier(st_d) - 45.0) < 1e-4
    cv.preset = "WHITE_30D"
    assert st_d.active_material.name == "M_白丝_15D_Cycles", st_d.active_material.name
    assert abs(cv.denier - 30.0) < 1e-4 and abs(shader_denier(st_d) - 30.0) < 1e-4
    cv.preset = "WHITE_45D"
    assert st_d.active_material.name == "M_白丝_15D_Cycles"
    assert abs(cv.denier - 45.0) < 1e-4 and abs(shader_denier(st_d) - 45.0) < 1e-4
    # switching back restores that preset's own default denier (shared material is not reset by addon)
    cv.preset = "BLACK_60D"
    assert abs(cv.denier - 60.0) < 1e-4 and abs(shader_denier(st_d) - 60.0) < 1e-4
    # manual override through the denier slider
    cv.denier = 35.0
    assert abs(shader_denier(st_d) - 35.0) < 1e-4
    # wet / length toggles must keep the manual denier
    cv.wet = "WADE"
    assert abs(shader_denier(st_d) - 35.0) < 1e-4, f"wet reset denier: {shader_denier(st_d)}"
    cv.wet = "NONE"
    assert abs(shader_denier(st_d) - 35.0) < 1e-4, f"dry reset denier: {shader_denier(st_d)}"
    cv.length = "THIGH"
    cv.length = "PANTYHOSE"
    assert abs(shader_denier(st_d) - 35.0) < 1e-4
    # fishnet has no denier socket: changing slider must be a harmless no-op
    cv.preset = "FISHNET"
    assert shader_denier(st_d) is None
    cv.denier = 40.0
    cv.preset = "BLACK_60D"
    assert abs(cv.denier - 60.0) < 1e-4 and abs(shader_denier(st_d) - 60.0) < 1e-4
    print("DENIER presets (30D/45D) + slider OK")

    # 2) Tifa character + stockings + actions
    if bpy.data.objects.get("Tifa.rig"):
        cv.character = "TIFA"
        assert cv.cloth_garment == "tifa_skirt", f"TIFA default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["Tifa.rig"]) == "Tifa_idle"
        assert bpy.data.objects["Tifa_Body"].hide_render is False
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.objects["Tifa_Legs_Stockings"].hide_render is False
        assert bpy.data.objects["Marie_Body"].hide_render is True if bpy.data.objects.get("Marie_Body") else True

        st_t = bpy.data.objects["Tifa_Legs_Stockings"]
        cv.preset = "WHITE_15D"
        m_before = st_t.active_material.name
        cv.preset = "PEARL_BLACK"
        assert st_t.active_material.name != m_before, f"Tifa stocking preset did not change: {m_before} -> {st_t.active_material.name}"
        cv.length = "THIGH"
        cv.wet = "RAIN"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        cv.hoop_gain = 0.7
        cv.hoop_gain = 0.9

        cv.pose = "wave"
        assert active_action_name(bpy.data.objects["Tifa.rig"]) == "Tifa_wave"
        cv.pose = "recline"
        assert active_action_name(bpy.data.objects["Tifa.rig"]) == "Tifa_recline"
        print("TIFA stockings & poses OK")

        # Cloth cache hit / enable / disable on pre-baked caches (idle + recline strong-drape diff)
        for tpose in ("idle", "recline"):
            cv.pose = tpose
            if cc.get_valid_entry(scene, "TIFA", "tifa_skirt", tpose) is not None:
                cv.cloth_use_cache = True
                res = cc.apply_cloth_cache(scene)
                assert res["state"] == "applied", res
                sk = bpy.data.objects["Tifa_Skirt"]
                assert sk.modifiers.get(cb.CACHE_MOD_NAME) is not None
                assert sk.modifiers.get(cb.CACHE_MOD_NAME).show_viewport is True
                assert sk.modifiers["Armature"].show_viewport is False, "Armature should be muted during cache playback"
                scene.frame_set(min(int(res["entry"]["start"]) + 10, int(res["entry"]["end"])))
                pts_cache = mesh_points_world(sk)

                cv.cloth_use_cache = False
                assert sk.modifiers.get(cb.CACHE_MOD_NAME) is None
                assert sk.modifiers["Armature"].show_viewport is True
                assert sk.modifiers["Armature"].show_render is True
                pts_arm = mesh_points_world(sk)
                diff = float(np.linalg.norm(pts_cache - pts_arm, axis=1).max())
                print(f"TIFA {tpose} cache vs armature max vertex diff (m):", round(diff, 4))
                assert diff > (0.02 if tpose == "recline" else 0.0001), f"Cache playback did not differ from armature on {tpose} (diff={diff})"

                cv.cloth_use_cache = True
                assert sk.modifiers.get(cb.CACHE_MOD_NAME) is not None
                assert sk.modifiers.get(cb.CACHE_MOD_NAME).filepath.startswith("//cloth_cache/"), sk.modifiers.get(cb.CACHE_MOD_NAME).filepath
                r_hit = cc.bake_current(scene, force=False)
                assert r_hit.get("cached_hit") is True, r_hit
            else:
                print(f"NOTE: Tifa {tpose} pre-bake not found on disk; skipped pre-bake assertions")

        # Switch garment to "none" -> pure armature clean state, then switch back
        cv.cloth_garment = "none"
        st_off = cc.apply_cloth_cache(scene)
        assert st_off["state"] == "off", st_off
        sk = bpy.data.objects["Tifa_Skirt"]
        assert sk.modifiers.get(cb.CACHE_MOD_NAME) is None
        assert sk.modifiers["Armature"].show_viewport is True
        cv.cloth_garment = "tifa_skirt"
        print("TIFA cloth cache apply/toggle OK")

    # 3) Marie character + stockings + actions + garment
    if "MARIE" in items.keys() and bpy.data.objects.get("Marie.rig"):
        cv.character = "MARIE"
        assert cv.cloth_garment == "marie_skirt", f"MARIE default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["Marie.rig"]) == f"Marie_{cv.pose}"
        assert bpy.data.objects["Marie_Body"].hide_render is False
        assert bpy.data.objects["Marie_Top"].hide_render is False
        assert bpy.data.objects["Marie_Skirt"].hide_render is False
        assert bpy.data.objects["Marie_Hair"].hide_render is False
        assert bpy.data.objects["Tifa_Body"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.objects["Marie_Legs_Stockings"].hide_render is False

        st_m = bpy.data.objects["Marie_Legs_Stockings"]
        cv.preset = "BLACK_60D"
        m0 = st_m.active_material.name
        cv.preset = "OIL_FLESH"
        assert st_m.active_material.name != m0, f"Marie stocking preset did not change: {m0} -> {st_m.active_material.name}"
        cv.length = "KNEE"
        cv.wet = "SPLASH"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"

        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["Marie.rig"]) == f"Marie_{pose}", f"{pose}: {active_action_name(bpy.data.objects['Marie.rig'])}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["Marie_Body"])
            assert np.isfinite(pts).all(), f"NaN body positions in {pose}"
            zs = pts[:, 2]
            assert float(zs.min()) > -0.2 and float(zs.max()) < 2.2, f"Marie body bbox exploded in {pose}: {zs.min()}, {zs.max()}"

        # Switch back to MAKEHUMAN restores clean state
        cv.character = "MAKEHUMAN"
        assert cv.cloth_garment == "none"
        assert active_action_name(bpy.data.objects["Human.rig"]) == cv.pose
        assert bpy.data.objects["Human"].hide_render is False
        assert bpy.data.objects["Marie_Body"].hide_render is True
        assert bpy.data.collections["CV_Marie"].hide_render is True
        for o in cc.all_managed_garment_objects():
            assert o.modifiers.get(cb.CACHE_MOD_NAME) is None
        print("MARIE character/stockings/actions/visibility OK")

    # 3b) Marie Rose swimsuit character (N52 bikini model + PRLB eyes/lashes/hair) + stockings + actions
    if "MARIE_SWIM" in items.keys() and bpy.data.objects.get("MSwim.rig"):
        cv.character = "MARIE_SWIM"
        assert cv.cloth_garment == "none", f"MARIE_SWIM default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["MSwim.rig"]) == f"MSwim_{cv.pose}"
        for nm in ("MSwim_Body", "MSwim_Face", "MSwim_Eyes", "MSwim_Lashes", "MSwim_Hair", "MSwim_Swimsuit",
                   "MSwim_Legs_Stockings"):
            assert bpy.data.objects[nm].hide_render is False, nm
        assert bpy.data.objects["MSwim_Legs"].hide_render is True
        assert bpy.data.objects["Marie_Body"].hide_render is True
        assert bpy.data.objects["Tifa_Body"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.collections["CV_Marie"].hide_render is True
        assert bpy.data.collections["CV_MSwim"].hide_render is False

        st_s = bpy.data.objects["MSwim_Legs_Stockings"]
        sw_m = [m.name for m in bpy.data.objects["MSwim_Swimsuit"].modifiers]
        assert sw_m[:3] == ["Armature", "CV_FitSub", "CV_PoseClear"], f"MSWIM swimsuit modifier stack: {sw_m}"
        assert bpy.data.objects["MSwim_Swimsuit"].modifiers["CV_PoseClear"].offset >= 0.003, "MSWIM pose clearance lost"
        cv.preset = "BLACK_60D"
        m0 = st_s.active_material.name
        cv.preset = "PEARL_FLESH"
        assert st_s.active_material.name != m0, f"MSWIM stocking preset did not change: {m0} -> {st_s.active_material.name}"
        cv.length = "THIGH"
        refit = st_s.modifiers.get("RE_Pose_Refit")
        assert refit is not None and refit.type == "SHRINKWRAP" and refit.offset >= 0.001, \
            f"MSWIM RE_Pose_Refit clearance lost after length change: {refit and refit.offset}"
        cv.wet = "WADE"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        # re-silk hoop tension field must exist with thigh > calf gradient (thicker thigh -> more sheer)
        hs = st_s.data.attributes.get("hoop_strain")
        assert hs is not None, "MSWIM hoop_strain attribute missing"
        vals = np.empty(len(st_s.data.vertices), dtype=np.float32)
        hs.data.foreach_get("value", vals)
        zs = np.array([v.co.z for v in st_s.data.vertices])
        thigh = float(vals[(zs > 0.55) & (zs < 0.70)].mean())
        calf = float(vals[(zs > 0.20) & (zs < 0.35)].mean())
        assert thigh > calf + 0.2, f"MSWIM hoop_strain gradient too weak: thigh={thigh}, calf={calf}"
        cv.hoop_gain = 0.7
        cv.hoop_gain = 0.9
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["MSwim.rig"]) == f"MSwim_{pose}", \
                f"{pose}: {active_action_name(bpy.data.objects['MSwim.rig'])}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["MSwim_Body"])
            assert np.isfinite(pts).all(), f"NaN body positions in MSWIM {pose}"
            assert float(pts[:, 2].min()) > -0.2 and float(pts[:, 2].max()) < 2.2, \
                f"MSWIM body bbox exploded in {pose}: {pts[:, 2].min()}, {pts[:, 2].max()}"
            pts_s = mesh_points_world(st_s)
            assert np.isfinite(pts_s).all(), f"NaN stocking positions in MSWIM {pose}"
            assert float(pts_s[:, 2].max()) < 1.05, f"MSWIM stocking shell escaped in {pose}"
        cv.character = "MAKEHUMAN"
        assert bpy.data.collections["CV_MSwim"].hide_render is True
        assert bpy.data.objects["MSwim_Body"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is False
        print("MARIE_SWIM character/stockings/actions/visibility OK")

    # 3c) Marie Rose bikini character (third rigmodels candidate: PRLB) + stockings + actions
    if bpy.data.objects.get("MBikini.rig"):
        cv.character = "MBIKINI"
        assert cv.cloth_garment == "none", f"MBIKINI default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["MBikini.rig"]) == f"MBikini_{cv.pose}"
        for nm in ("MBikini_Body", "MBikini_Face", "MBikini_Eyes", "MBikini_Lashes", "MBikini_Hair",
                   "MBikini_Bikini", "MBikini_Legs_Stockings"):
            assert bpy.data.objects[nm].hide_render is False, nm
        assert bpy.data.objects["MBikini_Legs"].hide_render is True
        assert bpy.data.collections["CV_MBikini"].hide_render is False
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.objects["Marie_Body"].hide_render is True
        assert bpy.data.objects["MSwim_Body"].hide_render is True

        st_b = bpy.data.objects["MBikini_Legs_Stockings"]
        cv.preset = "BLACK_60D"
        m0 = st_b.active_material.name
        cv.preset = "OIL_BLACK"
        assert st_b.active_material.name != m0, f"MBIKINI stocking preset did not change: {m0}"
        cv.length = "KNEE"
        refit = st_b.modifiers.get("RE_Pose_Refit")
        assert refit is not None and refit.type == "SHRINKWRAP" and refit.offset >= 0.001
        cv.wet = "RAIN"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["MBikini.rig"]) == f"MBikini_{pose}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["MBikini_Body"])
            assert np.isfinite(pts).all()
            assert float(pts[:, 2].min()) > -0.2 and float(pts[:, 2].max()) < 2.0
            if pose == "lying":
                # The raised left leg is nearly straight. Matching only bone
                # directions used to introduce a large axial twist here.
                bones = bpy.data.objects["MBikini.rig"].pose.bones
                assert bones["calf_l"].matrix_basis.to_quaternion().angle < np.deg2rad(20), \
                    "MBIKINI raised shin twists relative to the thigh"
                bikini_pts = mesh_points_world(bpy.data.objects["MBikini_Bikini"])
                mat_top = mesh_points_world(bpy.data.objects["Mat"])[:, 2].max()
                gap = min(pts[:, 2].min(), bikini_pts[:, 2].min()) - mat_top
                assert -0.001 <= gap <= 0.005, f"MBIKINI lying mat clearance {gap} m"
            if pose == "recline":
                body = bpy.data.objects["MBikini_Body"]
                for side in ("l", "r"):
                    knee = bpy.data.objects["MBikini.rig"].data.bones["calf_" + side].head_local
                    # Check the actual bend center against the skeleton.
                    ring = [v for v in body.data.vertices
                            if abs(v.co.z - knee.z) < 0.02 and v.co.x * knee.x > 0]
                    calf = body.vertex_groups["calf_" + side]
                    assert ring and 0.35 < np.mean([calf.weight(v.index) for v in ring]) < 0.65
        cv.character = "MAKEHUMAN"
        assert bpy.data.collections["CV_MBikini"].hide_render is True
        assert bpy.data.objects["MBikini_Body"].hide_render is True
        print("MBIKINI character/stockings/actions/visibility OK")

    # 3d) Shorekeeper barefoot character (Poisson foot rebuild) + stockings + actions
    if bpy.data.objects.get("Shore.rig"):
        cv.character = "SHORE"
        assert cv.cloth_garment == "none", f"SHORE default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["Shore.rig"]) == f"Shore_{cv.pose}"
        for nm in ("Shore_Body", "Shore_FootClean", "Shore_FootNails", "Shore_Legs_Stockings"):
            assert bpy.data.objects[nm].hide_render is False, nm
        assert bpy.data.objects["Shore_Legs"].hide_render is True
        assert bpy.data.collections["CV_Shore"].hide_render is False
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.objects["Marie_Body"].hide_render is True
        assert bpy.data.objects["MBikini_Body"].hide_render is True

        st_sh = bpy.data.objects["Shore_Legs_Stockings"]
        cv.preset = "BLACK_60D"
        m0 = st_sh.active_material.name
        cv.preset = "WHITE_15D"
        assert st_sh.active_material.name != m0, f"SHORE stocking preset did not change: {m0}"
        cv.length = "THIGH"
        refit = st_sh.modifiers.get("RE_Pose_Refit")
        assert refit is not None and refit.type == "SHRINKWRAP" and refit.offset >= 0.001
        cv.wet = "WADE"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        assert st_sh.data.attributes.get("hoop_strain") is not None, "SHORE hoop_strain missing"
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["Shore.rig"]) == f"Shore_{pose}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["Shore_FootClean"])
            assert np.isfinite(pts).all(), f"NaN barefoot positions in SHORE {pose}"
            assert float(pts[:, 2].min()) > -0.6 and float(pts[:, 2].max()) < 1.6, \
                f"SHORE barefoot bbox exploded in {pose}: {pts[:, 2].min()}, {pts[:, 2].max()}"
            if pose in ("idle", "recline", "lying"):
                check_ankle_surface(st_sh, bpy.data.objects["Shore.rig"], pose)
                dg = bpy.context.evaluated_depsgraph_get()
                shell = BVHTree.FromObject(st_sh, dg)
                for name in ("Shore_FootClean", "Shore_FootNails"):
                    surface = BVHTree.FromObject(bpy.data.objects[name], dg)
                    assert not shell.overlap(surface), f"Stocking intersects {name} in {pose}"
        cv.character = "MAKEHUMAN"
        assert bpy.data.collections["CV_Shore"].hide_render is True
        assert bpy.data.objects["Shore_FootClean"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is False
        print("SHORE barefoot/stockings/actions/visibility OK")

    # 3e) Endfield Kay swimsuit (MMD PMX, bare feet) + stockings + actions
    if bpy.data.objects.get("Kay.rig"):
        cv.character = "KAY"
        assert cv.cloth_garment == "none", f"KAY default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["Kay.rig"]) == f"Kay_{cv.pose}"
        for nm in ("Kay_Body", "Kay_Legs_Stockings"):
            assert bpy.data.objects[nm].hide_render is False, nm
        assert bpy.data.objects["Kay_Legs"].hide_render is True
        assert bpy.data.collections["CV_Kay"].hide_render is False
        assert bpy.data.objects["Human"].hide_render is True
        assert bpy.data.objects["Shore_Body"].hide_render is True if bpy.data.objects.get("Shore_Body") else True

        st_k = bpy.data.objects["Kay_Legs_Stockings"]
        # re-silk shell must have its foot-sole openings closed (no boundary verts below z=0.09).
        # A few pinched toe-tip slits (< 12 mm total) cannot be filled by bmesh.holes_fill;
        # the ~80 cm^2 sole/toe openings must all be gone.
        me_k = st_k.data
        ecount = {}
        for p in me_k.polygons:
            vs = list(p.vertices)
            for i in range(len(vs)):
                key = (min(vs[i], vs[(i + 1) % len(vs)]), max(vs[i], vs[(i + 1) % len(vs)]))
                ecount[key] = ecount.get(key, 0) + 1
        open_foot = [k for k, c in ecount.items()
                     if c == 1 and me_k.vertices[k[0]].co.z < 0.09 and me_k.vertices[k[1]].co.z < 0.09]
        open_len = sum((me_k.vertices[a].co - me_k.vertices[b].co).length for a, b in open_foot)
        assert open_len < 0.012, f"KAY stocking foot boundary left open: {len(open_foot)} edges / {open_len * 1000:.1f} mm"
        cv.preset = "BLACK_60D"
        m0 = st_k.active_material.name
        cv.preset = "WHITE_15D"
        assert st_k.active_material.name != m0, f"KAY stocking preset did not change: {m0}"
        cv.length = "THIGH"
        refit = st_k.modifiers.get("RE_Pose_Refit")
        assert refit is not None and refit.type == "SHRINKWRAP" and refit.offset >= 0.001
        cv.wet = "WADE"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        assert st_k.data.attributes.get("hoop_strain") is not None, "KAY hoop_strain missing"
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["Kay.rig"]) == f"Kay_{pose}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["Kay_Body"])
            assert np.isfinite(pts).all(), f"NaN body positions in KAY {pose}"
            # lying: long tail/hair/hat hang below the floor plane (skinless skirted by Floor/Mat), min z ~ -0.50
            assert float(pts[:, 2].min()) > -0.65 and float(pts[:, 2].max()) < 2.0, \
                f"KAY body bbox exploded in {pose}: {pts[:, 2].min()}, {pts[:, 2].max()}"
            pts_k = mesh_points_world(st_k)
            assert np.isfinite(pts_k).all(), f"NaN stocking positions in KAY {pose}"
            assert float(pts_k[:, 2].min()) > -0.5 and float(pts_k[:, 2].max()) < 1.7, f"KAY stocking escaped in {pose}"
        cv.character = "MAKEHUMAN"
        assert bpy.data.collections["CV_Kay"].hide_render is True
        assert bpy.data.objects["Kay_Body"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is False
        print("KAY endfield swimsuit/stockings/actions/visibility OK")

    # 3f) Endfield Pelica (MMD PMX) + stockings + actions
    if bpy.data.objects.get("Pelica.rig"):
        cv.character = "PELICA"
        assert cv.cloth_garment == "none", f"PELICA default cloth_garment={cv.cloth_garment}"
        assert active_action_name(bpy.data.objects["Pelica.rig"]) == f"Pelica_{cv.pose}"
        for nm in ("Pelica_Body", "Pelica_Legs_Stockings"):
            assert bpy.data.objects[nm].hide_render is False, nm
        assert bpy.data.objects["Pelica_Legs"].hide_render is True
        assert bpy.data.collections["CV_Pelica"].hide_render is False
        assert bpy.data.objects["Human"].hide_render is True
        st_p = bpy.data.objects["Pelica_Legs_Stockings"]
        cv.preset = "BLACK_60D"
        m0 = st_p.active_material.name
        cv.preset = "WHITE_15D"
        assert st_p.active_material.name != m0, f"PELICA stocking preset did not change: {m0}"
        cv.length = "KNEE"
        refit = st_p.modifiers.get("RE_Pose_Refit")
        assert refit is not None and refit.type == "SHRINKWRAP" and refit.offset >= 0.001
        cv.wet = "RAIN"
        cv.wet = "NONE"
        cv.length = "PANTYHOSE"
        cv.preset = "BLACK_60D"
        assert st_p.data.attributes.get("hoop_strain") is not None, "PELICA hoop_strain missing"
        for pose in ("idle", "wave", "walk", "recline", "lying"):
            cv.pose = pose
            assert active_action_name(bpy.data.objects["Pelica.rig"]) == f"Pelica_{pose}"
            scene.frame_set(scene.frame_start)
            pts = mesh_points_world(bpy.data.objects["Pelica_Body"])
            assert np.isfinite(pts).all(), f"NaN body positions in PELICA {pose}"
            assert float(pts[:, 2].min()) > -0.5 and float(pts[:, 2].max()) < 2.0, \
                f"PELICA body bbox exploded in {pose}: {pts[:, 2].min()}, {pts[:, 2].max()}"
            pts_p = mesh_points_world(st_p)
            assert np.isfinite(pts_p).all(), f"NaN stocking positions in PELICA {pose}"
            assert float(pts_p[:, 2].min()) > -0.5 and float(pts_p[:, 2].max()) < 1.3, f"PELICA stocking escaped in {pose}"
        cv.character = "MAKEHUMAN"
        assert bpy.data.collections["CV_Pelica"].hide_render is True
        assert bpy.data.objects["Pelica_Body"].hide_render is True
        assert bpy.data.objects["Human"].hide_render is False
        print("PELICA endfield/stockings/actions/visibility OK")

    # 4) Isolated delete/index test in a temporary cache dir (never touches real cache)
    tmpd = Path(tempfile.mkdtemp(prefix="cv_cloth_test_"))
    try:
        orig_idx, orig_dir = cc.INDEX_PATH, cc.CACHE_DIR
        cc.INDEX_PATH = tmpd / "index.json"
        cc.CACHE_DIR = tmpd
        idx = cc.load_index()
        idx["entries"][cc.make_key("TEST", "g1", "idle")] = {"pc2_name": "dummy.pc2"}
        cc.save_index(idx)
        assert cc.load_index()["entries"].get("TEST|g1|idle") is not None
        cc.INDEX_PATH, cc.CACHE_DIR = orig_idx, orig_dir
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    print("ALL_TESTS_PASSED True")


if __name__ == "__main__":
    main()
