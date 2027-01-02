"""Anime (MMD / 二次元游戏模型) 材质重建渲染工具。

mmd_tools 导入后 materials 使用 MMDShaderDev 节点组，在 Cycles 里会出现:
  * 眼睛等带 toon_no 的材质被算成全透明 -> 露出后面的灰白眼白;
  * Ambient Color(0.5) 被直接乘进颜色 -> 皮肤/半透明层整体发暗发褐;
  * 依赖 alpha 贴图的薄纱、发丝、高光层被当实心或全透明处理。

本模块把每个材质重建为 Principled BSDF + 自发光抬底（二次元平涂观感）:
  * Base Color = 底色贴图 (sRGB) x 材质 Diffuse Color(如有);
  * Alpha = 贴图自身 alpha x 材质 alpha（可强制不透明/忽略）;
  * 眼睛与高光叠层用近无光照的 emissive, 保证瞳色鲜明、高光可见;
  * 金属、皮肤、头发、布料分档设置粗糙度与自发光抬底比例;
  * 无贴图的 Glass 材质(如眼镜片)用低 alpha + 低粗糙度透明。

用法（在 Blender 脚本里）:
    import anime_look
    report = anime_look.rebuild_materials(alpha_force_opaque=["UP_Skin"])
"""
from __future__ import annotations

import re

import bpy

# ---------------------------------------------------------------- helpers

_SKIN_KEYS = ("skin", "face", "body", "腿", "躯干", "胸口", "颈")
_HAIR_KEYS = ("hair", "bangs", "发", "pony", "tail")
_EYE_CORE_KEYS = ("eye", "瞳")
_EYE_OVERLAY_KEYS = ("eye+", "eye hi", "eyehi", "hi2", "高光", "yan", "starby", "heart", "星目")
_METAL_KEYS = ("metal", "金属", "金属", "和田")
_GLASS_KEYS = ("glass", "镜")


def _find_shader_group(mat):
    if mat.node_tree is None:
        return None
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeGroup" and n.node_tree and n.node_tree.name == "MMDShaderDev":
            return n
    return None


def _input_image(shader, name):
    if shader is None:
        return None
    for i in shader.inputs:
        if i.name == name and i.is_linked:
            n = i.links[0].from_node
            if n.bl_idname == "ShaderNodeTexImage":
                return n.image
    return None


def _input_value(shader, name, default):
    if shader is None:
        return default
    for i in shader.inputs:
        if i.name == name and not i.is_linked:
            try:
                return tuple(i.default_value)
            except TypeError:
                return float(i.default_value)
    return default


def _image_stats(img):
    """(mean_alpha, alpha_coverage) cheaply from image pixels; falls back gracefully."""
    try:
        if img.size[0] == 0:
            return None
        w, h = img.size
        px_len = w * h * 4
        if px_len > 2048 * 2048 * 4:
            return (1.0, 1.0)
        import numpy as np
        px = np.empty(px_len, dtype=np.float32)
        img.pixels.foreach_get(px)
        a = px[3::4]
        return float(a.mean()), float((a > 0.5).mean())
    except Exception:
        return None


def _base_mat_name(name):
    """Blender 为同名材质追加的 .001 后缀剥掉，保证多模型共存时分类仍能命中中文名。"""
    return re.sub(r"\.\d{3}$", "", name or "")


