"""Build five leafy review trees from fresh branches and approved photographed leaf blades."""
import importlib.util
import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[3]
LEAVES = ROOT / "content/models/forest/mature-tree-v04-photo.glb"
BASE = Path(__file__).with_name("build_ashen_detailed_trees_v01.py")
loader = importlib.util.spec_from_file_location("branch_geometry", BASE)
branch = importlib.util.module_from_spec(loader)
loader.loader.exec_module(branch)

# The trunk heights are in scene units. Each mature blade keeps the source's own UVs.
TREES = {
    "wisp-willow": dict(seed=422, height=7.3, radius=.48, first=.33, limbs=13, spread=(53, 76),
                        reach=.49, broken=.23, fork=.55, lean=.25, droop=.20, density=6, leaf=.21, narrow=.52,
                        tint=(.70,.80,.64,1), bark="bark_brown_02"),
    "wisp-alder": dict(seed=239, height=6.9, radius=.29, first=.28, limbs=12, spread=(39, 68),
                       reach=.42, broken=.18, fork=.31, lean=.12, droop=.00, density=5, leaf=.16, narrow=.96,
                       tint=(.72,.82,.68,1), bark="chinese_hackberry_bark"),
    "plains-oak": dict(seed=753, height=8.3, radius=.56, first=.34, limbs=14, spread=(61, 84),
                       reach=.61, broken=.05, fork=.54, lean=.06, droop=.00, density=15, leaf=.20, narrow=1.05,
                       tint=(.98,.99,.79,1), bark="jolcham_oak_bark_01"),
    "plains-hawthorn": dict(seed=830, height=4.8, radius=.26, first=.25, limbs=15, spread=(55, 81),
                            reach=.62, broken=.07, fork=.24, lean=.29, droop=.00, density=13, leaf=.12, narrow=.89,
                            tint=(.86,.91,.67,1), bark="japanese_zelkova_bark"),
    "forest-birch": dict(seed=493, height=9.6, radius=.23, first=.39, limbs=12, spread=(34, 62),
                         reach=.32, broken=.04, fork=.23, lean=.08, droop=.06, density=10, leaf=.14, narrow=.88,
                         tint=(.80,.92,.72,1), bark="bark_platanus"),
}


def leaf_library():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(LEAVES))
    imported = set(bpy.data.objects) - before
    leaf = next(ob for ob in imported if ob.type == "MESH"
                and any(mat.name.startswith("Leaves |") for mat in ob.data.materials))
    data = leaf.data
    material = data.materials[0].copy()
    edges = [[] for _ in data.vertices]
    for edge in data.edges:
        a, b = edge.vertices
        edges[a].append(b)
        edges[b].append(a)
    polys = [[] for _ in data.vertices]
    for poly in data.polygons:
        polys[poly.vertices[0]].append(poly)
    seen = set()
    samples = []
    for initial in range(len(data.vertices)):
        if initial in seen:
            continue
        group = [initial]
        seen.add(initial)
        for i in group:
            for j in edges[i]:
                if j not in seen:
                    seen.add(j)
                    group.append(j)
        if not 4 <= len(group) <= 60:
            continue
        faces = [p for i in group for p in polys[i]]
        if len(faces) < 3:
            continue
        xyz = [data.vertices[i].co.copy() for i in group]
        center = sum(xyz, Vector()) / len(xyz)
        normal = sum((p.normal * p.area for p in faces), Vector()).normalized()
        if normal.length < .01:
            normal = max(faces, key=lambda polygon: polygon.area).normal.copy()
        axis = max((p-center for p in xyz), key=lambda v:v.length_squared)
        axis = (axis - normal * normal.dot(axis)).normalized()
        side = normal.cross(axis).normalized()
        if min(axis.length, side.length) < .5:
            continue
        length = max(p.dot(axis) for p in xyz) - min(p.dot(axis) for p in xyz)
        if length < .001:
            continue
        coords = [((p-center).dot(axis)/length, (p-center).dot(side)/length,
                   (p-center).dot(normal)/length) for p in xyz]
        index = {old:i for i,old in enumerate(group)}
        indices = [tuple(index[i] for i in p.vertices) for p in faces]
        uvs = [[tuple(data.uv_layers.active.data[i].uv) for i in p.loop_indices] for p in faces]
        samples.append((coords, indices, uvs))
        if len(samples) == 36:
            break
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    if len(samples) < 8:
        raise ValueError(f"Too few intact photographed leaf blades: {len(samples)}")
    return samples, material


