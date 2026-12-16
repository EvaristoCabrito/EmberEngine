"""Build thick Hablock banners and fit the same heraldic textile to both thrones."""
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[3]
loader=importlib.util.spec_from_file_location("hablock",Path(__file__).with_name("build_hablock_architecture_v01.py"))
A=importlib.util.module_from_spec(loader)
loader.loader.exec_module(A)


def cloth(name, width, length, offset, orient, torn):
    cols,rows=48,52
    verts=[]
    faces=[]
    uvs=[]
    for j in range(rows+1):
        t=j/rows
        for i in range(cols+1):
            u=i/cols
            rip=(.08+.13*math.sin(34*u)**2+.07*math.sin(72*u)) if torn else .005
            z=-t*length+t**9*rip
            x=(u-.5)*width+.04*t*math.sin(3*math.pi*t)
            y=(.051*math.sin(7*math.pi*u+.43*t)+.027*math.sin(15*u+4*t))*(.28+.72*t)
            p=Vector((x,y,z))
            if orient=="east":
                p=Vector((y,-x,z))
            verts.append(tuple(Vector(offset)+p))
    for j in range(rows):
        for i in range(cols):
            a=j*(cols+1)+i
            b=a+cols+1
            faces.append((a,b,b+1,a+1))
            uvs.append(((i/cols,1-j/rows),(i/cols,1-(j+1)/rows),
                        ((i+1)/cols,1-(j+1)/rows),((i+1)/cols,1-j/rows)))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    uv=mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv",[value for face in uvs for corner in face for value in corner])
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    thickness=ob.modifiers.new("Physical cloth thickness","SOLIDIFY")
    thickness.thickness=.022 if width>.5 else .011
    thickness.use_rim=True
    bpy.ops.object.modifier_apply(modifier=thickness.name)
    return A.finish(ob,name,"torn" if torn else "cloth")


def banner(wall,broken):
    wood="char" if broken else "wood"
    iron="rust" if broken else "iron"
    top=2.55 if not wall else 1.84
    if not wall:
        A.rod("Oak standard post",(0,.135,0),(0,.135,top+.16),.062,wood,32)
        A.rod("Forged post cap",(0,.135,top+.12),(0,.135,top+.23),.034,iron,20)
        A.block("Counterweighted stone foot",(0,.137,.12),(.39,.39,.24),"stone",bevel=.039)
    else:
        for x in (-.35,.35):
            A.rod("Wall mount",(x,.04,top),(x,.26,top),.035,iron,24)
            A.block("Wall mount plate",(x,.26,top),(.115,.044,.16),iron)
    A.rod("Banner crossbar",(-.48,0,top),(.48,0,top-.025*broken),.041,iron,24)
    cloth("Hanging cloth with woven crest",.82,1.46,(0,.021,top-.017),"south",broken)


def glb(path):
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True)


def main():
    output=Path(sys.argv[sys.argv.index("--")+1])
    textures=Path(sys.argv[sys.argv.index("--")+2])
    output.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from io_scene_gltf2.blender.imp.pbrMetallicRoughness import get_settings_group
    get_settings_group()
    A.materials()
    for material in ("cloth","torn"):
        source=[textures/f"{material}-{kind}.png" for kind in ("albedo","normal","arm")]
        A.P[material]=A.photo_material("Hablock embroidered arms "+material,*source)
    scene=bpy.context.scene
    cam=A.review.review_camera(scene)
    entries={}
    work=[(f"banner-{kind}-{era}",kind=="wall",era=="present")
          for era in ("past","present") for kind in ("post","wall")]
    work.extend((("throne-past",None,False),("throne-present",None,True)))
    if "--thrones-only" in sys.argv:
        work=[entry for entry in work if entry[1] is None]
    for key,wall,broken in work:
        previous=set(scene.objects)
        if wall is None:
            src=ROOT/"build/meshes/hablock-pbr-review-v01"/f"hablock-{key}-v03.glb"
            bpy.ops.import_scene.gltf(filepath=str(src))
            bpy.context.view_layer.update()
            coords=[obj.matrix_world@Vector(v) for obj in set(scene.objects)-previous if obj.type=="MESH" for v in obj.bound_box]
            throne=[obj for obj in set(scene.objects)-previous if obj.type=="MESH"]
            center_y=(max(p.y for p in coords)+min(p.y for p in coords))/2
            xmax=max(p.x for p in coords)
            top=max(p.z for p in coords)
            z=top*(.53 if broken else .68)
            hit=[]
            for obj in throne:
                inv=obj.matrix_world.inverted()
                origin=inv@Vector((xmax+2,center_y,z))
                direction=inv.to_3x3()@Vector((-1,0,0))
                exists,point,_,_=obj.ray_cast(origin,direction)
                if exists:
                    hit.append((obj.matrix_world@point).x)
            x=max(hit) if hit else xmax-.14
            cloth("Heraldic cloth mounted to the throne",.29,.33,
                  (x+.009,center_y,z+.11),"east",broken)
            A.rod("Heraldic cloth mount",(x-.025,center_y-.15,z+.11),(x-.025,center_y+.15,z+.11),
                  .014,"rust" if broken else "iron",16)
            version=5
        else:
            banner(wall,broken)
            version=1
        objects=set(scene.objects)-previous
        bpy.context.view_layer.update()
        points=[obj.matrix_world@Vector(v) for obj in objects if obj.type=="MESH" for v in obj.bound_box]
        lo,hi=(Vector(tuple(f(p[j] for p in points) for j in range(3))) for f in (min,max))
        center=(lo+hi)*.5
        radius=max(hi-lo)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            if obj.parent is None:
                obj.location.z-=lo.z
            obj.select_set(True)
        center.z-=lo.z
        folder=output/key
        folder.mkdir()
        stem=folder/f"hablock-{key}-v{version:02}"
        glb(stem.with_suffix(".glb"))
        bpy.ops.wm.save_as_mainfile(filepath=str(stem.with_suffix(".blend")))
        for view,angle in (("front",0),("right",math.pi/2),("left",-math.pi/2),("back",math.pi)):
            cam.location=center+Vector((math.sin(angle),-math.cos(angle),.26))*radius*2.1
            cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
            cam.data.ortho_scale=radius*1.30
            scene.render.filepath=str(folder/f"{view}.png")
            bpy.ops.render.render(write_still=True)
        entries[key]={"glb":str(stem.with_suffix(".glb")),"dimensions":list(hi-lo)}
        for obj in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    (output/"review.json").write_text(json.dumps(entries,indent=2),encoding="utf8")


if __name__=="__main__":
    main()