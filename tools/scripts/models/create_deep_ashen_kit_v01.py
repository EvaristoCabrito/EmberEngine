"""Deep Ashen kit v01: eight 3D pieces made for the three Deep Ashen maps (the user, 2026-12-09: "não se usa mais objetos 2D no jogo
criar objetos 3D novos para os seus mapas, não precisam ser equivalentes aos 2D removidos").

  ember-stone          a boulder split in two, coals alive in the split (its own fire)
  rock-outcrop         slabs of rock leaning out of the ground: laid where the ground steps up, so a height reads as one
  bramble              a dead thorn thicket, bare stems
  cult-totem           the cultists' sign: a post, two crossbars, boards hung from them, stones at its foot
  lean-to              a shelter of branches under a roof of boards
  hollow-ember-stump   the wide hollow stump of a great tree, coals alive inside (its own fire)
  bridge-pier          what stands of the old bridge: courses of cut stone, the top ones fallen
  low-stones           low stones half under the ash, at the foot of a step

Never made here, at the user's word of 2026-11-27 (create_ashen_crossing_kit_v01.py): a charcoal kiln, a burnt fallen trunk. No
hanging roots (2026-12-09: "eu não quero saber de raizes penduradas"). A cairn (stacked stones with a stake and a crossbar) and three
charred stumps were built with these and left out at the user's word on seeing them, 2026-12-09 ("esse aqui nao precisa nao";
"nenhum dos dois, nem o tronco nem a pedra com cruz"): not to be made again.

Headless: blender.exe -b -t 2 -P tools/scripts/models/create_deep_ashen_kit_v01.py
1 unit = one hex radius (a human is 2.65 units); every piece stands on z = 0, centred on the origin, inside one hex, no wider than
ashen_tools.KIT says (the maps were laid out with those widths). Every surface wears a photo texture of content/textures.
Writes content/models/deepashen/<name>-v01.glb and .blend, build/models-tmp/deepashen/manifest.json and one preview picture.
"""
from pathlib import Path
import json
import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector, noise

ROOT = Path(__file__).resolve().parents[3]
VERSION = "v01"
OUT = ROOT / "content" / "models" / "deepashen"
TMP = ROOT / "build" / "models-tmp" / "deepashen"
PREVIEW = ROOT / "work" / f"deep-ashen-kit-{VERSION}-preview.png"
TEX = ROOT / "content" / "textures"
PH, ACG = TEX / "polyhaven", TEX / "ambientcg"
TEXTURE_SIZE = 1024
TMP.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
(ROOT / "work").mkdir(exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0

BARK_M, CUT_M, PLANK_M, ROCK_M, STONE_M, CHAR_M, COAL_M = range(7)
ROCKY = (ROCK_M, STONE_M, COAL_M)


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.cameras, bpy.data.lights, bpy.data.meshes):
        for item in list(block):
            block.remove(item)


def image(path, colour):
    small = TMP / (Path(path).stem + f"-{TEXTURE_SIZE}.jpg")
    if not small.exists():
        src = bpy.data.images.load(str(path))
        src.scale(TEXTURE_SIZE, TEXTURE_SIZE)
        src.filepath_raw = str(small)
        src.file_format = "JPEG"
        src.save()
        bpy.data.images.remove(src)
    img = bpy.data.images.load(str(small), check_existing=True)
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return img


