"""Create photo-textured volumetric Hablock architecture for review, with no map edits."""
import importlib.util
import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.util.spec_from_file_location("review", Path(__file__).with_name("build_ashen_detailed_trees_v01.py"))
review = importlib.util.module_from_spec(loader)
loader.loader.exec_module(review)
HEX = math.sqrt(3)
TEXTURES = ROOT / "content/models/textures"
POLY = ROOT / "content/textures/polyhaven"
P = {}


def photo_material(name, color, normal, packed=None, rough=None, metal=0.0, tint=(1,1,1,1)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .80
    shader.inputs["Metallic"].default_value = metal

    def node(path, space):
        n = nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(path),check_existing=True)
        im.colorspace_settings.name = space
        im.pack()
        n.image = im
        return n.outputs["Color"]

    rgb = node(color,"sRGB")
    if tint != (1,1,1,1):
        color_mix = nodes.new("ShaderNodeMixRGB")
        color_mix.blend_type="MULTIPLY"
        color_mix.inputs[0].default_value=1
        color_mix.inputs[2].default_value=tint
        links.new(rgb,color_mix.inputs[1])
        rgb=color_mix.outputs[0]
    links.new(rgb,shader.inputs["Base Color"])
    normal_map = nodes.new("ShaderNodeNormalMap")
    normal_map.inputs["Strength"].default_value = .8
    links.new(node(normal,"Non-Color"),normal_map.inputs["Color"])
    links.new(normal_map.outputs["Normal"],shader.inputs["Normal"])
    if packed:
        channels = nodes.new("ShaderNodeSeparateColor")
        links.new(node(packed,"Non-Color"),channels.inputs[0])
        links.new(channels.outputs["Green"],shader.inputs["Roughness"])
        group = bpy.data.node_groups.get("glTF Material Output")
        if not group:
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            group.interface.new_socket("Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
        gltf = nodes.new("ShaderNodeGroup")
        gltf.node_tree = group
        links.new(channels.outputs["Red"],gltf.inputs["Occlusion"])
    elif rough:
        links.new(node(rough,"Non-Color"),shader.inputs["Roughness"])
    return mat


def materials():
    for key, folder, tint in (("stone","sandstone_cracks",(.85,.87,.90,1)),
                              ("moss","mossy_rock",(.78,.80,.68,1))):
        files=[POLY/folder/f"{folder}_{suffix}_2k.jpg" for suffix in ("diff","nor_gl","arm")]
        P[key]=photo_material(key,*files,tint=tint)
    for key,base,metal,tint in (("wood","farmhouse-dark-wood-v02",0,(.76,.68,.59,1)),
                                ("char","farmhouse-dark-wood-v02",0,(.39,.36,.33,1)),
                                ("iron","farmhouse-iron-v02",.78,(.93,.91,.89,1)),
                                ("rust","farmhouse-iron-v01",.58,(.76,.50,.36,1))):
        color,normal,rough=[TEXTURES/f"{base}-{suffix}.jpg" for suffix in ("color","normal","roughness")]
        P[key]=photo_material(key,color,normal,rough=rough,metal=metal,tint=tint)


def finish(ob,name,mat,bevel=0):
    ob.name=name
    ob.data.materials.append(P[mat])
    if bevel:
        mod=ob.modifiers.new("Worn bevel","BEVEL")
        mod.width=bevel
        mod.segments=3
        mod.limit_method="ANGLE"
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for f in ob.data.polygons:
        f.use_smooth=True
    if bevel:
        norm=ob.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
        bpy.ops.object.modifier_apply(modifier=norm.name)
    return ob


def block(name, pos, size, mat, angle=(0,0,0), bevel=.034):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    ob=bpy.context.object
    ob.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.rotation_euler=angle
    return finish(ob,name,mat,min(bevel,min(size)*.19))


def rod(name, a, b, radius, mat, vertices=24):
    a,b=Vector(a),Vector(b)
    v=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=v.length,location=(a+b)*.5)
    ob=bpy.context.object
    ob.rotation_euler=v.to_track_quat("Z","Y").to_euler()
    return finish(ob,name,mat,.002)


