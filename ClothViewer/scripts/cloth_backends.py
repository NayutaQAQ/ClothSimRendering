"""Cloth simulation backends for ClothViewer: NeDO primary, Blender legacy Cloth fallback.

Both backends simulate a garment layer against armature-deformed body (and optional prop) colliders.
`bake_to_pc2` produces a uniform `.pc2` point-cache file on disk + `MESH_CACHE` modifier for instant
playback and per-(character, garment, action) cache switching. Legacy `bake_with_fallback` is kept
for small standalone validations.
"""
from __future__ import annotations

import math
import shutil
import struct
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NEDO_MODULE = "bl_ext.user_default.nedo_sim"
NEDO_CACHE_MOD = "NeDO_Cache"
LEGACY_CLOTH_MOD = "CV_Cloth"
LEGACY_COLLISION_MOD = "CV_Collision"
CACHE_MOD_NAME = "CV_ClothCache"

_PC2_HEADER = struct.Struct("<12siiffi")
_PC2_MAGIC = b"POINTCACHE2\x00"
_NEDO_TEMP_MODS = ("NeDO_Cache", "NeDO_BakedCollisionTriangulation", "NeDO_CollisionTriangulation", "NeDO_BakedTearMask", "NeDO_ShapePreview")


def nedo_available():
    try:
        import importlib
        importlib.import_module(NEDO_MODULE)
        return True
    except Exception:
        return False


def _nedo():
    import importlib
    return importlib.import_module(NEDO_MODULE)


def clear_nedo(scene, cloth_objs, collider=None):
    try:
        mod = _nedo()
        sess = mod.bridge.get_session()
        sess.reset(scene, restore_meshes=True)
    except Exception:
        pass
    for obj in cloth_objs:
        m = obj.modifiers.get(NEDO_CACHE_MOD)
        if m:
            obj.modifiers.remove(m)
        if obj.data.shape_keys:
            obj.shape_key_clear()
        try:
            obj.nedo_obj.role = "NONE"
        except Exception:
            pass
    if collider is not None:
        try:
            collider.nedo_obj.role = "NONE"
        except Exception:
            pass


def clear_legacy(scene, cloth_objs, collider=None):
    for obj in cloth_objs:
        m = obj.modifiers.get(LEGACY_CLOTH_MOD)
        if m:
            pc = m.point_cache
            if pc is not None and pc.is_baked:
                with bpy.context.temp_override(scene=scene):
                    try:
                        bpy.ops.ptcache.free_bake({"point_cache": pc})
                    except Exception:
                        pass
            obj.modifiers.remove(m)
    if collider is not None:
        m = collider.modifiers.get(LEGACY_COLLISION_MOD)
        if m:
            collider.modifiers.remove(m)


def setup_nedo(scene, cloth, collider, pin_group="Support", cache_dir=None, quality="BALANCED"):
    mod = _nedo()
    cloth.nedo_obj.role = "CLOTH"
    cloth.nedo_obj.cloth_preset = "SILK"
    cloth.nedo_obj.pin_group = pin_group
    cloth.nedo_obj.pin_target_object = collider
    cloth.nedo_obj.pin_mode = "HARD"
    collider.nedo_obj.role = "COLLIDER"
    collider.hide_viewport = False
    ns = scene.nedo_scene
    ns.quality_preset = quality
    ns.enable_self_collision = True
    ns.enable_dat = True
    ns.enable_joint_body_dat = True
    ns.bake_mode = "POINT_CACHE"
    ns.cache_dir = str(cache_dir) if cache_dir else ""
    return mod


def bake_nedo(scene, cloth_objs, start, end, cache_dir=None):
    mod = _nedo()
    if cache_dir:
        scene.nedo_scene.cache_dir = str(cache_dir)
    scene.nedo_scene.bake_mode = "POINT_CACHE"
    sess = mod.bridge.get_session()
    frames, secs = sess.bake_timeline(bpy.context, start, end, mode="POINT_CACHE")
    return {"backend": "NEDO", "frames": frames, "seconds": round(secs, 3),
            "cache_files": [str(p) for p in sorted(Path(cache_dir).glob("*.pc2"))] if cache_dir else []}


def setup_legacy(scene, cloth, collider, pin_group="Support", start=1, end=24):
    # collider
    if collider.modifiers.get(LEGACY_COLLISION_MOD) is None:
        cm = collider.modifiers.new(LEGACY_COLLISION_MOD, "COLLISION")
    else:
        cm = collider.modifiers[LEGACY_COLLISION_MOD]
    cs = collider.collision
    cs.use = True
    cs.thickness_outer = 0.004
    cs.thickness_inner = 0.02
    cs.cloth_friction = 5.0
    # cloth
    old = cloth.modifiers.get(LEGACY_CLOTH_MOD)
    if old:
        cloth.modifiers.remove(old)
    cm = cloth.modifiers.new(LEGACY_CLOTH_MOD, "CLOTH")
    s = cm.settings
    s.quality = 5
    s.mass = 0.18
    s.tension_stiffness = 15.0
    s.compression_stiffness = 15.0
    s.shear_stiffness = 5.0
    s.bending_stiffness = 0.5
    s.tension_damping = 5.0
    s.compression_damping = 5.0
    s.shear_damping = 5.0
    s.bending_damping = 0.5
    s.vertex_group_mass = pin_group
    s.pin_stiffness = 1.0
    s.air_damping = 1.0
    col = cm.collision_settings
    col.use_collision = True
    col.distance_min = 0.003
    col.use_self_collision = True
    col.self_distance_min = 0.002
    col.self_friction = 5.0
    col.friction = 5.0
    cm.point_cache.frame_start = start
    cm.point_cache.frame_end = end
    return cm


def bake_legacy(scene, cloth_objs, start, end):
    scene.frame_start = start
    scene.frame_end = end
    scene.frame_set(start)
    t0 = time.perf_counter()
    for o in cloth_objs:
        m = o.modifiers.get(LEGACY_CLOTH_MOD)
        if m is not None:
            m.point_cache.frame_start = start
            m.point_cache.frame_end = end
    with bpy.context.temp_override(scene=scene):
        bpy.ops.ptcache.bake_all(bake=True)
    secs = time.perf_counter() - t0
    return {"backend": "CLOTH", "frames": end - start + 1, "seconds": round(secs, 3), "cache_files": []}


def rest_edge_lengths(cloth):
    me = cloth.data
    return [(e.vertices[0], e.vertices[1], (me.vertices[e.vertices[0]].co - me.vertices[e.vertices[1]].co).length)
            for e in me.edges]


def _bvh_from_eval(obj, dg):
    eo = obj.evaluated_get(dg)
    em = eo.to_mesh()
    em.calc_loop_triangles()
    verts = [eo.matrix_world @ v.co for v in em.vertices]
    tris = [tuple(t.vertices) for t in em.loop_triangles]
    eo.to_mesh_clear()
    return BVHTree.FromPolygons(verts, tris, all_triangles=True), verts, tris


def _eval_points(obj, dg):
    eo = obj.evaluated_get(dg)
    em = eo.to_mesh()
    pts = [eo.matrix_world @ v.co for v in em.vertices]
    eo.to_mesh_clear()
    return pts


def _combined_bvh(objs, dg):
    all_v = []
    all_t = []
    off = 0
    for o in objs:
        if o is None:
            continue
        eo = o.evaluated_get(dg)
        em = eo.to_mesh()
        em.calc_loop_triangles()
        all_v.extend(eo.matrix_world @ v.co for v in em.vertices)
        all_t.extend((t.vertices[0] + off, t.vertices[1] + off, t.vertices[2] + off) for t in em.loop_triangles)
        off += len(em.vertices)
        eo.to_mesh_clear()
    return BVHTree.FromPolygons(all_v, all_t, all_triangles=True)


def _solid_angle_inside_mask(pts, a_v, b_v, c_v):
    """Exact inside test for closed (geometrically watertight) meshes via solid angle sum, batched.

    a_v, b_v, c_v: precomputed triangle corner arrays (F,3) float64.
    """
    n = len(pts)
    inside = np.zeros(n, dtype=bool)
    if n == 0 or len(a_v) == 0:
        return inside
    step = 64 if len(a_v) > 8000 else 512
    for start_i in range(0, n, step):
        P = pts[start_i:start_i + step][:, None, :].astype(np.float64)
        A = a_v[None, :, :] - P
        B = b_v[None, :, :] - P
        C = c_v[None, :, :] - P
        la = np.sqrt((A * A).sum(axis=2))
        lb = np.sqrt((B * B).sum(axis=2))
        lc = np.sqrt((C * C).sum(axis=2))
        bc_x = B[..., 1] * C[..., 2] - B[..., 2] * C[..., 1]
        bc_y = B[..., 2] * C[..., 0] - B[..., 0] * C[..., 2]
        bc_z = B[..., 0] * C[..., 1] - B[..., 1] * C[..., 0]
        det = A[..., 0] * bc_x + A[..., 1] * bc_y + A[..., 2] * bc_z
        bc_dot = B[..., 0] * C[..., 0] + B[..., 1] * C[..., 1] + B[..., 2] * C[..., 2]
        ac_dot = A[..., 0] * C[..., 0] + A[..., 1] * C[..., 1] + A[..., 2] * C[..., 2]
        ab_dot = A[..., 0] * B[..., 0] + A[..., 1] * B[..., 1] + A[..., 2] * B[..., 2]
        den = la * lb * lc + la * bc_dot + lb * ac_dot + lc * ab_dot
        omega = 2.0 * np.arctan2(det, den)
        total = omega.sum(axis=1)
        inside[start_i:start_i + len(P)] = np.abs(total) > (2.0 * math.pi)
    return inside


