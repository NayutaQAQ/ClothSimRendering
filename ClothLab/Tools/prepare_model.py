"""Derive a skinned stocking shell from the pinned MakeHuman GLB, in metres."""
import copy
import json
import math
import struct
from pathlib import Path

from mesh_components import islands
from PIL import Image


def unpack_glb(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n]), bytearray(data[28 + n:])


def write_glb(path, doc, data):
    doc["buffers"][0]["byteLength"] = len(data)
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * ((-len(j)) % 4)
    data += b"\0" * ((-len(data)) % 4)
    path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 28 + len(j) + len(data), len(j), 0x4E4F534A)
                     + j + struct.pack("<II", len(data), 0x004E4942) + data)


def prepare(src, out):
    doc, data = unpack_glb(src)
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]

    def read(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        fmt = struct.Struct("<" + {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[a["componentType"]]
                            * {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]])
        offset = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return [fmt.unpack_from(data, offset + k * v.get("byteStride", fmt.size)) for k in range(a["count"])]

    def append(d, buf, values, code, kind, bounds=False):
        buf.extend(b"\0" * (-len(buf) % 4))
        offset = len(buf)
        fmt = struct.Struct("<" + code * len(values[0]))
        buf.extend(b"".join(fmt.pack(*value) for value in values))
        vid = len(d["bufferViews"])
        d["bufferViews"].append(dict(buffer=0, byteOffset=offset, byteLength=len(buf)-offset))
        a = dict(bufferView=vid, componentType={"f": 5126, "H": 5123, "I": 5125}[code],
                 count=len(values), type=kind)
        if bounds:
            a["min"] = list(map(min, zip(*values)))
            a["max"] = list(map(max, zip(*values)))
        d["accessors"].append(a)
        return len(d["accessors"])-1

    p = read(attrs["POSITION"])
    n = read(attrs["NORMAL"])
    uv = read(attrs["TEXCOORD_0"])
    joint = read(attrs["JOINTS_0"])
    weights = read(attrs["WEIGHTS_0"])
    input_indices = [v[0] for v in read(prim["indices"])]
    groups = islands(p, input_indices)
    body_indices = groups[0]
    if len(body_indices) < .65*len(input_indices) or min(p[i][1] for i in body_indices) > .02:
        raise ValueError("Unexpected MakeHuman base topology; inspect the source asset")
    # The exporter retains MakeHuman modelling helpers (garment cages, joint markers
    # and scalp guides). Only the skin island and the eye/mouth meshes are renderable.
    face_groups = [g for g in groups[1:] if len(g) >= 90 and
                   all(p[i][1] >= 1.43 and abs(p[i][0]) < .053 and p[i][2] > .05 for i in set(g))]
    visible = body_indices + [i for g in face_groups for i in g]
    # The source's suit atlas has an orange grid and seams baked into the legs.
    # Substitute the same MakeHuman UV layout with a CC0 plain skin for both tests.
    with Image.open(src.parent / "skin_young_caucasian_female.jpg") as skin:
        skin.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(out / "T_Skin.png")
    shell, shell_data = copy.deepcopy(doc), bytearray(data)

    # Color channels are weights/coverage, independent of vertex normal or lighting.
    # R = sock, G = matte top, B = shorts under the simulated skirt, A = cuff.
    def sat(x):
        return max(0.0, min(1.0, x))

    colors = []
    for x, y, z in p:
        arms = abs(x) > .18 and y > .92
        sock = sat((.675-y)/.016)
        top = sat((1.387-y)/.022) * sat((y-.855)/.022)
        if arms:
            top *= sat((.335-abs(x))/.039)
        shorts = sat((y-.695)/.025) * sat((.935-y)/.025) if not arms else 0
        cuff = sat((y-.630)/.009) * sock
        colors.append((sock, top, shorts, cuff))
    remap = {old:new for new,old in enumerate(sorted(set(visible)))}
    for name, data_src, code, kind in (
        ("POSITION",p,"f","VEC3"), ("NORMAL",n,"f","VEC3"), ("TEXCOORD_0",uv,"f","VEC2"),
        ("JOINTS_0",joint,"H","VEC4"), ("WEIGHTS_0",weights,"f","VEC4"), ("COLOR_0",colors,"f","VEC4"),
    ):
        attrs[name] = append(doc,data,[data_src[i] for i in remap],code,kind,name=="POSITION")
    prim["indices"] = append(doc,data,[(remap[i],) for i in visible],"H","SCALAR")
    doc["materials"][0].update(alphaMode="OPAQUE", doubleSided=False)
    doc["meshes"][0]["name"] = "Body"
    write_glb(out / "Body.glb", doc, data)

    # Clip the geometry at a fixed rest-height; the generated vertices retain interpolated bone weights.
    # Each clipped edge is cached so adjacent triangles share its cut vertex.
    attrs_new = {k: [] for k in ("POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0", "COLOR_0")}
    ind_new, cache = [], {}
    cutoff = .675
    for i in range(0, len(body_indices), 3):
        face = body_indices[i:i+3]
        poly = []
        for a, b in zip(face, face[1:]+face[:1]):
            ia, ib = p[a][1] <= cutoff, p[b][1] <= cutoff
            if ia:
                poly.append((a, a))
            if ia != ib:
                poly.append(tuple(sorted((a, b))))
        if len(poly) < 3:
            continue
        new = []
        for key in poly:
            if key not in cache:
                a, b = key
                t = 0.0 if a == b else (cutoff-p[a][1])/(p[b][1]-p[a][1])
                lerp = lambda seq: tuple(x+(y-x)*t for x, y in zip(seq[a], seq[b]))
                pos, norm = lerp(p), lerp(n)
                length = math.sqrt(sum(x*x for x in norm))
                norm = tuple(x/max(length, 1e-10) for x in norm)
                w = {}
                for k, factor in ((a, 1-t), (b, t)):
                    for j, weight in zip(joint[k], weights[k]):
                        w[j] = w.get(j, 0) + factor*weight
                pairs = sorted(w.items(), key=lambda a: -a[1])[:4]
                pairs += [(0, 0)] * (4-len(pairs))
                tot = sum(v for _, v in pairs)
                cache[key] = len(attrs_new["POSITION"])
                attrs_new["POSITION"].append(tuple(x+.0014*y for x, y in zip(pos, norm)))
                attrs_new["NORMAL"].append(norm)
                attrs_new["TEXCOORD_0"].append(lerp(uv))
                attrs_new["JOINTS_0"].append(tuple(j for j, _ in pairs))
                attrs_new["WEIGHTS_0"].append(tuple(v/tot for _, v in pairs))
                attrs_new["COLOR_0"].append((1.0, 0.0, 0.0, sat((pos[1]-.630)/.009)))
            new.append(cache[key])
        for k in range(1, len(new)-1):
            ind_new.extend([(new[0],), (new[k],), (new[k+1],)])
    sp = shell["meshes"][0]["primitives"][0]
    sp["attributes"] = {k: append(shell, shell_data, v, "H" if k == "JOINTS_0" else "f",
                                 "VEC" + str(len(v[0])), k == "POSITION") for k,v in attrs_new.items()}
    sp["indices"] = append(shell, shell_data, ind_new, "H", "SCALAR")
    shell["meshes"][0]["name"] = "Stockings"
    shell["materials"][0] = {"name": "Stocking", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .4}}
    shell.pop("animations", None)
    write_glb(out / "Stockings.glb", shell, shell_data)
    print(f"Body: kept {len(remap)}/{len(p)} vertices, {len(visible)//3} triangles; "
          f"stocking shell: {len(cache)} vertices, {len(ind_new)//3} triangles")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "ArtSource"
    out = src / "_generated"
    out.mkdir(exist_ok=True)
    prepare(src / "human.glb", out)
