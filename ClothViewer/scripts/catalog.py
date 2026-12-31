"""Asset catalog for ClothViewer: clothes (tops/dresses) and hairstyles, all CC0 from MakeHuman-2."""
import glob
import os
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def _folder(pattern):
    hits = sorted(glob.glob(str(ASSETS / pattern), recursive=True))
    return hits[0] if hits else None


def _obj(folder):
    if not folder:
        return None
    hits = sorted(glob.glob(os.path.join(folder, "*.obj")))
    return hits[0] if hits else None


# (key, label, folder glob, is_hair, rough, tint)
# Light, soft tops come first; the last three are the older MakeHuman dresses kept as extra options.
CLOTHES = [
    ("offshoulder_top", "白色一字肩长袖上衣", "clothes/offshoulder_longsleeve_top", False, 0.66, None),
    ("lace_up_blouse", "白色系带衬衫", "clothes/lace_up_blouse", False, 0.60, None),
    ("spaghetti_top", "白色细吊带背心", "clothes/spaghetti_strap_tank_top", False, 0.60, None),
    ("tank_top_02", "白色罗纹背心", "clothes/tank_top_02", False, 0.72, None),
    ("v_neck_top", "白色V领短袖", "clothes/v_neck_top", False, 0.70, None),
    ("sleeveless_shirt", "白色无袖衬衫", "clothes/sleeveless_shirt", False, 0.66, None),
    ("sequin_top", "亮片抹胸短裙", "clothes/sequind_bodikon_dress", False, 0.35, None),
    ("shift_dress", "黑色无袖直筒短裙", "clothes/shift_dress", False, 0.8, None),
    ("elegant_suit", "条纹衬衫+半裙套装", "clothes/female_elegantsuit01", False, 0.8, None),
]

HAIRS = [
    ("long01", "长直发", "hair/long01", True, 0.45, None),
    ("ponytail01", "马尾", "hair/ponytail01", True, 0.45, None),
    ("blunt_bob", "短波波", "hair/blunt_bob", True, 0.45, None),
    ("twintails", "双马尾", "hair/twintails", True, 0.45, None),
]


def resolve(entry):
    key, label, pattern, is_hair, rough, tint = entry
    folder = _folder(pattern)
    obj = _obj(folder)
    return {"key": key, "label": label, "folder": folder, "obj": obj, "is_hair": is_hair, "rough": rough, "tint": tint}