def _collider_geoms(objs, dg):
    """List of dicts with bvh, bbox and precomputed triangle corners for each non-None collider."""
    out = []
    for o in objs:
        if o is None:
            continue
        eo = o.evaluated_get(dg)
        em = eo.to_mesh()
        em.calc_loop_triangles()
        vs = np.array([eo.matrix_world @ v.co for v in em.vertices], dtype=np.float64)
        ts = np.array([tuple(t.vertices) for t in em.loop_triangles], dtype=np.int64)
        bvh = BVHTree.FromPolygons([tuple(v) for v in vs], [tuple(t) for t in ts], all_triangles=True)
        out.append({
            "bvh": bvh, "vs": vs, "ts": ts,
            "a": vs[ts[:, 0]], "b": vs[ts[:, 1]], "c": vs[ts[:, 2]],
            "lo": vs.min(axis=0), "hi": vs.max(axis=0),
        })
        eo.to_mesh_clear()
    return out


def _per_collider_inside_matrix(pts_world, geoms, margin_near=0.004):
    """Boolean matrix (C, N): whether point is inside each collider (solid-angle exact for candidates)."""
    n = len(pts_world)
    C = len(geoms)
    mat = np.zeros((C, n), dtype=bool)
    pad = 0.01
    for ci, g in enumerate(geoms):
        in_box = np.all((pts_world >= (g["lo"] - pad)) & (pts_world <= (g["hi"] + pad)), axis=1)
        idxs = np.nonzero(in_box)[0]
        if not len(idxs):
            continue
        cand = []
        for i in idxs:
            loc, nor, _, dist = g["bvh"].find_nearest(Vector(pts_world[i]))
            if loc is None or dist > 0.08:
                continue
            signed = float((pts_world[i] - np.array(loc, dtype=np.float64)) @ np.array(nor, dtype=np.float64))
            if signed < margin_near:
                cand.append(int(i))
        if cand:
            c_arr = np.array(cand, dtype=np.int64)
            ins = _solid_angle_inside_mask(pts_world[c_arr], g["a"], g["b"], g["c"])
            mat[ci, c_arr[ins]] = True
    return mat


def exact_inside_mask_and_depth(pts_world, geoms, penetration_mm=1.5):
    """Exact inside mask (any collider by >penetration_mm) and penetration depth (Euclidean, meters)."""
    n = len(pts_world)
    mat = _per_collider_inside_matrix(pts_world, geoms)
    inside_any = mat.any(axis=0)
    depth = np.zeros(n, dtype=np.float64)
    thresh = penetration_mm * 0.001
    if inside_any.any():
        midx = np.nonzero(inside_any)[0]
        for i in midx:
            best_d = 1e9
            for ci in np.nonzero(mat[:, i])[0]:
                loc, _, _, dist = geoms[int(ci)]["bvh"].find_nearest(Vector(pts_world[i]))
                if loc is not None and dist < best_d:
                    best_d = float(dist)
            if best_d > thresh:
                depth[i] = best_d
    return inside_any, depth


def _escape_push_positions(P, geoms, margin=0.004):
    """Move every point inside >=1 collider to a candidate outside ALL colliders (wedge-safe)."""
    n = len(P)
    mat = _per_collider_inside_matrix(P, geoms)
    inside_any = mat.any(axis=0)
    I = np.nonzero(inside_any)[0]
    if not len(I):
        return P.copy(), 0

    esc_steps = [0.012, 0.025, 0.045, 0.08, 0.14, 0.25]
    out = P.copy()
    K = 1 + len(esc_steps) + 4
    for b0 in range(0, len(I), 64):
        sub = I[b0:b0 + 64]
        m = len(sub)
        Cands = np.tile(P[sub][:, None, :], (1, K, 1))
        for r in range(m):
            i = sub[r]
            gis = np.nonzero(mat[:, i])[0]
            norms_sum = np.zeros(3, dtype=np.float64)
            col = 1
            for ci in gis:
                loc, nor, _, _ = geoms[int(ci)]["bvh"].find_nearest(Vector(P[i]))
                if loc is not None and col < K - len(esc_steps):
                    nv = np.array(nor, dtype=np.float64)
                    norms_sum += nv
                    Cands[r, col] = np.array(loc, dtype=np.float64) + nv * margin
                    col += 1
            nl = np.linalg.norm(norms_sum)
            dsum = norms_sum / nl if nl > 1e-9 else np.array([0.0, 0.0, 1.0])
            # individual escape along each normal & combined direction
            dirs = []
            for ci in gis:
                _, nor, _, _ = geoms[int(ci)]["bvh"].find_nearest(Vector(P[i]))
                if nor is not None:
                    dirs.append(np.array(nor, dtype=np.float64))
            dirs.append(dsum)
            for dvec in dirs:
                for st in (margin + 0.006, esc_steps[1]):
                    if col < K:
                        Cands[r, col] = P[i] + dvec * st
                        col += 1
            # fill remaining slots with pure combined outward steps
            for st in esc_steps:
                if col < K:
                    Cands[r, col] = P[i] + dsum * st
                    col += 1
        flat = Cands.reshape(-1, 3)
        in_cnt = _per_collider_inside_matrix(flat, geoms).sum(axis=0).reshape(m, K).astype(np.float64)
        dists = np.linalg.norm(Cands - P[sub][:, None, :], axis=2)
        cost = in_cnt * 100.0 + dists * 10.0
        best_k = np.argmin(cost, axis=1)
        out[sub] = Cands[np.arange(m), best_k]
    new_mat = _per_collider_inside_matrix(out, geoms)
    remaining = int(new_mat.any(axis=0).sum())
    return out, remaining


def fit_initial_nonpenetrating(scene, cloth, colliders, pin_group="Support", margin=0.004, iters=6, penetration_mm=1.5):
    """Smooth, non-interpenetrating initial garment positions at current pose (plus pre-Armature rest positions)."""
    nv = len(cloth.data.vertices)
    rest_co = np.empty(nv * 3, dtype=np.float32)
    cloth.data.vertices.foreach_get("co", rest_co)
    rest_co = rest_co.reshape(nv, 3).astype(np.float64).copy()

    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    posed_local = _posed_local_eval(cloth).astype(np.float64)
    mw = np.array(cloth.matrix_world, dtype=np.float64)
    P_pa = posed_local @ mw[:3, :3].T + mw[:3, 3]
    P = P_pa.copy()

    me = cloth.data
    edges = np.array([tuple(e.vertices) for e in me.edges], dtype=np.int64)
    deg = np.zeros(nv, dtype=np.float64)
    if len(edges):
        np.add.at(deg, edges[:, 0], 1.0)
        np.add.at(deg, edges[:, 1], 1.0)
    deg_safe = np.maximum(deg, 1.0)

    vg = cloth.vertex_groups.get(pin_group)
    pin_mask = np.zeros(nv, dtype=bool)
    if vg is not None:
        for v in me.vertices:
            if any(g.group == vg.index and g.weight >= 0.5 for g in v.groups):
                pin_mask[v.index] = True
    free_mask = ~pin_mask

    # Gravity-hung initial bell from pinned waistband (nearest pin column + rest geodesic arc length)
    if pin_mask.any():
        import heapq
        pin_idx = np.nonzero(pin_mask)[0]
        # Dijkstra rest distances from Support pins over rest mesh edges
        adj_w = [[] for _ in range(nv)]
        for a, b in edges.tolist():
            wlen = float(np.linalg.norm(rest_co[a] - rest_co[b]))
            adj_w[a].append((b, wlen))
            adj_w[b].append((a, wlen))
        dist_pin = np.full(nv, 1e9, dtype=np.float64)
        pq = []
        for pi in pin_idx.tolist():
            dist_pin[pi] = 0.0
            heapq.heappush(pq, (0.0, pi))
        while pq:
            dcur, u = heapq.heappop(pq)
            if dcur > dist_pin[u] + 1e-12:
                continue
            for v, wl in adj_w[u]:
                nd = dcur + wl
                if nd < dist_pin[v] - 1e-12:
                    dist_pin[v] = nd
                    heapq.heappush(pq, (nd, v))
        # nearest pin anchor in posed space (3D Euclidean to pins)
        pin_pos = P_pa[pin_mask]
        nearest_local = np.argmin(np.linalg.norm(P_pa[:, None, :] - pin_pos[None, :, :], axis=2), axis=1)
        anchor = pin_pos[nearest_local]
        cw = pin_pos.mean(axis=0)
        # horizontal outward radial direction from waist center
        rel_h = np.stack([anchor[:, 0] - cw[0], anchor[:, 1] - cw[1], np.zeros(len(anchor))], axis=1)
        rl_h = np.linalg.norm(rel_h, axis=1, keepdims=True)
        rdir = np.where(rl_h > 1e-4, rel_h / np.maximum(rl_h, 1e-6), np.array([[1.0, 0.0, 0.0]]))
        s_arc = np.minimum(dist_pin, 0.32)  # cap at 32 cm hang distance
        grav_dir = np.array([0.0, 0.0, -1.0])
        P_drop = anchor + grav_dir[None, :] * s_arc[:, None] + rdir * (0.35 * s_arc[:, None])
        # keep pins anchored at original waist position
        P_drop[pin_mask] = P_pa[pin_mask]
        # blend lightly with pure-armature pose only on waist vicinity to avoid sharp top transition
        P = np.where((s_arc < 0.02)[:, None], P_pa, P_drop)
        # few smooth rounds of Laplacian relaxation so bell is smooth before collider escape
        for _ in range(4):
            acc = np.zeros_like(P)
            if len(edges):
                np.add.at(acc, edges[:, 0], P[edges[:, 1]])
                np.add.at(acc, edges[:, 1], P[edges[:, 0]])
            mnb = acc / deg_safe[:, None]
            P = np.where((free_mask & (s_arc >= 0.015))[:, None], 0.5 * P + 0.5 * mnb, P)

    geoms = _collider_geoms(colliders, dg)
    for it in range(iters):
        P, _ = _escape_push_positions(P, geoms, margin=margin)
        if it < iters - 1:
            for _ in range(3):
                acc = np.zeros_like(P)
                if len(edges):
                    np.add.at(acc, edges[:, 0], P[edges[:, 1]])
                    np.add.at(acc, edges[:, 1], P[edges[:, 0]])
                mnb = acc / deg_safe[:, None]
                P = np.where(free_mask[:, None], 0.5 * P + 0.5 * mnb, P)

    P, rem_final = _escape_push_positions(P, geoms, margin=margin + 0.0005)

    mw_inv = np.linalg.inv(mw[:3, :3])
    posed_init_local = ((P - mw[:3, 3]) @ mw_inv.T)

    J = np.empty((nv, 3, 3), dtype=np.float64)
    eps = 0.005
    cloth.data.vertices.foreach_set("co", rest_co.ravel())
    cloth.data.update()
    rest_base_posed = _posed_local_eval(cloth)
    for axis in range(3):
        rc = rest_co.copy()
        rc[:, axis] += eps
        cloth.data.vertices.foreach_set("co", rc.ravel())
        cloth.data.update()
        ps = _posed_local_eval(cloth)
        J[:, :, axis] = (ps - rest_base_posed) / eps
    cloth.data.vertices.foreach_set("co", rest_co.ravel())
    cloth.data.update()

    rest_init_local = rest_co.copy()
    moved = np.linalg.norm(posed_init_local - posed_local, axis=1) > 1e-6
    midx = np.nonzero(moved)[0]
    if len(midx):
        dlp = posed_init_local[midx] - posed_local[midx]
        Js = J[midx]
        bad = np.abs(np.linalg.det(Js)) < 1e-10
        if bad.any():
            Js[bad] = np.eye(3)[None, :, :] * 1e-5
        drl = np.linalg.solve(Js, dlp[..., None])[..., 0]
        rest_init_local[midx] = rest_co[midx] + drl

    stats = {"init_inside_after": int(rem_final), "fit_max_shift_m": round(float(np.linalg.norm(posed_init_local - posed_local, axis=1).max()), 4)}
    return posed_init_local.astype(np.float32), rest_init_local.astype(np.float32), stats