def links(name, a, b, mat, n=14, radius=.078):
    a,b=Vector(a),Vector(b)
    axis=(b-a).normalized()
    for i in range(n):
        t=i/max(n-1,1)
        bpy.ops.mesh.primitive_torus_add(major_segments=20,minor_segments=8,location=a.lerp(b,t),
                                         major_radius=radius,minor_radius=radius*.20)
        ob=bpy.context.object
        ob.rotation_euler=axis.to_track_quat("Y","Z").to_euler()
        ob.rotation_euler.rotate_axis("Y",i*math.pi/2)
        ob.scale.y=1.45
        finish(ob,name,mat)
        

def portcullis(rng, ruin):
    iron="rust" if ruin else "iron"
    for x in (-.72,2.45):
        block("Vertical iron runner",(x,0,1.73),(.11,.35,3.46),iron)
    moving=[]
    for i in range(10):
        x=-.61+i*.31
        drop=.12+(.20*i/9 if ruin else 0)
        angle=(0,rng.uniform(-.083,.083) if ruin else 0,0)
        moving.append(block("Forged vertical bar",(x,0,1.42-drop),(.077,.087,2.67),iron,angle))
        bpy.ops.mesh.primitive_cone_add(vertices=4,radius1=0,radius2=.058,depth=.19,location=(x,0,.04-drop))
        moving.append(finish(bpy.context.object,"Bar spear foot",iron))
    for z in (.49,1.26,2.02,2.57):
        moving.append(block("Riveted crossbar",(.77,0,z),(3.04,.10,.072),iron,(0,.045 if ruin else 0,0)))
        for i in range(10):
            x=-.61+i*.31
            moving.append(rod("Rivet",(x,-.064,z),(x,-.095,z),.028,iron,12))
    rod("Axle",(-.68,0,3.38),(2.42,0,3.38),.10,iron)
    for x in (-.57,2.32):
        bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=12,location=(x,0,3.35),
                                        rotation=(0,math.pi/2,0),major_radius=.19,minor_radius=.052)
        finish(bpy.context.object,"Winding drum",iron)
        links("Lift chain",(x,0,3.15),(x,.0,2.65),iron,n=6,radius=.042)
    if ruin:
        return
    pivot=bpy.data.objects.new("Portcullis lift",None)
    bpy.context.scene.collection.objects.link(pivot)
    for obj in moving:
        obj.parent=pivot
    for frame,z in ((1,2.28),(48,.17),(96,2.28)):
        pivot.location.z=z
        pivot.keyframe_insert(data_path="location",frame=frame)
    pivot.animation_data.action.name="Portcullis lift and lower"
    bpy.context.scene.frame_set(1)


def drawbridge(rng,ruin):
    iron="rust" if ruin else "iron"
    lower=-.75
    for x in (-.56,2.28):
        block("Oak stringer",(x,2.25,.12),(.22,6.0,.24),"char" if ruin else "wood")
    for i in range(21):
        y=lower+.145+i*.285
        top=.30 if not ruin else .30+rng.uniform(-.025,.012)
        for x in (.04,1.70):
            width=1.62 if not ruin else rng.uniform(1.46,1.62)
            block("Individual oak plank",(x,y,top),(width,.267,.14),"char" if ruin and i%5==0 else "wood",
                  (0,0,rng.uniform(-.012,.012) if ruin else 0),.027)
    for x in (-.75,2.45):
        block("Iron edge strap",(x,2.24,.388),(.097,5.96,.045),iron)
        for y in (0,1.5,3,4.5):
            block("Low rail upright",(x,y,.59),(.12,.16,.42),"char" if ruin else "wood")
        if not ruin:
            block("Oak rail",(x,2.25,.80),(.12,4.64,.16),"wood")
            links("Drawbridge chain",(x,4.69,.42),(x,.12,2.96),iron,n=37)
        else:
            links("Slumped broken chain",(x,1.20,.45),(x,2.38,.39),iron,n=10)