def tinted_leaves(base, spec, key):
    mat = base.copy()
    mat.name = key + " | photographed leaf blades"
    graph = mat.node_tree
    bsdf = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED")
    color = bsdf.inputs["Base Color"]
    if color.links:
        link = color.links[0]
        source = link.from_socket
        graph.links.remove(link)
        tint = graph.nodes.new("ShaderNodeMixRGB")
        tint.blend_type = "MULTIPLY"
        tint.inputs[0].default_value = 1
        tint.inputs[2].default_value = spec["tint"]
        graph.links.new(source, tint.inputs[1])
        graph.links.new(tint.outputs[0], color)
    return mat


def add_canopy(tree, tips, samples, material, spec):
    rng = random.Random(spec["seed"] + 12)
    vertices, faces, uvs = [], [], []
    for origin, stem, breadth in tips:
        if origin.z < spec["height"] * .29:
            continue
        if spec["density"] < 8 and rng.random() < .22:
            continue
        anchor = stem.lerp(origin, rng.uniform(.20,.87))
        radius = min(.54, max(.15, breadth * .51))
        for i in range(spec["density"]):
            leaf, polygons, atlas = rng.choice(samples)
            offset = Vector(tuple(rng.gauss(0,radius*.52) for _ in range(3)))
            if spec["droop"]:
                offset.z -= abs(offset.z) + spec["droop"] * rng.uniform(.3,1.7)
            pos = anchor + offset
            direction = offset + Vector((0,0,-spec["droop"]*.5))
            if direction.length < .001:
                continue
            direction.normalize()
            normal = direction.cross(Vector((0,0,1))).normalized()
            if normal.length < .1:
                normal = Vector((0,1,0))
            normal = Quaternion(direction,rng.uniform(-1.2,1.2)) @ normal
            side = normal.cross(direction).normalized()
            size = spec["leaf"] * rng.uniform(.7,1.28)
            start = len(vertices)
            vertices.extend(pos + size * (x*direction + y*side*spec["narrow"] + z*normal) for x,y,z in leaf)
            faces.extend(tuple(start+i for i in p) for p in polygons)
            uvs.extend(atlas)
    if len(faces) < 1200:
        raise ValueError("The new tree canopy has too few physical leaf surfaces.")
    geometry = bpy.data.meshes.new("Individual sculpted and textured leaves")
    geometry.from_pydata(vertices, [], faces)
    geometry.materials.append(material)
    uv = geometry.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [value for face in uvs for point in face for value in point])
    geometry.update()
    canopy = bpy.data.objects.new("Individually textured leaves", geometry)
    bpy.context.scene.collection.objects.link(canopy)
    bpy.ops.object.select_all(action="DESELECT")
    tree.select_set(True)
    canopy.select_set(True)
    bpy.context.view_layer.objects.active = tree
    bpy.ops.object.join()
    return len(faces)


