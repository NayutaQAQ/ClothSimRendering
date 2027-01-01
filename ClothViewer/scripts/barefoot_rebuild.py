"""Bare-foot surface reconstruction from sandal-cut skin patches (local study / offline render).

Method (screened Poisson surface reconstruction, open3d + Blender 5.x + numpy):
  1. Bake current armature/IK pose into a static mesh via depsgraph.
  2. Gather all visible "腿" skin geometry around the ankles: the 5 cut foot patches per side
     plus the lower shin pieces (covers every strap-cut gap between foot, ankle and shin);
     nail islands are kept aside as decorative overlays.
  3. Sample oriented points (positions + smooth normals) using Phong tessellation of the source
     triangles so the coarse source facets are smoothly interpolated. Run Screened Poisson
     reconstruction per side -> watertight smooth foot that bridges every sandal-strap slit
     while keeping the five separate toes.
  4. Light volume-preserving Taubin smoothing (marching-cube stair noise), clip at cuff_top, then
     weighted Laplacian fairing concentrated near the original patch boundary curves (former slits
     leave faint Poisson grooves) with a mild global component; blend the cuff band onto the
     analytic leg cross-section r(theta, z) fitted to the original shin and finish flush at the
     rim with exact horizontal ray hits.
  5. Transfer skin colour: nearest-point projection onto the original skin triangles with
     barycentric UV interpolation pushed toward each triangle interior (avoids dark AO/shadow
     texels painted along cut edges), bilinear texture lookup, sRGB->linear conversion, replace
     the narrow band near former slits by nearest clean interior skin colour and gently smooth.
  6. Nails: original nail islands projected +0.35mm along the new surface normal, keeping their
     original UVs / material.
  7. Remove old foot patches, nails and hidden sandals from the character mesh; bisect the old
     legs cleanly at join_z (new cuff overlaps flush above it).

Note on Blender image pixels: `Image.pixels` rows are bottom-up (row index = int(v * (H-1))),
whereas PIL rows are top-down (row index = int((1 - v) * (H-1))). This module uses Blender
`pixels` order consistently.
"""
import glob
import math
import os
import sys

import numpy as np
import bpy
import bmesh
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree

TAUBIN_ITERS = 12
PHONG_ALPHA = 0.75
SAMPLE_DS = 0.0007
POISSON_DEPTH = 10
COLOR_SMOOTH_ITERS = 12
SOURCE_TOP_Z = 0.32
# Weighted fairing near former strap slits: gaps leave light Poisson grooves; relax locally
FIX_BASE_WEIGHT = 0.35
FIX_ITERS = 40
FIX_LAMBDA = 0.55
FIX_FULL_D = 0.0012
FIX_ZERO_D = 0.0060


# ----------------------------------------------------------------------------- open3d loader
def _load_open3d(verbose=False):
    try:
        import open3d as o3d
        return o3d
    except Exception:
        pass
    cands = []
    la = os.environ.get("LOCALAPPDATA")
    if la:
        cands += sorted(glob.glob(os.path.join(la, "Programs", "Python", "Python3*", "Lib", "site-packages")), reverse=True)
    for p in cands:
        if p and os.path.isdir(p) and p not in sys.path:
            sys.path.append(p)
    try:
        import open3d as o3d
        return o3d
    except Exception as exc:
        raise RuntimeError(
            "barefoot_rebuild requires open3d (pip install open3d): %s" % exc
        )


# ----------------------------------------------------------------------------- numeric helpers
def _material_components_bmesh(bm, mi):
    bm.faces.ensure_lookup_table()
    visited = set()
    comps = []
    for f in bm.faces:
        if f.material_index != mi or f.index in visited:
            continue
        stack = [f]
        vis = {f.index}
        fl = []
        while stack:
            cf = stack.pop()
            fl.append(cf)
            for ed in cf.edges:
                for lf in ed.link_faces:
                    if lf.material_index == mi and lf.index not in vis:
                        vis.add(lf.index)
                        stack.append(lf)
        visited |= vis
        comps.append(fl)
    return comps


def _bilinear_tex(tex_arr, uv, W, H):
    u = uv[:, 0] % 1.0
    v = uv[:, 1] % 1.0
    x = u * (W - 1)
    y = v * (H - 1)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, W - 1)
    y1 = np.minimum(y0 + 1, H - 1)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    c00 = tex_arr[y0, x0, :3]
    c10 = tex_arr[y0, x1, :3]
    c01 = tex_arr[y1, x0, :3]
    c11 = tex_arr[y1, x1, :3]
    return (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy


def _taubin_np(V, F, iters=TAUBIN_ITERS, lam=0.5, mu=-0.53):
    V = np.asarray(V, dtype=np.float64).copy()
    if len(F) == 0:
        return V
    F = np.asarray(F, dtype=np.int64)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=len(V)).astype(np.float64)
    deg = np.maximum(deg, 1.0)
    src, dst = E[:, 0], E[:, 1]
    for _ in range(iters):
        for f in (lam, mu):
            for ci in range(3):
                acc = np.bincount(src, weights=V[dst, ci], minlength=len(V))
                V[:, ci] += f * (acc / deg - V[:, ci])
    return V


