"""The Farmlands' fields kit v01 (2026-12-10; the user, of Farmlands 003: "onde estão as plantações, isso parece uma cidade normal e não
uma fazenda", "NUNCA deixar as texturas base peladas de tabuleiro", "CRIAR PLANTAÇÃO DE TRIGO EM 3D, GERAR OS PROMPTS DAS TEXTURAS COMO
VOCÊ PRECISA").

  blender -b -t 2 -P tools/scripts/models/create_farmfields_kit_v01.py -- [name ...] [--replace-final]

Pieces, each content/models/farmfields/<name>-v01.glb, their measures in build/models-tmp/farmfields/manifest.json
(register_farmfields_kit_v01.py reads it). 1 unit = one hex radius (a hex is 1.73 across; a human is 2.65 tall).

  wheat-field     a block of ripe wheat, 7 hexes by 5 rows of hexes (12.12 x 7.5): planting rows of cut-out cards, crossed
  pasture-field   a block of pasture grass, 7 x 5 hexes
  pasture-plot    the same, 3 x 3 hexes
  pasture-row     the same, 3 hexes in a row (the margins along lanes and walls)
  tallgrass-field / tallgrass-plot / tallgrass-row   the same three, of tall grass to the waist (the user, 2026-12-10: "want to make
                  some tall grass too with textures?"): the hills and the board's rim

A block is ONE piece that stands on its middle hex and spreads over all its hexes (make_farmlands_farm.py lays them side by side): a
field of thousands of hexes is a hundred pieces. Nothing is modelled by hand here (the user, the same day, of a fence, a scarecrow and
baskets built from tubes and boxes: "essas merdas mal feitas não"; deleted): every surface is a photograph the user generates
(the prompts: docs/FARMFIELDS_TEXTURE_PROMPTS.md; PNGs with the generator's own alpha, never a colour keyed out here: "esse magenta
não dá"), stood as cards; under the wheat, the wheat seen
from above (farmlands-wheat-v01.jpg, his). A piece is built only once its photographs are in content/models/textures/, never with a
stand-in (the user, 2026-11-05: "Textura em tudo. Se não tiver textura, vai pro lixo").

The mesh builder is the farmhouse kit's (create_farmhouse_kit_v01.py, itself on the Light House kit's): one builder, not a copy.
(FARMFIELDS_TEXTURES / FARMFIELDS_OUT: another folder to read the photographs from / to write to, for a geometry test outside the
project.)
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve()
_source = (HERE.parent / "create_farmhouse_kit_v01.py").read_text(encoding="utf-8")
_cut = _source.find("\n# --- small shared parts")
if _cut < 0:
    raise SystemExit("create_farmhouse_kit_v01.py: the builder's end marker ('# --- small shared parts') is gone")
exec(compile(_source[:_cut], str(HERE.parent / "create_farmhouse_kit_v01.py"), "exec"))  # Farm, MATERIALS, material, T, Rx.., MT, ROOT

import os

import numpy as np

KIT, VERSION = "farmfields", "v01"
OUT = Path(os.environ.get("FARMFIELDS_OUT") or ROOT / "content" / "models" / KIT)
TMP = OUT if os.environ.get("FARMFIELDS_OUT") else ROOT / "build" / "models-tmp" / KIT
PHOTOS = Path(os.environ.get("FARMFIELDS_TEXTURES") or MT)
TMP.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

HEX, ROW = 1.7320508, 1.5   # the step between two hexes of a row, and between two rows
WHEAT_HEIGHT, GRASS_HEIGHT, TALL_HEIGHT = 1.25, 0.46, 1.05   # (a human is 2.65: wheat and tall grass to the waist, pasture to the shin)
PLANTING = 0.5              # between two planting rows

# The photographs (cut-outs carry their alpha): the wheat's row seen from the side, twice; the pasture's fringe; the wheat from above.
WHEAT_SIDES = [PHOTOS / "farmfields-wheat-side-v01.png", PHOTOS / "farmfields-wheat-side-v02.png"]
GRASS_SIDES = [PHOTOS / "farmfields-grass-side-v01.png"]
TALL_SIDES = [PHOTOS / "farmfields-tallgrass-side-v01.png"]
WHEAT_TOP = MT / "farmlands-wheat-v01.jpg"
MATERIALS['wheat-top'] = dict(colour=WHEAT_TOP, rough_v=0.95)


def card_material(key, path, explicit_clip=False):
    """A cut-out photograph (its alpha = the cut): alpha-tested, seen from both sides. Returns it with the crop's width over its
    height in the photograph, and how far up the photograph the crop reaches (0 .. 1)."""
    if key not in _made:
        mat = bpy.data.materials.new(f"Farmfields {key}")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = nodes.get("Principled BSDF")
        shader.inputs["Roughness"].default_value = 0.9
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(path), check_existing=True)
        links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        alpha = tex.outputs["Alpha"]
        if explicit_clip:
            # Blender 5's glTF exporter reads the clip threshold from the shader graph.
            cutoff = nodes.new("ShaderNodeMath")
            cutoff.operation = "GREATER_THAN"
            cutoff.inputs[1].default_value = 0.4
            links.new(alpha, cutoff.inputs[0])
            alpha = cutoff.outputs[0]
        links.new(alpha, shader.inputs["Alpha"])
        mat.blend_method = "CLIP"
        mat.alpha_threshold = 0.4
        mat.use_backface_culling = False
        _made[key] = mat
    # The crop's own top in the photograph (a photograph saved as the generator gave it has an empty band above the tallest ear): the
    # card shows the photograph up to there, so a card's top is the crop's top whichever way the file was saved.
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    rows = np.where((px.reshape(h, w, 4)[..., 3] > 0.5).mean(axis=1) > 0.004)[0]   # (row 0 is the photograph's bottom)
    top = min(h, int(rows[-1]) + 3) / h if len(rows) else 1.0
    return _made[key], w / max(1.0, h * top), top


def block(name, seed, cols, rows, sides, height, key, rows_planted, top=None, height_variation=True, explicit_clip=False):
    """A block of crop over cols x rows hexes, centred on its middle hex. `rows_planted`: the crop stands in planting rows along X
    (wheat); otherwise in tufts turned every way (pasture). `top`: the crop seen from above, a sheet just off the soil under the cards."""
    b = Farm(name, seed)
    r = b.rng
    w, d = cols * HEX, rows * ROW
    cards = []
    for i, path in enumerate(sides, 1):
        card_key = f'{key}-{i}'
        _, aspect, crop_top = card_material(card_key, path, explicit_clip)
        cards.append((b.mi(card_key), aspect, crop_top))

    def card(p0, p1, h, lean):
        """One card from p0 to p1 on the ground, h tall, its top leaning `lean` to its left."""
        mi, aspect, top = cards[r.randrange(len(cards))]
        p0, p1 = Vector(p0), Vector(p1)
        across = Vector((-(p1 - p0).y, (p1 - p0).x, 0)).normalized() * lean
        u0 = r.random()
        u1 = u0 + (p1 - p0).length / (h * aspect)
        b.face((b.v(p0), b.v(p1), b.v(p1 + across + Vector((0, 0, h))), b.v(p0 + across + Vector((0, 0, h)))),
               ((u0, 0), (u1, 0), (u1, top), (u0, top)), mi, False)

    if rows_planted:
        n = round(d / PLANTING)
        for k in range(n):
            y = -d / 2 + (k + 0.5) * PLANTING
            x = -w / 2
            while x < w / 2 - 1e-6:   # the row in lengths of about two hexes, each its own height and its own stretch of the photograph
                x1 = min(w / 2, x + r.uniform(2.6, 4.2))
                if w / 2 - x1 < 1.2:
                    x1 = w / 2
                for lean in (-0.16, 0.16):   # two cards leaning apart: a crest, not a blade
                    card((x, y + r.uniform(-0.04, 0.04), 0), (x1, y + r.uniform(-0.04, 0.04), 0), height * r.uniform(0.93, 1.07), lean)
                x = x1
            x = -w / 2 + r.uniform(0.2, 0.7)
            while x < w / 2 - 0.2:    # short cards across the row: it has body seen along it
                a = r.uniform(-0.5, 0.5)
                y0, y1 = max(-d / 2 + 0.3, y - PLANTING * 0.55), min(d / 2 - 0.3, y + PLANTING * 0.55)   # (behind the field's first and last row: never a card end-on at its edge)
                if y1 - y0 > 0.25:
                    card((x - a * 0.2, y0, 0), (x + a * 0.2, y1, 0), height * r.uniform(0.9, 1.04), r.uniform(-0.08, 0.08))
                x += r.uniform(0.7, 1.1)
    else:
        step = 0.56
        nx, ny = round(w / step), round(d / step)
        for iy in range(ny):
            for ix in range(nx):   # a tuft: three cards through one point, a third of a turn apart, each leaning its own way
                x = -w / 2 + (ix + r.uniform(0.25, 0.75)) * w / nx
                y = -d / 2 + (iy + r.uniform(0.25, 0.75)) * d / ny
                a0, h = r.uniform(0, pi), height * r.uniform(0.75, 1.15) if height_variation else height
                for k in range(3):
                    a, half = a0 + k * pi / 3 + r.uniform(-0.2, 0.2), r.uniform(0.36, 0.52) * max(1.0, height / 0.7)
                    p0 = (max(-w / 2, min(w / 2, x - cos(a) * half)), max(-d / 2, min(d / 2, y - sin(a) * half)), 0)
                    p1 = (max(-w / 2, min(w / 2, x + cos(a) * half)), max(-d / 2, min(d / 2, y + sin(a) * half)), 0)
                    if (Vector(p1) - Vector(p0)).length > 0.3:
                        card(p0, p1, h * r.uniform(0.9, 1.1) if height_variation else h, r.uniform(-0.2, 0.2))
    if top:
        mi, z, inset = b.mi(top), 0.10, 0.0   # (just off the soil: no edge of it shows at the field's side; block to block it is one sheet)
        span = 7 * PLANTING   # the photograph shows seven planting rows across: its rows on the block's rows
        quad = [(-w / 2 + inset, -d / 2 + inset), (w / 2 - inset, -d / 2 + inset), (w / 2 - inset, d / 2 - inset), (-w / 2 + inset, d / 2 - inset)]
        b.face([b.v((x, y, z)) for x, y in quad], [((y + d / 2) / span, x / span) for x, y in quad], mi, False)
    # (The cards keep their own face normals. Tried 2026-12-10: every normal straight up, for one colour under the sun; a card seen
    # from its back then has its normal turned down and goes dark: the field came out in light and dark patches.)
    return b.finish(), dict(footprint='one', blocks=False)


def wheat_field():
    obj, info = block("farmfields-wheat-field", 311, 7, 5, [p for p in WHEAT_SIDES if p.exists()], WHEAT_HEIGHT, 'wheat-card', True, 'wheat-top')
    return obj, dict(info, name='Campo de trigo 3D (7 x 5 hexes)')


def pasture_field():
    obj, info = block("farmfields-pasture-field", 312, 7, 5, GRASS_SIDES, GRASS_HEIGHT, 'grass-card', False)
    return obj, dict(info, name='Pasto 3D (7 x 5 hexes)')


def pasture_plot():
    obj, info = block("farmfields-pasture-plot", 313, 3, 3, GRASS_SIDES, GRASS_HEIGHT, 'grass-card', False)
    return obj, dict(info, name='Pasto 3D (3 x 3 hexes)')


def pasture_row():
    obj, info = block("farmfields-pasture-row", 314, 3, 1, GRASS_SIDES, GRASS_HEIGHT, 'grass-card', False)
    return obj, dict(info, name='Pasto 3D (3 hexes em fila)')


def tallgrass_field():
    obj, info = block("farmfields-tallgrass-field", 315, 7, 5, TALL_SIDES, TALL_HEIGHT, 'tallgrass-card', False)
    return obj, dict(info, name='Capim alto 3D (7 x 5 hexes)')


def tallgrass_plot():
    obj, info = block("farmfields-tallgrass-plot", 316, 3, 3, TALL_SIDES, TALL_HEIGHT, 'tallgrass-card', False)
    return obj, dict(info, name='Capim alto 3D (3 x 3 hexes)')


def tallgrass_row():
    obj, info = block("farmfields-tallgrass-row", 317, 3, 1, TALL_SIDES, TALL_HEIGHT, 'tallgrass-card', False)
    return obj, dict(info, name='Capim alto 3D (3 hexes em fila)')


PHOTO_PIECES = {
    'vegetable-row': ('vegetable-side-v01', 'Fileira de horta 3D', 0.55, False),
    'fence-run': ('fence-side-v01', 'Cerca de madeira 3D', 1.5, True),
    'stonewall-run': ('stonewall-side-v01', 'Muro de pedra seca 3D', 1.1, True),
    'hedge-run': ('hedge-side-v01', 'Sebe 3D', 1.9, True),
    'wildflowers-plot': ('wildflowers-side-v01', 'Flores do campo 3D', 0.5, False),
    'sheaves': ('sheaves-v01', 'Medas de trigo 3D', 1.9, False),
    'scarecrow': ('scarecrow-v01', 'Espantalho 3D', 2.9, False),
    'scarecrow-grim': ('scarecrow-v02', 'Espantalho soturno 3D', 2.9, False),
    'haystack': ('haystack-v01', 'Monte de feno 3D', 3.2, True),
}


def photo_piece(key, path):
    _, label, height, blocks = PHOTO_PIECES[key]
    name = f'farmfields-{key}'
    material = f'{key}-card'
    if key == 'wildflowers-plot':
        obj, _ = block(name, 318, 3, 3, [path], height, material, False, height_variation=False, explicit_clip=True)
    else:
        b = Farm(name, 319)
        _, aspect, top = card_material(material, path, explicit_clip=True)
        mi = b.mi(material)

        def photo_card(half, offset=0, lean=0, cross=False):
            points = [(-half, offset, 0), (half, offset, 0),
                      (half, offset + lean, height), (-half, offset + lean, height)]
            if cross:
                points = [(-y, x, z) for x, y, z in points]
            b.face([b.v(p) for p in points], ((0, 0), (1, 0), (1, top), (0, top)), mi, False)

        if key == 'vegetable-row':
            photo_card(1.5 * HEX, -0.04, -0.16)
            photo_card(1.5 * HEX, 0.04, 0.16)
        elif key.endswith('-run'):
            photo_card(1.5 * HEX, -0.175 if key == 'hedge-run' else 0)
            if key == 'hedge-run':
                photo_card(1.5 * HEX, 0.175)
        else:
            half = height * aspect / 2
            photo_card(half)
            photo_card(half, cross=True)
        obj = b.finish()
    return obj, dict(name=label, footprint='one', blocks=blocks)


ASSETS, WAITING = {}, {}
for _name, _fn, _photo in (('wheat-field', wheat_field, WHEAT_SIDES[0]), ('pasture-field', pasture_field, GRASS_SIDES[0]),
                           ('pasture-plot', pasture_plot, GRASS_SIDES[0]), ('pasture-row', pasture_row, GRASS_SIDES[0]),
                           ('tallgrass-field', tallgrass_field, TALL_SIDES[0]), ('tallgrass-plot', tallgrass_plot, TALL_SIDES[0]),
                           ('tallgrass-row', tallgrass_row, TALL_SIDES[0])):
    if _photo.exists():
        ASSETS[_name] = _fn
    else:
        WAITING[_name] = _photo.name
for _key, (_stem, _, _, _) in PHOTO_PIECES.items():
    _photo = PHOTOS / f'farmfields-{_stem}.png'
    if _photo.exists():
        ASSETS[_key] = lambda key=_key, path=_photo: photo_piece(key, path)
    else:
        WAITING[_key] = _photo.name


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    force = '--replace-final' in argv
    wanted = [a for a in argv if not a.startswith('--')] or list(ASSETS)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    manifest_path = TMP / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    for name, photo_name in WAITING.items():
        print(f"FARMFIELDS {name}: waits for content/models/textures/{photo_name}")
    for key in wanted:
        if key not in ASSETS:
            raise SystemExit(f"{key}: not a piece of this kit, or its photograph is missing ({WAITING.get(key, '?')})")
        glb = OUT / f"{key}-{VERSION}.glb"
        if glb.exists() and not force:
            raise FileExistsError(f"Refusing to overwrite existing file: {glb}")
        obj, info = ASSETS[key]()
        for mat in obj.data.materials:
            mat.name = mat.name.replace("Lighthouse ", "Farmfields ")
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        cut_out = any(m.blend_method == "CLIP" for m in obj.data.materials)
        bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True, export_apply=True, export_texcoords=True,
                                  export_normals=True, export_tangents=True, export_materials="EXPORT",
                                  export_image_format="AUTO" if cut_out else "JPEG", export_yup=True)
        bounds = [Vector(c) for c in obj.bound_box]
        size = [max(p[i] for p in bounds) - min(p[i] for p in bounds) for i in range(3)]
        manifest[key] = dict(info, key=key, file=f"{key}-{VERSION}.glb", height=round(size[2], 3), width=round(max(size[0], size[1]), 3),
                             depth=round(min(size[0], size[1]), 3), triangles=len(obj.data.polygons), materials=[m.name for m in obj.data.materials])
        print(f"FARMFIELDS {key}: x={size[0]:.3f} y={size[1]:.3f} z={size[2]:.3f} faces={len(obj.data.polygons)} materials={len(obj.data.materials)}")
        obj.location.y = (len(manifest) - 1) * 9.0
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    blend = OUT / f"farmfields-kit-{VERSION}.blend"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print("FARMFIELDS done", ", ".join(wanted))


if __name__ == '__main__':
    raise SystemExit(
        'O kit Farmlands de cartões foi aposentado. '
        'Use tools/scripts/models/create_farmfields_solids.py para as peças de cenário.'
    )