def _classify(mat, img, mean_alpha, alpha_cov, has_image):
    mname = _base_mat_name(mat.name)
    low = mname.lower()
    if not has_image:
        # 终末地/MMD 的 发影/目影 是无贴图黑色半透明阴影面片，不是玻璃
        if mname.endswith("影") or "shadow" in low:
            return "shadow"
        return "glass"
    # 中文材质名（终末地 / 鸣潮 MMD 移植模型）：目/目白/目HL/睫眉/面/肌/素体·xx
    if mname in ("目", "眼", "目珠") or mname.startswith(("目_", "Eye_")):
        return "eye"
    if mname in ("目HL", "目Hi", "目高光") or "目hl" in low:
        return "eye_overlay"
    if mname in ("目白", "眼白"):
        return "eye_white"
    if mname.startswith("睫眉") or mname.startswith("睫毛") or mname.startswith("眉毛"):
        return "lash"
    if mname in ("面", "脸", "顔") or mname == "肌" or mname.startswith("素体"):
        return "skin"
    is_eye_name = "eye" in low or "瞳" in mname or "目" in mname
    if is_eye_name and any(k in low for k in (" hi", "hi2", "+", "high")) or "高光" in mname:
        return "eye_overlay"
    if "eye" in low and not any(k in low for k in ("lash", "brow", "white", "glass")):
        return "eye"
    if any(k in low for k in _METAL_KEYS):
        return "metal"
    # 名字带叠加层标记的贴花层（+ / hi / star / heart 等）先按 overlay 处理,
    # 避免 "Face+"、"Hair_Bangs+" 被下面的 skin/hair 关键字误判成实体层。
    # 注意 "Up_Skin" 这类皮肤层贴图的 alpha 通道是遮罩(不是透明度), 不能当 overlay。
    overlay_name = (low.endswith("+") or low in ("hi", "hi2") or low.startswith("hi ")
                    or any(k in low for k in ("高光", "star", "heart", "星目")))
    if overlay_name:
        return "overlay"
    if any(k in low for k in _SKIN_KEYS):
        return "skin"
    if any(k in low for k in _HAIR_KEYS) or mname in ("发", "尾", "头发"):
        return "hair"
    # 只在小块区域不透明的贴花叠层（表情、腮红、星标、高光等）
    if mean_alpha is not None and mean_alpha < 0.35 and alpha_cov < 0.6:
        return "overlay"
    if mean_alpha is not None and mean_alpha < 0.62 and alpha_cov < 0.85:
        return "cloth_alpha"
    return "cloth"


# 每类: (roughness, metallic, emission_strength, alpha_from_tex)
# 皮肤层默认不吃贴图 alpha: 鸣潮系模型的 Up_Skin 等皮肤贴图把 alpha 通道当遮罩用,
# 直接当透明度会让脖子/躯干出现 73% 的透明破洞。
_STYLE = {
    "eye":         (0.25, 0.0, 0.42, True),
    "eye_overlay": (0.20, 0.0, 1.00, True),
    "eye_white":   (0.40, 0.0, 0.22, False),
    "lash":        (0.50, 0.0, 0.30, True),
    "skin":        (0.62, 0.0, 0.13, False),
    "hair":        (0.38, 0.0, 0.06, True),
    "metal":       (0.26, 0.85, 0.05, True),
    "cloth":       (0.70, 0.0, 0.11, True),
    "cloth_alpha": (0.68, 0.0, 0.13, True),
    "overlay":     (0.40, 0.0, 0.45, True),
    "glass":       (0.05, 0.0, 0.05, True),
    "shadow":      (0.90, 0.0, 0.0, False),
}