def _weighted_laplacian_np(V, F, weights, iters=FIX_ITERS, lam=FIX_LAMBDA):
    V = np.asarray(V, dtype=np.float64).copy()
    if len(F) == 0:
        return V
    F = np.asarray(F, dtype=np.int64)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=len(V)).astype(np.float64)
    deg = np.maximum(deg, 1.0)
    src, dst = E[:, 0], E[:, 1]
    w = np.asarray(weights, dtype=np.float64)
    for _ in range(iters):
        for ci in range(3):
            acc = np.bincount(src, weights=V[dst, ci], minlength=len(V))
            V[:, ci] += lam * w * (acc / deg - V[:, ci])
    return V


def _build_boundary_kd(boundary_pts):
    if boundary_pts is None or len(boundary_pts) == 0:
        return None
    kd = kdtree.KDTree(len(boundary_pts))
    for i, p in enumerate(boundary_pts):
        kd.insert((float(p[0]), float(p[1]), float(p[2])), i)
    kd.balance()
    return kd


def _boundary_dists(V, boundary_kd):
    n = len(V)
    d = np.full(n, 1.0, dtype=np.float64)
    if boundary_kd is None:
        return d
    for i in range(n):
        p = V[i]
        _co, _idx, dist = boundary_kd.find((float(p[0]), float(p[1]), float(p[2])))
        if dist is not None:
            d[i] = dist
    return d


def _boundary_relax_weights(V, boundary_kd):
    d = _boundary_dists(V, boundary_kd)
    bw = np.clip((FIX_ZERO_D - d) / (FIX_ZERO_D - FIX_FULL_D), 0.0, 1.0)
    return np.clip(FIX_BASE_WEIGHT + (1.0 - FIX_BASE_WEIGHT) * bw, 0.0, 1.0)


def _smooth_scalar_np(C, F, iters=COLOR_SMOOTH_ITERS, rate=0.5):
    C = np.asarray(C, dtype=np.float64).copy()
    F = np.asarray(F, dtype=np.int64)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=0)
    E = np.concatenate([E, E[:, ::-1]], axis=0)
    deg = np.bincount(E[:, 0], minlength=len(C)).astype(np.float64)
    deg = np.maximum(deg, 1.0)
    src, dst = E[:, 0], E[:, 1]
    for _ in range(iters):
        for ci in range(C.shape[1]):
            acc = np.bincount(src, weights=C[dst, ci], minlength=len(C))
            C[:, ci] += rate * (acc / deg - C[:, ci])
    return C


def _clip_below(V, F, zcut):
    """Clip triangle mesh to z <= zcut, preserving winding and sharing cut-edge vertices."""
    V = np.asarray(V, dtype=np.float64)
    F = np.asarray(F, dtype=np.int32)
    z = V[:, 2]
    below = z <= zcut
    fc = below[F]
    keep_mask = np.all(fc, axis=1)
    out_f = [tuple(int(x) for x in t) for t in F[keep_mask]]
    mix_mask = np.any(fc, axis=1) & ~keep_mask
    if not np.any(mix_mask):
        return V, np.array(out_f, dtype=np.int32)
    Vlist = V.tolist()
    edge_cache = {}

    def interp_pt(i, j):
        key = (i, j) if i < j else (j, i)
        if key in edge_cache:
            return edge_cache[key]
        zi, zj = z[i], z[j]
        t = (zcut - zi) / (zj - zi) if abs(zj - zi) > 1e-15 else 0.0
        t = min(max(t, 0.0), 1.0)
        p = V[i] + t * (V[j] - V[i])
        p[2] = zcut
        idx = len(Vlist)
        Vlist.append(p.tolist())
        edge_cache[key] = idx
        return idx

    for tri in F[mix_mask]:
        poly = []
        for k in range(3):
            i = int(tri[k])
            j = int(tri[(k + 1) % 3])
            in_i = bool(below[i])
            in_j = bool(below[j])
            if in_i:
                poly.append(i)
            if in_i != in_j:
                poly.append(interp_pt(i, j))
        for k in range(1, len(poly) - 1):
            out_f.append((poly[0], poly[k], poly[k + 1]))
    return np.array(Vlist, dtype=np.float64), np.array(out_f, dtype=np.int32)


