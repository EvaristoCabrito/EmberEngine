"""Piloto TSNC: monta base.png, normal.png e orm.png (R=AO, G=rough, B=metal) de 10 materiais em scratch/tsnc-piloto/fontes.
Só lê content/textures; nada é gravado fora de scratch/tsnc-piloto."""
import os
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX = os.path.join(ROOT, "content", "textures")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes")

POLY = ["aerial_asphalt_01", "bark_brown_02", "brown_mud_rocks_01", "coast_sand_rocks_02"]
ACG = ["bricks-076c", "metal-024", "planks-037a", "rock-030", "tiles-083", "leather-030"]


def gray(path, size, fill):
    if path and os.path.exists(path):
        return Image.open(path).convert("L")
    return Image.new("L", size, fill)


for m in POLY:
    d = os.path.join(TEX, "polyhaven", m)
    o = os.path.join(OUT, m)
    os.makedirs(o, exist_ok=True)
    Image.open(os.path.join(d, f"{m}_diff_2k.jpg")).convert("RGB").save(os.path.join(o, "base.png"))
    Image.open(os.path.join(d, f"{m}_nor_gl_2k.jpg")).convert("RGB").save(os.path.join(o, "normal.png"))
    Image.open(os.path.join(d, f"{m}_arm_2k.jpg")).convert("RGB").save(os.path.join(o, "orm.png"))
    print(m, "ok")

for m in ACG:
    d = os.path.join(TEX, "ambientcg", m)
    o = os.path.join(OUT, m)
    os.makedirs(o, exist_ok=True)
    base = Image.open(os.path.join(d, f"{m}_color_2k.jpg")).convert("RGB")
    base.save(os.path.join(o, "base.png"))
    Image.open(os.path.join(d, f"{m}_normalgl_2k.jpg")).convert("RGB").save(os.path.join(o, "normal.png"))
    ao = gray(os.path.join(d, f"{m}_ambientocclusion_2k.jpg"), base.size, 255)
    rough = gray(os.path.join(d, f"{m}_roughness_2k.jpg"), base.size, 255)
    metal = gray(os.path.join(d, f"{m}_metalness_2k.jpg"), base.size, 0)
    Image.merge("RGB", (ao, rough, metal)).save(os.path.join(o, "orm.png"))
    print(m, "ok", base.size)