def rebuild_materials(alpha_force_opaque=(), alpha_force_transparent=(), alpha_ignore=(), verbose=True, eye_gamma=1.0):
    """Rebuild all materials currently on MMD meshes for Cycles/EEVEE anime look.

    alpha_force_opaque: material names whose alpha texture should be ignored (= always opaque)
    alpha_force_transparent: names to force use texture alpha even if stats say opaque
    alpha_ignore: alias of alpha_force_opaque (legacy)
    Returns list of dict reports.
    """
    force_opaque = set(alpha_force_opaque) | set(alpha_ignore)
    force_trans = set(alpha_force_transparent)
    report = []
    hidden_slots = set()
    for mat in list(bpy.data.materials):
        if mat.node_tree is None:
            continue
        shader = _find_shader_group(mat)
        if shader is None:
            continue  # not an mmd_tools material
        base_img = _input_image(shader, "Base Tex")
        diff_col = _input_value(shader, "Diffuse Color", (1, 1, 1, 1))
        mat_alpha = float(_input_value(shader, "Alpha", 1.0))
        has_image = base_img is not None and base_img.size[0] > 0 and base_img.size[1] > 0
        if has_image and not base_img.has_data:
            try:
                base_img.pixels[0]
            except Exception:
                has_image = False
        st = _image_stats(base_img) if has_image else None
        mean_a, cov_a = st if st else (1.0, 1.0)
        kind = _classify(mat, base_img, mean_a, cov_a, has_image)
        rough, metal, emit, from_tex = _STYLE[kind]

        name = mat.name
        use_alpha = True
        if name in force_opaque:
            use_alpha = False
            kind = kind + "|opaque"
        if name in force_trans and name not in force_opaque:
            from_tex = True
        if not has_image:
            from_tex = False
        # 材质本身 alpha 明显小于 1 且不是 0(0 表示模型作者故意隐藏的叠层)
        mat_hidden = mat_alpha <= 1e-4

        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (520, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (40, 0)
        # 半透明/眼睛/高光层不参与投影: MMD/二游里薄纱与眼睛几乎不压暗下层皮肤,
        # 而 Cycles 的 alpha 会让阴影也按 alpha 变暗 -> 下层皮肤发褐。
        translucent = (not has_image) or (use_alpha and from_tex and (mean_a < 0.995 or cov_a < 0.995 or mat_alpha < 0.999))
        if translucent or kind in ("eye", "eye_overlay", "overlay", "cloth_alpha", "glass"):
            lp = nt.nodes.new("ShaderNodeLightPath")
            lp.location = (40, 360)
            transp = nt.nodes.new("ShaderNodeBsdfTransparent")
            transp.location = (40, 220)
            mxs = nt.nodes.new("ShaderNodeMixShader")
            mxs.location = (300, 40)
            nt.links.new(lp.outputs["Is Shadow Ray"], mxs.inputs["Fac"])
            nt.links.new(bsdf.outputs["BSDF"], mxs.inputs[1])
            nt.links.new(transp.outputs["BSDF"], mxs.inputs[2])
            nt.links.new(mxs.outputs["Shader"], out.inputs["Surface"])
        else:
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        def set_in(sock_name, val):
            if sock_name in bsdf.inputs:
                bsdf.inputs[sock_name].default_value = val
                return True
            return False

        set_in("Roughness", rough)
        set_in("Metallic", metal)
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25 if kind not in ("metal",) else 0.5

        if has_image:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-360, 60)
            tex.image = base_img
            try:
                tex.interpolation = "Linear"
            except Exception:
                pass
            # Base Color = tex * diffuse color
            col_sock = tex.outputs["Color"]
            dc = tuple(diff_col[:3])
            if max(abs(c - 1.0) for c in dc) > 1e-3:
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.location = (-140, 100)
                mix.inputs["Factor"].default_value = 1.0
                nt.links.new(tex.outputs["Color"], mix.inputs["A"])
                mix.inputs["B"].default_value = (dc[0], dc[1], dc[2], 1.0)
                col_sock = mix.outputs["Result"]
            # 瞳色略提饱和/压一点亮度, 防止浅色瞳在强光下被冲成空白
            if kind == "eye":
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.location = (-60, 260)
                hsv.inputs["Saturation"].default_value = 1.35
                hsv.inputs["Value"].default_value = 0.92
                nt.links.new(col_sock, hsv.inputs["Color"])
                col_sock = hsv.outputs["Color"]
                if eye_gamma and abs(eye_gamma - 1.0) > 1e-3:
                    gm = nt.nodes.new("ShaderNodeGamma")
                    gm.location = (-60, 120)
                    gm.inputs["Gamma"].default_value = eye_gamma
                    nt.links.new(col_sock, gm.inputs["Color"])
                    col_sock = gm.outputs["Color"]
            # 头发整体压暗并略偏冷银, 避免浅色发与白皙皮肤糊成一片(读作"光头")
            if kind == "hair":
                tint = nt.nodes.new("ShaderNodeMix")
                tint.data_type = "RGBA"
                tint.blend_type = "MULTIPLY"
                tint.location = (-60, 220)
                tint.inputs["Factor"].default_value = 1.0
                nt.links.new(col_sock, tint.inputs["A"])
                tint.inputs["B"].default_value = (0.80, 0.82, 0.92, 1.0)
                col_sock = tint.outputs["Result"]
            if kind == "eye":
                # 眼睛走"无光照感"发光: 直接显示瞳色贴图, 不被强光冲白
                bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
                nt.links.new(col_sock, bsdf.inputs["Emission Color"])
                set_in("Emission Strength", 0.95)
            else:
                nt.links.new(col_sock, bsdf.inputs["Base Color"])
                # Emission = same color, low strength -> flat anime look
                nt.links.new(col_sock, bsdf.inputs["Emission Color"])
                set_in("Emission Strength", emit)
            # Alpha
            if use_alpha and from_tex:
                a_sock = tex.outputs["Alpha"]
                if mat_alpha < 1.0:
                    mul = nt.nodes.new("ShaderNodeMath")
                    mul.operation = "MULTIPLY"
                    mul.location = (-140, -160)
                    mul.inputs[1].default_value = max(0.0, mat_alpha)
                    nt.links.new(a_sock, mul.inputs[0])
                    a_sock = mul.outputs["Value"]
                nt.links.new(a_sock, bsdf.inputs["Alpha"])
        else:
            # glass / 无贴图（阴影面片用纯黑半透明）
            if kind == "shadow":
                set_in("Base Color", (0.0, 0.0, 0.0, 1.0))
                set_in("Emission Color", (0.0, 0.0, 0.0, 1.0))
                set_in("Emission Strength", 0.0)
                bsdf.inputs["Alpha"].default_value = max(0.0, min(1.0, mat_alpha))
            else:
                set_in("Base Color", (0.85, 0.92, 0.98, 1.0))
                set_in("Emission Color", (0.85, 0.92, 0.98, 1.0))
                set_in("Emission Strength", emit)
                bsdf.inputs["Alpha"].default_value = max(0.05, min(1.0, mat_alpha if mat_alpha > 0 else 0.25))

        # 隐藏材质（作者把 alpha 设为 0 的反面层 / 表情叠加面片）：
        # 必须断开贴图 alpha 连线再把默认值设 0，否则连线优先、仍按贴图 alpha 半透明显示。
        if mat_hidden and name not in force_trans:
            for ln in list(bsdf.inputs["Alpha"].links):
                nt.links.remove(ln)
            bsdf.inputs["Alpha"].default_value = 0.0
            hidden_slots.add(name)

        # EEVEE / viewport 混合模式
        try:
            alpha_used = use_alpha and has_image and from_tex
            if mat_hidden:
                mat.surface_render_method = "BLENDED"
            elif alpha_used and (mean_a < 0.995 or cov_a < 0.995 or mat_alpha < 0.999 or kind in ("eye_overlay", "overlay")):
                mat.surface_render_method = "BLENDED"
            else:
                mat.surface_render_method = "DITHERED"
        except Exception:
            pass
        try:
            mat.use_transparency_overlap = True
        except Exception:
            pass
        if hasattr(mat, "use_backface_culling") and kind in ("cloth", "cloth_alpha") and "in" in name.lower():
            mat.use_backface_culling = False

        report.append({
            "mat": name, "kind": kind, "image": base_img.name if has_image else None,
            "mean_alpha": None if mean_a is None else round(mean_a, 3),
            "alpha_cov": None if cov_a is None else round(cov_a, 3),
            "mat_alpha": mat_alpha, "emit": emit, "rough": rough, "metal": metal,
        })
    if verbose:
        for r in report:
            print("LOOK", r["mat"], "->", r["kind"], "img=", r["image"], "meanA=", r["mean_alpha"],
                  "covA=", r["alpha_cov"], "matA=", round(r["mat_alpha"], 2), "emit=", r["emit"])
    if hidden_slots:
        _delete_hidden_material_faces(hidden_slots)
    # Coplanar near-invisible decals (e.g. 守岸人 声痕, 1948 faces exactly overlapping 胸口):
    # in Cycles the primary ray hits the transparent decal first, offsets past the coincident
    # skin surface and sees the dark body interior -> chest/neck/waist turn grey-brown & see-through.
    # Reference MMD->Blender rigs (MonsoonFinal) avoid this by hiding replaced/coplanar base layers
    # (GN_HideReplacedBase); here we drop only decal faces that duplicate an opaque layer 1:1.
    _delete_coplanar_invisible_overlays(report)
    return report