def stones(rng, kind):
    size = {"gatehouse-collapsed":(4*HEX,10.0,114),"roof-rubble":(2*HEX,2.4,53),
            "breach-edge":(1.54,1.6,37)}[kind]
    width,length,count=size
    for i in range(count):
        x=rng.uniform(-.60,width-.70)
        y=rng.uniform(-.63,length-.77)
        radius=min(1.45,width*.81)
        z=rng.uniform(.15,.39)/(1+.30*max(abs(x-width*.40),abs(y-length*.42)))
        if kind=="breach-edge":
            z+=(1.1-max(0,x+.4))*(1-i/count)*.85
        if kind=="gatehouse-collapsed":
            z+=rng.uniform(.05,1.88)*math.exp(-((x-width*.30)**2+(y-length*.43)**2)*.083)
        dx=rng.uniform(.19,radius)
        dy=rng.uniform(.24,min(length*.73,1.12))
        h=rng.uniform(.18,.73)
        block("Broken masonry ashlar",(x,y,max(h*.54,z)),(dx,dy,h),
              "moss" if i%8==0 else "stone",(rng.uniform(-.35,.35),rng.uniform(-.37,.34),rng.uniform(-.9,.9)),.072)
    if kind!="breach-edge":
        for i in range(7 if kind=="gatehouse-collapsed" else 3):
            x=rng.uniform(-.25,width-.95)
            y=rng.uniform(.28,length-.65)
            block("Splintered vault timber",(x,y,.46),(rng.uniform(.85,2.2),.24,.22),"char",
                  (.05,rng.uniform(-.18,.18),rng.uniform(-.65,.65)))


def stairs(rng,ruin,crypt=False):
    for step in range(8):
        top=.22*(8-step if crypt else step+1)
        count=3 if crypt else 4
        for segment in range(count):
            x=(segment-(count-1)*.5)*.45
            mat="moss" if ruin and (step+segment)%5==0 else "stone"
            z=top-(rng.uniform(0,.044) if ruin else 0)
            block("Stone stair course",(x,step*.32-.62,z*.5),(.436,.31,z),mat,
                  (0,0,rng.uniform(-.032,.032) if ruin else 0),.048 if ruin else .021)


def rails(rng,ruin):
    block("Stone sill",(.86,0,.13),(3.17,.49,.26),"stone")
    for i in range(8 if not ruin else 6):
        x=-.52+i*.395
        for n,(z,diam) in enumerate(((.29,.25),(.42,.17),(.62,.21),(.84,.16),(.98,.25))):
            rod("Shaped stone baluster",(x,0,z-.10),(x,0,z+.10),diam*.5,"moss" if ruin and i%4==0 else "stone",16)
    block("Stone coping",(.81 if not ruin else .43,0,1.128),(3.10 if not ruin else 2.32,.41,.16),"stone")
    if ruin:
        for i in range(9):
            x,y=rng.uniform(1.7,2.13),rng.uniform(-.33,.38)
            block("Broken railing",(x,y,.28),(.23,.16,.21),"stone",(rng.random(),rng.random(),rng.random()),.032)


def hatch(rng):
    block("Crypt threshold",(0,0,.11),(1.52,1.58,.22),"stone")
    block("Sealed ashlar hatch",(0,0,.268),(1.31,1.38,.094),"stone",bevel=.024)
    for x in (-.38,.38):
        bpy.ops.mesh.primitive_torus_add(major_segments=24,minor_segments=8,major_radius=.09,minor_radius=.017,location=(x,0,.327))
        finish(bpy.context.object,"Forged lifting ring","iron")


def stable(rng,ruin):
    for x in (-.66,.68):
        for y in (-.61,1.02):
            height=rng.uniform(.73,1.59) if ruin else 1.92
            block("Oak stall upright",(x,y,height*.5),(.24,.25,height),"char" if ruin else "wood",
                  (0,rng.uniform(-.15,.20) if ruin else 0,0))
    for x in (-.66,.68):
        for z in (.55,1.18):
            if not ruin or rng.random()>.46:
                block("Oak stall rail",(x,.20,z),(.12,1.82,.20),"char" if ruin else "wood",
                      (rng.uniform(-.30,.30) if ruin else 0,0,0))
    if ruin:
        for i in range(8):
            block("Charred fallen slat",(rng.uniform(-.58,.57),rng.uniform(-.5,.8),.095),
                  (.13,rng.uniform(.35,.76),.17),"char",(0,0,rng.uniform(-1.4,1.4)),.022)


