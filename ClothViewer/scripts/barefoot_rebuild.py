"""Bare-foot mesh reconstruction from sandal-cut skin patches (local study / offline render).

Algorithm (self-contained, Blender 5.x + numpy, no external model paths):
  1. Bake current armature/IK pose into a static mesh via depsgraph (removing modifiers later keeps pose exact).
  2. Sample positions and smooth interpolated vertex normals on the clean foot skin patches; place native
     Blender Metaball elements slightly INSIDE the skin (smooth Blinn fields sum across sandal-strap slits,
     fusing cut patches without hard cap-intersection creases). Add dense ankle bridge ball rings to fuse ankle.
  3. Closed-loop auto-calibration of metaball center inset depth: measures median normal offset to original
     skin and adjusts inset until surface offset converges (~0.15mm), so toes are not puffy and nails never sink.
  4. Closed-volume voxel polish (temporarily cap top -> voxel remesh -> Taubin smooth) to eliminate any local
     self-intersections/folded clefts at toe webbing while keeping smooth metaball volume.
  5. Horizontal cut top, fill tiny non-top pinholes, conform cuff band onto a smooth analytic leg cross-section
     surface r(theta, z) (Fourier k<=5 in theta x quadratic in z with IRLS outlier rejection) with positive outward
     offset blending flush (2 microns) at the top rim onto exact horizontal-ray leg intersections.
  6. Texture: Cycles Selected-to-Active DIFFUSE COLOR bake on STANDALONE single-material foot objects (so no
     other material texture on the character is ever touched), source = clean foot skin patches below join_z and
     all visible leg-material faces above join_z (no inner-wall/filter-hole gaps), pre-filled average skin background.
     Followed by local outlier / blue-halo texel repair via neighborhood box sums and diffusion.
  7. Original toenail islands (with original UVs and leg material) projected +0.5mm outward onto new foot surface.

Note on Blender image pixels: `Image.pixels` rows are bottom-up (row index = int(v * (H-1))), whereas PIL rows
are top-down (row index = int((1 - v) * (H-1))). This module uses Blender `pixels` order consistently.
"""
import math
import numpy as np
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree



def _taubin_bmesh(bm, weights, iters=15, lam=0.5, mu=-0.53):
    bm.verts.index_update(); bm.verts.ensure_lookup_table()
    n = len(bm.verts)
    ev = np.array([[e.verts[0].index, e.verts[1].index] for e in bm.edges if e.verts[0] != e.verts[1]], dtype=np.int32)
    if len(ev) == 0:
        return
    deg = np.bincount(ev.ravel(), minlength=n).astype(np.float64)
    deg_safe = np.where(deg > 0, deg, 1.0)
    warr = np.array(weights, dtype=np.float64)
    co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    for _ in range(iters):
        for f in (lam, mu):
            acc = np.zeros_like(co)
            np.add.at(acc, ev[:, 0], co[ev[:, 1]])
            np.add.at(acc, ev[:, 1], co[ev[:, 0]])
            step = (f * warr)[:, None] * (acc / deg_safe[:, None] - co)
            step[deg == 0] = 0
            co = co + step
    for i, v in enumerate(bm.verts):
        v.co = co[i]


def _material_components_bmesh(bm, mi):
    bm.faces.ensure_lookup_table()
    visited = set()
    comps = []
    for f in bm.faces:
        if f.material_index != mi or f.index in visited:
            continue
        stack = [f]; vis = {f.index}; fl = []
        while stack:
            cf = stack.pop(); fl.append(cf)
            for ed in cf.edges:
                for lf in ed.link_faces:
                    if lf.material_index == mi and lf.index not in vis:
                        vis.add(lf.index); stack.append(lf)
        visited |= vis
        comps.append(fl)
    return comps


