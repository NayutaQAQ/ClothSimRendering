"""Print useful mesh and rig metadata without loading any external code."""
import json
import struct
import sys
from pathlib import Path

b = Path(sys.argv[1]).read_bytes()
j = json.loads(b[20:20 + struct.unpack_from("<I", b, 12)[0]])
for key in ("scenes", "meshes", "materials", "images"):
    print(key, json.dumps(j.get(key, []), ensure_ascii=False)[:6000])
print("nodes", [(i, n.get("name"), n.get("translation"), n.get("rotation"))
                for i, n in enumerate(j["nodes"]) if i < 120])
print("clips", [n["name"] for n in j.get("animations", [])])
for mesh in j["meshes"]:
    for p in mesh["primitives"]:
        for field in ("POSITION", "TEXCOORD_0"):
            a = j["accessors"][p["attributes"][field]]
            print(field, a.get("min"), a.get("max"), a["count"])