def _basis(th, z):
    t = (np.asarray(z, dtype=np.float64) - 0.22) / 0.04
    cols = []
    for d in (0, 1, 2):
        zp = t ** d
        cols.append(zp)
        for k in range(1, 6):
            cols.append(zp * np.cos(k * th))
            cols.append(zp * np.sin(k * th))
    return np.column_stack(cols)


def _leg_axis_and_fit(all_leg_bvh, side):
    c0 = np.array([-0.089, 0.068]) if side < 0 else np.array([0.089, 0.068])
    hx, hy = [], []
    for th in np.linspace(-math.pi, math.pi, 72, endpoint=False):
        dx, dy = math.cos(th), math.sin(th)
        hit, _, _, _ = all_leg_bvh.ray_cast(
            Vector((c0[0] + dx * 0.07, c0[1] + dy * 0.07, 0.22)), Vector((-dx, -dy, 0.0)), 0.14)
        if hit is not None:
            hx.append(hit.x)
            hy.append(hit.y)
    c_leg = np.array([np.mean(hx), np.mean(hy)]) if hx else c0
    zs_fit = np.linspace(0.19, 0.27, 25)
    ths = np.linspace(-math.pi, math.pi, 360, endpoint=False)
    rows_th, rows_z, vals_r = [], [], []
    for zf in zs_fit:
        for th in ths:
            dx, dy = math.cos(th), math.sin(th)
            hit, _, _, _ = all_leg_bvh.ray_cast(
                Vector((c_leg[0] + dx * 0.08, c_leg[1] + dy * 0.08, float(zf))), Vector((-dx, -dy, 0.0)), 0.16)
            if hit is not None:
                rows_th.append(th)
                rows_z.append(zf)
                vals_r.append(math.hypot(hit.x - c_leg[0], hit.y - c_leg[1]))
    if len(rows_th) < 30:
        return c_leg, None
    th_a = np.array(rows_th)
    z_a = np.array(rows_z)
    r_a = np.array(vals_r)
    B = _basis(th_a, z_a)
    coef = np.linalg.lstsq(B, r_a, rcond=None)[0]
    for _ in range(4):
        res = np.abs(r_a - B @ coef)
        sc_r = max(float(np.median(res)), 0.00015)
        w = np.where(res < 2.5 * sc_r, 1.0, 0.02)
        coef = np.linalg.lstsq(B * w[:, None], r_a * w, rcond=None)[0]
    return c_leg, coef


def _conform_cuff(V, c_leg, coef, all_leg_bvh, cuff_top, z_cstart=0.195,
                  z_blend_start=0.185, z_blend_full=0.205):
    if coef is None:
        return V
    m = V[:, 2] >= z_blend_start
    if not np.any(m):
        return V
    idx = np.where(m)[0]
    P = V[idx]
    dx = P[:, 0] - c_leg[0]
    dy = P[:, 1] - c_leg[1]
    rl = np.hypot(dx, dy)
    ok = rl > 1e-9
    if not np.any(ok):
        return V
    rl_safe = np.maximum(rl, 1e-12)
    th = np.arctan2(dy, dx)
    ux = np.where(ok, dx / rl_safe, 0.0)
    uy = np.where(ok, dy / rl_safe, 0.0)
    B = _basis(th, P[:, 2])
    r_f = B @ coef
    t_off = np.clip((cuff_top - P[:, 2]) / (cuff_top - z_cstart), 0.0, 1.0)
    off_v = 0.00006 + 0.00019 * t_off
    rr = r_f + off_v
    pan = np.column_stack([c_leg[0] + rr * ux, c_leg[1] + rr * uy, P[:, 2]])
    w_top = np.clip((P[:, 2] - (cuff_top - 0.008)) / 0.008, 0.0, 1.0)
    for j in np.where(w_top > 0)[0]:
        z = float(P[j, 2])
        hit, _, _, _ = all_leg_bvh.ray_cast(
            Vector((c_leg[0] + ux[j] * 0.075, c_leg[1] + uy[j] * 0.075, z)),
            Vector((-ux[j], -uy[j], 0.0)), 0.15)
        if hit is not None:
            wt = float(w_top[j])
            off_ex = 0.00003 * (1 - wt) + 0.000002 * wt
            pex = np.array([hit.x + ux[j] * off_ex, hit.y + uy[j] * off_ex, z])
            pan[j] = pan[j] * (1 - wt) + pex * wt
    w_conf = np.clip((P[:, 2] - z_blend_start) / (z_blend_full - z_blend_start), 0.0, 1.0)
    w_conf = w_conf * w_conf * (3 - 2 * w_conf)
    V[idx] = V[idx] * (1 - w_conf[:, None]) + pan * w_conf[:, None]
    return V