def _bilinear_tex(tex_arr, uv, W, H):
    u = uv[:, 0] % 1.0
    v = uv[:, 1] % 1.0
    x = u * (W - 1)
    y = v * (H - 1)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, W - 1); y1 = np.minimum(y0 + 1, H - 1)
    fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    c00 = tex_arr[y0, x0, :3]; c10 = tex_arr[y0, x1, :3]
    c01 = tex_arr[y1, x0, :3]; c11 = tex_arr[y1, x1, :3]
    return (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy


def _make_baked_skin_material(src_mat, label="L"):
    bsize = 1024
    m = bpy.data.materials.new("FootSkinBaked")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    sbsdf = next((n for n in src_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    rough = 0.62; emit_s = 0.13; spec = 0.5
    if sbsdf:
        rough = float(sbsdf.inputs["Roughness"].default_value)
        if "Specular IOR Level" in sbsdf.inputs:
            spec = float(sbsdf.inputs["Specular IOR Level"].default_value)
        if not sbsdf.inputs["Emission Strength"].is_linked:
            emit_s = float(sbsdf.inputs["Emission Strength"].default_value)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = spec
    bsdf.inputs["Emission Strength"].default_value = emit_s
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.new(f"FootSkinBakedTex_{label}", width=bsize, height=bsize, alpha=False)
    img.colorspace_settings.name = "sRGB"
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    nt.nodes.active = tex
    tex.select = True
    return m


def _sample_points_normals(polys_co, polys_vn, ds=0.0032, seed=7):
    rng = np.random.default_rng(seed)
    pts, nrm = [], []
    for p3, vn3 in zip(polys_co, polys_vn):
        p0, p1, p2 = p3
        vn0, vn1, vn2 = vn3
        area = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0))
        k = max(1, int(round(area / (ds * ds))))
        r1 = np.sqrt(rng.random(k)); r2 = rng.random(k)
        a = 1 - r1; b = r1 * (1 - r2); c = r1 * r2
        pts.extend((a[i] * p0 + b[i] * p1 + c[i] * p2 for i in range(k)))
        nn = a[:, None] * np.array(vn0) + b[:, None] * np.array(vn1) + c[:, None] * np.array(vn2)
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
        nrm.extend(nn)
    return np.array(pts), np.array(nrm)


def build_clean_foot(obj, hide_spec_path, join_z=0.205, cuff_top=None, z_ankle_start=0.115,
                     verbose=True, **kwargs):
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
    src_tex_arr = None; src_tex_wh = None
    for n in src_mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            simg = n.image
            W_s, H_s = simg.size
            sp = np.empty(W_s * H_s * 4, dtype=np.float32)
            simg.pixels.foreach_get(sp)
            src_tex_arr = sp.reshape(H_s, W_s, 4)
            src_tex_wh = (W_s, H_s)
            break

    bm_p = bmesh.new(); bm_p.from_mesh(posed_me)
    uvl_p = bm_p.loops.layers.uv.active
    foot_patch_faces = set()
    nails_saved = []
    for fl in _material_components_bmesh(bm_p, mi_p):
        fc = len(fl)
        pts_c = np.array([[v.co.x, v.co.y, v.co.z] for f in fl for v in f.verts])
        c = pts_c.mean(0)
        zmin_c, zmax_c = pts_c[:, 2].min(), pts_c[:, 2].max()
        if fc <= 30 and zmax_c < 0.05 and zmin_c > 0.008:
            vcoords = {v.index: tuple(v.co) for v in {v for f in fl for v in f.verts}}
            isl_n = [[(lp.vert.index, tuple(lp[uvl_p].uv)) for lp in f.loops] for f in fl]
            nails_saved.append((vcoords, isl_n))
            continue
        if zmin_c < 0.045 and 0.05 < abs(c[0]) < 0.14 and zmax_c < 0.19:
            for f in fl:
                foot_patch_faces.add(f.index)
    bm_p.free()

    l_co, l_tris = [], []
    for poly in posed_me.polygons:
        if poly.material_index != mi_p:
            continue
        vs = [posed_me.vertices[vi].co for vi in poly.vertices]
        for k in range(1, len(vs) - 1):
            b = len(l_co)
            l_co.extend([tuple(vs[0]), tuple(vs[k]), tuple(vs[k + 1])])
            l_tris.append((b, b + 1, b + 2))
    all_leg_bvh = BVHTree.FromPolygons(l_co, l_tris, all_triangles=True, epsilon=0.0)

    # Leg outer faces for texture? Use ALL visible leg faces above join_z (no visibility-filter holes).
    # Clean leg reference BVH only above z=0.19 (for texture leg sampling if needed).
    leg_tex_pids = {p.index for p in posed_me.polygons
                    if p.material_index == mi_p and (join_z - 0.03) <= (sum(posed_me.vertices[v].co.z for v in p.vertices) / len(p.vertices)) <= (cuff_top + 0.08)}

    # Foot sample points with smooth vertex normals (per side)
    vnorm = {v.index: np.array(v.normal[:], dtype=np.float64) for v in posed_me.vertices}
    vco = {v.index: np.array(v.co[:], dtype=np.float64) for v in posed_me.vertices}
    tris_by_side = {(-1): [], (1): []}
    cal_pts, cal_nrm = [], []
    for fi in foot_patch_faces:
        poly = posed_me.polygons[fi]
        vids = list(poly.vertices)
        for k in range(1, len(vids) - 1):
            i0, i1, i2 = vids[0], vids[k], vids[k + 1]
            p0, p1, p2 = vco[i0], vco[i1], vco[i2]
            cx = (p0[0] + p1[0] + p2[0]) / 3.0
            cz = (p0[2] + p1[2] + p2[2]) / 3.0
            tri = ((p0, p1, p2), (vnorm[i0], vnorm[i1], vnorm[i2]))
            tris_by_side[-1 if cx < 0 else 1].append(tri)
            if cz < 0.10:
                cal_pts.append((p0 + p1 + p2) / 3.0)
                nrm_t = vnorm[i0] + vnorm[i1] + vnorm[i2]
                cal_nrm.append(nrm_t / max(np.linalg.norm(nrm_t), 1e-12))
    cal_pts = np.array(cal_pts); cal_nrm = np.array(cal_nrm)

    foot_samples = {}
    for side in (-1, 1):
        S, N = _sample_points_normals(*zip(*tris_by_side[side]), ds=0.0030, seed=11 + side)
        foot_samples[side] = (S[S[:, 2] < (z_ankle_start + 0.045)], N[S[:, 2] < (z_ankle_start + 0.045)])

    # Precompute ankle bridge ring parameters once per side
    c_leg_by_side = {-1: np.array([-0.089, 0.068]), 1: np.array([0.089, 0.068])}
    for side in (-1, 1):
        c0 = c_leg_by_side[side]
        hx, hy = [], []
        for th in np.linspace(-math.pi, math.pi, 72, endpoint=False):
            dx, dy = math.cos(th), math.sin(th)
            hit, _, _, _ = all_leg_bvh.ray_cast(Vector((c0[0] + dx * 0.07, c0[1] + dy * 0.07, 0.22)), Vector((-dx, -dy, 0.0)), 0.14)
            if hit is not None:
                hx.append(hit.x); hy.append(hit.y)
        if hx:
            c_leg_by_side[side] = np.array([np.mean(hx), np.mean(hy)])

    th_ring = np.linspace(-math.pi, math.pi, 40, endpoint=False)
    B_ring = np.column_stack([np.ones_like(th_ring), np.cos(th_ring), np.sin(th_ring), np.cos(2 * th_ring), np.sin(2 * th_ring)])
    z_ankle_balls_start = 0.098
    n_z_mb = int(round((cuff_top - z_ankle_balls_start) / 0.0040)) + 1
    zs_mb = np.linspace(z_ankle_balls_start, cuff_top, n_z_mb)

    ankle_params = {}
    for side in (-1, 1):
        c_leg = c_leg_by_side[side]
        r_leg_top = np.zeros(len(th_ring))
        for j, th in enumerate(th_ring):
            dx, dy = math.cos(th), math.sin(th)
            hit, _, _, _ = all_leg_bvh.ray_cast(Vector((c_leg[0] + dx * 0.07, c_leg[1] + dy * 0.07, 0.205)), Vector((-dx, -dy, 0.0)), 0.14)
            r_leg_top[j] = math.hypot(hit.x - c_leg[0], hit.y - c_leg[1]) if hit is not None else 0.024
        r_leg_smooth = B_ring @ np.linalg.lstsq(B_ring, r_leg_top, rcond=None)[0]

        S_all, _ = foot_samples[side]
        near_pts = S_all[(S_all[:, 2] > 0.09) & (S_all[:, 2] < 0.14)]
        c_bot = np.array([np.median(near_pts[:, 0]), np.median(near_pts[:, 1])]) if len(near_pts) else np.array([c_leg[0], c_leg[1] - 0.02])
        r_bot_est = np.zeros(len(th_ring))
        for j, th in enumerate(th_ring):
            dx, dy = math.cos(th), math.sin(th)
            vec = near_pts[:, :2] - c_bot if len(near_pts) else np.zeros((1, 2))
            proj = vec[:, 0] * dx + vec[:, 1] * dy
            perp = np.abs(-vec[:, 0] * dy + vec[:, 1] * dx)
            cand = proj[(perp < 0.006) & (proj > 0.008)]
            r_bot_est[j] = np.percentile(cand, 88) if len(cand) >= 2 else np.median(r_leg_smooth)
        r_bot_smooth = B_ring @ np.linalg.lstsq(B_ring, r_bot_est, rcond=None)[0]

        rings = []
        for z_k in zs_mb:
            t_k = max(0.0, min(1.0, (z_k - z_ankle_start) / (0.20 - z_ankle_start)))
            ts = t_k * t_k * (3 - 2 * t_k)
            c_k = (1 - ts) * c_bot + ts * c_leg
            rr_arr = (1 - ts) * r_bot_smooth + ts * r_leg_smooth
            rings.append((float(z_k), c_k, rr_arr))
        ankle_params[side] = rings

    R_BALL = 0.0078

    def eval_metaball(depth_in):
        mb_data = bpy.data.metaballs.new("FootMB_cal")
        mb_data.resolution = 0.00065
        mb_data.render_resolution = 0.0006
        mb_data.threshold = 0.6
        mb_obj = bpy.data.objects.new("FootMB_cal", mb_data)
        sc.collection.objects.link(mb_obj)
        mb_obj.matrix_world = obj.matrix_world.copy()
        for side in (-1, 1):
            S, N = foot_samples[side]
            for p, n in zip(S, N):
                el = mb_data.elements.new(type="BALL")
                el.radius = R_BALL
                el.stiffness = 2.0
                co = p - n * depth_in
                el.co = Vector((float(co[0]), float(co[1]), float(co[2])))
            for z_k, c_k, rr_arr in ankle_params[side]:
                for j, th in enumerate(th_ring):
                    rb_center = max(rr_arr[j] - depth_in, 0.004)
                    x = c_k[0] + rb_center * math.cos(th)
                    y = c_k[1] + rb_center * math.sin(th)
                    el = mb_data.elements.new(type="BALL")
                    el.radius = R_BALL
                    el.stiffness = 2.0
                    el.co = Vector((x, y, z_k))
        bpy.context.view_layer.update()
        dg_m = bpy.context.evaluated_depsgraph_get()
        me_out = bpy.data.meshes.new_from_object(mb_obj.evaluated_get(dg_m))
        bpy.data.objects.remove(mb_obj, do_unlink=True)
        bpy.data.metaballs.remove(mb_data)
        return me_out

    # Closed-loop calibration of inset depth so surface matches original foot skin normal offset ~ -0.15mm
    depth_in = 0.0045
    mb_mesh = None
    for it in range(3):
        me_try = eval_metaball(depth_in)
        bm_t = bmesh.new(); bm_t.from_mesh(me_try)
        bmesh.ops.triangulate(bm_t, faces=list(bm_t.faces))
        bmesh.ops.recalc_face_normals(bm_t, faces=list(bm_t.faces))
        bvh_t = BVHTree.FromBMesh(bm_t)
        errs = []
        # subsample reference points (stride to ~800)
        step_c = max(1, len(cal_pts) // 800)
        for s, n in zip(cal_pts[::step_c], cal_nrm[::step_c]):
            loc, _, _, _ = bvh_t.find_nearest(Vector(s), 0.012)
            if loc is not None:
                errs.append(float(np.dot(np.array(loc[:]) - s, n)))
        med_err = float(np.median(errs)) if errs else 0.0
        bm_t.free()
        if verbose:
            print(f"CAL ib={it} depth_in={depth_in*1000:.3f}mm median_offset={med_err*1000:.3f}mm mesh_v={len(me_try.vertices)}", flush=True)
        if mb_mesh is not None:
            bpy.data.meshes.remove(mb_mesh)
        mb_mesh = me_try
        # target offset = -0.12mm (surface ~0.12mm inside original skin so nails sit cleanly and toes not puffy)
        corr = med_err - (-0.00012)
        if abs(corr) < 0.00012 and it >= 1:
            break
        depth_in = max(0.002, min(0.008, depth_in + 0.85 * corr))

    bm_m = bmesh.new()
    bm_m.from_mesh(mb_mesh)
    bpy.data.meshes.remove(mb_mesh)
    bmesh.ops.triangulate(bm_m, faces=list(bm_m.faces))
    # Keep big components (>1500 verts) only (left & right foot, remove any stray tiny blobs)
    bm_m.verts.index_update(); bm_m.verts.ensure_lookup_table()
    nv = len(bm_m.verts)
    par = list(range(nv))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for f in bm_m.faces:
        vs = [v.index for v in f.verts]
        for x in vs[1:]:
            ra, rb = find(vs[0]), find(x)
            if ra != rb:
                par[ra] = rb
    groups = {}
    for i in range(nv):
        groups.setdefault(find(i), []).append(i)
    big_roots = sorted(groups, key=lambda r: -len(groups[r]))[:2]
    keep_ids = set(i for r in big_roots for i in groups[r])
    dels = [v for v in bm_m.verts if v.index not in keep_ids]
    if dels:
        bmesh.ops.delete(bm_m, geom=dels, context="VERTS")
    bm_m.verts.index_update(); bm_m.verts.ensure_lookup_table()

    # Polish smooth Taubin on foot below ankle conform band (volume preserving)
    ws = []
    for v in bm_m.verts:
        z = v.co.z
        if z <= 0.15:
            ws.append(0.32)
        elif z >= 0.18:
            ws.append(0.0)
        else:
            ws.append(0.32 * 0.5 * (1 + math.cos(math.pi * (z - 0.15) / 0.03)))
    _taubin_bmesh(bm_m, ws, iters=32, lam=0.45, mu=-0.48)

    # Voxel polish pass on CLOSED metaball volume: eliminates any self-intersections/folded slots at toe clefts.
    # Temporarily cap all boundary loops -> closed manifold -> voxel remesh at 0.8mm -> Taubin smooth.
    bedges_mb = [e for e in bm_m.edges if len(e.link_faces) == 1]
    if bedges_mb:
        bmesh.ops.holes_fill(bm_m, edges=bedges_mb, sides=0)
    bmesh.ops.triangulate(bm_m, faces=list(bm_m.faces))
    bmesh.ops.recalc_face_normals(bm_m, faces=list(bm_m.faces))
    bm_m.normal_update()
    me_tmp_mb = bpy.data.meshes.new("MB_VoxPolishSrc")
    bm_m.to_mesh(me_tmp_mb)
    bm_m.free()
    o_tmp_mb = bpy.data.objects.new("MB_VoxPolishSrc", me_tmp_mb)
    sc.collection.objects.link(o_tmp_mb)
    mod_vp = o_tmp_mb.modifiers.new("VoxP", "REMESH")
    mod_vp.mode = "VOXEL"
    mod_vp.voxel_size = 0.0010
    mod_vp.adaptivity = 0.0
    mod_vp.use_smooth_shade = True
    mod_vp.use_remove_disconnected = False
    bpy.context.view_layer.update()
    dg_v = bpy.context.evaluated_depsgraph_get()
    me_vox_p = bpy.data.meshes.new_from_object(o_tmp_mb.evaluated_get(dg_v))
    bpy.data.objects.remove(o_tmp_mb, do_unlink=True)
    bpy.data.meshes.remove(me_tmp_mb)

    bm_m = bmesh.new()
    bm_m.from_mesh(me_vox_p)
    bpy.data.meshes.remove(me_vox_p)
    bmesh.ops.triangulate(bm_m, faces=list(bm_m.faces))
    # keep 2 largest components
    bm_m.verts.index_update(); bm_m.verts.ensure_lookup_table()
    nv2 = len(bm_m.verts)
    par2 = list(range(nv2))
    def find2(a):
        while par2[a] != a:
            par2[a] = par2[par2[a]]; a = par2[a]
        return a
    for f in bm_m.faces:
        vs = [v.index for v in f.verts]
        for x in vs[1:]:
            ra, rb = find2(vs[0]), find2(x)
            if ra != rb:
                par2[ra] = rb
    groups2 = {}
    for i in range(nv2):
        groups2.setdefault(find2(i), []).append(i)
    roots2 = sorted(groups2, key=lambda r: -len(groups2[r]))[:2]
    keep2 = set(i for r in roots2 for i in groups2[r])
    dels2 = [v for v in bm_m.verts if v.index not in keep2]
    if dels2:
        bmesh.ops.delete(bm_m, geom=dels2, context="VERTS")
    bmesh.ops.recalc_face_normals(bm_m, faces=list(bm_m.faces))
    bm_m.normal_update()
    # Light Taubin polish to remove voxel stepping (volume preserving)
    ws_vp = [0.25 if v.co.z < 0.175 else 0.0 for v in bm_m.verts]
    _taubin_bmesh(bm_m, ws_vp, iters=14, lam=0.45, mu=-0.48)
    if verbose:
        print(f"VOXEL_POLISH verts={len(bm_m.verts)} faces={len(bm_m.faces)}", flush=True)

    # Cut top at cuff_top (clean single loop per foot)
    bmesh.ops.bisect_plane(bm_m, geom=list(bm_m.verts) + list(bm_m.edges) + list(bm_m.faces),
                           dist=1e-6, plane_co=(0, 0, cuff_top), plane_no=(0, 0, 1),
                           clear_outer=True, clear_inner=False)
    # NO remove_doubles after bisect; fill tiny non-top holes if any
    extra_b0 = [e for e in bm_m.edges if len(e.link_faces) == 1 and not all(abs(v.co.z - cuff_top) < 1e-4 for v in e.verts)]
    if extra_b0 and len(extra_b0) < 200:
        bmesh.ops.holes_fill(bm_m, edges=extra_b0, sides=0)
        bmesh.ops.triangulate(bm_m, faces=list(bm_m.faces))
    bmesh.ops.recalc_face_normals(bm_m, faces=list(bm_m.faces))
    bm_m.normal_update()

    # Fill any unexpected non-top boundary loops (tiny pinholes) so skin mesh has no holes
    extra_bedges = [e for e in bm_m.edges if len(e.link_faces) == 1 and not all(abs(v.co.z - cuff_top) < 1e-4 for v in e.verts)]
    if extra_bedges:
        bmesh.ops.holes_fill(bm_m, edges=extra_bedges, sides=0)
        bmesh.ops.triangulate(bm_m, faces=list(bm_m.faces))
        for f in bm_m.faces:
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm_m, faces=list(bm_m.faces))
    bm_m.normal_update()

    # Toe-region light smoothing to open narrow pinched crevices between big toe and 2nd toe
    ws_toe = []
    for v in bm_m.verts:
        if v.co.y < -0.032 and v.co.z < 0.055:
            ws_toe.append(0.38)
        else:
            ws_toe.append(0.0)
    _taubin_bmesh(bm_m, ws_toe, iters=24, lam=0.48, mu=-0.51)

    # Conform cuff via smooth analytic leg surface r(theta, z): Fourier k<=5 in theta x quadratic in z + IRLS.
    # Analytic function of theta avoids radial-ray vertex bunching and inner-wall ray artifacts.
    def _fit_leg_surf(c_leg_xy):
        zs_fit = np.linspace(0.19, 0.27, 25)
        rows_th, rows_z, vals_r = [], [], []
        ths = np.linspace(-math.pi, math.pi, 360, endpoint=False)
        for zf in zs_fit:
            for th in ths:
                dx, dy = math.cos(th), math.sin(th)
                hit, _, _, _ = all_leg_bvh.ray_cast(Vector((c_leg_xy[0] + dx * 0.08, c_leg_xy[1] + dy * 0.08, float(zf))), Vector((-dx, -dy, 0.0)), 0.16)
                if hit is not None:
                    rows_th.append(th); rows_z.append(zf)
                    vals_r.append(math.hypot(hit.x - c_leg_xy[0], hit.y - c_leg_xy[1]))
        th_a = np.array(rows_th); z_a = np.array(rows_z); r_a = np.array(vals_r)

        def basis(th_v, z_v):
            tzn = (z_v - 0.22) / 0.04
            cols = []
            for d in (0, 1, 2):
                zp = tzn ** d
                cols.append(zp)
                for k in range(1, 6):
                    cols.append(zp * np.cos(k * th_v))
                    cols.append(zp * np.sin(k * th_v))
            return np.column_stack(cols)

        B = basis(th_a, z_a)
        coef = np.linalg.lstsq(B, r_a, rcond=None)[0]
        for _ in range(4):
            res = np.abs(r_a - B @ coef)
            sc_r = max(float(np.median(res)), 0.00015)
            w = np.where(res < 2.5 * sc_r, 1.0, 0.02)
            coef = np.linalg.lstsq(B * w[:, None], r_a * w, rcond=None)[0]
        return lambda th_v, z_v: basis(np.asarray(th_v, dtype=np.float64), np.asarray(z_v, dtype=np.float64)) @ coef

    surf_fits = {side: _fit_leg_surf(c_leg_by_side[side]) for side in (-1, 1)}
    z_cstart = 0.195
    for v in bm_m.verts:
        z = v.co.z
        if z < z_cstart:
            continue
        side = -1 if v.co.x < 0 else 1
        c_leg = c_leg_by_side[side]
        dx, dy = v.co.x - c_leg[0], v.co.y - c_leg[1]
        rl = math.hypot(dx, dy)
        if rl < 1e-6:
            continue
        th = math.atan2(dy, dx)
        ux, uy = dx / rl, dy / rl
        r_f = float(surf_fits[side]([th], [z])[0])
        t_off = max(0.0, min(1.0, (cuff_top - z) / (cuff_top - z_cstart)))
        off_v = 0.00006 + 0.00019 * t_off
        rr = r_f + off_v
        p_an = Vector((c_leg[0] + rr * math.cos(th), c_leg[1] + rr * math.sin(th), z))
        # Blend top 8mm smoothly onto exact horizontal-ray intersection with original leg (flush rim)
        w_top = max(0.0, min(1.0, (z - (cuff_top - 0.008)) / 0.008))
        if w_top > 0:
            hit, _, _, _ = all_leg_bvh.ray_cast(Vector((c_leg[0] + ux * 0.075, c_leg[1] + uy * 0.075, z)), Vector((-ux, -uy, 0.0)), 0.15)
            if hit is not None:
                off_ex = 0.00003 * (1 - w_top) + 0.000002 * w_top
                p_ex = Vector((hit.x + ux * off_ex, hit.y + uy * off_ex, z))
                v.co = p_an.lerp(p_ex, w_top)
            else:
                v.co = p_an
        else:
            v.co = p_an

    # Split into left/right standalone single-material objects
    foot_objs = []
    for side in (-1, 1):
        sel_f = [f for f in bm_m.faces if f.calc_center_median().x * side > 0]
        vset = {v for f in sel_f for v in f.verts}
        bmf = bmesh.new()
        rmap = {v: bmf.verts.new(v.co) for v in vset}
        for f in sel_f:
            try:
                nf = bmf.faces.new([rmap[v] for v in f.verts])
                nf.smooth = True
            except ValueError:
                pass
        # no remove_doubles after conform (merging rim vertices creates non-manifold rings and dark seams)
        bmf.normal_update()
        fme = bpy.data.meshes.new(f"FootClean_{'L' if side < 0 else 'R'}")
        bmf.to_mesh(fme)
        bmf.free()
        fobj = bpy.data.objects.new(f"FootClean_{'L' if side < 0 else 'R'}", fme)
        sc.collection.objects.link(fobj)
        fobj.matrix_world = obj.matrix_world.copy()
        mat_new = _make_baked_skin_material(src_mat, "L" if side < 0 else "R")
        fme.materials.clear()
        fme.materials.append(mat_new)
        for p in fme.polygons:
            p.material_index = 0
            p.use_smooth = True

        prev_active = bpy.context.view_layer.objects.active
        for o in bpy.context.selected_objects:
            o.select_set(False)
        fobj.select_set(True)
        bpy.context.view_layer.objects.active = fobj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.004, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        if prev_active is not None:
            bpy.context.view_layer.objects.active = prev_active

        # Bake source: clean foot patches below join_z + ALL visible leg faces (mi_p) above join_z (complete coverage)
        src_me_bk = bpy.data.meshes.new("MB_BakeSrcMe")
        src_obj_bk = bpy.data.objects.new("MB_BakeSrcObj", src_me_bk)
        sc.collection.objects.link(src_obj_bk)
        src_obj_bk.matrix_world = obj.matrix_world.copy()
        src_me_bk.materials.append(src_mat)
        bm_sb = bmesh.new()
        uvl_sb = bm_sb.loops.layers.uv.new("UVMap")
        vmap_sb = {}
        uvd_pm = posed_me.uv_layers.active.data
        use_src_pids = set()
        for pi in foot_patch_faces:
            p_ = posed_me.polygons[pi]
            if sum(posed_me.vertices[v].co.z for v in p_.vertices) / len(p_.vertices) < join_z:
                use_src_pids.add(pi)
        for p_ in posed_me.polygons:
            if p_.material_index == mi_p and sum(posed_me.vertices[v].co.z for v in p_.vertices) / len(p_.vertices) >= join_z - 0.002:
                use_src_pids.add(p_.index)
        for pi in sorted(use_src_pids):
            p_ = posed_me.polygons[pi]
            nvs = []
            for vi in p_.vertices:
                if vi not in vmap_sb:
                    vmap_sb[vi] = bm_sb.verts.new(posed_me.vertices[vi].co)
                nvs.append(vmap_sb[vi])
            try:
                nf = bm_sb.faces.new(nvs)
                nf.material_index = 0
                nf.smooth = True
                for lp, li_old in zip(nf.loops, range(p_.loop_start, p_.loop_start + p_.loop_total)):
                    lp[uvl_sb].uv = uvd_pm[li_old].uv
            except ValueError:
                pass
        bmesh.ops.triangulate(bm_sb, faces=list(bm_sb.faces))
        bm_sb.to_mesh(src_me_bk)
        bm_sb.free()

        old_engine = sc.render.engine
        old_samples = sc.cycles.samples
        sc.render.engine = "CYCLES"
        sc.cycles.samples = 32
        fl_obj = bpy.data.objects.get("Prev_Floor")
        old_fl = fl_obj.hide_render if fl_obj else None
        if fl_obj:
            fl_obj.hide_render = True
        obj.hide_render = True
        fobj.hide_render = False
        src_obj_bk.hide_render = False
        fobj.hide_set(False)
        src_obj_bk.hide_set(False)
        for o in bpy.context.selected_objects:
            o.select_set(False)
        src_obj_bk.select_set(True)
        fobj.select_set(True)
        bpy.context.view_layer.objects.active = fobj

        bimg = next(n.image for n in mat_new.node_tree.nodes if n.type == "TEX_IMAGE")
        uvs_f = np.array([tuple(uvd_pm[li].uv) for pi in foot_patch_faces for li in range(posed_me.polygons[pi].loop_start, posed_me.polygons[pi].loop_start + posed_me.polygons[pi].loop_total)])
        mean_c = _bilinear_tex(src_tex_arr, uvs_f, *src_tex_wh).mean(0).tolist()
        bimg.pixels.foreach_set(np.tile(np.array(mean_c + [1.0], dtype=np.float32), bimg.size[0] * bimg.size[1]))
        bimg.update()

        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True,
                            cage_extrusion=0.003, max_ray_distance=0.012, margin=6, use_clear=False)
        obj.hide_render = False
        if fl_obj and old_fl is not None:
            fl_obj.hide_render = old_fl
        sc.cycles.samples = old_samples
        sc.render.engine = old_engine
        bpy.data.objects.remove(src_obj_bk, do_unlink=True)
        bpy.data.meshes.remove(src_me_bk)

        _repair_baked_outliers(bimg, size=bimg.size[0], verbose=verbose)
        bimg.pack()
        foot_objs.append(fobj)

    bm_m.free()

    # Toenails projected +0.5mm outward onto calibrated foot surfaces
    nail_co, nail_tris = [], []
    for fobj in foot_objs:
        off = len(nail_co)
        for v in fobj.data.vertices:
            nail_co.append(tuple(v.co))
        for p in fobj.data.polygons:
            vs = list(p.vertices)
            for k in range(1, len(vs) - 1):
                nail_tris.append((off + vs[0], off + vs[k], off + vs[k + 1]))
    nails_bvh = BVHTree.FromPolygons(nail_co, nail_tris, all_triangles=True)

    nail_me = bpy.data.meshes.new("FootNailsClean")
    nail_obj = bpy.data.objects.new("FootNailsClean", nail_me)
    sc.collection.objects.link(nail_obj)
    nail_obj.matrix_world = obj.matrix_world.copy()
    nail_me.materials.append(src_mat)
    bm_n = bmesh.new()
    uvl_n = bm_n.loops.layers.uv.new("UVMap")
    for vcoords, isl_n in nails_saved:
        ivmap = {}
        for orig_id, co3 in vcoords.items():
            loc, nrm, idx, dist = nails_bvh.find_nearest(Vector(co3), 0.03)
            q = (loc + nrm * 0.0005) if (loc is not None and nrm is not None) else Vector(co3)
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
    for p in nail_me.polygons:
        p.use_smooth = True

    # Replace main obj with posed static mesh minus old foot below join_z and hidden sandals
    old_me = obj.data
    obj.data = posed_me
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    if obj.data.shape_keys:
        obj.shape_key_clear()
    bm_del = bmesh.new()
    bm_del.from_mesh(posed_me)
    bm_del.verts.ensure_lookup_table(); bm_del.edges.ensure_lookup_table(); bm_del.faces.ensure_lookup_table()
    # Delete hidden sandal polygons below z=0.35 first
    hid_polys = [f for f in bm_del.faces if f.material_index in hide_slot_mis and (sum(v.co.z for v in f.verts) / len(f.verts)) < 0.35]
    if hid_polys:
        bmesh.ops.delete(bm_del, geom=hid_polys, context="FACES")
    # Clean horizontal bisect on 腿 faces at exact join_z (no jagged original leg edges below join_z; UVs interpolated)
    leg_fs = [f for f in bm_del.faces if f.material_index == mi_p]
    leg_geom = list(leg_fs) + list({e for f in leg_fs for e in f.edges}) + list({v for f in leg_fs for v in f.verts})
    bmesh.ops.bisect_plane(bm_del, geom=leg_geom, dist=1e-6, plane_co=(0, 0, join_z), plane_no=(0, 0, 1),
                           clear_outer=False, clear_inner=True)
    bmesh.ops.delete(bm_del, geom=[v for v in bm_del.verts if not v.link_faces and v.co.z < join_z], context="VERTS")
    bm_del.to_mesh(posed_me)
    bm_del.free()
    posed_me.update()
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)

    return [foot_objs[0], foot_objs[1], nail_obj]


