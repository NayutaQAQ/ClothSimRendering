"""Find position-welded GLB islands to identify exported modelling helpers."""
from collections import defaultdict


def islands(pos, indices):
    parents = list(range(len(pos)))

    def find(x):
        while x != parents[x]:
            parents[x] = parents[parents[x]]
            x = parents[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parents[max(a,b)] = min(a,b)

    by_pos = {}
    for k, v in enumerate(pos):
        key = tuple(round(x,6) for x in v)
        if key in by_pos:
            union(k, by_pos[key])
        by_pos[key] = k
    for i in range(0,len(indices),3):
        a,b,c = indices[i:i+3]
        union(a,b)
        union(b,c)
    groups = defaultdict(list)
    for i in range(0,len(indices),3):
        groups[find(indices[i])].extend(indices[i:i+3])
    return sorted(groups.values(), key=len, reverse=True)


if __name__ == "__main__":
    import struct
    from pathlib import Path
    from prepare_model import unpack_glb
    doc, buf = unpack_glb(Path(__file__).resolve().parents[1]/"ArtSource/human.glb")

    def read(i, fmt):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        f = struct.Struct("<"+fmt)
        off=v.get("byteOffset",0)+a.get("byteOffset",0)
        return [f.unpack_from(buf,off+k*f.size) for k in range(a["count"])]

    pr = doc["meshes"][0]["primitives"][0]
    pos = read(pr["attributes"]["POSITION"],"fff")
    ind = [v[0] for v in read(pr["indices"],"H" if doc["accessors"][pr["indices"]]["componentType"]==5123 else "I")]
    for ids in islands(pos,ind)[:45]:
        keys = set(ids)
        print(len(ids)//3,len(keys), f"vtx {min(keys)}-{max(keys)}",
              tuple(round(min(pos[i][j] for i in keys),4) for j in range(3)),
              tuple(round(max(pos[i][j] for i in keys),4) for j in range(3)))