# ----------------------------------------------------------------------------- skin appearance
def _read_skin_texture(src_mat):
    for n in src_mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            simg = n.image
            W_s, H_s = simg.size
            if W_s == 0 or H_s == 0:
                continue
            sp = np.empty(W_s * H_s * 4, dtype=np.float32)
            simg.pixels.foreach_get(sp)
            return sp.reshape(H_s, W_s, 4), (W_s, H_s)
    return None, None


def _skin_style(src_mat):
    nt = src_mat.node_tree
    p = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    rough, spec, emit = 0.62, 0.25, 0.13
    mul = np.ones(3, dtype=np.float64)
    if p is not None:
        rough = float(p.inputs["Roughness"].default_value)
        if "Specular IOR Level" in p.inputs:
            spec = float(p.inputs["Specular IOR Level"].default_value)
        if "Emission Strength" in p.inputs and not p.inputs["Emission Strength"].is_linked:
            emit = float(p.inputs["Emission Strength"].default_value)

        def trace(sock, depth=0):
            nonlocal mul
            if depth > 4 or not sock.is_linked:
                return
            n = sock.links[0].from_node
            if n.type == "MIX" and getattr(n, "blend_type", "") == "MULTIPLY" and n.data_type == "RGBA":
                ins = [n.inputs["A"], n.inputs["B"]]
                for x in ins:
                    if not x.is_linked:
                        try:
                            mul *= np.array(x.default_value[:3], dtype=np.float64)
                        except Exception:
                            pass
                for x in ins:
                    if x.is_linked:
                        trace(x, depth + 1)
            elif n.type == "TEX_IMAGE":
                return
            else:
                for x in n.inputs:
                    if x.is_linked:
                        trace(x, depth + 1)
                        break

        trace(p.inputs["Base Color"])
    return mul, rough, spec, emit


def _make_vertex_skin_material(src_mat):
    _mul, rough, spec, emit = _skin_style(src_mat)
    m = bpy.data.materials.new("FootPatchedSkin")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "FootSkinCol"
    attr.attribute_type = "GEOMETRY"
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def _sample_phong_cloud(P, Nrm, ds=SAMPLE_DS, alpha=PHONG_ALPHA, seed=7):
    rng = np.random.default_rng(seed)
    tri = P.reshape(-1, 3, 3)
    nrm = Nrm.reshape(-1, 3, 3)
    p0, p1, p2 = tri[:, 0], tri[:, 1], tri[:, 2]
    n0, n1, n2 = nrm[:, 0], nrm[:, 1], nrm[:, 2]
    area = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
    ks = np.maximum(1, np.rint(area / (ds * ds)).astype(np.int64))
    total = int(ks.sum())
    idx = np.repeat(np.arange(len(tri)), ks)
    r1 = np.sqrt(rng.random(total))
    r2 = rng.random(total)
    a = 1.0 - r1
    b = r1 * (1.0 - r2)
    c = r1 * r2
    p = a[:, None] * p0[idx] + b[:, None] * p1[idx] + c[:, None] * p2[idx]
    N0, N1, N2 = n0[idx], n1[idx], n2[idx]
    d0 = np.einsum("ij,ij->i", p - p0[idx], N0)[:, None]
    d1 = np.einsum("ij,ij->i", p - p1[idx], N1)[:, None]
    d2 = np.einsum("ij,ij->i", p - p2[idx], N2)[:, None]
    pstar = a[:, None] * (p - d0 * N0) + b[:, None] * (p - d1 * N1) + c[:, None] * (p - d2 * N2)
    pts = (1.0 - alpha) * p + alpha * pstar
    nn = a[:, None] * N0 + b[:, None] * N1 + c[:, None] * N2
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
    return pts, nn