def chandelier(rng,ruin):
    iron="rust" if ruin else "iron"
    z=.55 if ruin else .21
    bpy.ops.mesh.primitive_torus_add(major_radius=.63,minor_radius=.049,major_segments=64,minor_segments=14,
                                    location=(0,0,z),rotation=(.54 if ruin else 0,-.13 if ruin else 0,0))
    finish(bpy.context.object,"Forged chandelier ring",iron)
    for i in range(8):
        angle=math.tau*i/8
        x,y=.63*math.cos(angle),.63*math.sin(angle)
        lift=(.52*y) if ruin else 0
        rod("Iron candle socket",(x,y,z+lift),(x,y,z+lift+.13),.069,iron,18)
        if not ruin:
            links("Hanging support",(x,y,z+.06),(0,0,1.28),iron,n=12,radius=.041)
            if "wax" not in P:
                wax=bpy.data.materials.new("Aged beeswax")
                wax.use_nodes=True
                wax.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.43,.32,.18,1)
                P["wax"]=wax
            rod("Real wax candle",(x,y,z+.11),(x,y,z+rng.uniform(.27,.40)),.041,"wax",16)
    if ruin:
        links("Broken hanger",(-.54,.18,.19),(.26,.66,.16),iron,n=9,radius=.045)


BUILD = {
    "portcullis-past": (portcullis,False), "portcullis-present":(portcullis,True),
    "drawbridge-past":(drawbridge,False),"drawbridge-present":(drawbridge,True),
    "wall-walk-stairs-past":(stairs,False),"wall-walk-stairs-present":(stairs,True),
    "balcony-railing-past":(rails,False),"balcony-railing-present":(rails,True),
    "gatehouse-collapsed":(stones,"gatehouse-collapsed"),"roof-rubble":(stones,"roof-rubble"),
    "breach-edge":(stones,"breach-edge"),"crypt-hatch-past":(hatch,),
    "crypt-stairs-present":(stairs,True,True),
    "stable-past":(stable,False),"stable-present":(stable,True),
    "chandelier-past":(chandelier,False),"chandelier-present":(chandelier,True),
}


def run():
    out=Path(sys.argv[sys.argv.index("--")+1])
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    camera=review.review_camera(scene)
    materials()
    result={}
    for index,(key,(build,*args)) in enumerate(BUILD.items()):
        scene.frame_set(1)
        before=set(scene.objects)
        build(random.Random(8001+index//2),*args)
        bpy.context.view_layer.update()
        objects=set(scene.objects)-before
        bounds=[ob.matrix_world@Vector(v) for ob in objects if ob.type=="MESH" for v in ob.bound_box]
        low=Vector(tuple(min(v[i] for v in bounds) for i in range(3)))
        high=Vector(tuple(max(v[i] for v in bounds) for i in range(3)))
        for ob in objects:
            if ob.type=="MESH" and not ob.parent:
                ob.location.z-=low.z
        dimensions=high-low
        center=(high+low)*.5
        center.z-=low.z
        folder=out/key
        folder.mkdir()
        bpy.ops.object.select_all(action="DESELECT")
        for ob in objects:
            ob.select_set(True)
        stem=folder/f"hablock-{key}-v01"
        bpy.ops.export_scene.gltf(filepath=str(stem.with_suffix(".glb")),export_format="GLB",
                                  use_selection=True,export_yup=True,export_animations=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(stem.with_suffix(".blend")))
        radius=max(dimensions)
        for name,heading in (("front",0),("right",math.pi/2),("left",-math.pi/2),("back",math.pi)):
            camera.location=center+Vector((math.sin(heading),-math.cos(heading),.32))*radius*2.2
            camera.rotation_euler=(center-camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale=radius*1.34
            scene.render.filepath=str(folder/f"{name}.png")
            bpy.ops.render.render(write_still=True)
        result[key]={"dimensions_xyz":list(dimensions),
                     "glb":str(stem.with_suffix(".glb").relative_to(out)),
                     "triangles":sum(len(poly.vertices)-2 for ob in objects if ob.type=="MESH" for poly in ob.data.polygons)}
        print(key,result[key],flush=True)
        for obj in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    with (out/"review.json").open("x",encoding="utf8") as fh:
        json.dump(result,fh,indent=2)


if __name__=="__main__":
    run()