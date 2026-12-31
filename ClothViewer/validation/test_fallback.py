"""Verify automatic fallback from NeDO to legacy Blender Cloth.

Run: ClothViewer/BlenderPortable/blender.exe --background ClothViewer/viewer.blend \
        --python ClothViewer/validation/test_fallback.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ClothViewer" / "validation"))
sys.path.insert(0, str(ROOT / "ClothViewer" / "scripts"))
import cloth_backends as cb  # noqa: E402
import run_cloth_validation as v  # noqa: E402

OUT = ROOT / "ClothViewer" / "validation" / "out"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    scene, collider = v.setup_scene()
    skirt = v.make_skirt("CV_FallbackSkirt")
    results = {}
    # 1) NeDO extension reported unavailable
    cb.nedo_available = lambda: False
    r = cb.bake_with_fallback(scene, skirt, collider, 1, 24, OUT / "fallback_cache")
    results["unavailable"] = {"used": r["used"], "fallback_reason": r["fallback_reason"],
                              "seconds": r["seconds"], "metrics": {k: v for k, v in r["metrics"].items() if k != "frames"}}
    cb.clear_legacy(scene, [skirt], collider)
    scene.frame_set(1)
    # 2) NeDO setup raises
    cb.nedo_available = lambda: True
    def boom(*a, **k):
        raise RuntimeError("simulated NeDO setup failure")
    cb.setup_nedo = boom
    r = cb.bake_with_fallback(scene, skirt, collider, 1, 24, OUT / "fallback_cache")
    results["setup_error"] = {"used": r["used"], "fallback_reason": r["fallback_reason"],
                              "seconds": r["seconds"], "metrics": {k: v for k, v in r["metrics"].items() if k != "frames"}}
    (OUT / "fallback_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FALLBACK_REPORT", json.dumps(results, ensure_ascii=False))
    print("FALLBACK_OK", all(x["used"] == "CLOTH" for x in results.values()))


if __name__ == "__main__":
    main()