def arm_obj_for_pin(cloth):
    return next((m.object for m in cloth.modifiers if m.type == "ARMATURE" and m.object is not None), None)


def make_rigid_pin_proxy(scene, cloth, arm_obj, pin_bone, name="CV_PinProxy_tmp"):
    """Duplicate garment mesh skinned 100% to `pin_bone`; same vertex order -> NeDO DIRECT_TARGET pins."""
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    pm = cloth.data.copy()
    pm.name = name
    proxy = bpy.data.objects.new(name, pm)
    cloth.users_collection[0].objects.link(proxy) if cloth.users_collection else scene.collection.objects.link(proxy)
    proxy.matrix_world = cloth.matrix_world.copy()
    proxy.parent = arm_obj
    proxy.matrix_parent_inverse = arm_obj.matrix_world.inverted()
    proxy.vertex_groups.clear()
    vg = proxy.vertex_groups.new(name=pin_bone)
    vg.add(list(range(len(pm.vertices))), 1.0, "REPLACE")
    for m in list(proxy.modifiers):
        proxy.modifiers.remove(m)
    am = proxy.modifiers.new("Armature", "ARMATURE")
    am.object = arm_obj
    proxy.hide_viewport = False
    proxy.hide_render = True
    proxy.display_type = "WIRE"
    try:
        proxy.hide_set(False)
    except Exception:
        pass
    if hasattr(proxy, "nedo_obj"):
        proxy.nedo_obj.role = "NONE"
    return proxy


def align_proxy_to_initial_local(proxy, arm_obj, pin_bone, desired_local_for_pins, pin_indices, frame):
    """Adjust proxy base positions so proxy evaluated positions at `frame` equal desired pin local positions."""
    scene = bpy.context.scene
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = proxy.evaluated_get(dg)
    em = eo.to_mesh()
    buf = np.empty(len(em.vertices) * 3, dtype=np.float32)
    em.vertices.foreach_get("co", buf)
    eo.to_mesh_clear()
    cur_local = buf.reshape(-1, 3).astype(np.float64)
    pb = arm_obj.pose.bones.get(pin_bone)
    if pb is None:
        return
    R = np.array(pb.matrix.to_3x3(), dtype=np.float64)
    R_world = np.array(proxy.matrix_world.to_3x3(), dtype=np.float64) @ R
    mw_p = np.array(proxy.matrix_world, dtype=np.float64)
    Rm = mw_p[:3, :3]
    d_local = np.asarray(desired_local_for_pins, dtype=np.float64) - cur_local[pin_indices]
    d_world = d_local @ Rm.T
    d_base_world = d_world @ np.linalg.inv(R_world).T
    d_base_local = d_base_world @ np.linalg.inv(Rm)
    base = np.empty(len(proxy.data.vertices) * 3, dtype=np.float32)
    proxy.data.vertices.foreach_get("co", base)
    base = base.reshape(-1, 3).astype(np.float64)
    base[pin_indices] += d_base_local
    proxy.data.vertices.foreach_set("co", base.astype(np.float32).ravel())
    proxy.data.update()


def _edge_lengths_from_coords(coords, edges):
    out = []
    for e in edges:
        i, j = e.vertices[0], e.vertices[1]
        rl = float(np.linalg.norm(coords[i] - coords[j]))
        out.append((i, j, rl))
    return out


def write_pc2(path, frames_local, start_frame, sample_rate=1.0):
    """Write (S, N, 3) float32 object-local coordinates as a Blender POINTCACHE2 (.pc2) file."""
    arr = np.asarray(frames_local, dtype="<f4")
    if arr.ndim != 3 or arr.shape[2] != 3 or arr.shape[0] < 1:
        raise ValueError(f"Invalid pc2 frame array shape: {arr.shape}")
    if not np.isfinite(arr).all():
        raise ValueError("Non-finite coordinates in pc2 frames")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = _PC2_HEADER.pack(_PC2_MAGIC, 1, int(arr.shape[1]), float(start_frame), float(sample_rate), int(arr.shape[0]))
    with path.open("wb") as f:
        f.write(header)
        f.write(np.ascontiguousarray(arr, dtype="<f4").tobytes())
    return path


def read_pc2_header(path):
    path = Path(path)
    size = path.stat().st_size
    with path.open("rb") as f:
        raw = f.read(_PC2_HEADER.size)
    if len(raw) < _PC2_HEADER.size:
        raise ValueError(f"Truncated PC2 file: {path}")
    magic, version, num_points, start_frame, sample_rate, num_samples = _PC2_HEADER.unpack(raw)
    if magic != _PC2_MAGIC or version != 1:
        raise ValueError(f"Invalid PC2 magic/version in {path}")
    expected = _PC2_HEADER.size + num_samples * num_points * 12
    if size < expected or num_samples < 1 or num_points < 1:
        raise ValueError(f"Invalid PC2 payload size in {path}: {size} vs {expected}")
    return {"num_points": int(num_points), "start_frame": float(start_frame),
            "sample_rate": float(sample_rate), "num_samples": int(num_samples), "bytes": int(size)}


def read_pc2(path):
    meta = read_pc2_header(path)
    arr = np.fromfile(str(path), dtype="<f4", offset=_PC2_HEADER.size,
                      count=meta["num_samples"] * meta["num_points"] * 3)
    arr = arr.reshape(meta["num_samples"], meta["num_points"], 3)
    return meta, arr


def attach_cache_modifier(cloth, pc2_path, frame_start, move_to_end=True):
    """Attach/update MESH_CACHE modifier (`CV_ClothCache`) with OVERWRITE / SCENE playback."""
    p = Path(pc2_path)
    m = cloth.modifiers.get(CACHE_MOD_NAME)
    if m is None:
        m = cloth.modifiers.new(CACHE_MOD_NAME, "MESH_CACHE")
    m.cache_format = "PC2"
    if bpy.data.filepath:
        try:
            m.filepath = bpy.path.relpath(str(p.resolve())).replace("\\", "/")
        except Exception:
            m.filepath = str(p.resolve()).replace("\\", "/")
    else:
        m.filepath = str(p.resolve()).replace("\\", "/")
    m.deform_mode = "OVERWRITE"
    m.play_mode = "SCENE"
    m.frame_start = float(frame_start)
    m.frame_scale = 1.0
    m.show_viewport = True
    m.show_render = True
    if move_to_end:
        idx = cloth.modifiers.find(m.name)
        if idx >= 0 and idx < len(cloth.modifiers) - 1:
            try:
                cloth.modifiers.move(idx, len(cloth.modifiers) - 1)
            except Exception:
                pass
    return m


