"""Assemble ClothViewer/viewer.blend from _work/base.blend + props + poses + hair + tops + UI."""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import asset_lib  # noqa: E402
import catalog  # noqa: E402
import cv_props  # noqa: E402
import pose_lib as pl  # noqa: E402
import tifa_pack  # noqa: E402
import marie_pack  # noqa: E402
import marie_swim_pack  # noqa: E402
import marie_bikini_pack  # noqa: E402
import shorekeeper_pack  # noqa: E402
import endfield_pack  # noqa: E402
import momiji_pack  # noqa: E402

WORK = ROOT / "ClothViewer" / "_work"
OUT = ROOT / "ClothViewer" / "viewer.blend"


def hide_obj(o):
    o.hide_render = True
    try:
        o.hide_set(True)
    except Exception:
        pass


def main():
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "base.blend"))
    scene = bpy.context.scene
    human = bpy.data.objects["Human"]
    arm = bpy.data.objects["Human.rig"]

    # 1) props
    chaise = cv_props.make_chaise()
    mat = cv_props.make_mat()
    for o in chaise + mat:
        hide_obj(o)

    # 2) new pose actions (static pose + micro loop)
    for name, ops, micro in (("recline", pl.RECLINE_OPS, pl.recline_micro), ("lying", pl.LYING_OPS, pl.lying_micro)):
        act = pl.keyframe_pose(arm, name, ops, micro, frames=72, fps=24)
        act.use_fake_user = True
        print("ACTION", name, int(act.frame_range[0]), int(act.frame_range[1]))
    for a in bpy.data.actions:
        a.use_fake_user = True
    # keep the rig in its rest pose while garments are imported, weighted and fitted
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = None
    pl.reset_pose(arm)

    # 3) hair
    for entry in catalog.HAIRS:
        info = catalog.resolve(entry)
        if not info["obj"]:
            print("MISSING HAIR", entry[0])
            continue
        hair = asset_lib.import_mh_asset(info["obj"], info["folder"], f"Hair_{info['key']}", is_hair=True, rough_default=info["rough"])
        asset_lib.bind_to_armature(hair, arm, is_hair=True)
        hide_obj(hair)
        print("HAIR", info["key"], len(hair.data.vertices))

    # 4) tops
    for entry in catalog.CLOTHES:
        info = catalog.resolve(entry)
        if not info["obj"]:
            print("MISSING TOP", entry[0])
            continue
        top = asset_lib.import_mh_asset(info["obj"], info["folder"], f"Top_{info['key']}", is_hair=False,
                                        rough_default=info["rough"], tint=info["tint"])
        asset_lib.fit_and_bind(top, arm, human, is_hair=False)
        hide_obj(top)
        print("TOP", info["key"], len(top.data.vertices))

    # 4b) local Tifa character pack (optional, gitignored): clean rig + stockings + retargeted actions
    if (tifa_pack.PACK_DIR / "source_highres.blend").exists():
        try:
            tifa = tifa_pack.build_tifa_into_scene(arm, hide_initial=True)
            tarm = tifa["arm"]
            if tarm.animation_data is None:
                tarm.animation_data_create()
            tarm.animation_data.action = bpy.data.actions.get("Tifa_idle")
            print("TIFA", tarm.name, "actions", list(tifa["actions"].keys()), "objects", len(tifa["objects"]),
                  "skirt_verts", len(tifa["skirt"].data.vertices) if tifa.get("skirt") else None)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("TIFA PACK FAILED:", e)

    # 4c) local Marie Rose character pack (optional, gitignored): costume + full body + stockings + actions
    if (marie_pack.WZ_DIR / "model.obj").exists() and (marie_pack.PR_DIR / "model.obj").exists():
        try:
            marie = marie_pack.build_marie_into_scene(arm, hide_initial=True)
            marm = marie["arm"]
            if marm.animation_data is None:
                marm.animation_data_create()
            marm.animation_data.action = bpy.data.actions.get("Marie_idle")
            if bpy.data.actions.get("Marie_idle") and getattr(bpy.data.actions["Marie_idle"], "slots", None):
                marm.animation_data.action_slot = bpy.data.actions["Marie_idle"].slots[0]
            print("MARIE", marm.name, "actions", list(marie["actions"].keys()), "objects", len(marie["objects"]),
                  "skirt_verts", len(marie["skirt"].data.vertices) if marie.get("skirt") else None)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("MARIE PACK FAILED:", e)

    # 4d) local Marie Rose swimsuit pack (optional, gitignored): N52 bikini model + PRLB eyes/lashes/hair + stockings + actions
    if (marie_swim_pack.SWIM_DIR / "model.obj").exists() and (marie_swim_pack.PR_DIR / "model.obj").exists():
        try:
            mswim = marie_swim_pack.build_marie_swim_into_scene(arm, hide_initial=True)
            sarm = mswim["arm"]
            if sarm.animation_data is None:
                sarm.animation_data_create()
            sarm.animation_data.action = bpy.data.actions.get("MSwim_idle")
            if bpy.data.actions.get("MSwim_idle") and getattr(bpy.data.actions["MSwim_idle"], "slots", None):
                sarm.animation_data.action_slot = bpy.data.actions["MSwim_idle"].slots[0]
            print("MSWIM", sarm.name, "actions", list(mswim["actions"].keys()), "objects", len(mswim["objects"]),
                  "swimsuit_verts", len(mswim["swimsuit"].data.vertices))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("MSWIM PACK FAILED:", e)

    # 4e) local Marie Rose bikini pack (PRLB third candidate) + stockings + actions
    if (marie_bikini_pack.PR_DIR / "model.obj").exists():
        try:
            mbik = marie_bikini_pack.build_mbikini_into_scene(arm, hide_initial=True)
            barm = mbik["arm"]
            if barm.animation_data is None:
                barm.animation_data_create()
            barm.animation_data.action = bpy.data.actions.get("MBikini_idle")
            if bpy.data.actions.get("MBikini_idle") and getattr(bpy.data.actions["MBikini_idle"], "slots", None):
                barm.animation_data.action_slot = bpy.data.actions["MBikini_idle"].slots[0]
            print("MBIKINI", barm.name, "actions", list(mbik["actions"].keys()), "objects", len(mbik["objects"]))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("MBIKINI PACK FAILED:", e)

    # 4f) local Shorekeeper bare-foot pack (Poisson rebuild) + stockings + actions
    if shorekeeper_pack.PMX_PATH.exists() and shorekeeper_pack.HIDE_SPEC.exists():
        try:
            shore = shorekeeper_pack.build_shore_into_scene(arm, hide_initial=True)
            sarm = shore["arm"]
            if sarm.animation_data is None:
                sarm.animation_data_create()
            sarm.animation_data.action = bpy.data.actions.get("Shore_idle")
            if bpy.data.actions.get("Shore_idle") and getattr(bpy.data.actions["Shore_idle"], "slots", None):
                sarm.animation_data.action_slot = bpy.data.actions["Shore_idle"].slots[0]
            print("SHORE", sarm.name, "actions", list(shore["actions"].keys()), "objects", len(shore["objects"]))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("SHORE PACK FAILED:", e)

    # 4g) local Endfield Kay swimsuit pack (MMD PMX, bare feet) + stockings + actions
    if endfield_pack.KAY_PMX.exists():
        try:
            kay = endfield_pack.build_kay_into_scene(arm, hide_initial=True)
            karm = kay["arm"]
            if karm.animation_data is None:
                karm.animation_data_create()
            karm.animation_data.action = bpy.data.actions.get("Kay_idle")
            if bpy.data.actions.get("Kay_idle") and getattr(bpy.data.actions["Kay_idle"], "slots", None):
                karm.animation_data.action_slot = bpy.data.actions["Kay_idle"].slots[0]
            print("KAY", karm.name, "actions", list(kay["actions"].keys()), "objects", len(kay["objects"]))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("KAY PACK FAILED:", e)

    # 4h) local Endfield Pelica pack (MMD PMX) + stockings + actions
    if endfield_pack.PELICA_PMX.exists():
        try:
            pel = endfield_pack.build_pelica_into_scene(arm, hide_initial=True)
            parm = pel["arm"]
            if parm.animation_data is None:
                parm.animation_data_create()
            parm.animation_data.action = bpy.data.actions.get("Pelica_idle")
            if bpy.data.actions.get("Pelica_idle") and getattr(bpy.data.actions["Pelica_idle"], "slots", None):
                parm.animation_data.action_slot = bpy.data.actions["Pelica_idle"].slots[0]
            print("PELICA", parm.name, "actions", list(pel["actions"].keys()), "objects", len(pel["objects"]))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("PELICA PACK FAILED:", e)

    if momiji_pack.FBX_FILE.exists():
        momiji_pack.build_momiji_into_scene(arm)

    # restore idle pose for the saved scene
    idle = bpy.data.actions.get("idle")
    arm.animation_data.action = idle
    if idle and getattr(arm.animation_data, "action_slot", None) is None and getattr(idle, "slots", None):
        arm.animation_data.action_slot = idle.slots[0]
    scene.frame_start, scene.frame_end = 1, 60
    scene.frame_set(20)

    # 5) embed UI script and register
    ui_src = (ROOT / "ClothViewer" / "scripts" / "viewer_ui.py").read_text(encoding="utf-8")
    txt = bpy.data.texts.get("viewer_ui.py") or bpy.data.texts.new("viewer_ui.py")
    txt.clear()
    txt.write(ui_src)
    txt.use_module = True
    ns = {"__name__": "viewer_ui_build"}
    exec(compile(ui_src, "viewer_ui.py", "exec"), ns)
    ns["register"]()

    # 6) default selection: Momiji + recline pose; MakeHuman if the local FBX is absent
    for o in bpy.data.objects:
        if o.name.startswith("Hair_"):
            show = o.name == "Hair_long01"
            o.hide_render = not show
            try:
                o.hide_set(not show)
            except Exception:
                pass
        if o.name.startswith("Top_"):
            show = o.name == "Top_offshoulder_top"
            o.hide_render = not show
            try:
                o.hide_set(not show)
            except Exception:
                pass
    scene.cv.character = "MOMIJI" if bpy.data.objects.get(momiji_pack.ARM_NAME) else "MAKEHUMAN"
    scene.cv.preset = "BLACK_60D"
    scene.cv.denier = 60.0
    scene.cv.hair = "long01"
    scene.cv.top = "offshoulder_top"
    scene.cv.pose = "recline"
    scene.cv.cam = "recline_front"
    scene.cv.cloth_garment = "none"
    scene.cv.cloth_use_cache = True
    try:
        ns["_apply_character_visibility"](scene)
        ns["on_pose"](scene, None)
        ns["on_preset"](scene.cv, None)
    except Exception as e:
        print("CV visibility init:", e)
    # pack all textures (asset images come from _downloads; viewer.blend must be self-contained)
    packed = 0
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file:
            try:
                img.pack()
                packed += 1
            except Exception as e:
                print("PACK FAIL", img.name, e)
    print("PACKED IMAGES:", packed)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
    print("VIEWER SAVED", OUT)


if __name__ == "__main__":
    main()
