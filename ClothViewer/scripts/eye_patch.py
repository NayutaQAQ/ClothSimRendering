"""Eye layer patch for MMD models whose eye layers are coplanar.

In MMD, eye layers (white backing / iris / highlight overlays) are drawn in material order on
(almost) coincident surfaces. In Cycles coplanar surfaces z-fight (or the outer white backing shell
occludes the iris), so eyes render blank white. Fix: extract the intended eye layers into separate
objects and move them slightly toward the camera (-Y forward = -Y since our cameras look +Y),
so they sit cleanly in front of the backing shell in the intended order.

apply_eye_patch({"eye": -0.0012, "hi": -0.0020}, hide=("白色",))
  * dict: material name -> Y offset in metres (negative = toward camera/front)
  * hide: material names hidden (re-mapped to a Transparent BSDF)
Returns list of created object names.
"""
import json
from pathlib import Path

import bpy
import numpy as np


def _model_meshes(meshes=None):
    if meshes is not None:
        return [o for o in meshes if o.type == "MESH" and len(o.data.vertices) > 100]
    return [o for o in bpy.data.objects if o.type == "MESH" and len(o.data.vertices) > 100 and o.name != "Prev_Floor"]


def apply_eye_patch(extract, hide=(), meshes=None):
    created = []
    for obj in _model_meshes(meshes):
        me = obj.data
        names = [m.name if m else "" for m in me.materials]
        mw = np.array(obj.matrix_world)
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64)
        W = co @ mw[:3, :3].T + mw[:3, 3]

        for matname, dy in extract.items():
            if matname not in names:
                print("EYEFIX missing material", matname)
                continue
            mi = names.index(matname)
            faces = [p for p in me.polygons if p.material_index == mi]
            if not faces:
                continue
            vmap = {}
            verts = []
            polys = []
            for p in faces:
                idx = []
                for vi in p.vertices:
                    if vi not in vmap:
                        vmap[vi] = len(verts)
                        verts.append(tuple(W[vi]))
                    idx.append(vmap[vi])
                polys.append(idx)
            pm = bpy.data.meshes.new(f"eyepatch_{matname}")
            pm.from_pydata(verts, [], polys)
            pm.update()
            # copy UVs from original
            if me.uv_layers:
                src = me.uv_layers[0].data
                duv = pm.uv_layers.new(name="UVMap")
                k = 0
                for p in faces:
                    for li in p.loop_indices:
                        duv.data[k].uv = src[li].uv
                        k += 1
            for m in me.materials:
                pm.materials.append(m)
            for i, p in enumerate(pm.polygons):
                p.material_index = mi
                p.use_smooth = True
            po = bpy.data.objects.new(f"eyepatch_{matname}", pm)
            bpy.context.scene.collection.objects.link(po)
            po.location = (0.0, dy, 0.0)
            created.append(po.name)
            print(f"EYEFIX extracted {matname}: {len(polys)} faces dy={dy*1000:.1f}mm -> {po.name}")

        if hide:
            hide_idx = {i for i, n in enumerate(names) if n in hide}
            if hide_idx:
                tm = bpy.data.materials.get("EYEFIX_HIDE")
                if tm is None:
                    tm = bpy.data.materials.new("EYEFIX_HIDE")
                    tm.use_nodes = True
                    nt = tm.node_tree
                    nt.nodes.clear()
                    out = nt.nodes.new("ShaderNodeOutputMaterial")
                    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                    nt.links.new(tr.outputs[0], out.inputs[0])
                me.materials.append(tm)
                hid = len(me.materials) - 1
                orig = np.array([p.material_index for p in me.polygons], dtype=np.int32)
                for hi in hide_idx:
                    orig[orig == hi] = hid
                me.polygons.foreach_set("material_index", orig)
                me.update()
                print("EYEFIX hid", sorted(names[i] for i in hide_idx))
    return created


def _transparent_mat(name):
    tm = bpy.data.materials.get(name)
    if tm is None:
        tm = bpy.data.materials.new(name)
        tm.use_nodes = True
        nt = tm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(tr.outputs[0], out.inputs[0])
    return tm


def hide_islands(spec_path, meshes=None):
    """Hide selected mesh islands (material + face count + world centroid) via a transparent slot."""
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    by_mat = {}
    for e in spec:
        by_mat.setdefault(e["mat"], []).append(e)
    tm = _transparent_mat("HIDE_ISL_T")
    scanned = _model_meshes(meshes)
    for obj in scanned:
        me = obj.data
        names = [m.name if m else "" for m in me.materials]
        if not any(n in by_mat for n in names):
            continue
        mw = np.array(obj.matrix_world)
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64)
        W = co @ mw[:3, :3].T + mw[:3, 3]
        npoly = len(me.polygons)
        pmat = np.empty(npoly, dtype=np.int32)
        me.polygons.foreach_get("material_index", pmat)
        ls = np.empty(npoly, dtype=np.int32)
        lt = np.empty(npoly, dtype=np.int32)
        me.polygons.foreach_get("loop_start", ls)
        me.polygons.foreach_get("loop_total", lt)
        lv = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", lv)
        new_idx = None
        hidden_slot = None
        for mi, nm in enumerate(names):
            entries = by_mat.get(nm)
            if not entries:
                continue
            sel = np.where(pmat == mi)[0]
            if len(sel) == 0:
                continue
            parent = {}

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            def union(a, b):
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[ra] = rb

            pv = {}
            for pi in sel:
                s, t = int(ls[pi]), int(lt[pi])
                vs = [int(x) for x in lv[s:s + t]]
                pv[int(pi)] = vs
                for v in vs:
                    if v not in parent:
                        parent[v] = v
                for v in vs[1:]:
                    union(vs[0], v)
            comp = {}
            for pi, vs in pv.items():
                comp.setdefault(find(vs[0]), []).append(pi)
            hit = []
            for r, plist in comp.items():
                fc = len(plist)
                cands = [e for e in entries if e["faces"] == fc]
                if not cands:
                    continue
                c = np.mean([W[pv[pi]].mean(0) for pi in plist], axis=0)
                best = min(cands, key=lambda e: (c[0] - e["cx"]) ** 2 + (c[1] - e["cy"]) ** 2 + (c[2] - e["cz"]) ** 2)
                d = ((c[0] - best["cx"]) ** 2 + (c[1] - best["cy"]) ** 2 + (c[2] - best["cz"]) ** 2) ** 0.5
                if d < 0.006:
                    hit.extend(plist)
            if not hit:
                continue
            if hidden_slot is None:
                me.materials.append(tm)
                hidden_slot = len(me.materials) - 1
                new_idx = np.array(pmat, dtype=np.int32)
            new_idx[hit] = hidden_slot
            print(f"HIDDEN_ISLANDS {nm}: {len(hit)} faces (matched)", flush=True)
        if new_idx is not None:
            me.polygons.foreach_set("material_index", new_idx)
            me.update()
