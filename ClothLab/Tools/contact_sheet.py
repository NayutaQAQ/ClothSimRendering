"""Make labeled contact sheets from UE captures (Pillow)."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def assemble(source, names, columns, target):
    width, height = 450, 253
    margin, caption = 12, 30
    rows = (len(names)+columns-1)//columns
    out = Image.new("RGB",(columns*(width+margin)+margin,rows*(height+caption+margin)+margin),"#151c29")
    draw = ImageDraw.Draw(out)
    font = ImageFont.load_default(size=15)
    for i,(filename,label) in enumerate(names):
        x, y = margin+i%columns*(width+margin), margin+i//columns*(height+caption+margin)
        with Image.open(source/f"{filename}.png") as raw:
            assert raw.size == (2560,1440), f"Unexpected frame size: {filename} {raw.size}"
            out.paste(raw.convert("RGB").resize((width,height),Image.Resampling.LANCZOS),(x,y+caption))
        draw.text((x+1,y+5),label,font=font,fill="#e8f1ff")
    out.save(target,quality=94,subsampling=0)


root = Path(sys.argv[1])
names = [("Layered","Opaque skin layer"),("Masked","Dithered shell"),("Translucent","Translucent shell")]
assemble(root, [(f"pose_{pose}_{mode}", f"{pose.upper()} | {title}")
                for pose in ("a","b") for mode,title in names],3,root.parent/"hosiery.jpg")
assemble(root,[("studio_6","01 | Twill / studio light"),("studio_7","02 | Satin / rim light"),
               ("studio_8","03 | Edge strain preview"),("studio_9","04 | Canvas / side light")],
         2,root.parent/"studio.jpg")
