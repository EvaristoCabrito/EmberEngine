"""Build six new phototextured leafless trees; offline black previews only."""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Quaternion, noise

ROOT = Path(__file__).resolve().parents[3]
BARK = ROOT / 'content/textures/polyhaven/bark_brown_02'
TINT = (0.60, 0.47, 0.43, 1.0)  # dead, dark bark
TILE = 2.0  # metres of bark one texture repeat covers

SIDES = [48, 26, 16, 12, 8]
SEGS = [60, 25, 16, 10, 6]

# one entry per tree: what makes its outline different from the others
TREES = {
    "oak": dict(seed=701, height=8.2, radius=0.66, first=0.31, limbs=11, spread=(51, 80), reach=0.53, broken=0.13, fork=0.53),
    "snag": dict(seed=828, height=6.4, radius=0.44, first=0.35, limbs=8, spread=(55, 74), reach=0.46, broken=0.55, snapped=True),
    "ash": dict(seed=153, height=10.2, radius=0.31, first=0.48, limbs=11, spread=(31, 55), reach=0.37, broken=0.15),
    "beech": dict(seed=624, height=7.8, radius=0.42, first=0.37, limbs=13, spread=(58, 81), reach=0.54, broken=0.14),
    "fir": dict(seed=844, height=9.0, radius=0.24, first=0.32, limbs=16, spread=(57, 89), reach=0.33, broken=0.34),
    "fungal": dict(seed=492, height=6.0, radius=0.48, first=0.32, limbs=9, spread=(49, 78), reach=0.46, broken=0.42, snapped=True),
}


class Mesh:
    def __init__(self):
        self.verts, self.faces, self.uvs = [], [], []

    def tube(self, pts, radii, sides, shape=None, cap=False, rng=None):
        """A tube along pts. shape(i, angle) scales the radius of ring i at that angle. cap closes a snapped end."""
        n = len(pts)
        tangents = []
        for i in range(n):
            a = pts[max(i - 1, 0)]
            b = pts[min(i + 1, n - 1)]
            tangents.append((b - a).normalized())
        t0 = tangents[0]
        ref = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
        nrm = t0.cross(ref).normalized()
        if abs(t0.z) > 0.9:  # trunks: keep angle 0 on world +X so root lobes land where the roots are
            nrm = Vector((1, 0, 0))
        u_span = max(0.2, 2 * math.pi * radii[0] / TILE)
        if u_span > 0.75:
            u_span = round(u_span) or 1
        rings, vs = [], []
        length = 0.0
        pointed = not cap and radii[-1] < 0.012
        for i in range(n):
            if i:
                q = tangents[i - 1].rotation_difference(tangents[i])
                nrm = (q @ nrm).normalized()
                length += (pts[i] - pts[i - 1]).length
            vs.append(length / TILE)
            if pointed and i == n - 1:
                rings.append([len(self.verts)])
                self.verts.append(pts[i][:])
                break
            bi = tangents[i].cross(nrm).normalized()
            ring = []
            for j in range(sides):
                ang = 2 * math.pi * j / sides
                r = radii[i] * (shape(i, ang) if shape else 1.0)
                p = pts[i] + (nrm * math.cos(ang) + bi * math.sin(ang)) * r
                if cap and i == n - 1:
                    p += tangents[i] * radii[i] * rng.uniform(-0.5, 0.9)
                ring.append(len(self.verts))
                self.verts.append(p[:])
            rings.append(ring)
        for i in range(len(rings) - 1):
            a, b = rings[i], rings[i + 1]
            for j in range(sides):
                k = (j + 1) % sides
                u0, u1 = u_span * j / sides, u_span * (j + 1) / sides
                if len(b) == 1:
                    self.faces.append((a[j], a[k], b[0]))
                    self.uvs.append(((u0, vs[i]), (u1, vs[i]), ((u0 + u1) / 2, vs[i + 1])))
                else:
                    self.faces.append((a[j], a[k], b[k], b[j]))
                    self.uvs.append(((u0, vs[i]), (u1, vs[i]), (u1, vs[i + 1]), (u0, vs[i + 1])))
        # Keep the foot of each branch closed for exact union.
        start_center = len(self.verts)
        self.verts.append(pts[0][:])
        for j in range(sides):
            k = (j + 1) % sides
            self.faces.append((rings[0][k], rings[0][j], start_center))
            self.uvs.append(((0.1, 0.1), (0.2, 0.1), (0.15, 0.2)))
        if not pointed:
            c = len(self.verts)
            self.verts.append((pts[-1] - tangents[-1] * radii[-1] * 0.5)[:])
            last = rings[-1]
            for j in range(sides):
                k = (j + 1) % sides
                self.faces.append((last[j], last[k], c))
                self.uvs.append(((0.1, 0.1), (0.2, 0.1), (0.15, 0.2)))

    def to_object(self, name, material):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        uv = me.uv_layers.new(name='UVMap')
        flat = [c for face in self.uvs for corner in face for c in corner]
        uv.data.foreach_set('uv', flat)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.materials.append(material)
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def path(rng, start, direction, length, segs, gnarl, lift):
    """Points of one limb: it wanders by gnarl each step and bends toward the sky by lift."""
    pts = [start.copy()]
    d = direction.normalized()
    step = length / segs
    for i in range(segs):
        jitter = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))) * gnarl
        d = (d + jitter + Vector((0, 0, lift))).normalized()
        pts.append(pts[-1] + d * step)
    return pts