def _sample_vertex_colors(V, F, src_p, src_uv, tex_arr, tex_wh, mul, boundary_dists=None):
    N = len(V)
    uv_out = np.zeros((N, 2), dtype=np.float64)
    if src_p is not None and len(src_p) >= 3:
        tri_pts = [tuple(p) for p in src_p]
        tris_idx = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(tri_pts) // 3)]
        bvh = BVHTree.FromPolygons(tri_pts, tris_idx, all_triangles=True, epsilon=0.0)
        for i in range(N):
            loc, nrm, idx, dist = bvh.find_nearest(Vector(V[i]), 0.06)
            if loc is None or idx is None:
                continue
            a = src_p[3 * idx]
            b = src_p[3 * idx + 1]
            c = src_p[3 * idx + 2]
            v0 = b - a
            v1 = c - a
            v2 = np.array(loc[:], dtype=np.float64) - a
            d00 = float(v0 @ v0)
            d01 = float(v0 @ v1)
            d11 = float(v1 @ v1)
            d20 = float(v2 @ v0)
            d21 = float(v2 @ v1)
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-16:
                w1 = w2 = 0.0
            else:
                w1 = (d11 * d20 - d01 * d21) / den
                w2 = (d00 * d21 - d01 * d20) / den
            w0 = 1.0 - w1 - w2
            w = np.maximum(np.array([w0, w1, w2], dtype=np.float64), 0.0)
            sw0 = float(w.sum())
            if sw0 > 1e-12:
                w /= sw0
            else:
                w = np.array([1.0, 1.0, 1.0]) / 3.0
            # Points close to a source-triangle edge (usually a strap-cut edge carrying painted
            # AO/shadow texels) are sampled deeper toward the triangle interior.
            min_w = float(w.min())
            t_near = min(max((0.32 - min_w) / 0.32, 0.0), 1.0)
            beta = 0.15 + 0.70 * t_near
            w = (1.0 - beta) * w + beta / 3.0
            uv_out[i] = w[0] * src_uv[3 * idx] + w[1] * src_uv[3 * idx + 1] + w[2] * src_uv[3 * idx + 2]
    if tex_arr is not None and tex_wh is not None:
        col = _bilinear_tex(tex_arr, uv_out, tex_wh[0], tex_wh[1])
        # Blender byte-image `pixels` are sRGB-encoded floats; vertex colours are scene-linear.
        col = np.where(col <= 0.04045, col / 12.92, ((col + 0.055) / 1.055) ** 2.4)
    else:
        col = np.tile(np.array([0.85, 0.60, 0.55], dtype=np.float64), (N, 1))
    col = col * mul[None, :]
    # Replace colour of the narrow band near former strap slits / seams by clean interior skin
    # colour sampled from the nearest unaffected vertex (removes painted AO lines along cuts).
    if boundary_dists is not None and len(F) > 0:
        mask = boundary_dists < 0.0038
        unmasked = np.where(~mask)[0]
        masked = np.where(mask)[0]
        if len(unmasked) > 0 and len(masked) > 0:
            kd = kdtree.KDTree(len(unmasked))
            for j, vi in enumerate(unmasked):
                kd.insert((float(V[vi, 0]), float(V[vi, 1]), float(V[vi, 2])), j)
            kd.balance()
            for vi in masked:
                _co, jj, _d = kd.find((float(V[vi, 0]), float(V[vi, 1]), float(V[vi, 2])))
                if jj is not None:
                    col[vi] = col[unmasked[jj]]
    if len(F) > 0:
        col = _smooth_scalar_np(col, F, iters=COLOR_SMOOTH_ITERS, rate=0.5)
    return np.clip(col, 0.0, 1.0)