def material(name, colour, normal, rough=None, arm=None, tint=(1, 1, 1), glow=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Metallic"].default_value = 0.0
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image(colour, True)
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs["B"].default_value = (*tint, 1.0)
    links.new(tex.outputs["Color"], mix.inputs["A"])
    links.new(mix.outputs["Result"], shader.inputs["Base Color"])
    ntex = nodes.new("ShaderNodeTexImage")
    ntex.image = image(normal, False)
    nmap = nodes.new("ShaderNodeNormalMap")
    links.new(ntex.outputs["Color"], nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"], shader.inputs["Normal"])
    rtex = nodes.new("ShaderNodeTexImage")
    rtex.image = image(arm or rough, False)
    if arm:
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(rtex.outputs["Color"], sep.inputs["Color"])
        links.new(sep.outputs["Green"], shader.inputs["Roughness"])
    else:
        links.new(rtex.outputs["Color"], shader.inputs["Roughness"])
    if glow:
        etex = nodes.new("ShaderNodeTexImage")
        etex.image = image(glow, True)
        links.new(etex.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 3.0
    return mat


def materials():
    """The kit's surfaces, in slot order (BARK_M ... COAL_M)."""
    ph = lambda n, s: PH / n / f"{n}_{s}_2k.jpg"
    acg = lambda n, s: ACG / n / f"{n}_{s}_2k.jpg"
    return [
        material("Deep Ashen charred bark | Poly Haven bark_brown_02", ph("bark_brown_02", "diff"), ph("bark_brown_02", "nor_gl"),
                 arm=ph("bark_brown_02", "arm"), tint=(0.40, 0.37, 0.36)),
        material("Deep Ashen cut wood | ambientCG Wood060", acg("wood-060", "color"), acg("wood-060", "normalgl"),
                 rough=acg("wood-060", "roughness"), tint=(0.48, 0.44, 0.40)),
        material("Deep Ashen grey boards | ambientCG Planks037A", acg("planks-037a", "color"), acg("planks-037a", "normalgl"),
                 rough=acg("planks-037a", "roughness"), tint=(0.60, 0.58, 0.56)),
        material("Deep Ashen rock | Poly Haven rock_boulder_dry", ph("rock_boulder_dry", "diff"), ph("rock_boulder_dry", "nor_gl"),
                 arm=ph("rock_boulder_dry", "arm"), tint=(0.78, 0.77, 0.77)),
        material("Deep Ashen cut stone | Poly Haven rock_boulder_dry", ph("rock_boulder_dry", "diff"), ph("rock_boulder_dry", "nor_gl"),
                 arm=ph("rock_boulder_dry", "arm"), tint=(0.62, 0.62, 0.63)),
        material("Deep Ashen char | Poly Haven burned_ground_01", ph("burned_ground_01", "diff"), ph("burned_ground_01", "nor_gl"),
                 arm=ph("burned_ground_01", "arm"), tint=(0.75, 0.72, 0.70)),
        material("Deep Ashen live coals | ambientCG Lava004", acg("lava-004", "color"), acg("lava-004", "normalgl"),
                 rough=acg("lava-004", "roughness"), glow=acg("lava-004", "emission")),
    ]


# --- shapes -----------------------------------------------------------------------------------------------------------------------
def tube(bm, uv, pts, radii, sides=8, seed=0.0, mat=BARK_M, cap=CUT_M, wobble=0.12):
    """A limb along the points, its radius given at each: bark round it, a cut face at both ends."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    radii = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    tangents = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    x = tangents[0].orthogonal().normalized()
    rings, along = [], 0.0
    for i in range(n):
        t = tangents[i]
        x = x - t * x.dot(t)
        x = x.normalized() if x.length > 1e-6 else t.orthogonal().normalized()
        y = t.cross(x)
        if i:
            along += (pts[i] - pts[i - 1]).length
        ring = []
        for s in range(sides):
            a = 2 * math.pi * s / sides
            w = 1.0 + wobble * noise.noise(Vector((seed + math.cos(a) * 1.7, seed + math.sin(a) * 1.7, along * 2.3)))
            ring.append(bm.verts.new(pts[i] + (x * math.cos(a) + y * math.sin(a)) * radii[i] * w))
        rings.append((along, ring, x.copy(), y.copy()))
    girth = 2 * math.pi * max(radii)
    for i in range(n - 1):
        (d0, r0, _, _), (d1, r1, _, _) = rings[i], rings[i + 1]
        for s in range(sides):
            nx = (s + 1) % sides
            face = bm.faces.new((r0[s], r0[nx], r1[nx], r1[s]))
            face.material_index = mat
            face.smooth = True
            u0, u1 = s / sides * girth, (s + 1) / sides * girth
            for loop, co in zip(face.loops, ((u0, d0), (u1, d0), (u1, d1), (u0, d1))):
                loop[uv].uv = (co[0] * 0.5 + seed * 0.37, co[1] * 0.5 + seed * 0.61)
    for idx in (0, n - 1):
        _, ring, x, y = rings[idx]
        face = bm.faces.new(ring if idx else list(reversed(ring)))
        face.material_index = cap
        centre = sum((v.co for v in ring), Vector()) / sides
        size = max(radii[idx], 0.02) * 3.0
        for loop in face.loops:
            d = loop.vert.co - centre
            loop[uv].uv = (0.5 + d.dot(x) / size, 0.5 + d.dot(y) / size)


def limb(bm, uv, start, end, radius, taper=0.85, crook=0.5, steps=None, tip=None, **kw):
    """A crooked limb from start to end; `tip` ends it in a broken point of that length."""
    start, end = Vector(start), Vector(end)
    axis = end - start
    length = axis.length
    z = axis.normalized()
    x = z.orthogonal().normalized()
    y = z.cross(x)
    seed = kw.get("seed", 0.0)
    steps = steps or max(3, int(length / 0.28))
    pts, radii = [], []
    for i in range(steps + 1):
        t = i / steps
        ends = math.sin(math.pi * t)  # the crook dies at both ends: the limb starts and ends where it was told
        bend = Vector((noise.noise(Vector((seed, t * length * 0.9, 0.0))), noise.noise(Vector((seed + 7.3, t * length * 0.9, 1.0))), 0.0))
        pts.append(start + z * (t * length) + (x * bend.x + y * bend.y) * radius * crook * ends * 2.0)
        radii.append(radius * (1.0 - (1.0 - taper) * t))
    if tip:
        pts.append(end + z * tip)
        radii.append(radius * 0.12)
    tube(bm, uv, pts, radii, **kw)


def box(bm, uv, centre, size, rot=None, mat=PLANK_M, seed=0.0, jitter=0.0, scale=0.6, rng=None):
    """A sawn board or a cut stone: a box of size (x, y, z) about centre, turned by rot; `jitter` knocks its corners about."""
    rot = rot or Matrix.Identity(3)
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    corners = [Vector((sx * hx, sy * hy, sz * hz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    moved = [c + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * jitter if jitter and rng else c for c in corners]
    verts = [bm.verts.new(Vector(centre) + rot @ c) for c in moved]
    faces = [((0, 1, 3, 2), 1, 2), ((4, 6, 7, 5), 1, 2), ((0, 4, 5, 1), 0, 2), ((2, 3, 7, 6), 0, 2), ((0, 2, 6, 4), 0, 1), ((1, 5, 7, 3), 0, 1)]
    for idx, a, b in faces:
        face = bm.faces.new([verts[i] for i in idx])
        face.material_index = mat
        for loop, i in zip(face.loops, idx):
            c = corners[i]
            u, v = (c[a], c[b]) if size[a] >= size[b] else (c[b], c[a])  # the grain runs along the board
            loop[uv].uv = (u * scale + seed * 0.31, v * scale + seed * 0.17)


def rock(bm, uv, centre, size, seed, mat=ROCK_M, sub=3, cuts=6, rot=None, rough=0.20, flat=()):
    """A boulder about centre, `size` across each way: a ball knocked uneven and broken along a few planes. `flat`: planes it is
    cut by on purpose, (direction, how far from its middle, 0 to 1)."""
    made = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    verts = made["verts"]
    rng = random.Random(int(seed * 1000) + 17)
    planes = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.2, 1))).normalized(), rng.uniform(0.60, 0.86)) for _ in range(cuts)]
    planes += [(Vector(d).normalized(), o) for d, o in flat]
    rot = rot or Matrix.Identity(3)
    half = Vector(size) / 2
    off = Vector((seed, seed * 0.7, seed * 1.3))
    shaped = []
    for v in verts:
        d = v.co.normalized()
        p = d * (1.0 + rough * noise.noise(d * 1.4 + off) + rough * 0.45 * noise.noise(d * 3.3 + off * 2.0))
        for n, o in planes:
            over = p.dot(n) - o
            if over > 0:
                p -= n * over
        shaped.append(p)
    fit = [max(abs(p[i]) for p in shaped) for i in range(3)]  # the boulder fills the box it was given, no more
    for v, p in zip(verts, shaped):
        v.co = Vector(centre) + rot @ Vector((p.x / fit[0] * half.x, p.y / fit[1] * half.y, p.z / fit[2] * half.z))
    for face in {f for v in verts for f in v.link_faces}:
        face.material_index = mat
        face.smooth = True
        face.normal_update()
        n = face.normal
        axis = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != axis]
        for loop in face.loops:
            co = loop.vert.co
            loop[uv].uv = (co[a] * 0.55 + seed * 0.23 + axis * 0.31, co[b] * 0.55 + seed * 0.41)


def bezier(p0, p1, p2, n):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t for t in (i / n for i in range(n + 1))]


def turn(deg, axis="Z"):
    return Matrix.Rotation(math.radians(deg), 3, axis)


# --- the eight pieces -----------------------------------------------------------------------------------------------------------------
def ember_stone(bm, uv, rng):
    # two halves of one boulder, their broken faces toward each other; coals in the split
    rock(bm, uv, (-0.40, 0.02, 0.36), (0.80, 1.05, 1.20), 3.1, flat=[((1, 0.05, 0.1), 0.30)], rot=turn(-6, "Y"))
    rock(bm, uv, (0.42, -0.03, 0.30), (0.74, 0.98, 1.00), 5.7, flat=[((-1, 0.08, 0.05), 0.26)], rot=turn(9, "Y"))
    for i, (x, y, s) in enumerate(((0.0, -0.22, 0.20), (0.03, 0.05, 0.24), (-0.02, 0.30, 0.18), (0.02, -0.42, 0.13))):
        rock(bm, uv, (x, y, 0.05), (s, s * 1.2, s * 0.8), 11.0 + i, mat=COAL_M, sub=2, cuts=3)
    for i, (x, y, s) in enumerate(((-0.55, -0.62, 0.30), (0.60, 0.58, 0.26), (0.10, 0.70, 0.20))):
        rock(bm, uv, (x, y, 0.04), (s, s * 1.3, s * 0.7), 21.0 + i, sub=2, cuts=4)
    return [{"at": [0.0, -0.05, 0.10], "height": 0.55, "radius": 0.16, "turbulence": 0.8}]


def rock_outcrop(bm, uv, rng):
    # strata leaning one way, the tallest behind
    lean = turn(-16, "Y")
    for i, (x, y, sx, sy, sz) in enumerate(((0.28, 0.10, 0.62, 1.10, 2.90), (-0.12, -0.18, 0.58, 1.20, 2.20), (-0.50, 0.12, 0.52, 1.00, 1.50),
                                            (0.10, 0.50, 0.50, 0.62, 1.90), (-0.30, -0.56, 0.60, 0.50, 0.90))):
        rock(bm, uv, (x, y, sz * 0.30), (sx, sy, sz), 31.0 + i * 1.7, rot=lean @ turn(i * 7 - 10), rough=0.16, cuts=7)
    rock(bm, uv, (0.58, -0.50, 0.06), (0.42, 0.50, 0.34), 39.0, sub=2, cuts=4)
    return None


def bramble(bm, uv, rng):
    for i in range(15):
        a = 2 * math.pi * i / 15 + rng.uniform(-0.25, 0.25)
        foot = Vector((math.cos(a) * rng.uniform(0.05, 0.22), math.sin(a) * rng.uniform(0.05, 0.22), -0.04))
        out = rng.uniform(0.45, 0.80)
        top = rng.uniform(0.85, 1.50)
        mid = Vector((math.cos(a) * out * 0.45, math.sin(a) * out * 0.45, top * 0.95))
        end = Vector((math.cos(a + rng.uniform(-0.4, 0.4)) * out, math.sin(a + rng.uniform(-0.4, 0.4)) * out, top * rng.uniform(0.55, 0.9)))
        pts = bezier(foot, mid, end, 6)
        r = rng.uniform(0.020, 0.032)
        tube(bm, uv, pts, [r * (1.0 - 0.75 * k / 6) for k in range(7)], sides=5, seed=61.0 + i, wobble=0.2)
        for k in (2, 4):  # two twigs off each stem
            b = a + rng.uniform(-1.4, 1.4)
            twig = pts[k] + Vector((math.cos(b), math.sin(b), rng.uniform(0.2, 0.9))).normalized() * rng.uniform(0.18, 0.34)
            if twig.x ** 2 + twig.y ** 2 < 0.80 ** 2:
                tube(bm, uv, [pts[k], (pts[k] + twig) / 2 + Vector((0, 0, 0.03)), twig], [r * 0.6, r * 0.45, r * 0.2], sides=4, seed=80.0 + i * 2 + k)
    return None


def cult_totem(bm, uv, rng):
    limb(bm, uv, (0.0, 0.0, -0.05), (0.03, 0.02, 2.78), 0.105, taper=0.78, crook=0.3, seed=71.0, sides=10, tip=0.26)
    limb(bm, uv, (-0.72, 0.03, 2.10), (0.70, -0.02, 2.22), 0.055, taper=0.9, crook=0.3, seed=72.0, sides=7)
    limb(bm, uv, (-0.44, -0.03, 1.52), (0.46, 0.04, 1.44), 0.048, taper=0.9, crook=0.3, seed=73.0, sides=7)
    for i, (x, z, w, h, tilt) in enumerate(((-0.55, 1.78, 0.16, 0.50, 5), (-0.24, 1.72, 0.13, 0.66, -4), (0.30, 1.80, 0.15, 0.56, 3), (0.58, 1.86, 0.12, 0.42, -6),
                                            (-0.30, 1.14, 0.14, 0.52, 4), (0.28, 1.10, 0.16, 0.48, -3))):
        box(bm, uv, (x, 0.07 if i % 2 else -0.07, z), (w, 0.028, h), turn(tilt, "Y"), seed=74.0 + i)
    for i in range(3):  # three stakes leaning on the post
        a = 2 * math.pi * i / 3 + 0.5
        limb(bm, uv, (math.cos(a) * 0.60, math.sin(a) * 0.60, -0.04), (math.cos(a) * 0.08, math.sin(a) * 0.08, 1.05), 0.04, sides=6, seed=77.0 + i, crook=0.3, tip=0.1)
    for i in range(6):
        a = 2 * math.pi * i / 6
        s = rng.uniform(0.20, 0.30)
        rock(bm, uv, (math.cos(a) * 0.42, math.sin(a) * 0.42, 0.04), (s, s * 1.2, s * 0.75), 78.0 + i, sub=2, cuts=4, rot=turn(i * 50))
    return None


def lean_to(bm, uv, rng):
    ridge_z, front, back = 1.66, -0.46, 0.74
    for sx in (-1, 1):  # two forked uprights
        limb(bm, uv, (sx * 0.70, front, -0.05), (sx * 0.66, front + 0.02, ridge_z + 0.20), 0.07, taper=0.8, crook=0.3, seed=81.0 + sx, sides=8)
        limb(bm, uv, (sx * 0.67, front, ridge_z - 0.30), (sx * 0.56, front - 0.10, ridge_z + 0.16), 0.045, sides=6, seed=83.0 + sx, crook=0.2)
    limb(bm, uv, (-0.80, front + 0.01, ridge_z), (0.80, front, ridge_z + 0.03), 0.06, taper=0.9, crook=0.25, seed=85.0, sides=8)
    slope = math.atan2(ridge_z, back - front)
    for i in range(6):  # the rafters, from the ridge down to the ground behind
        x = -0.68 + i * 0.272
        limb(bm, uv, (x, front - 0.06, ridge_z + 0.09), (x + rng.uniform(-0.04, 0.04), back, 0.0), 0.036, sides=6, seed=86.0 + i, crook=0.35, taper=0.85)
    rot = turn(-math.degrees(slope), "X")
    for k in range(5):  # boards across the rafters, weathered, one short
        t = (k + 0.6) / 5.4
        y, z = front + (back - front) * t, ridge_z * (1 - t) + 0.10
        w = 1.50 - (0.34 if k == 2 else 0.0) + rng.uniform(-0.05, 0.05)
        box(bm, uv, ((-0.17 if k == 2 else 0.0) + rng.uniform(-0.03, 0.03), y, z), (w, 0.30, 0.035), rot @ turn(rng.uniform(-2, 2)), seed=90.0 + k)
    for i, (x, y, s) in enumerate(((-0.62, 0.70, 0.26), (0.66, 0.66, 0.22))):  # stones holding the rafters' feet
        rock(bm, uv, (x, y, 0.04), (s, s * 1.3, s * 0.8), 95.0 + i, sub=2, cuts=4)
    return None


def hollow_ember_stump(bm, uv, rng):
    # the wall of a great hollow stump: a jagged rim, bark outside, char inside
    sides, outer, inner = 28, [], []
    for s in range(sides):
        a = 2 * math.pi * s / sides
        n1 = noise.noise(Vector((math.cos(a) * 1.3, math.sin(a) * 1.3, 9.0)))
        n2 = noise.noise(Vector((math.cos(a) * 3.1, math.sin(a) * 3.1, 4.0)))
        ro = 0.56 * (1.0 + 0.10 * n1 + 0.05 * n2)
        h = 0.95 + 0.55 * n1 + 0.30 * abs(n2) + (0.25 if s % 7 == 0 else 0.0)
        gap = 0.32 <= a / (2 * math.pi) <= 0.44  # the side that burnt through: low
        h = 0.30 + 0.12 * abs(n2) if gap else max(0.5, min(1.62, h))
        col_o = [(ro * (1.28 if z == 0 else 1.0), z) for z in (0.0, 0.35 * h, h)]
        outer.append([bm.verts.new((math.cos(a) * r, math.sin(a) * r, z - (0.05 if z == 0 else 0.0))) for r, z in col_o])
        inner.append([bm.verts.new((math.cos(a) * (ro - 0.13) * (1.05 if z == 0 else 1.0), math.sin(a) * (ro - 0.13) * (1.05 if z == 0 else 1.0), max(z, 0.10))) for _, z in col_o])
    for s in range(sides):
        n = (s + 1) % sides
        for k in range(2):
            for quad, mat, vscale in (((outer[s][k], outer[n][k], outer[n][k + 1], outer[s][k + 1]), BARK_M, 0.5),
                                      ((inner[n][k], inner[s][k], inner[s][k + 1], inner[n][k + 1]), CHAR_M, 0.8)):
                face = bm.faces.new(quad)
                face.material_index = mat
                face.smooth = True
                u0, u1 = (s / sides * 3.6, (s + 1) / sides * 3.6) if mat == BARK_M else ((s + 1) / sides * 3.6, s / sides * 3.6)
                for loop, u in zip(face.loops, (u0, u1, u1, u0)):
                    loop[uv].uv = (u * vscale, loop.vert.co.z * vscale)
        rim = bm.faces.new((outer[s][2], outer[n][2], inner[n][2], inner[s][2]))
        rim.material_index = CHAR_M
        for loop in rim.loops:
            loop[uv].uv = (loop.vert.co.x * 0.9 + 0.5, loop.vert.co.y * 0.9 + 0.5)
    floor = bm.faces.new([inner[s][0] for s in range(sides)])
    floor.material_index = CHAR_M
    for loop in floor.loops:
        loop[uv].uv = (loop.vert.co.x * 0.9 + 0.5, loop.vert.co.y * 0.9 + 0.5)
    for i, (x, y, s) in enumerate(((0.0, 0.02, 0.30), (-0.18, -0.14, 0.22), (0.20, -0.10, 0.20), (0.08, 0.22, 0.18), (-0.15, 0.18, 0.16))):
        rock(bm, uv, (x, y, 0.13), (s, s * 1.15, s * 0.6), 101.0 + i, mat=COAL_M, sub=2, cuts=3)
    for k in range(5):  # the root flare
        a = 2 * math.pi * k / 5 + 0.3
        tube(bm, uv, bezier((math.cos(a) * 0.54, math.sin(a) * 0.54, 0.30), (math.cos(a) * 0.70, math.sin(a) * 0.70, 0.16), (math.cos(a) * 0.80, math.sin(a) * 0.80, -0.06), 4),
             [0.13, 0.115, 0.10, 0.08, 0.05], sides=7, seed=105.0 + k, cap=CHAR_M)
    return [{"at": [0.0, 0.0, 0.18], "height": 0.75, "radius": 0.26, "turbulence": 0.9}]


def bridge_pier(bm, uv, rng):
    course, z = 0.30, 0.0
    plan = (((-0.34, 0.66), (0.34, 0.66)), ((-0.50, 0.36), (0.0, 0.62), (0.50, 0.36)), ((-0.34, 0.66), (0.34, 0.66)), ((-0.50, 0.36), (0.0, 0.62)), ((-0.30, 0.70),), ((-0.44, 0.40),))
    for k, row in enumerate(plan):
        for j, (x, w) in enumerate(row):
            box(bm, uv, (x + rng.uniform(-0.015, 0.015), rng.uniform(-0.02, 0.02), z + course / 2), (w - 0.02, 0.80 - (0.04 if k % 2 else 0.0), course - 0.015),
                turn(rng.uniform(-1.5, 1.5)), mat=STONE_M, seed=110.0 + k * 3 + j, jitter=0.022, scale=0.5, rng=rng)
        z += course
    for i, (x, y, w, tz, tx) in enumerate(((0.52, -0.50, 0.42, 25, 14), (0.50, 0.44, 0.36, -40, -10), (0.12, -0.62, 0.34, 70, 8))):  # blocks that fell
        box(bm, uv, (x, y, 0.10), (w, 0.30, 0.26), turn(tz) @ turn(tx, "X"), mat=STONE_M, seed=120.0 + i, jitter=0.022, scale=0.5, rng=rng)
    return None


def low_stones(bm, uv, rng):
    for i, (x, y, sx, sy, sz) in enumerate(((-0.34, 0.20, 0.74, 0.92, 0.58), (0.36, -0.14, 0.62, 0.70, 0.46), (0.02, -0.56, 0.44, 0.40, 0.30),
                                            (0.42, 0.48, 0.36, 0.42, 0.26), (-0.52, -0.42, 0.30, 0.34, 0.22))):
        rock(bm, uv, (x, y, sz * 0.22), (sx, sy, sz), 131.0 + i * 1.9, sub=3 if i < 2 else 2, cuts=5, rot=turn(i * 37), rough=0.18)
    return None


PIECES = [
    ("ember-stone", "Pedra rachada com brasa 3D", ember_stone),
    ("rock-outcrop", "Afloramento de pedra 3D", rock_outcrop),
    ("bramble", "Espinheiro seco 3D", bramble),
    ("cult-totem", "Totem do culto 3D", cult_totem),
    ("lean-to", "Abrigo de galhos 3D", lean_to),
    ("hollow-ember-stump", "Toco oco em brasa 3D", hollow_ember_stump),
    ("bridge-pier", "Pilar de ponte em ruína 3D", bridge_pier),
    ("low-stones", "Pedras baixas na cinza 3D", low_stones),
]


def build(key, maker, mats):
    rng = random.Random(sum(map(ord, key)))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    fire = maker(bm, uv, rng) or []
    # the engine stands a model on its lowest point with its bounds centred on the hex: nothing under z = 0, bounds centred
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=0.0001, plane_co=(0, 0, 0), plane_no=(0, 0, -1), clear_outer=True)
    xs, ys = [v.co.x for v in bm.verts], [v.co.y for v in bm.verts]
    shift = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0.0))
    for v in bm.verts:
        v.co -= shift
    fire = [{**f, "at": [round(f["at"][0] - shift.x, 4), round(f["at"][1] - shift.y, 4), f["at"][2]]} for f in fire]
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    # a rock's broken faces keep their edge
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and all(f.material_index in ROCKY for f in e.link_faces) and e.calc_face_angle(0.0) > math.radians(34)]
    bmesh.ops.split_edges(bm, edges=sharp)
    bm.normal_update()
    name = f"deepashen-{key}-{VERSION}"
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    return obj, fire


def point(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render(objs):
    """Two rows on a pale ash floor, each piece with a person-high post beside it for scale."""
    extras, per_row = [], 4
    for i, obj in enumerate(objs):
        obj.location.x = (i % per_row - (per_row - 1) / 2) * 2.7
        obj.location.y = 2.0 - (i // per_row) * 4.0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=2.65, location=(obj.location.x + 1.12, obj.location.y - 0.2, 1.325))
        extras.append(bpy.context.object)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    floor = bpy.context.object
    fmat = bpy.data.materials.new("Preview ash floor")
    fmat.use_nodes = True
    fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.41, 0.40, 1)
    floor.data.materials.append(fmat)
    extras.append(floor)
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("Preview world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.56, 0.58, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    bpy.ops.object.camera_add(location=(4.0, -15.0, 14.0))
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 15.0
    point(camera, (0, 0.2, 0.9))
    scene.camera = camera
    extras.append(camera)
    for location, power in (((-6, -8, 9), 2000), ((8, -5, 5), 600), ((0, 8, 5), 350)):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.data.energy = power
        light.data.size = 6.0
        point(light, (0, 0, 0.8))
        extras.append(light)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.resolution_x, scene.render.resolution_y = 2000, 1150
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(PREVIEW)
    bpy.ops.render.render(write_still=True)
    for extra in extras:
        bpy.data.objects.remove(extra)
    for obj in objs:
        obj.location.x = obj.location.y = 0.0


reset_scene()
mats = materials()
manifest, built = {}, []
for key, title, maker in PIECES:
    obj, fire = build(key, maker, mats)
    built.append(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    file = f"{key}-{VERSION}.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / file), export_format="GLB", use_selection=True, export_apply=True, export_texcoords=True,
        export_normals=True, export_tangents=True, export_materials="EXPORT", export_image_format="JPEG", export_yup=True,
    )
    bounds = [Vector(c) for c in obj.bound_box]
    lo = [min(b[i] for b in bounds) for i in range(3)]
    hi = [max(b[i] for b in bounds) for i in range(3)]
    manifest[key] = {
        "name": title, "file": file, "blocks": False, "height": round(hi[2] - max(lo[2], 0.0), 3), "width": round(max(hi[0] - lo[0], hi[1] - lo[1]), 3),
        "base": round(lo[2], 4), "centre": [round((lo[0] + hi[0]) / 2, 4), round((lo[1] + hi[1]) / 2, 4)],
        "triangles": len(obj.data.polygons), "fire": fire,
    }
    print(f"DEEPASHEN {key}: x={hi[0] - lo[0]:.3f} y={hi[1] - lo[1]:.3f} z={hi[2] - lo[2]:.3f} base={lo[2]:.3f} triangles={len(obj.data.polygons)}")
(TMP / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f"deep-ashen-kit-{VERSION}.blend"))
render(built)
print("DEEPASHEN done", OUT, PREVIEW)