def _delete_hidden_material_faces(hidden_names):
    """Remove faces of default-hidden (alpha=0) materials.

    These are typically expression overlays (终末地 `表情`) that are exact duplicates
    of the face surface. Setting their material alpha to 0 is not enough in Cycles:
    the primary ray still hits the coincident transparent layer, gets offset past the
    real face and sees the dark head interior, turning the whole face grey-brown.
    Deleting their faces avoids the coincident-surface artifact entirely.
    """
    import bmesh

    total = 0
    for obj in list(bpy.data.objects):
        if obj.type != "MESH" or obj.name == "Prev_Floor":
            continue
        me = obj.data
        slots = [i for i, m in enumerate(me.materials) if m is not None and m.name in hidden_names]
        if not slots:
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        drop = [f for f in bm.faces if f.material_index in slots]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="FACES")
            # drop loose verts left behind
            loose = [v for v in bm.verts if not v.link_faces]
            if loose:
                bmesh.ops.delete(bm, geom=loose, context="VERTS")
            bm.to_mesh(me)
            me.update()
            total += len(drop)
        bm.free()
    if total:
        print(f"ANIME_LOOK removed {total} faces of hidden materials {sorted(hidden_names)}", flush=True)


def _delete_coplanar_invisible_overlays(report):
    """Remove decal layers whose faces coincide 1:1 with an opaque layer and are ~fully transparent.

    Such layers (e.g. 守岸人 `声痕`: mean alpha 0.003, 1948 faces sharing every vertex with `胸口`)
    have almost no visible content of their own, but in Cycles the primary ray hits them first and
    ray-offsets past the coincident opaque surface, exposing the dark interior behind the skin.
    Require a near-1:1 vertex overlap in both directions so local decals (blush, heart, star) and
    hair/eye highlight layers are never touched.
    """
    import bmesh
    import numpy as np

    candidates = {r["mat"] for r in report
                  if r["kind"] == "overlay"
                  and (r["mean_alpha"] is not None and r["mean_alpha"] < 0.05)
                  and r["mat_alpha"] > 1e-4}
    if not candidates:
        return
    solids = {r["mat"] for r in report if r["kind"] not in ("overlay", "eye_overlay", "shadow", "glass")}
    if not solids:
        return
    q = 20000.0  # 0.05 mm vertex quantisation
    vsets = {}
    fcounts = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name == "Prev_Floor":
            continue
        me = obj.data
        if not me.vertices:
            continue
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) * q
        for p in me.polygons:
            m = me.materials[p.material_index] if me.materials else None
            if m is None:
                continue
            nm = m.name
            fcounts[nm] = fcounts.get(nm, 0) + 1
            s = vsets.setdefault(nm, set())
            for vi in p.vertices:
                s.add((int(round(co[vi, 0])), int(round(co[vi, 1])), int(round(co[vi, 2]))))
    drop_names = set()
    partners = {}
    for ov in candidates:
        a = vsets.get(ov)
        if not a:
            continue
        for so in solids:
            b = vsets.get(so)
            if not b or fcounts.get(ov, 0) < 0.8 * fcounts.get(so, 0):
                continue
            inter = len(a & b)
            if inter >= 0.95 * len(a) and inter >= 0.95 * len(b):
                drop_names.add(ov)
                partners[ov] = so
                break
    if not drop_names:
        return
    total = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name == "Prev_Floor":
            continue
        me = obj.data
        slots = [i for i, m in enumerate(me.materials) if m is not None and m.name in drop_names]
        if not slots:
            continue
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
            total += len(drop)
        bm.free()
    if total:
        detail = ", ".join(f"{k}=>{partners[k]}" for k in sorted(drop_names))
        print(f"ANIME_LOOK removed {total} coplanar invisible overlay faces: {detail}", flush=True)