# ----------------------------------------------------------------------------- main rebuild
def build_clean_foot(obj, hide_spec_path, join_z=0.205, cuff_top=None, verbose=True, **kwargs):
    if cuff_top is None:
        cuff_top = join_z + 0.032
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    src_mat = next(m for m in obj.data.materials if m and m.name == "腿")
    posed_me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    names_p = [m.name if m else "" for m in posed_me.materials]
    mi_p = names_p.index("腿")
    hide_slot_mis = {i for i, nm in enumerate(names_p) if nm.startswith("HIDE_ISL_T")}

    # Original texture pixels (row = v*(H-1) convention verified)
    tex_arr, tex_wh = _read_skin_texture(src_mat)
    mul, _rough, _spec, _emit = _skin_style(src_mat)

    # Component scan on 腿 material
    bm_p = bmesh.new()
    bm_p.from_mesh(posed_me)
    uvl_p = bm_p.loops.layers.uv.active
    foot_face_ids = set()
    nail_face_ids = set()
    nail_islands = []
    for fl in _material_components_bmesh(bm_p, mi_p):
        fc = len(fl)
        pts = np.array([[v.co.x, v.co.y, v.co.z] for f in fl for v in f.verts])
        c = pts.mean(0)
        zmin_c, zmax_c = pts[:, 2].min(), pts[:, 2].max()
        if fc <= 30 and zmax_c < 0.05 and zmin_c > 0.008:
            for f in fl:
                nail_face_ids.add(f.index)
            vcoords = {v.index: tuple(v.co) for v in {v for f in fl for v in f.verts}}
            isl_n = [[(lp.vert.index, tuple(lp[uvl_p].uv)) for lp in f.loops] for f in fl]
            nail_islands.append((vcoords, isl_n))
            continue
        if zmin_c < 0.045 and 0.05 < abs(c[0]) < 0.14 and zmax_c < 0.19:
            for f in fl:
                foot_face_ids.add(f.index)
    bm_p.free()
    if verbose:
        print(f"SKIN_SCAN foot_faces={len(foot_face_ids)} nail_islands={len(nail_islands)}", flush=True)

    # Per-side source triangles (positions, normals, UVs) from all visible 腿 skin near ankles
    uv_layer = posed_me.uv_layers.active.data if posed_me.uv_layers.active else None
    raw = {-1: {"p": [], "n": [], "uv": []}, 1: {"p": [], "n": [], "uv": []}}
    edge_count = {}
    for poly in posed_me.polygons:
        if poly.material_index != mi_p or poly.index in nail_face_ids:
            continue
        vids = list(poly.vertices)
        if max(posed_me.vertices[v].co.z for v in vids) >= SOURCE_TOP_Z:
            continue
        side = -1 if poly.center.x < 0 else 1
        pts = [np.array(posed_me.vertices[v].co[:], dtype=np.float64) for v in vids]
        nrms = []
        for v in vids:
            nv = np.array(posed_me.vertices[v].normal[:], dtype=np.float64)
            ln = float(np.linalg.norm(nv))
            nrms.append(nv / ln if ln > 1e-12 else np.array([0.0, 0.0, 1.0]))
        if uv_layer is not None:
            uvs = [np.array(uv_layer[li].uv[:], dtype=np.float64)
                   for li in range(poly.loop_start, poly.loop_start + poly.loop_total)]
        else:
            uvs = [np.zeros(2, dtype=np.float64) for _ in vids]
        d = raw[side]
        for k in range(1, len(vids) - 1):
            d["p"].extend([pts[0], pts[k], pts[k + 1]])
            d["n"].extend([nrms[0], nrms[k], nrms[k + 1]])
            d["uv"].extend([uvs[0], uvs[k], uvs[k + 1]])
        nv_ = len(vids)
        for k in range(nv_):
            a, b = vids[k], vids[(k + 1) % nv_]
            key = (a, b) if a < b else (b, a)
            edge_count[key] = edge_count.get(key, 0) + 1
    # Sample original skin patch boundary edges (former strap slits / seams) for local fairing
    boundary_pts = []
    for (a, b), cnt in edge_count.items():
        if cnt != 1:
            continue
        pa = np.array(posed_me.vertices[a].co[:], dtype=np.float64)
        pb = np.array(posed_me.vertices[b].co[:], dtype=np.float64)
        if min(pa[2], pb[2]) >= 0.27:
            continue
        seg_len = float(np.linalg.norm(pb - pa))
        kk = max(2, int(seg_len / 0.0003) + 1)
        for s in np.linspace(0.0, 1.0, kk):
            p = pa + (pb - pa) * s
            if p[2] < 0.27:
                boundary_pts.append(p)
    boundary_pts = np.array(boundary_pts, dtype=np.float64) if boundary_pts else None
    boundary_kd = _build_boundary_kd(boundary_pts)
    if verbose:
        print(f"SKIN_BOUNDARY samples={0 if boundary_pts is None else len(boundary_pts)}", flush=True)
    src = {}
    for side in (-1, 1):
        src[side] = {
            "p": np.array(raw[side]["p"], dtype=np.float64),
            "n": np.array(raw[side]["n"], dtype=np.float64),
            "uv": np.array(raw[side]["uv"], dtype=np.float64),
        }
        if verbose:
            print(f"SKIN_SRC side={side} tris={len(src[side]['p']) // 3}", flush=True)

    # Leg surface BVH for analytic cuff fit
    l_co, l_tris = [], []
    for poly in posed_me.polygons:
        if poly.material_index != mi_p:
            continue
        zc = poly.center.z
        if zc < 0.17 or zc > 0.33:
            continue
        vs = [posed_me.vertices[vi].co for vi in poly.vertices]
        for k in range(1, len(vs) - 1):
            b = len(l_co)
            l_co.extend([tuple(vs[0]), tuple(vs[k]), tuple(vs[k + 1])])
            l_tris.append((b, b + 1, b + 2))
    all_leg_bvh = BVHTree.FromPolygons(l_co, l_tris, all_triangles=True, epsilon=0.0)

    o3d = _load_open3d(verbose=verbose)

    all_V, all_F, all_C = [], [], []
    voff = 0
    for side in (-1, 1):
        P = src[side]["p"]
        Nrm = src[side]["n"]
        pts, nrms = _sample_phong_cloud(P, Nrm, ds=SAMPLE_DS, alpha=PHONG_ALPHA, seed=17 + side)
        if verbose:
            print(f"PHONG_CLOUD side={side} points={len(pts)}", flush=True)
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(pts)
        pcd.normals = o3d.utility.Vector3dVector(nrms)
        mesh, _dens = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
            pcd, depth=POISSON_DEPTH, width=0, scale=1.1, linear_fit=False)
        V = np.asarray(mesh.vertices, dtype=np.float64).copy()
        F = np.asarray(mesh.triangles, dtype=np.int32).copy()
        if verbose:
            print(f"POISSON side={side} verts={len(V)} faces={len(F)}", flush=True)
        V = _taubin_np(V, F, iters=TAUBIN_ITERS, lam=0.5, mu=-0.53)
        V, F = _clip_below(V, F, cuff_top)
        w_relax = _boundary_relax_weights(V, boundary_kd)
        V = _weighted_laplacian_np(V, F, w_relax, iters=FIX_ITERS, lam=FIX_LAMBDA)
        c_leg, coef = _leg_axis_and_fit(all_leg_bvh, side)
        V = _conform_cuff(V, c_leg, coef, all_leg_bvh, cuff_top)
        d_b_final = _boundary_dists(V, boundary_kd)
        col = _sample_vertex_colors(V, F, src[side]["p"], src[side]["uv"], tex_arr, tex_wh, mul,
                                    boundary_dists=d_b_final)
        if verbose:
            print(f"FOOT_SIDE side={side} final_verts={len(V)} final_faces={len(F)} "
                  f"color_mean={np.round(col.mean(0), 3).tolist()}", flush=True)
        all_V.append(V)
        all_F.append(F.astype(np.int64) + voff)
        all_C.append(col)
        voff += len(V)

    V_all = np.concatenate(all_V, axis=0)
    F_all = np.concatenate(all_F, axis=0).astype(np.int32)
    C_all = np.concatenate(all_C, axis=0)

    # Foot object with vertex-colour skin material
    foot_mat = _make_vertex_skin_material(src_mat)
    fme = bpy.data.meshes.new("FootPatchedClean")
    fme.from_pydata(V_all.tolist(), [], F_all.tolist())
    fme.update()
    fme.materials.append(foot_mat)
    for p in fme.polygons:
        p.use_smooth = True
    fme.update()
    cattr = fme.color_attributes.new(name="FootSkinCol", type="FLOAT_COLOR", domain="POINT")
    rgba = np.ones((len(V_all), 4), dtype=np.float32)
    rgba[:, :3] = C_all.astype(np.float32)
    cattr.data.foreach_set("color", rgba.ravel())
    fme.update()
    fobj = bpy.data.objects.new("FootPatchedClean", fme)
    sc.collection.objects.link(fobj)
    fobj.matrix_world = obj.matrix_world.copy()

    # Nails projected onto new surface (+0.35mm outward), original UVs / material copy
    foot_bvh = BVHTree.FromPolygons(
        [tuple(v) for v in V_all], [tuple(int(x) for x in f) for f in F_all], all_triangles=True)
    nail_me = bpy.data.meshes.new("FootNailsClean")
    bm_n = bmesh.new()
    uvl_n = bm_n.loops.layers.uv.new("UVMap")
    for vcoords, isl_n in nail_islands:
        ivmap = {}
        for orig_id, co3 in vcoords.items():
            loc, nrm, idx, dist = foot_bvh.find_nearest(Vector(co3), 0.03)
            q = (loc + nrm * 0.00035) if (loc is not None and nrm is not None) else Vector(co3)
            ivmap[orig_id] = bm_n.verts.new(q)
        for face_data in isl_n:
            try:
                nf = bm_n.faces.new([ivmap[fd[0]] for fd in face_data])
                nf.material_index = 0
                nf.smooth = True
                for lp, fd in zip(nf.loops, face_data):
                    lp[uvl_n].uv = fd[1]
            except ValueError:
                pass
    bm_n.to_mesh(nail_me)
    bm_n.free()
    nail_mat = src_mat.copy()
    nail_mat.name = "FootNailMat"
    nail_me.materials.append(nail_mat)
    for p in nail_me.polygons:
        p.use_smooth = True
    nail_obj = bpy.data.objects.new("FootNailsClean", nail_me)
    sc.collection.objects.link(nail_obj)
    nail_obj.matrix_world = obj.matrix_world.copy()

    # Replace main obj with posed static mesh: remove old foot patches, nails, hidden sandals; cut legs
    old_me = obj.data
    obj.data = posed_me
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    if obj.data.shape_keys:
        obj.shape_key_clear()
    bm_del = bmesh.new()
    bm_del.from_mesh(posed_me)
    bm_del.faces.ensure_lookup_table()
    del_faces = []
    for f in bm_del.faces:
        fi = f.index
        if fi in foot_face_ids or fi in nail_face_ids:
            del_faces.append(f)
        elif f.material_index in hide_slot_mis and f.calc_center_median().z < 0.35:
            del_faces.append(f)
    if del_faces:
        bmesh.ops.delete(bm_del, geom=del_faces, context="FACES")
    bm_del.faces.ensure_lookup_table()
    bm_del.edges.ensure_lookup_table()
    bm_del.verts.ensure_lookup_table()
    leg_fs = [f for f in bm_del.faces if f.material_index == mi_p]
    leg_geom = list(leg_fs) + list({e for f in leg_fs for e in f.edges}) + list({v for f in leg_fs for v in f.verts})
    bmesh.ops.bisect_plane(bm_del, geom=leg_geom, dist=1e-6, plane_co=(0, 0, join_z), plane_no=(0, 0, 1),
                           clear_outer=False, clear_inner=True)
    loose = [v for v in bm_del.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm_del, geom=loose, context="VERTS")
    bm_del.to_mesh(posed_me)
    bm_del.free()
    posed_me.update()
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)

    return [fobj, nail_obj]