def detach_cache_modifier(cloth):
    for nm in (CACHE_MOD_NAME, NEDO_CACHE_MOD):
        m = cloth.modifiers.get(nm)
        if m is not None:
            try:
                cloth.modifiers.remove(m)
            except Exception:
                pass


def set_cache_playback_mode(cloth, enabled):
    """When enabled: mute non-cache modifiers (cached positions already include pose).

    When disabled: restore saved non-cache modifier flags so pure armature/shrinkwrap resumes.
    """
    cache = cloth.modifiers.get(CACHE_MOD_NAME)
    if enabled:
        if "cv_pre_cache_mods" not in cloth:
            cloth["cv_pre_cache_mods"] = {
                m.name: [bool(m.show_viewport), bool(m.show_render)]
                for m in cloth.modifiers if m.name != CACHE_MOD_NAME
            }
        saved = cloth.get("cv_pre_cache_mods", {})
        for m in cloth.modifiers:
            if m.name != CACHE_MOD_NAME:
                m.show_viewport = False
                m.show_render = False
        if cache is not None:
            cache.show_viewport = True
            cache.show_render = True
    else:
        saved = cloth.get("cv_pre_cache_mods", {})
        for m in cloth.modifiers:
            if m.name == CACHE_MOD_NAME:
                m.show_viewport = False
                m.show_render = False
            elif m.name in saved:
                sv, sr = saved[m.name]
                m.show_viewport = bool(sv)
                m.show_render = bool(sr)
        if "cv_pre_cache_mods" in cloth:
            del cloth["cv_pre_cache_mods"]
        if saved:
            pass
        else:
            # fallback restore armature if no snapshot was stored
            for m in cloth.modifiers:
                if m.type == "ARMATURE":
                    m.show_viewport = True
                    m.show_render = True


def _clear_nedo_internal_mods(cloth):
    for m in list(cloth.modifiers):
        if m.name in _NEDO_TEMP_MODS or m.name.startswith("NeDO_"):
            if m.name != CACHE_MOD_NAME:
                try:
                    cloth.modifiers.remove(m)
                except Exception:
                    pass


def measure_frame(scene, cloth, collider, frame, edges_rest, penetration_mm=1.5):
    """Measure non-adjacent geometric triangle self-intersection, exact collider penetration, edge stretch.

    `collider` may be a single Object or a list of Objects (body + props). Stretch reports both
    raw max_stretch and max_stretch_main (edges with rest length >= 2 mm) plus p95/p99/p999.
    """
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    c_bvh, c_verts, c_tris = _bvh_from_eval(cloth, dg)
    cols = list(collider) if isinstance(collider, (list, tuple)) else [collider]
    pairs = c_bvh.overlap(c_bvh)
    self_pairs = set()
    for a, b in pairs:
        if a >= b:
            continue
        if set(c_tris[a]) & set(c_tris[b]):
            continue
        self_pairs.add((a, b))
    geoms = _collider_geoms(cols, dg)
    pts_np = np.array([tuple(p) for p in c_verts], dtype=np.float64)
    _, depth_arr = exact_inside_mask_and_depth(pts_np, geoms, penetration_mm=penetration_mm)
    inside = int((depth_arr > 0).sum())
    max_depth = float(depth_arr.max()) if inside else 0.0

    mw_scale = sum(cloth.matrix_world.to_scale()) / 3.0
    ratios = []
    max_stretch = 0.0
    max_main = 0.0
    for i, j, rl in edges_rest:
        if rl < 1e-6:
            continue
        r = ((c_verts[i] - c_verts[j]).length / mw_scale) / rl
        ratios.append(r)
        if r > max_stretch:
            max_stretch = r
        if rl >= 0.002 and r > max_main:
            max_main = r
    if ratios:
        p95, p99, p999 = float(np.percentile(ratios, 95)), float(np.percentile(ratios, 99)), float(np.percentile(ratios, 99.9))
    else:
        p95, p99, p999 = 0.0, 0.0, 0.0
    return {"frame": frame, "self_pairs": len(self_pairs), "inside": inside,
            "max_penetration_mm": round(max_depth * 1000, 2), "max_stretch": round(max_stretch, 3),
            "max_stretch_main": round(max_main, 3), "stretch_p95": round(p95, 3), "stretch_p99": round(p99, 3),
            "stretch_p999": round(p999, 3)}


def _summarize_frame_rows(rows):
    return {
        "sampled_frames": [r["frame"] for r in rows],
        "max_self_pairs": max(r["self_pairs"] for r in rows),
        "sum_self_pairs": sum(r["self_pairs"] for r in rows),
        "max_inside": max(r["inside"] for r in rows),
        "max_penetration_mm": max(r["max_penetration_mm"] for r in rows),
        "max_stretch": max(r["max_stretch"] for r in rows),
        "max_stretch_main": max(r.get("max_stretch_main", r["max_stretch"]) for r in rows),
        "stretch_p95": max(r.get("stretch_p95", 0) for r in rows),
        "stretch_p99": max(r.get("stretch_p99", 0) for r in rows),
        "stretch_p999": max(r.get("stretch_p999", 0) for r in rows),
    }


def evaluate_frames(scene, cloth, collider, start, end, edges_rest, sample=None):
    frames = list(range(start, end + 1)) if sample is None else sample
    rows = [measure_frame(scene, cloth, collider, f, edges_rest) for f in frames]
    s = _summarize_frame_rows(rows)
    s.pop("sampled_frames", None)
    s["frames"] = rows
    return s


def _measure_pc2_playback(scene, cloth, collider, start, end, edges_rest, sample_count=12):
    """Measure metrics on actual MESH_CACHE playback state (cache modifier active, armature muted)."""
    frames = list(range(start, end + 1))
    if sample_count and len(frames) > sample_count:
        idxs = sorted({round(i * (len(frames) - 1) / (sample_count - 1)) for i in range(sample_count)})
        frames = [frames[i] for i in idxs]
    rows = [measure_frame(scene, cloth, collider, f, edges_rest) for f in frames]
    s = _summarize_frame_rows(rows)
    s["frames"] = rows
    return s


def _posed_local_for_rest(scene, cloth, rest_co, frame):
    cloth.data.vertices.foreach_set("co", np.asarray(rest_co, dtype=np.float32).ravel())
    cloth.data.update()
    scene.frame_set(frame)
    return _posed_local_eval(cloth)


