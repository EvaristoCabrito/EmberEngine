"""Build volumetric swamp and tundra vegetation for offline review."""
import importlib.util
import json
import math
from pathlib import Path
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
base_path = Path(__file__).with_name("build_ashen_detailed_trees_v01.py")
spec = importlib.util.spec_from_file_location("tree_review", base_path)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

UP = Vector((0, 0, 1))
SET = {
    "swamp-cattails": (2187, 1.45),
    "swamp-sedge": (8004, .86),
    "swamp-fern": (3762, .72),
    "swamp-willow-scrub": (8982, 1.72),
    "tundra-cottongrass": (1681, .44),
    "tundra-dwarf-willow": (6774, .32),
    "tundra-dwarf-birch": (7659, .48),
    "tundra-reindeer-lichen": (5421, .17),
}


class PlantMesh:
    def __init__(self, materials):
        self.verts, self.faces, self.tags, self.uvs = [], [], [], []
        self.materials = materials

    def tube(self, points, widths, thickness, side, material, sides):
        """Closed bent tube with an elliptical section, including flattened leaf blades."""
        start = len(self.verts)
        for i, point in enumerate(points):
            tangent = (points[min(i+1, len(points)-1)] - points[max(i-1, 0)]).normalized()
            lateral = side - tangent * tangent.dot(side)
            if lateral.length < .001:
                lateral = tangent.cross(Vector((0, 1, 0)))
            lateral.normalize()
            depth = tangent.cross(lateral).normalized()
            for j in range(sides):
                phase = math.tau * j/sides
                self.verts.append(tuple(point + lateral * (math.cos(phase)*widths[i])
                                        + depth * (math.sin(phase)*thickness[i])))
        self.faces.append(tuple(start+j for j in reversed(range(sides))))
        self.tags.append(material)
        self.uvs.append(tuple((.5, 0.0) for _ in range(sides)))
        for i in range(len(points)-1):
            a = start+i*sides
            b = a+sides
            for j in range(sides):
                k = (j+1)%sides
                self.faces.append((a+j,a+k,b+k,b+j))
                self.tags.append(material)
                v0,v1=i/(len(points)-1),(i+1)/(len(points)-1)
                u0,u1=j/sides,(j+1)/sides
                self.uvs.append(((u0,v0),(u1,v0),(u1,v1),(u0,v1)))
        end = start+(len(points)-1)*sides
        self.faces.append(tuple(end+j for j in range(sides)))
        self.tags.append(material)
        self.uvs.append(tuple((.5, 1.0) for _ in range(sides)))

    def shoot(self, a, bend, end, radius, material, sides=8, tip=.18, steps=10):
        points=[]; widths=[]
        for i in range(steps+1):
            t=i/steps
            points.append(a*((1-t)**2)+bend*(2*t*(1-t))+end*(t*t))
            widths.append(radius*(tip+(1-tip)*(1-t)**.87))
        self.tube(points,widths,widths,Vector((1,0,0)),material,sides)

    def blade(self, start, direction, rise, spread, width, material, fullness=.84):
        normal=direction.cross(UP).normalized()
        points, widths, thickness = [], [], []
        for i in range(13):
            t=i/12
            points.append(start + direction*(spread*(t**1.47)) + UP*(rise*math.sin(t*math.pi*.63)))
            outline=max(.022, math.sin((.05+.95*t)*math.pi)**fullness)
            widths.append(width*outline)
            thickness.append(max(width*.014, width*(.10-.07*t)*outline))
        self.tube(points,widths,thickness,normal,material,8)

    def ellipsoid(self, at, size, mat, sides=12, rings=8):
        points, widths, depths = [], [], []
        for i in range(rings+1):
            angle = math.pi*i/rings
            span = max(.025,math.sin(angle))
            points.append(at+UP*(-size[2]*math.cos(angle)))
            widths.append(size[0]*span)
            depths.append(size[1]*span)
        self.tube(points,widths,depths,Vector((1,0,0)),mat,sides)

    def object(self,name):
        data=bpy.data.meshes.new(name)
        data.from_pydata(self.verts,[],self.faces)
        for mat in self.materials:
            data.materials.append(mat)
        uv=data.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv",[value for face in self.uvs for corner in face for value in corner])
        data.polygons.foreach_set("material_index",self.tags)
        data.polygons.foreach_set("use_smooth",[True]*len(self.faces))
        data.update()
        ob=bpy.data.objects.new(name,data)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def baked_material_photo(source,color,identifier,folder):
    original=bpy.data.images.load(str(source),check_existing=True)
    values=np.empty(len(original.pixels),dtype=np.float32)
    original.pixels.foreach_get(values)
    width,height=original.size
    data=values.reshape(height,width,4)
    subset=data[height//3:height//3+256,width//3:width//3+256,:3]
    luminance=subset @ np.array((.21,.72,.07),dtype=np.float32)
    median=max(.025,float(np.median(luminance)))
    variation=np.clip((luminance/median)**.32,.69,1.31)
    bg=np.ones((*variation.shape,4),dtype=np.float32)
    bg[:,:,:3]=np.clip(variation[:,:,None]*np.asarray(color),0,1)
    photo=bpy.data.images.new(identifier,width=variation.shape[1],height=variation.shape[0],alpha=False,float_buffer=True)
    photo.pixels.foreach_set(bg.ravel())
    path=folder/(identifier+".png")
    photo.filepath_raw=str(path)
    photo.file_format="PNG"
    photo.save()
    bpy.data.images.remove(photo)
    reusable=bpy.data.images.load(str(path))
    reusable.pack()
    return reusable


def palette(out):
    sources={
        "leaf":ROOT/"content/textures/ambientcg/grass-005/grass-005_color_1k.jpg",
        "wood":ROOT/"content/textures/polyhaven/bark_brown_02/bark_brown_02_diff_2k.jpg",
        "lichen":ROOT/"content/textures/polyhaven/lichen_rock/lichen_rock_diff_2k.jpg",
    }
    folder=out/"materials"
    folder.mkdir()
    entries=(
        ("Olive leaf",(.115,.155,.050),.54),
        ("Deep marsh leaf",(.058,.099,.031),.66),
        ("Dry blade",(.30,.200,.087),.88),
        ("Cattail seed head",(.13,.065,.036),.90),
        ("Cold green leaf",(.115,.136,.084),.67),
        ("Willow wood",(.070,.048,.031),.90),
        ("Rusty birch leaf",(.278,.117,.046),.79),
        ("Old cotton",(.68,.62,.47),.93),
        ("Pale lichen",(.414,.452,.375),.98),
        ("Lichen inner stalk",(.245,.273,.207),.94),
        ("Pale marsh leaf",(.143,.174,.076),.60),
    )
    out=[]
    for index,(name,color,roughness) in enumerate(entries):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(*color,1)
        bsdf.inputs["Roughness"].default_value=roughness
        category="wood" if index in (3,5) else ("lichen" if index in (7,8,9) else "leaf")
        image=mat.node_tree.nodes.new("ShaderNodeTexImage")
        image.image=baked_material_photo(sources[category],color,f"plant-albedo-{index:02}",folder)
        mat.node_tree.links.new(image.outputs["Color"],bsdf.inputs["Base Color"])
        if name in {"Cattail seed head","Old cotton","Pale lichen"}:
            noise=mat.node_tree.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value=95
            noise.inputs["Detail"].default_value=3
            bump=mat.node_tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value=.32
            bump.inputs["Distance"].default_value=.0025
            mat.node_tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
            mat.node_tree.links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
        out.append(mat)
    return out


def horizontal(rng):
    angle=rng.uniform(0,math.tau)
    return Vector((math.cos(angle),math.sin(angle),0))


def base_points(rng,count,radius):
    return [horizontal(rng)*(radius*math.sqrt(rng.random())) for _ in range(count)]


def grasses(mesh,rng,height,kind):
    cottongrass=kind=="tundra-cottongrass"
    cattails=kind=="swamp-cattails"
    tuft=.13 if cottongrass else .23
    leaves=155 if kind=="swamp-sedge" else 90
    for start in base_points(rng,leaves,tuft):
        mat=rng.choices((4,2) if cottongrass else (0,1,2,10),k=1)[0]
        mesh.blade(start,horizontal(rng),rng.uniform(.24,.85)*height,rng.uniform(.14,.54)*height,
                   rng.uniform(.005,.014)*height,mat,.62)
    if not (cottongrass or cattails):
        return
    for start in base_points(rng,13 if cottongrass else 7,tuft*.85):
        direction=horizontal(rng)
        head=start+direction*rng.uniform(.03,.16)*height+UP*rng.uniform(.75,.99)*height
        mesh.shoot(start,start.lerp(head,.45)+direction*.025,head,.004 if cottongrass else .009,4 if cottongrass else 0,
                   tip=.72,sides=10)
        if cattails:
            center=head+UP*.107
            mesh.ellipsoid(center,(.027,.026,.116),3,sides=20,rings=18)
            mesh.shoot(head,head+UP*.12,head+UP*.24,.006,2,sides=8)
            continue
        for j in range(36):
            angle=horizontal(rng)
            center=head + angle*rng.uniform(0,.020)+UP*rng.uniform(-.009,.025)
            radius=rng.uniform(.003,.007)
            mesh.ellipsoid(center,(radius,radius*.72,rng.uniform(.012,.020)),7,sides=8,rings=5)


def fern(mesh,rng,height):
    for i in range(29):
        direction=horizontal(rng)
        side=direction.cross(UP)
        scale=rng.uniform(.56,1.15)
        root=direction*rng.uniform(0,.095)
        def spine(t):
            return root+direction*(height*scale*.98*t)+UP*(height*scale*math.sin(t*math.pi*.68))
        joints=[spine(j/17) for j in range(18)]
        radii=[.012*scale*(.09+.91*(1-j/17)) for j in range(18)]
        mesh.tube(joints,radii,radii,side,1,10)
        # Each pair is represented by curved closed leaflets around the rachis.
        for j in range(2,16):
            t=j/17
            center=spine(t)
            for sign in (-1,1):
                span=scale*height*(.26*math.sin(math.pi*t)**.82+.02)
                outward=(side*sign+direction*.43).normalized()
                offset=center+direction*rng.uniform(-.014,.014)
                mesh.blade(offset,outward,span*.26,span,span*.145,
                           rng.choice((0,1,10) if i%8 else (2,10)),.63)


def shrub(mesh,rng,height,kind):
    wet=kind=="swamp-willow-scrub"
    birch=kind=="tundra-dwarf-birch"
    blades=(6,4,2) if birch else ((0,4,10) if wet else (4,4,10))
    trunks=13 if wet else 17
    for start in base_points(rng,trunks,.32 if wet else .17):
        direction=horizontal(rng)
        tip=start+direction*height*rng.uniform(.19,.62)+UP*height*rng.uniform(.52,1.04)
        mid=start.lerp(tip,.5)+UP*height*.14
        mesh.shoot(start,mid,tip,height*(.025 if wet else .019),5,sides=10)
        for j in range(5):
            t=(j+1)/6
            anchor=start*((1-t)**2)+mid*(2*t*(1-t))+tip*(t*t)
            move=(direction*.44+horizontal(rng)).normalized()
            outer=anchor+move*height*rng.uniform(.13,.33)+UP*height*rng.uniform(.02,.19)
            elbow=anchor.lerp(outer,.5)+UP*height*.036
            mesh.shoot(anchor,elbow,outer,height*.009,5)
            for k in range(7):
                u=(k+1)/8
                pos=anchor*((1-u)**2)+elbow*(2*u*(1-u))+outer*(u*u)
                dirleaf=(move*.55+horizontal(rng)).normalized()
                length=rng.uniform(.065,.15)*height*(1.9 if not wet else 1.0)
                mesh.blade(pos,dirleaf,length*.37,length,length*(.16 if wet else .28),rng.choice(blades),.87)


def lichen(mesh,rng,height):
    def grow(start,heading,length,rad,depth):
        curled=(heading+horizontal(rng)*.35+UP*.32).normalized()
        end=start+heading*length
        control=start.lerp(end,.56)+UP*length*.13
        mesh.shoot(start,control,end,rad,8 if depth<2 else 9,sides=8,tip=.47 if depth else .21,steps=6)
        if depth:
            for _ in range(2 if depth==3 else 3):
                direction=(curled+horizontal(rng)*rng.uniform(.4,.83)).normalized()
                grow(end,direction,length*rng.uniform(.53,.74),rad*.69,depth-1)
    for start in base_points(rng,110,height*1.84):
        direction=(UP+horizontal(rng)*rng.uniform(.08,.38)).normalized()
        grow(start,direction,height*rng.uniform(.22,.47),height*rng.uniform(.022,.036),3)


def main():
    out=Path(sys.argv[sys.argv.index("--")+1])
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    camera=review.review_camera(scene)
    for obj in scene.objects:
        if obj.type=="LIGHT":
            obj.location *= .14
            obj.data.energy *= .018
            obj.data.size *= .18
            obj.rotation_euler=(Vector((0,0,.45))-obj.location).to_track_quat("-Z","Y").to_euler()
    materials=palette(out)
    results={}
    for kind,(seed,height) in SET.items():
        rng=random.Random(seed)
        shape=PlantMesh(materials)
        if kind=="swamp-fern":
            fern(shape,rng,height)
        elif kind=="tundra-reindeer-lichen":
            lichen(shape,rng,height)
        elif kind in {"swamp-willow-scrub","tundra-dwarf-willow","tundra-dwarf-birch"}:
            shrub(shape,rng,height,kind)
        else:
            grasses(shape,rng,height,kind)
        name=kind+"-v01"
        ob=shape.object(name)
        axes=list(zip(*shape.verts))
        dimensions=[max(axis)-min(axis) for axis in axes]
        for v in ob.data.vertices:
            v.co.z-=min(axes[2])
        triangles=sum(len(f)-2 for f in shape.faces)
        folder=out/kind
        folder.mkdir()
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        bpy.ops.export_scene.gltf(filepath=str(folder/f"{name}.glb"),export_format="GLB",use_selection=True,export_yup=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/f"{name}.blend"))
        size=max(dimensions)
        for tag,direction,zoom in (("three-quarter",(1,-2,1.1),1.33),("side",(2,1,.61),1.33),
                                   ("back",(-1,2,1.12),1.33),("detail",(1,-2,1.4),.74)):
            target=Vector((0,0,dimensions[2]*.46))
            camera.location=target+Vector(direction)*size*2.0
            camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale=size*zoom
            scene.render.filepath=str(folder/f"{tag}.png")
            bpy.ops.render.render(write_still=True)
        results[kind]={"width":max(dimensions[:2]),"height":dimensions[2],"triangles":triangles}
        print(name,results[kind],flush=True)
        bpy.data.objects.remove(ob,do_unlink=True)
    with (out/"review.json").open("x",encoding="utf8") as file:
        json.dump(results,file,indent=2)


if __name__=="__main__":
    main()