# ----------------------------------------------------------------------------- uniform stocking target
def make_stocking_target(foot_obj, body_obj, join_z=0.205, voxel=0.0020, depth=7,
                         taubin_iters=32, body_top_z=0.95, verbose=True):
    """Build a uniform, smooth leg+foot target mesh for re-silk stocking generation.

    QEM COLLAPSE decimation on the high-resolution Poisson foot creates 23-41 mm long sliver
    edges across the ankle/instep. Under sheer dark stockings those chords show up as hard
    diagonal grooves even though the bare foot itself is smooth. Instead, uniformly resample
    the smooth bare foot (2 mm voxel down-sample -> Screened Poisson -> Taubin fairing) so
    every edge stays ~2-3 mm and follows the true surface, then join it with the original
    lower-leg skin. Vertex weights are transferred by the caller from the original rig mesh.
    """
    o3d = _load_open3d()
    me = foot_obj.data
    V0 = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    N0 = np.array([tuple(v.normal) for v in me.vertices], dtype=np.float64)
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(V0)
    pcd.normals = o3d.utility.Vector3dVector(N0)
    ds = pcd.voxel_down_sample(voxel_size=voxel)
    pm, _dens = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
        ds, depth=depth, width=0, scale=1.1, linear_fit=False)
    V = np.asarray(pm.vertices, dtype=np.float64)
    F = np.asarray(pm.triangles, dtype=np.int64)
    keep = V[:, 2] <= join_z + 0.002
    sel = np.where(keep[F].all(axis=1))[0]
    used = np.unique(F[sel])
    remap = np.full(len(V), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    V = V[used]
    F = remap[F[sel]]
    V = _taubin_np(V, F, iters=taubin_iters, lam=0.5, mu=-0.53)
    if verbose:
        print(f"STOCK_TARGET uniform_foot verts={len(V)} faces={len(F)} "
              f"voxel={voxel*1000:.1f}mm depth={depth} taubin={taubin_iters}", flush=True)

    fme = bpy.data.meshes.new("CV_StockingFootTmp")
    fme.from_pydata(V.tolist(), [], F.tolist())
    fme.update()
    for p in fme.polygons:
        p.use_smooth = True
    fobj = bpy.data.objects.new("CV_StockingFootTmp", fme)
    bpy.context.scene.collection.objects.link(fobj)
    fobj.matrix_world = foot_obj.matrix_world.copy()

    legs = body_obj.copy()
    legs.data = body_obj.data.copy()
    legs.name = "CV_StockingTarget"
    legs.data.name = "CV_StockingTarget"
    bpy.context.scene.collection.objects.link(legs)
    leg_mi = {i for i, m in enumerate(legs.data.materials) if m and m.name == "腿"}
    bm = bmesh.new()
    bm.from_mesh(legs.data)
    bm.faces.ensure_lookup_table()
    dels = [f for f in bm.faces
            if f.material_index not in leg_mi or f.calc_center_median().z > body_top_z]
    if dels:
        bmesh.ops.delete(bm, geom=dels, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()

    # Ensure both objects are selectable even when their source character is hidden
    for o in (legs, fobj):
        o.hide_viewport = False
        o.hide_render = False
        try:
            o.hide_set(False)
        except Exception:
            pass
    for o in bpy.data.objects:
        o.select_set(False)
    legs.select_set(True)
    fobj.select_set(True)
    bpy.context.view_layer.objects.active = legs
    bpy.ops.object.join()
    for m in list(legs.modifiers):
        legs.modifiers.remove(m)
    if verbose:
        print(f"STOCK_TARGET joined verts={len(legs.data.vertices)}", flush=True)
    return legs