def build(key, spec, samples, base_material):
    tips = []
    original = branch.BranchMesh
    original_path = branch.path

    class LeafBranches(original):
        def tube(self, pts, radii, sides, **kwargs):
            if sides <= branch.SIDES[3] and not kwargs.get("cap"):
                breadth = (pts[-1] - pts[0]).length
                tips.append((pts[-1].copy(), pts[len(pts)//2].copy(), breadth))
            return super().tube(pts, radii, sides, **kwargs)

    def path(rng, start, direction, length, segs, gnarl, lift):
        points = original_path(rng,start,direction,length,segs,gnarl,lift)
        if spec["droop"] and segs <= branch.SEGS[2]:
            for i,point in enumerate(points):
                point.z -= length * spec["droop"] * (i/segs)**2
        return points

    branch.BranchMesh = LeafBranches
    branch.path = path
    branch.BARK = ROOT / "content/textures/polyhaven" / spec["bark"]
    branch.TINT = (.79,.75,.68,1) if key == "forest-birch" else (.69,.60,.52,1)
    try:
        bark = branch.bark_material()
        if key == "forest-birch":
            cluster = LeafBranches()
            rng = random.Random(spec["seed"])
            for angle, scale in ((.1, 1.0), (2.0, .88), (4.15, .77)):
                x, y = math.cos(angle), math.sin(angle)
                start = Vector((.10*x, .10*y, 0))
                direction = Vector((.13*x, .13*y, 1))
                branch.stem(cluster,rng,start,direction,spec["height"]*scale,spec["radius"]*scale,
                            0,spec,spec["first"],spec["limbs"]//2,roots=(0,))
            tree = cluster.to_object(key,bark)
        else:
            tree = branch.build(key,spec,bark)
    finally:
        branch.BranchMesh = original
        branch.path = original_path

    # Open-plains specimens lean while keeping the trunk foot centred at X/Y zero.
    for vertex in tree.data.vertices:
        vertex.co.x += spec["lean"] * vertex.co.z * (vertex.co.z/spec["height"])**.67 if vertex.co.z > 0 else 0
    shifted = [(p + Vector((max(0,p.z)*spec["lean"]*(max(0,p.z)/spec["height"])**.67,0,0)),
                q + Vector((max(0,q.z)*spec["lean"]*(max(0,q.z)/spec["height"])**.67,0,0)), l) for p,q,l in tips]
    leaf_faces = add_canopy(tree,shifted,samples,tinted_leaves(base_material,spec,key),spec)
    return tree, leaf_faces


def main():
    out = Path(sys.argv[sys.argv.index("--")+1])
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    camera = branch.review_camera(bpy.context.scene)
    samples, material = leaf_library()
    report = {}
    for key,spec in TREES.items():
        tree, leaves = build(key,spec,samples,material)
        tree.name = f"{key}-leafy-v01"
        box = list(zip(*(v.co[:] for v in tree.data.vertices)))
        low,high = min(box[2]),max(box[2])
        height = high-low
        width = max(max(axis)-min(axis) for axis in box[:2])
        for vertex in tree.data.vertices:
            vertex.co.z -= low
        folder = out/key
        folder.mkdir()
        bpy.ops.object.select_all(action="DESELECT")
        tree.select_set(True)
        bpy.context.view_layer.objects.active = tree
        stem = folder/tree.name
        bpy.ops.export_scene.gltf(filepath=str(stem.with_suffix(".glb")),export_format="GLB",use_selection=True,export_yup=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(stem.with_suffix(".blend")))
        full = max(height*1.17,width*1.31)
        for label,position,z,scale in (
                ("three-quarter",(12,-17,10),height*.5,full), ("front",(0,-19,8),height*.5,full),
                ("branch",(9,-12,7),height*.63,height*.54), ("base",(5,-8,3),height*.14,height*.44)):
            camera.location=position
            camera.rotation_euler=(Vector((0,0,z))-camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale=scale
            bpy.context.scene.render.filepath=str(folder/f"{label}.png")
            bpy.ops.render.render(write_still=True)
        report[key] = dict(height=height,width=width,leaf_faces=leaves,
                           triangles=sum(len(p.vertices)-2 for p in tree.data.polygons))
        print(key,report[key],flush=True)
        bpy.data.objects.remove(tree,do_unlink=True)
    with (out/"review.json").open("x",encoding="utf8") as stream:
        json.dump(report,stream,indent=2)


if __name__ == "__main__":
    main()