def _posed_local_eval(obj):
    """Evaluated object-local vertex coordinates (call with desired modifier flags)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(dg)
    em = eo.to_mesh()
    n = len(em.vertices)
    buf = np.empty(n * 3, dtype=np.float32)
    em.vertices.foreach_get("co", buf)
    eo.to_mesh_clear()
    return buf.reshape(-1, 3)


def compute_collision_cleared_pose(scene, cloth, colliders, offset=0.003, max_push=0.012):
    """Compute collision-free posed positions and matching pre-Armature rest positions at current frame.

    Only moves cloth vertices that lie inside a collider or closer than `offset` to its surface.
    Returns (posed_local_cleared, rest_local_cleared).
    """
    nv = len(cloth.data.vertices)
    rest_co = np.empty(nv * 3, dtype=np.float32)
    cloth.data.vertices.foreach_get("co", rest_co)
    rest_co = rest_co.reshape(nv, 3).copy()

    posed_local = _posed_local_eval(cloth)
    mw = np.array(cloth.matrix_world, dtype=np.float64)
    posed_world = posed_local @ mw[:3, :3].T + mw[:3, 3]
    b_bvh = _combined_bvh(colliders, bpy.context.evaluated_depsgraph_get())
    delta_world = np.zeros_like(posed_world)
    n_touch = 0
    for i in range(nv):
        p = posed_world[i]
        loc, nor, idx, dist = b_bvh.find_nearest(Vector(p))
        if loc is None:
            continue
        signed = (Vector(p) - loc).dot(nor)
        if signed < offset:
            push = max(offset - signed, 0.0)
            push = min(push, max_push)
            dp = nor * push
            # keep tangential position unchanged: target point along normal
            target = loc + nor * (max(signed + push, offset))
            dp_vec = Vector(target) - Vector(p)
            if dp_vec.length > max_push:
                dp_vec = dp_vec.normalized() * max_push
            delta_world[i] = (dp_vec.x, dp_vec.y, dp_vec.z)
            n_touch += 1
    posed_local_cleared = posed_local + delta_world @ np.linalg.inv(mw[:3, :3]).T

    # Exact per-vertex Jacobian J_i: d(posed_local) / d(rest_local) for linear blend / dual-quaternion skinning
    J = np.empty((nv, 3, 3), dtype=np.float64)
    eps = 0.01
    for axis in range(3):
        cloth.data.vertices.foreach_set("co", rest_co.ravel())
        arr_mod = rest_co.copy()
        arr_mod[:, axis] += eps
        cloth.data.vertices.foreach_set("co", arr_mod.ravel())
        cloth.data.update()
        p_shift = _posed_local_eval(cloth)
        J[:, :, axis] = (p_shift - posed_local) / eps
    cloth.data.vertices.foreach_set("co", rest_co.ravel())
    cloth.data.update()

    rest_local_cleared = rest_co.copy()
    moved_idx = np.nonzero(np.linalg.norm(delta_world, axis=1) > 1e-6)[0]
    if len(moved_idx):
        dlp = delta_world[moved_idx] @ np.linalg.inv(mw[:3, :3]).T  # desired posed local delta (world->local linear)
        # Wait: posed_local delta maps from rest_local via J; compute exact posed local delta first
        posed_local_clear_real = posed_local_cleared[moved_idx]
        dlp = posed_local_clear_real - posed_local[moved_idx]
        J_sub = J[moved_idx]
        det = np.linalg.det(J_sub)
        sing = np.abs(det) < 1e-10
        if sing.any():
            J_sub[sing] = np.eye(3)[None, :, :] * 1e-5
        drl = np.linalg.solve(J_sub, dlp[..., None])[..., 0]
        rest_local_cleared[moved_idx] = rest_co[moved_idx] + drl.astype(np.float32)
    return posed_local_cleared.astype(np.float32), rest_local_cleared.astype(np.float32), n_touch


def _sample_pose_basis(arm_obj, action, frame, prev_q=None):
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = action
    slots = list(getattr(action, "slots", []))
    if slots:
        arm_obj.animation_data.action_slot = slots[0]
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()
    out = {}
    for pb in arm_obj.pose.bones:
        loc, q, scl = pb.matrix_basis.decompose()
        q.normalize()
        if prev_q is not None and pb.name in prev_q and q.dot(prev_q[pb.name]) < 0:
            q.negate()
        if prev_q is not None:
            prev_q[pb.name] = q.copy()
        out[pb.name] = (loc.copy(), q.copy(), scl.copy())
    return out


def build_preroll_timeline(scene, arm_obj, action, start, end, preroll_frames=20, settle_frames=10, idle_action=None):
    """Build a temporary armature action on frames [1 .. hold_end + (end-start+1)]:

    1..preroll_frames: smoothstep blend from idle pose to target pose at `start`;
    preroll_frames+1..hold_end: static hold (gravity drape & self-collision settle);
    hold_end+1..: exact original action sampled at frames start..end.

    Returns dict with action, sim_start, sim_end, out_start, out_end, restore info.
    """
    prev_action = arm_obj.animation_data.action if arm_obj.animation_data else None
    prev_slot = getattr(arm_obj.animation_data, "action_slot", None) if arm_obj.animation_data else None
    prev_f0, prev_f1 = scene.frame_start, scene.frame_end
    prev_rot_modes = {pb.name: pb.rotation_mode for pb in arm_obj.pose.bones}
    prev_basis = {pb.name: pb.matrix_basis.copy() for pb in arm_obj.pose.bones}

    if idle_action is None:
        aname = action.name if action else ""
        if aname.startswith("Tifa_"):
            idle_action = bpy.data.actions.get("Tifa_idle")
        elif aname.startswith("Marie_"):
            idle_action = bpy.data.actions.get("Marie_idle")
        else:
            idle_action = bpy.data.actions.get("idle")
    if idle_action is None:
        idle_action = action

    prev_q = {}
    f_idle0 = max(1, int(round(idle_action.frame_range[0]))) if idle_action else start
    idle_basis = _sample_pose_basis(arm_obj, idle_action, f_idle0, prev_q) if idle_action else {}
    act_basis = {}
    for f in range(start, end + 1):
        act_basis[f] = _sample_pose_basis(arm_obj, action, f, prev_q)
    tgt0 = act_basis[start]

    preroll_frames = max(0, int(preroll_frames))
    settle_frames = max(0, int(settle_frames))
    hold_end = preroll_frames + settle_frames
    expected = end - start + 1
    sim_start = 1
    out_start = hold_end + 1
    sim_end = hold_end + expected

    tmp_act = bpy.data.actions.new("CV_Preroll_tmp")
    tmp_act.use_fake_user = False
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = tmp_act
    if hasattr(tmp_act, "slots"):
        slot = tmp_act.slots.new(id_type="OBJECT", name=arm_obj.name)
        arm_obj.animation_data.action_slot = slot

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    prev_key_q = {}

    def _apply_and_key(basis_map, f):
        for pb in arm_obj.pose.bones:
            if pb.name not in basis_map:
                continue
            loc, q, scl = basis_map[pb.name]
            q = q.copy()
            q.normalize()
            if pb.name in prev_key_q and q.dot(prev_key_q[pb.name]) < 0:
                q.negate()
            prev_key_q[pb.name] = q.copy()
            pb.location = loc
            pb.rotation_quaternion = q
            pb.scale = scl
            pb.keyframe_insert(data_path="location", frame=f, group=pb.name)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=pb.name)

    from mathutils import Quaternion
    for f in range(sim_start, preroll_frames + 1):
        u = f / float(max(preroll_frames, 1))
        a = u * u * (3.0 - 2.0 * u)  # smoothstep ease-in/out
        bm = {}
        for name, (l0, q0, s0) in idle_basis.items():
            if name not in tgt0:
                continue
            l1, q1, s1 = tgt0[name]
            if q0.dot(q1) < 0:
                q1 = Quaternion((-q1.w, -q1.x, -q1.y, -q1.z))
            q = q0.slerp(q1, a)
            q.normalize()
            loc = l0.lerp(l1, a)
            scl = s0.lerp(s1, a)
            bm[name] = (loc, q, scl)
        _apply_and_key(bm, f)
    for f in range(preroll_frames + 1, hold_end + 1):
        _apply_and_key(tgt0, f)
    for f_act in range(start, end + 1):
        _apply_and_key(act_basis[f_act], hold_end + (f_act - start) + 1)

    try:
        for layer in tmp_act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"
    except Exception:
        pass

    scene.frame_start = sim_start
    scene.frame_end = sim_end
    scene.frame_set(sim_start)
    bpy.context.view_layer.update()

    info = {
        "action": tmp_act, "sim_start": sim_start, "sim_end": sim_end,
        "out_start": out_start, "out_end": sim_end,
        "prev_action": prev_action, "prev_slot": prev_slot,
        "prev_f0": prev_f0, "prev_f1": prev_f1,
        "prev_rot_modes": prev_rot_modes, "prev_basis": prev_basis,
    }
    return info


def restore_preroll_timeline(scene, arm_obj, info):
    if info is None or arm_obj is None:
        return
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = info["prev_action"]
    if info.get("prev_slot") is not None:
        arm_obj.animation_data.action_slot = info["prev_slot"]
    for pb in arm_obj.pose.bones:
        if pb.name in info["prev_rot_modes"]:
            pb.rotation_mode = info["prev_rot_modes"][pb.name]
        if pb.name in info["prev_basis"]:
            pb.matrix_basis = info["prev_basis"][pb.name]
    scene.frame_start = info["prev_f0"]
    scene.frame_end = info["prev_f1"]
    act = info.get("action")
    if act is not None and act.name in bpy.data.actions:
        bpy.data.actions.remove(act)
    bpy.context.view_layer.update()


def _quality_gate_check(m, stretch_p95_gate, max_p99_gate, stretch_p999_gate, max_self_gate, max_pen_mm_gate):
    vals = [m.get("stretch_p95"), m.get("stretch_p99"), m.get("stretch_p999")]
    if any(v is None or not math.isfinite(v) for v in vals):
        return False, "non-finite stretch quantiles"
    if vals[0] > stretch_p95_gate:
        return False, f"p95={vals[0]}>{stretch_p95_gate}"
    if vals[1] > max_p99_gate:
        return False, f"p99={vals[1]}>{max_p99_gate}"
    if vals[2] > stretch_p999_gate:
        return False, f"p999={vals[2]}>{stretch_p999_gate}"
    if m.get("max_self_pairs", 0) > max_self_gate:
        return False, f"self_pairs={m.get('max_self_pairs')}>{max_self_gate}"
    if m.get("max_penetration_mm", 0) > max_pen_mm_gate:
        return False, f"pen_mm={m.get('max_penetration_mm')}>{max_pen_mm_gate}"
    return True, "ok"


def _quality_score(m):
    """Lower is better; strongly penalizes self-intersection & penetration (visible artifacts) + stretch.

    Transparent heuristic so a legacy fallback with thousands of self-overlaps never displaces a
    clean-self-collision NeDO result merely for slightly smoother mean stretch.
    """
    return (
        m.get("max_self_pairs", 0) * 5.0
        + m.get("max_inside", 0) * 4.0
        + m.get("max_penetration_mm", 0) * 2.0
        + max(0.0, m.get("stretch_p95", 0) - 1.5) * 400.0
        + max(0.0, m.get("stretch_p999", 0) - 10.0) * 20.0
    )


def bake_to_pc2(scene, cloth, colliders, start, end, out_pc2, pin_group="Support",
                quality="BALANCED", cloth_preset="COTTON", preserve_rest_angles=True,
                body_friction=0.45, self_friction=0.30, legacy_bending=1.0, legacy_mass=0.25,
                metrics_samples=12, allow_nedo=True, max_stretch_gate=5.0, max_p99_gate=9.0,
                stretch_p95_gate=2.5, stretch_p999_gate=18.0, max_self_gate=150, max_pen_mm_gate=30.0,
                body_contact_radius=0.004, cloth_contact_radius=0.002, clear_offset=0.0,
                query_radius=0.012, edge_ke=None, density=None, preroll_frames=0, settle_frames=12,
                joint_body_dat=False, pin_mode="HARD", attachment_stiffness=None,
                gradient_clip=None, damping_rate=None, body_contact_stiffness=None, cloth_contact_stiffness=None,
                nedo_time_budget=75.0, initial_fit_mode="none", progress=None):
    """Bake [start..end] of cloth's current action to `out_pc2` (NeDO primary, legacy Cloth fallback).

    Initial condition: non-interpenetrating smooth fit at target pose (`inside` verified by solid-angle test).
    Pre-roll: optional `preroll_frames` transition (0 default -> no standing-to-lying sweep) + `settle_frames`
    hold at target pose on positive sim frames [1..sim_end], then slice sim samples corresponding to
    [start..end] and write uniform .pc2 with frame_start=start for MESH_CACHE playback.

    Both backends are evaluated on identical metrics; if preferred NeDO fails gate, legacy runs and is
    accepted if it passes gate or beats NeDO's score; if neither passes gate, best candidate is kept with
    explicit `quality_gate_passed=False` and `selection_note` (never hides raw metrics).
    """
    colliders = [c for c in colliders if c is not None]
    if not colliders:
        raise ValueError("At least one collider is required")
    main_collider = colliders[0]
    out_pc2 = Path(out_pc2)
    out_pc2.parent.mkdir(parents=True, exist_ok=True)
    tmp_cache_dir = out_pc2.parent / f"_nedo_tmp_{int(time.time() * 1000)}"
    tmp_cache_dir.mkdir(parents=True, exist_ok=True)
    nedo_keep_pc2 = tmp_cache_dir / "_nedo_candidate_keep.pc2"

    nv = len(cloth.data.vertices)
    rest_co = np.empty(nv * 3, dtype=np.float32)
    cloth.data.vertices.foreach_get("co", rest_co)
    rest_co = rest_co.reshape(nv, 3).copy()
    edges_rest = _edge_lengths_from_coords(rest_co, list(cloth.data.edges))

    orig_mods = {m.name: (m.show_viewport, m.show_render) for m in cloth.modifiers if m.name != CACHE_MOD_NAME}
    orig_names = list(orig_mods.keys())
    roles_before = {o.name: o.nedo_obj.role for o in scene.objects if o.type == "MESH" and hasattr(o, "nedo_obj")}
    col_vis_before = {c.name: (c.hide_viewport, [col.hide_viewport for col in c.users_collection]) for c in colliders}

    detach_cache_modifier(cloth)
    _clear_nedo_internal_mods(cloth)
    cloth["cv_pre_cache_mods"] = {name: [sv, sr] for name, (sv, sr) in orig_mods.items()}

    def _prepare_colliders_for_viewport():
        for c in colliders:
            c.hide_viewport = False
            for col in c.users_collection:
                try:
                    col.hide_viewport = False
                except Exception:
                    pass
            try:
                c.hide_set(False)
            except Exception:
                pass

    def _prep_support_group_binary():
        if pin_group not in cloth.vertex_groups:
            raise ValueError(f"Pin group '{pin_group}' missing on {cloth.name}")
        vg = cloth.vertex_groups[pin_group]
        n_pin = 0
        for v in cloth.data.vertices:
            w = next((g.weight for g in v.groups if g.group == vg.index), 0.0)
            if w >= 0.5:
                vg.add([v.index], 1.0, "REPLACE")
                n_pin += 1
        if n_pin < 3:
            raise ValueError(f"Pin group '{pin_group}' has too few anchors ({n_pin})")
        return n_pin

    # pin_bone rigid assignment for Support vertices (restored in finally)
    arm_obj = next((m.object for m in cloth.modifiers if m.type == "ARMATURE" and m.object is not None), None)
    pin_bone = None
    saved_pin_vgroups = {}
    pin_indices_list = []
    vg_support = cloth.vertex_groups.get(pin_group)
    result_pin_bone = None
    if vg_support is not None and arm_obj is not None:
        bone_names_set = {b.name for b in arm_obj.data.bones}
        gsum = {}
        for v in cloth.data.vertices:
            w_sup = next((g.weight for g in v.groups if g.group == vg_support.index), 0.0)
            if w_sup >= 0.5:
                pin_indices_list.append(v.index)
                saved_pin_vgroups[v.index] = [(g.group, float(g.weight)) for g in v.groups if g.group != vg_support.index]
                for gi, w in saved_pin_vgroups[v.index]:
                    gn = cloth.vertex_groups[gi].name if gi < len(cloth.vertex_groups) else ""
                    if gn in bone_names_set:
                        gsum[gn] = gsum.get(gn, 0.0) + w
        pin_bone = max(gsum.items(), key=lambda kv: kv[1])[0] if gsum else "hips"
        if pin_bone not in bone_names_set:
            pin_bone = arm_obj.data.bones[0].name
        vg_pin = cloth.vertex_groups.get(pin_bone) or cloth.vertex_groups.new(name=pin_bone)
        bone_vg_indices = {g.index for g in cloth.vertex_groups if g.name != pin_group}
        for vi in pin_indices_list:
            for gi in list(bone_vg_indices):
                cloth.vertex_groups[gi].remove([vi])
        vg_pin.add(pin_indices_list, 1.0, "REPLACE")
        vg_support.add(pin_indices_list, 1.0, "REPLACE")
        result_pin_bone = pin_bone

    result = {"preferred": "NEDO", "used": None, "fallback_reason": None, "pin_bone": result_pin_bone}
    t_start_all = time.perf_counter()
    preroll_info = None
    preroll_restored = [False]

    def _restore_preroll():
        if preroll_info is not None and not preroll_restored[0]:
            restore_preroll_timeline(scene, arm_obj, preroll_info)
            preroll_restored[0] = True

    pin_proxy = None
    arm_vis_before = None

    try:
        _prep_support_group_binary()
        _prepare_colliders_for_viewport()
        cloth.hide_viewport = False
        for col in cloth.users_collection:
            col.hide_viewport = False
        try:
            cloth.hide_set(False)
        except Exception:
            pass

        if arm_obj is not None:
            arm_vis_before = (arm_obj.hide_viewport, [c.hide_viewport for c in arm_obj.users_collection],
                              arm_obj.hide_get() if hasattr(arm_obj, "hide_get") else False)
            arm_obj.hide_viewport = False
            try:
                arm_obj.hide_set(False)
            except Exception:
                pass
            for c in arm_obj.users_collection:
                c.hide_viewport = False

        expected_frames = end - start + 1
        # Baseline metrics on pure armature + original non-sim modifiers
        for m in cloth.modifiers:
            if m.name in orig_mods:
                m.show_viewport = orig_mods[m.name][0]
        scene.frame_start = start
        scene.frame_end = end
        bpy.context.view_layer.update()
        b_frames = list(range(start, end + 1))
        if len(b_frames) > 6:
            b_frames = [b_frames[i] for i in sorted({round(i * (len(b_frames) - 1) / 5) for i in range(6)})]
        b_rows = [measure_frame(scene, cloth, colliders, f, edges_rest) for f in b_frames]
        baseline_metrics = _summarize_frame_rows(b_rows)
        baseline_metrics.pop("sampled_frames", None)
        result["baseline_metrics"] = baseline_metrics

        cur_action = arm_obj.animation_data.action if (arm_obj is not None and arm_obj.animation_data) else None
        sim_start, sim_end, out_start = start, end, start
        if cur_action is not None and (preroll_frames > 0 or settle_frames > 0):
            preroll_info = build_preroll_timeline(scene, arm_obj, cur_action, start, end,
                                                 preroll_frames=preroll_frames, settle_frames=settle_frames)
            sim_start, sim_end, out_start = preroll_info["sim_start"], preroll_info["sim_end"], preroll_info["out_start"]
            out_offset = out_start - sim_start
        else:
            out_offset = 0
        sim_total_frames = sim_end - sim_start + 1
        scene.frame_start, scene.frame_end = sim_start, sim_end

        # Initial positions at sim_start (default: clean pure-armature mesh with self_pairs=0)
        cloth.data.vertices.foreach_set("co", rest_co.ravel())
        cloth.data.update()
        for m in cloth.modifiers:
            m.show_viewport = (m.type == "ARMATURE")
        scene.frame_set(sim_start)
        bpy.context.view_layer.update()
        if initial_fit_mode == "fit":
            init_posed_local, init_rest_local, fit_stats = fit_initial_nonpenetrating(
                scene, cloth, colliders, pin_group=pin_group, margin=max(0.0035, float(body_contact_radius) + 0.0005), iters=6)
        else:
            init_posed_local = _posed_local_eval(cloth).astype(np.float32)
            init_rest_local = rest_co.copy()
            fit_stats = {"mode": "pure_armature_start"}
        result["initial_fit"] = fit_stats
        print("INITIAL FIT", fit_stats, flush=True)

        candidates = []

        # ---------------- NeDO candidate ----------------
        if allow_nedo and nedo_available():
            try:
                cloth.data.vertices.foreach_set("co", np.asarray(init_posed_local, dtype=np.float32).ravel())
                cloth.data.update()
                for m in cloth.modifiers:
                    m.show_viewport = False
                for c in colliders:
                    c.nedo_obj.role = "COLLIDER"
                    c.hide_viewport = False

                if pin_bone and arm_obj is not None:
                    cloth.data.vertices.foreach_set("co", rest_co.ravel())
                    cloth.data.update()
                    pin_proxy = make_rigid_pin_proxy(scene, cloth, arm_obj, pin_bone)
                    # align proxy initial evaluated local positions to fit initial pin positions
                    pidx_arr = np.array(pin_indices_list, dtype=np.int64)
                    align_proxy_to_initial_local(pin_proxy, arm_obj, pin_bone, init_posed_local[pidx_arr], pidx_arr, sim_start)

                cloth.data.vertices.foreach_set("co", np.asarray(init_posed_local, dtype=np.float32).ravel())
                cloth.data.update()

                setup_nedo(scene, cloth, main_collider, pin_group=pin_group, cache_dir=tmp_cache_dir, quality=quality)
                cloth.nedo_obj.pin_mode = pin_mode
                if attachment_stiffness is not None and hasattr(cloth.nedo_obj, "attachment_stiffness"):
                    cloth.nedo_obj.attachment_stiffness = float(attachment_stiffness)
                if pin_proxy is not None:
                    cloth.nedo_obj.pin_target_object = pin_proxy
                op = cloth.nedo_obj
                op.cloth_preset = cloth_preset
                if edge_ke is not None and hasattr(op, "edge_ke"):
                    op.edge_ke = float(edge_ke)
                if density is not None and hasattr(op, "density"):
                    op.density = float(density)
                op.preserve_rest_angles = bool(preserve_rest_angles)
                op.friction = float(body_friction)
                op.cloth_friction = float(self_friction)
                ns = scene.nedo_scene
                ns.sync_timeline = False
                ns.enable_self_collision = True
                ns.enable_dat = True
                ns.enable_joint_body_dat = bool(joint_body_dat)
                ns.body_contact_radius = float(body_contact_radius)
                ns.cloth_contact_radius = float(cloth_contact_radius)
                ns.query_radius = max(float(query_radius), float(cloth_contact_radius) * 2.0, 0.002)
                if gradient_clip is not None:
                    ns.gradient_clip = float(gradient_clip)
                if damping_rate is not None:
                    ns.damping_rate = float(damping_rate)
                if body_contact_stiffness is not None:
                    ns.body_contact_stiffness = float(body_contact_stiffness)
                if cloth_contact_stiffness is not None:
                    ns.cloth_contact_stiffness = float(cloth_contact_stiffness)
                ns.cache_dir = str(tmp_cache_dir)

                # Time-budget guard around session.step_bake_frame (raises -> bake_timeline cleans up & rethrows)
                mod_nedo = _nedo()
                sess = mod_nedo.bridge.get_session()
                orig_step = sess.step_bake_frame
                deadline = time.perf_counter() + float(nedo_time_budget)
                ne_do_ref = [0]

                def _guarded_step(context, bake_ctx, frame):
                    if time.perf_counter() > deadline:
                        raise TimeoutError(f"NeDO exceeded time budget {nedo_time_budget:.0f}s at sim frame {frame}")
                    ne_do_ref[0] += 1
                    return orig_step(context, bake_ctx, frame)

                sess.step_bake_frame = _guarded_step
                try:
                    b = bake_nedo(scene, [cloth], sim_start, sim_end, cache_dir=tmp_cache_dir)
                finally:
                    sess.step_bake_frame = orig_step

                if b["frames"] != sim_total_frames:
                    raise RuntimeError(f"NeDO baked {b['frames']} of {sim_total_frames} frames")
                pc2_files = [pf for pf in tmp_cache_dir.glob("*.pc2") if pf.name != "_nedo_candidate_keep.pc2"]
                valid = []
                for pf in pc2_files:
                    try:
                        meta = read_pc2_header(pf)
                        if meta["num_points"] == nv and meta["num_samples"] == sim_total_frames:
                            valid.append(pf)
                    except Exception:
                        pass
                if not valid:
                    raise RuntimeError(f"NeDO produced no valid .pc2 (found {len(pc2_files)} files)")

                _, raw_arr = read_pc2(valid[0])
                sliced = np.ascontiguousarray(raw_arr[out_offset:out_offset + expected_frames], dtype="<f4")
                if sliced.shape != (expected_frames, nv, 3) or not np.isfinite(sliced).all():
                    raise RuntimeError(f"Invalid sliced NeDO cache shape {sliced.shape}")
                write_pc2(nedo_keep_pc2, sliced, float(start))

                # measure candidate on clean MESH_CACHE playback
                cloth.data.vertices.foreach_set("co", rest_co.ravel())
                cloth.data.update()
                detach_cache_modifier(cloth)
                _clear_nedo_internal_mods(cloth)
                _restore_preroll()
                scene.frame_start, scene.frame_end = start, end
                attach_cache_modifier(cloth, nedo_keep_pc2, start)
                set_cache_playback_mode(cloth, True)
                metrics = _measure_pc2_playback(scene, cloth, colliders, start, end, edges_rest, metrics_samples)
                eff_self_gate = max(int(max_self_gate), int(float(baseline_metrics.get("max_self_pairs", 0)) * 1.2))
                result["self_gate_used"] = eff_self_gate
                ok, reason = _quality_gate_check(metrics, stretch_p95_gate, max_p99_gate, stretch_p999_gate, eff_self_gate, max_pen_mm_gate)
                candidates.append({
                    "used": "NEDO", "metrics": metrics, "seconds": b["seconds"],
                    "ok": ok, "reason": reason, "path": nedo_keep_pc2, "b": b, "sliced": sliced,
                })
                detach_cache_modifier(cloth)
                set_cache_playback_mode(cloth, False)
            except Exception as e:
                import traceback
                nedo_error = f"{type(e).__name__}: {e}"
                result["fallback_reason"] = nedo_error
                print("NEDO FAILED -> fallback to Cloth:", nedo_error, flush=True)
                traceback.print_exc()
            finally:
                cloth.data.vertices.foreach_set("co", rest_co.ravel())
                cloth.data.update()
                detach_cache_modifier(cloth)
                _clear_nedo_internal_mods(cloth)
                try:
                    mod = _nedo()
                    mod.bridge.get_session().reset(scene, restore_meshes=False)
                except Exception:
                    pass
                for c in colliders:
                    cm = c.modifiers.get(LEGACY_COLLISION_MOD)
                    if cm is not None:
                        c.modifiers.remove(cm)
                _restore_preroll()
                scene.frame_start, scene.frame_end = start, end
        else:
            result["fallback_reason"] = "nedo_sim unavailable" if (not allow_nedo or not nedo_available()) else "not attempted"

        # Decide whether legacy needed: run if no passing NeDO candidate
        need_legacy = not (candidates and candidates[0]["ok"])
        if need_legacy:
            if pin_proxy is not None:
                pin_proxy.hide_viewport = True
                pin_proxy.hide_render = True
                try:
                    pin_proxy.hide_set(True)
                except Exception:
                    pass
            # ensure preroll active if exists (restore_preroll may have restored original action)
            if preroll_info is not None and preroll_restored[0]:
                preroll_restored[0] = False
                cur_act_now = arm_obj.animation_data.action if arm_obj and arm_obj.animation_data else None
                # rebuild fresh preroll action on armature
                base_act = cur_action if cur_action is not None else cur_act_now
                preroll_info = build_preroll_timeline(scene, arm_obj, base_act, start, end,
                                                     preroll_frames=preroll_frames, settle_frames=settle_frames)
                sim_start, sim_end, out_start = preroll_info["sim_start"], preroll_info["sim_end"], preroll_info["out_start"]

            cloth.data.vertices.foreach_set("co", np.asarray(init_rest_local, dtype=np.float32).ravel())
            cloth.data.update()
            for m in cloth.modifiers:
                m.show_viewport = (m.type == "ARMATURE")
            _prepare_colliders_for_viewport()
            for c in colliders:
                if c.modifiers.get(LEGACY_COLLISION_MOD) is None:
                    cm = c.modifiers.new(LEGACY_COLLISION_MOD, "COLLISION")
                else:
                    cm = c.modifiers[LEGACY_COLLISION_MOD]
                cs = c.collision
                cs.use = True
                cs.thickness_outer = max(0.003, float(body_contact_radius))
                cs.thickness_inner = 0.015
                cs.cloth_friction = max(1.0, float(body_friction) * 10.0)

            t0 = time.perf_counter()
            cm = setup_legacy(scene, cloth, main_collider, pin_group=pin_group, start=sim_start, end=sim_end)
            s = cm.settings
            s.quality = 8
            s.mass = float(legacy_mass)
            s.bending_stiffness = float(legacy_bending)
            s.tension_stiffness = 20.0
            s.compression_stiffness = 20.0
            s.shear_stiffness = 8.0
            cm.collision_settings.distance_min = max(0.003, float(body_contact_radius) * 0.8)
            cm.collision_settings.self_distance_min = max(0.0015, float(cloth_contact_radius))
            cm.collision_settings.self_friction = 3.0
            cm.collision_settings.friction = max(1.0, float(body_friction) * 10.0)
            cm.collision_settings.use_self_collision = True
            bake_legacy(scene, [cloth], sim_start, sim_end)

            frames_arr = np.empty((expected_frames, nv, 3), dtype=np.float32)
            for fi, f in enumerate(range(out_start, sim_end + 1)):
                scene.frame_set(f)
                bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()
                eo = cloth.evaluated_get(dg)
                em = eo.to_mesh()
                if len(em.vertices) != nv:
                    em_n = len(em.vertices)
                    eo.to_mesh_clear()
                    raise RuntimeError(f"Legacy evaluated vertex count {em_n} != {nv}")
                buf = np.empty(nv * 3, dtype=np.float32)
                em.vertices.foreach_get("co", buf)
                eo.to_mesh_clear()
                frames_arr[fi] = buf.reshape(nv, 3)
            write_pc2(out_pc2, frames_arr, float(start))
            secs = time.perf_counter() - t0

            cm = cloth.modifiers.get(LEGACY_CLOTH_MOD)
            if cm:
                pc = cm.point_cache
                if pc is not None and pc.is_baked:
                    with bpy.context.temp_override(scene=scene):
                        try:
                            bpy.ops.ptcache.free_bake({"point_cache": pc})
                        except Exception:
                            pass
                cloth.modifiers.remove(cm)
            for c in colliders:
                ccm = c.modifiers.get(LEGACY_COLLISION_MOD)
                if ccm is not None:
                    c.modifiers.remove(ccm)
            cloth.data.vertices.foreach_set("co", rest_co.ravel())
            cloth.data.update()
            _restore_preroll()
            scene.frame_start, scene.frame_end = start, end
            attach_cache_modifier(cloth, out_pc2, start)
            set_cache_playback_mode(cloth, True)
            metrics_l = _measure_pc2_playback(scene, cloth, colliders, start, end, edges_rest, metrics_samples)
            eff_self_gate_l = max(int(max_self_gate), int(float(baseline_metrics.get("max_self_pairs", 0)) * 1.2))
            result["self_gate_used"] = eff_self_gate_l
            ok_l, reason_l = _quality_gate_check(metrics_l, stretch_p95_gate, max_p99_gate, stretch_p999_gate, eff_self_gate_l, max_pen_mm_gate)
            candidates.append({
                "used": "CLOTH", "metrics": metrics_l, "seconds": round(secs, 3),
                "ok": ok_l, "reason": reason_l, "path": out_pc2, "sliced": frames_arr,
            })
            detach_cache_modifier(cloth)
            set_cache_playback_mode(cloth, False)

        # Select candidate honestly
        ok_cands = [c for c in candidates if c["ok"]]
        if ok_cands:
            # prefer NeDO if passing, else passing legacy
            chosen = next((c for c in ok_cands if c["used"] == "NEDO"), ok_cands[0])
            result["quality_gate_passed"] = True
            result["selection_note"] = "passed_quality_gate"
        else:
            chosen = min(candidates, key=lambda c: _quality_score(c["metrics"]))
            result["quality_gate_passed"] = False
            others = ", ".join(f"{c['used']}(score {_quality_score(c['metrics']):.0f}, {c['reason']})" for c in candidates if c is not chosen)
            result["selection_note"] = f"below_gate_kept_{chosen['used']} (score {_quality_score(chosen['metrics']):.0f}, {chosen['reason']}; others: {others})"
            print("QUALITY GATE NOTICE:", result["selection_note"], flush=True)

        if chosen["path"].resolve() != out_pc2.resolve():
            shutil.copy2(str(chosen["path"]), str(out_pc2))

        result.update({
            "backend": chosen["used"], "used": chosen["used"],
            "frames": expected_frames, "seconds": chosen["seconds"],
            "total_seconds": round(time.perf_counter() - t_start_all, 3),
            "pc2": str(out_pc2), "pc2_bytes": out_pc2.stat().st_size,
            "point_count": nv, "quality": quality, "cloth_preset": cloth_preset,
            "preserve_rest_angles": bool(preserve_rest_angles),
            "pin_count": len(pin_indices_list), "start": start, "end": end, "fps": scene.render.fps,
            "nedo_failed_metrics": (next(( {k: v for k, v in c["metrics"].items() if k != "frames"} for c in candidates if c["used"] == "NEDO" and not c["ok"]), None)),
        })
        attach_cache_modifier(cloth, out_pc2, start)
        set_cache_playback_mode(cloth, True)
        final_metrics = _measure_pc2_playback(scene, cloth, colliders, start, end, edges_rest, metrics_samples)
        result["metrics"] = final_metrics
        return result
    finally:
        if pin_proxy is not None:
            pm_data = pin_proxy.data
            bpy.data.objects.remove(pin_proxy, do_unlink=True)
            if pm_data is not None and pm_data.users == 0:
                bpy.data.meshes.remove(pm_data)
            pin_proxy = None
        _restore_preroll()
        # restore pin vertex weights
        if saved_pin_vgroups:
            vg_sup_now = cloth.vertex_groups.get(pin_group)
            sup_idx = vg_sup_now.index if vg_sup_now is not None else -1
            for v in cloth.data.vertices:
                if v.index in saved_pin_vgroups:
                    for g in list(v.groups):
                        if g.group != sup_idx:
                            try:
                                cloth.vertex_groups[g.group].remove([v.index])
                            except Exception:
                                pass
            for vi, pairs in saved_pin_vgroups.items():
                for gi, w in pairs:
                    if gi < len(cloth.vertex_groups) and w > 0:
                        try:
                            cloth.vertex_groups[gi].add([vi], w, "REPLACE")
                        except Exception:
                            pass

        for m in list(cloth.modifiers):
            if m.name != CACHE_MOD_NAME and (m.name not in orig_names or m.name in _NEDO_TEMP_MODS or m.name == LEGACY_CLOTH_MOD):
                cloth.modifiers.remove(m)
        if len(cloth.data.vertices) == nv:
            cloth.data.vertices.foreach_set("co", rest_co.ravel())
            cloth.data.update()
        for c in colliders:
            ccm = c.modifiers.get(LEGACY_COLLISION_MOD)
            if ccm is not None:
                c.modifiers.remove(ccm)
            if hasattr(c, "nedo_obj"):
                c.nedo_obj.role = roles_before.get(c.name, "NONE")
            if c.name in col_vis_before:
                hv, col_hv = col_vis_before[c.name]
                c.hide_viewport = hv
                for col, hv_col in zip(c.users_collection, col_hv):
                    try:
                        col.hide_viewport = hv_col
                    except Exception:
                        pass
        for name, role in roles_before.items():
            o = scene.objects.get(name)
            if o is not None and hasattr(o, "nedo_obj") and o.nedo_obj.role != role:
                try:
                    o.nedo_obj.role = role
                except Exception:
                    pass
        try:
            cloth.nedo_obj.role = roles_before.get(cloth.name, "NONE")
            cloth.nedo_obj.pin_target_object = None
        except Exception:
            pass
        if hasattr(scene, "nedo_scene"):
            scene.nedo_scene.sync_timeline = False
        try:
            mod = _nedo()
            mod.bridge.get_session().reset(scene, restore_meshes=False)
        except Exception:
            pass
        shutil.rmtree(tmp_cache_dir, ignore_errors=True)
        if arm_obj is not None and arm_vis_before is not None:
            hv_arm, col_hv_list, hset_arm = arm_vis_before
            for c, hv_c in zip(arm_obj.users_collection, col_hv_list):
                c.hide_viewport = hv_c
            arm_obj.hide_viewport = hv_arm
            try:
                arm_obj.hide_set(hset_arm)
            except Exception:
                pass

        for m in cloth.modifiers:
            if m.name != CACHE_MOD_NAME:
                if m.name in orig_mods:
                    sv, sr = orig_mods[m.name]
                    m.show_viewport = sv
                    m.show_render = sr
                elif m.type in ("CLOTH", "SHRINKWRAP", "NODES", "SUBSURF", "SMOOTH"):
                    m.show_viewport = False
                    m.show_render = False
                elif m.type == "ARMATURE":
                    m.show_viewport = True
                    m.show_render = True
        scene.frame_start, scene.frame_end = start, end
        if cloth.modifiers.get(CACHE_MOD_NAME) is not None:
            cloth["cv_pre_cache_mods"] = {m.name: [orig_mods.get(m.name, (True, True))[0], orig_mods.get(m.name, (True, True))[1]]
                                          for m in cloth.modifiers if m.name != CACHE_MOD_NAME}
            set_cache_playback_mode(cloth, True)


def bake_with_fallback(scene, cloth, collider, start, end, cache_dir, pin_group="Support"):
    """Try NeDO first; if unavailable or the bake fails/incomplete, fall back to legacy Blender Cloth."""
    edges_rest = rest_edge_lengths(cloth)
    result = {"preferred": "NEDO", "used": None, "fallback_reason": None}
    if nedo_available():
        try:
            setup_nedo(scene, cloth, collider, pin_group=pin_group, cache_dir=cache_dir)
            b = bake_nedo(scene, [cloth], start, end, cache_dir=cache_dir)
            if b["frames"] != end - start + 1:
                raise RuntimeError(f"NeDO baked {b['frames']} of {end - start + 1} frames")
            result.update(b)
            result["metrics"] = evaluate_frames(scene, cloth, collider, start, end, edges_rest)
            result["used"] = "NEDO"
            return result
        except Exception as e:
            result["fallback_reason"] = f"{type(e).__name__}: {e}"
            clear_nedo(scene, [cloth], collider)
    else:
        result["fallback_reason"] = "nedo_sim extension not enabled"
    setup_legacy(scene, cloth, collider, pin_group=pin_group, start=start, end=end)
    b = bake_legacy(scene, [cloth], start, end)
    result.update(b)
    result["metrics"] = evaluate_frames(scene, cloth, collider, start, end, edges_rest)
    result["used"] = "CLOTH"
    return result