def taper(r0, segs, tip, power=0.85, collar=False):
    out = []
    for i in range(segs + 1):
        t = i / segs
        r = r0 * (tip + (1 - tip) * (1 - t) ** power)
        if collar:  # thicker where the limb leaves its parent
            r *= 1 + 0.35 * math.exp(-t * 9)
        out.append(r)
    return out


def at(pts, t):
    f = t * (len(pts) - 1)
    i = min(int(f), len(pts) - 2)
    return pts[i].lerp(pts[i + 1], f - i), (pts[i + 1] - pts[i]).normalized(), i, f - i


def limb(mesh, rng, start, direction, length, r0, level, spec, lift):
    broken = level in (1, 2) and rng.random() < spec['broken']
    if broken:
        length *= rng.uniform(0.25, 0.5)
    segs = max(3, SEGS[level] // (2 if broken else 1))
    gnarl = [0.0, 0.15, 0.20, 0.24, 0.26][level]
    pts = path(rng, start, direction, length, segs, gnarl, lift)
    radii = taper(r0, segs, 0.62 if broken else 0.0, collar=True)
    mesh.tube(pts, radii, SIDES[level], cap=broken, rng=rng)
    if level >= 4:
        return
    count = [0, 6, 4, 2][level]
    if broken:
        count = rng.randint(0, 1)
    spin = rng.uniform(0, 6.28)
    for c in range(count):
        t = 0.28 + 0.68 * (c + rng.uniform(0.15, 0.85)) / max(count, 1)
        p, tan, i, f = at(pts, t)
        pr = radii[i] + (radii[i + 1] - radii[i]) * f
        cr = max(0.011, pr * rng.uniform(0.5, 0.72))
        spin += math.radians(137.5 + rng.uniform(-35, 35))
        side = tan.cross(Vector((0, 0, 1)))
        if side.length < 0.05:
            side = Vector((1, 0, 0))
        side = Quaternion(tan, spin) @ side.normalized()
        ang = math.radians(rng.uniform(32, 62))
        d = tan * math.cos(ang) + side * math.sin(ang)
        cl = length * rng.uniform(0.50, 0.72) * (1 - 0.30 * t)
        limb(mesh, rng, p, d, max(cl, 0.18), cr, level + 1, spec, lift * 0.6)


def stem(mesh, rng, start, direction, length, r0, tip, spec, first, limbs, roots=None, cap=False):
    """A trunk or one of the leaders of a forked trunk, and the limbs that leave it."""
    segs = SEGS[0]
    pts = path(rng, start, direction, length, segs, 0.045, 0.22)
    drift = pts[-1] - (start + direction.normalized() * length)
    pts = [p - Vector((drift.x, drift.y, 0)) * (i / segs) * 0.85 for i, p in enumerate(pts)]
    radii = taper(r0, segs, tip, power=0.9)
    off = Vector((spec['seed'] * 3.1, spec['seed'] * 1.7, 0))

    def shape(i, ang):
        h = pts[i].z
        point = Vector((math.cos(ang), math.sin(ang), h * 0.25)) + off
        s = 1 + 0.15 * noise.noise(point * 2.1) + 0.055 * noise.noise(point * 7.0)
        s += 0.025 * math.sin(14 * ang + 0.7 * h)
        if roots:  # only a gentle widening where the trunk meets the ground, no root lobes
            s *= 1 + 0.30 * math.exp(-h / 0.28)
        return s

    mesh.tube(pts, radii, SIDES[0], shape=shape, cap=cap, rng=rng)
    spin = rng.uniform(0, 6.28)
    for c in range(limbs):
        t = first + (0.97 - first) * (c + rng.uniform(0.1, 0.9)) / limbs
        p, tan, i, f = at(pts, t)
        pr = radii[i] + (radii[i + 1] - radii[i]) * f
        spin += math.radians(137.5 + rng.uniform(-25, 25))
        side = Vector((math.cos(spin), math.sin(spin), 0))
        lo, hi = spec['spread']
        ang = math.radians((lo + (hi - lo) * rng.random()) * (1 - 0.40 * (t - first) / (1 - first)))
        d = tan * math.cos(ang) + side * math.sin(ang)
        cr = max(0.03, pr * rng.uniform(0.50, 0.70))
        cl = spec['height'] * spec['reach'] * (1 - 0.5 * (t - first) / (1 - first)) * rng.uniform(0.8, 1.15)
        limb(mesh, rng, p, d, cl, cr, 1, spec, 0.05)
    return pts, radii


def build(name, spec, material):
    rng = random.Random(spec['seed'])
    mesh = BranchMesh()
    h, r = spec['height'], spec['radius']
    nroots = rng.randint(5, 6)
    roots = [2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / nroots for k in range(nroots)]
    up = Vector((0, 0, 1))
    base = Vector((0, 0, 0.0))
    if spec.get('fork'):
        fh = h * spec['fork']
        pts, radii = stem(mesh, rng, base, up, fh + 0.15, r, 0.80, spec, 0.75, 1, roots)
        az = rng.uniform(0, 6.28)
        for k in range(2):
            lean = math.radians(rng.uniform(15, 21))
            d = Vector((math.cos(az + math.pi * k) * math.sin(lean), math.sin(az + math.pi * k) * math.sin(lean),
                        math.cos(lean)))
            stem(mesh, rng, pts[-3], d, (h - fh) * rng.uniform(0.9, 1.05), radii[-1] * (0.78 - 0.1 * k), 0.0, spec,
                 0.22, spec['limbs'] // 2 + 1)
    elif spec.get('snapped'):
        stem(mesh, rng, base, up, h + 0.15, r, 0.52, spec, spec['first'], spec['limbs'], roots, cap=True)
    else:
        stem(mesh, rng, base, up, h + 0.15, r, 0.0, spec, spec['first'], spec['limbs'], roots)
    # no roots (the user, 2026-11-11: "remove the root"): the trunk stands straight on the ground
    obj = mesh.to_object(name, material)
    if name == "fungal":
        add_fungi(obj, spec)
    return obj


def bark_material():
    mat = bpy.data.materials.new('DeadBark')
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

    def image(suffix, data=False):
        img = bpy.data.images.load(str(BARK / f'{BARK.name}_{suffix}_2k.jpg'))
        img.pack()
        if data:
            img.colorspace_settings.name = 'Non-Color'
        node = nt.nodes.new('ShaderNodeTexImage')
        node.image = img
        return node

    tint = nt.nodes.new('ShaderNodeMix')  # the glTF exporter writes this as the base colour factor
    tint.data_type = 'RGBA'
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1.0
    tint.inputs[7].default_value = TINT
    nt.links.new(image('diff').outputs['Color'], tint.inputs[6])
    nt.links.new(tint.outputs[2], bsdf.inputs['Base Color'])
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(image('nor_gl', True).outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Roughness'].default_value = 0.9
    bsdf.inputs['Metallic'].default_value = 0.0
    return mat


class BranchMesh(Mesh):
    """Union the solid trunk and structural limbs, preserving the branch UVs."""

    def __init__(self):
        super().__init__()
        self.structural = []

    def tube(self, pts, radii, sides, **kwargs):
        if sides < SIDES[1]:
            return super().tube(pts, radii, sides, **kwargs)
        component = Mesh()
        component.tube(pts, radii, sides, **kwargs)
        self.structural.append(component)

    def to_object(self, name, material):
        trunk = self.structural[0].to_object(name, material)
        bpy.context.view_layer.objects.active = trunk
        for component in self.structural[1:]:
            limb_obj = component.to_object("limb", material)
            modifier = trunk.modifiers.new("Fused fork", "BOOLEAN")
            modifier.operation = "UNION"
            modifier.solver = "EXACT"
            modifier.object = limb_obj
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            bpy.data.objects.remove(limb_obj, do_unlink=True)
        twig_obj = super().to_object("Twigs", material)
        bpy.ops.object.select_all(action="DESELECT")
        trunk.select_set(True)
        twig_obj.select_set(True)
        bpy.context.view_layer.objects.active = trunk
        bpy.ops.object.join()
        return trunk


def add_fungi(tree, spec):
    rng = random.Random(spec["seed"] + 1)
    mat = bpy.data.materials.new("Dark shelf fungi")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.17, 0.105, 0.065, 1)
    bsdf.inputs["Roughness"].default_value = 0.88
    selected = [tree]
    for angle, h in ((0.1, 1.10), (0.6, 1.25), (1.05, 1.38), (0.45, 1.52), (2.4, 1.7), (2.1, 1.9)):
        reach = 0.39
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16,
                                             location=(reach * math.cos(angle), reach * math.sin(angle), h))
        obj = bpy.context.object
        obj.rotation_euler.z = angle
        obj.scale = (rng.uniform(0.15, 0.25), rng.uniform(0.21, 0.29), rng.uniform(0.036, 0.067))
        obj.data.materials.append(mat)
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        selected.append(obj)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in selected:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = tree
    bpy.ops.object.join()


def review_camera(scene):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 760, 920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Black review")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    scene.render.film_transparent = False
    cam = bpy.data.objects.new("Review camera", bpy.data.cameras.new("Review camera"))
    scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    scene.camera = cam
    for i, (xyz, energy, size) in enumerate((((4,-6,10),1950,7),((-6,-2,5),650,6),((2,6,8),1800,6))):
        light = bpy.data.objects.new(f"Review area {i}", bpy.data.lights.new(f"Review area {i}", "AREA"))
        light.data.energy = energy
        light.data.shape, light.data.size = "DISK", size
        scene.collection.objects.link(light)
        light.location = xyz
        light.rotation_euler = (Vector((0,0,4)) - light.location).to_track_quat("-Z","Y").to_euler()
    return cam


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    destination = Path(args[0])
    destination.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    material = bark_material()
    camera = review_camera(scene)
    report = {}
    for key, spec in TREES.items():
        folder = destination / key
        folder.mkdir()
        tree = build(key, spec, material)
        bpy.ops.object.select_all(action="DESELECT")
        tree.select_set(True)
        bpy.context.view_layer.objects.active = tree
        xyz = list(zip(*(v.co[:] for v in tree.data.vertices)))
        base, top = min(xyz[2]), max(xyz[2])
        for vertex in tree.data.vertices:
            vertex.co.z -= base
        height = top - base
        width = max(max(axis) - min(axis) for axis in xyz[:2])
        triangles = sum(len(poly.vertices)-2 for poly in tree.data.polygons)
        if triangles < 12000:
            raise ValueError(f"{key}: insufficient branch geometry ({triangles} triangles)")
        name = f"ashen-dead-tree-{key}-v01"
        bpy.ops.export_scene.gltf(filepath=str(folder / f"{name}.glb"), export_format="GLB",
                                  use_selection=True, export_yup=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"{name}.blend"))
        views = (
            ("three-quarter", (12,-17,11), height * .50, max(height*1.13,width*1.29)),
            ("front", (0,-20,9), height * .50, max(height*1.13,width*1.29)),
            ("fork", (8,-13,7), height * .62, height*.59),
            ("base", (6,-9,3), height*.14, height*.44),
        )
        for label, location, z, scale in views:
            camera.location = location
            camera.rotation_euler = (Vector((0,0,z)) - camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale = scale
            scene.render.filepath = str(folder / (label + ".png"))
            bpy.ops.render.render(write_still=True)
        report[key] = {"glb": f"{key}/{name}.glb", "height": height, "width": width, "triangles": triangles}
        print("Tree ready:", key, triangles, flush=True)
        bpy.data.objects.remove(tree, do_unlink=True)
    import json
    with (destination / "review.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    main()