def _repair_baked_outliers(bimg, size=1024, thresh=0.045, iters=8, verbose=True):
    arr = np.empty(size * size * 4, dtype=np.float32)
    bimg.pixels.foreach_get(arr)
    rgb = arr.reshape(size, size, 4)[:, :, :3].astype(np.float64).copy()
    for it in range(iters):
        rad_m = 20
        pad = np.pad(rgb, ((rad_m, rad_m), (rad_m, rad_m), (0, 0)), mode="edge")
        cs = np.cumsum(np.cumsum(pad, axis=0), axis=1)
        cs = np.pad(cs, ((1, 0), (1, 0), (0, 0)), mode="constant")
        k = 2 * rad_m + 1
        S = cs[k:, k:] - cs[:-k, k:] - cs[k:, :-k] + cs[:-k, :-k]
        mean_c = S / (k * k)
        diff = np.linalg.norm(rgb - mean_c, axis=-1)
        lum = rgb.mean(-1); lum_m = mean_c.mean(-1)
        blueish = (rgb[:, :, 2] > rgb[:, :, 0] - 0.015) & (diff > 0.016)
        dark = ((lum_m - lum) > 0.026) & (diff > 0.022)
        bad = ((diff > thresh) & ((lum_m - lum) > 0.016)) | blueish | dark
        n_bad = int(bad.sum())
        if n_bad == 0:
            break
        good = ~bad
        rad = 14
        def bsum(a):
            pad_g = np.pad(a, ((rad, rad), (rad, rad), (0, 0)), mode="constant") if a.ndim == 3 else np.pad(a, ((rad, rad), (rad, rad)), mode="constant")
            cs2 = np.cumsum(np.cumsum(pad_g, axis=0), axis=1)
            if a.ndim == 3:
                cs2 = np.pad(cs2, ((1, 0), (1, 0), (0, 0)), mode="constant")
            else:
                cs2 = np.pad(cs2, ((1, 0), (1, 0)), mode="constant")
            kk = 2 * rad + 1
            return cs2[kk:, kk:] - cs2[:-kk, kk:] - cs2[kk:, :-kk] + cs2[:-kk, :-kk]
        cnt = bsum(good.astype(np.float64))
        sval = bsum(np.where(good[..., None], rgb, 0.0))
        fill = sval / np.maximum(cnt[..., None], 1.0)
        # keep already-smooth background pixels unchanged (only replace bad)
        # but don't accidentally inpaint margin background if it's blue? margin is pre-filled skin color so never blue
        apply_mask = bad & (cnt > 0)
        rgb[apply_mask] = fill[apply_mask]
    out = np.ones((size, size, 4), dtype=np.float32)
    out[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    bimg.pixels.foreach_set(out.ravel())
    bimg.update()
    if verbose:
        print(f"BAKE_OUTLIER_LAST_PASS fixed_cum n_last={n_bad}", flush=True)
