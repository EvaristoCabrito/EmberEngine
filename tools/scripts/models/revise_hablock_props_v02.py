"""Hablock review v02: repair four shapes and pack additional PBR channels."""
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
V1 = ROOT / "build/meshes/hablock-triposr-v01-review"
loader = importlib.util.spec_from_file_location("architecture", Path(__file__).with_name("build_hablock_architecture_v01.py"))
architecture = importlib.util.module_from_spec(loader)
loader.loader.exec_module(architecture)
A=architecture


def surface(name, tint, roughness, metallic=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*tint,1)
    p.inputs["Roughness"].default_value=roughness
    p.inputs["Metallic"].default_value=metallic
    return m


def ring(name, profile, mat, center=(0,0,0), fluted=0):
    count=96
    coordinates=[]
    for radius,z in profile:
        for j in range(count):
            t=math.tau*j/count
            r=radius*(1+fluted*math.cos(16*t))
            coordinates.append((center[0]+r*math.cos(t),center[1]+r*math.sin(t),center[2]+z))
    faces=[(a*count+j,a*count+(j+1)%count,((a+1)%len(profile))*count+(j+1)%count,((a+1)%len(profile))*count+j)
           for a in range(len(profile)) for j in range(count)]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(coordinates,[],faces)
    mesh.update()
    uv=mesh.uv_layers.new(name="UVMap")
    for p in mesh.polygons:
        a,j=divmod(p.index,count)
        for i,(u,v) in zip(p.loop_indices,((j,a),(j+1,a),(j+1,a+1),(j,a+1))):
            uv.data[i].uv=(u/count,v/max(1,len(profile)-1))
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    return A.finish(ob,name,mat)


def fountain():
    ring("Level carved limestone basin",[(.02,0),(1.31,0),(1.46,.13),(1.57,.26),
         (1.59,.54),(1.49,.60),(1.37,.58),(1.36,.37),(1.21,.26),(.02,.26)],"stone",fluted=.014)
    ring("Shallow dark water",[(.05,.29),(1.37,.29),(1.37,.345),(.05,.345)],"water")
    ring("Carved central pedestal",[(.035,.25),(.43,.25),(.39,.38),(.32,.42),(.20,.70),
         (.18,.88),(.27,1.04),(.43,1.08),(.44,1.17),(.34,1.24),(.045,1.24)],"stone",fluted=.028)
    for j in range(14):
        t=math.tau*j/14
        x,y=1.49*math.cos(t),1.49*math.sin(t)
        A.block("Stone apron moulding",(x,y,.33),(.19,.17,.40),"stone",(0,0,t),.048)


def broken_column():
    for x,y,r,z,l,angle in ((-.42,-.34,.16,.18,.77,.31),(.34,.27,.165,.21,.69,-.46),(.49,-.45,.24,.25,.36,.80)):
        start=(x-l*math.cos(angle)/2,y-l*math.sin(angle)/2,z)
        end=(x+l*math.cos(angle)/2,y+l*math.sin(angle)/2,z+.035)
        core=A.rod("Separated fractured column segment",start,end,r,"stone",48)
        for j in range(9):
            u=math.tau*j/9
            side,upright=math.sin(u)*r*.84,math.cos(u)*r*.84
            if z+upright<.03:
                continue
            shift=Vector((-side*math.sin(angle),side*math.cos(angle),upright))
            A.rod("Worn fluting rib",Vector(start)+shift,Vector(end)+shift,r*.115,"stone",12)
    A.block("Detached capital",(-.49,.31,.18),(.44,.42,.31),"stone",(.16,.23,.27),.061)
    for i in range(7):
        A.block("Fracture chip",(.55*math.cos(i*2.8),.6*math.sin(i*2.8),.073),(.15,.13,.12),
                "moss",(i*.2,.29,i*.33),.033)


def fallen_target():
    profile=[(.025,-.05),(.37,-.05),(.51,-.022),(.52,.035),(.49,.071),(.025,.071)]
    disc=ring("Fallen circular straw target",profile,"straw")
    disc.location=(.04,-.08,.16)
    disc.rotation_euler=(.104,-.32,.29)
    for i,(size,angle) in enumerate(((.14,.12),(.27,.12),(.397,.12))):
        bpy.ops.mesh.primitive_torus_add(major_segments=80,minor_segments=8,major_radius=size,minor_radius=.011,
                                        location=(.018,-.093,.224+i*.008),rotation=(.107,-.32,angle))
        A.finish(bpy.context.object,"Worn concentric target ring","ink")
    for a,b in (((-.63,-.58,.06),(.17,-.16,.12)),((-.28,.44,.07),(.64,-.22,.09)),((-.61,.09,.08),(.09,.62,.08))):
        A.rod("Grounded split trestle",a,b,.043,"char",16)


def broken_throne(path):
    bpy.ops.import_scene.gltf(filepath=str(path))
    base=list(obj for obj in bpy.context.scene.objects if obj.type=="MESH")
    from mathutils.bvhtree import BVHTree
    import bmesh
    for obj in base:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        local=obj.matrix_world.inverted()
        point=local@Vector((0,0,1.18))
        axis=(obj.matrix_world.to_3x3().transposed()@Vector((0,0,1))).normalized()
        geom=list(bm.verts)+list(bm.edges)+list(bm.faces)
        cut=bmesh.ops.bisect_plane(bm,geom=geom,dist=.001,plane_co=point,plane_no=axis,
                                   clear_outer=True,clear_inner=False)
        edge_cut=[e for e in cut["geom_cut"] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
        if edge_cut:
            closed=bmesh.ops.holes_fill(bm,edges=edge_cut,sides=0).get("faces",[])
            for face in closed:
                face.material_index=max(0,len(obj.data.materials)-1)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
    A.block("Fallen canopy beam",(.30,.27,.19),(.94,.13,.16),"char",(.19,.30,-.64),.032)
    A.block("Split canopy beam",(-.14,.49,.12),(.13,.72,.15),"char",(.12,.15,.52),.030)
    for i in range(5):
        A.block("Limestone fragments",(.58+.08*math.sin(i*3),.13*i-.32,.095),
                (.19,.16,.14),"stone",(.25,i*.24,.30),.040)
    bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=10,major_radius=.125,minor_radius=.027,
                                    location=(.61,-.32,.080),rotation=(.23,.19,0))
    A.finish(bpy.context.object,"Broken coronet base","rust")
    for i in (0,1,2,3,5):
        t=i*math.tau/7
        A.rod("Coronet point",(.61+.12*math.cos(t),-.32+.12*math.sin(t),.09),
              (.61+.13*math.cos(t),-.32+.13*math.sin(t),.15),.016,"rust",12)


def image_map(name, rgb, folder):
    tex=bpy.data.images.new(name,width=rgb.shape[1],height=rgb.shape[0],alpha=False,float_buffer=True)
    tex.colorspace_settings.name="Non-Color"
    rgba=np.ones((*rgb.shape[:2],4),dtype=np.float32)
    rgba[:,:,:3]=rgb
    tex.pixels.foreach_set(rgba.ravel())
    tex.filepath_raw=str(folder/(name+".png"))
    tex.file_format="PNG"
    tex.save()
    p=tex.filepath_raw
    bpy.data.images.remove(tex)
    loaded=bpy.data.images.load(p)
    loaded.colorspace_settings.name="Non-Color"
    loaded.pack()
    return loaded


def map_photographic_surface(mat, name, folder):
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    p=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    if p.inputs["Normal"].is_linked or not p.inputs["Base Color"].is_linked:
        return None
    source=p.inputs["Base Color"].links[0].from_node
    if source.type!="TEX_IMAGE":
        return None
    image=source.image
    pixels=np.empty(len(image.pixels),dtype=np.float32)
    image.pixels.foreach_get(pixels)
    w,h=image.size
    rgb=pixels.reshape(h,w,4)[:,:,:3]
    luma=np.sqrt(np.maximum(0,rgb@np.array((.21,.72,.07),np.float32)))
    dy,dx=np.gradient(luma)
    normal=np.stack((-dx*2.25,-dy*2.25,np.ones_like(dx)),axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    normal=.5+.5*normal
    rough=np.clip(.86-(luma-.42)*.29,.53,.99)
    ntex=nodes.new("ShaderNodeTexImage")
    ntex.image=image_map(name+"-normal",normal,folder)
    rtex=nodes.new("ShaderNodeTexImage")
    rtex.image=image_map(name+"-roughness",np.repeat(rough[:,:,None],3,axis=2),folder)
    nmap=nodes.new("ShaderNodeNormalMap")
    links.new(ntex.outputs["Color"],nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"],p.inputs["Normal"])
    links.new(rtex.outputs["Color"],p.inputs["Roughness"])
    return p


def bake_ao(objects, key, folder):
    """Bake geometry occlusion onto each compatible UV layout."""
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=12
    scene.render.bake.margin=12
    for i,ob in enumerate(objects):
        if not ob.data.uv_layers.active or not ob.data.materials:
            continue
        if any(mat.node_tree.nodes.get("Hablock baked AO") for mat in ob.data.materials):
            continue
        atlas=bpy.data.images.new(f"{key}-ao-{i}",width=1024,height=1024,alpha=False)
        atlas.colorspace_settings.name="Non-Color"
        for slot in ob.material_slots:
            slot.material=slot.material.copy()
            graph=slot.material.node_tree
            target=graph.nodes.new("ShaderNodeTexImage")
            target.name="Hablock baked AO"
            target.image=atlas
            graph.nodes.active=target
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        bpy.ops.object.bake(type="AO",use_selected_to_active=False)
        atlas.filepath_raw=str(folder/f"{key}-ao-{i}.png")
        atlas.file_format="PNG"
        atlas.save()
        atlas.pack()
        for mat in ob.data.materials:
            graph=mat.node_tree
            group=bpy.data.node_groups.get("glTF Material Output")
            if not group:
                group=bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
                group.interface.new_socket("Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
            existing=next((n for n in graph.nodes if n.type=="GROUP" and n.node_tree==group),None)
            node=existing or graph.nodes.new("ShaderNodeGroup")
            node.node_tree=group
            graph.links.new(graph.nodes["Hablock baked AO"].outputs["Color"],node.inputs["Occlusion"])


def main():
    out=Path(sys.argv[sys.argv.index("--")+1])
    out.mkdir(parents=True,exist_ok=False)
    report=json.loads((V1/"review.json").read_text(encoding="utf8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    A.materials()
    A.P.update(water=surface("Still dark water",(.031,.047,.047),.21,.12),
               straw=surface("Weathered braided straw",(.21,.125,.051),.97),
               ink=surface("Faded target rings",(.076,.052,.032),.96))
    scene=bpy.context.scene
    camera=A.review.review_camera(scene)
    measurements={}
    repairs={"fountain-past":fountain,"column-present":broken_column,"target-present":fallen_target}
    for key,entry in report.items():
        folder=out/key
        folder.mkdir()
        before=set(scene.objects)
        source=V1/"models"/entry["glb"]
        if key=="throne-present":
            broken_throne(source)
        elif key in repairs:
            repairs[key]()
        else:
            bpy.ops.import_scene.gltf(filepath=str(source))
        bpy.context.view_layer.update()
        objects=set(scene.objects)-before
        meshes=[o for o in objects if o.type=="MESH"]
        for i,mat in enumerate({m for o in meshes for m in o.data.materials}):
            map_photographic_surface(mat,f"{key}-{i}",folder)
        if key not in repairs:
            bake_ao(meshes,key,folder)
        scene.render.engine="BLENDER_EEVEE"
        box=[o.matrix_world@Vector(v) for o in meshes for v in o.bound_box]
        lo,hi=(Vector(tuple(f(v[j] for v in box) for j in range(3))) for f in (min,max))
        center=(lo+hi)*.5
        radius=max(hi-lo)
        stem=folder/f"hablock-{key}-v02"
        bpy.ops.object.select_all(action="DESELECT")
        for o in objects:
            if not o.parent:
                o.location.z-=lo.z
            o.select_set(True)
        center.z-=lo.z
        bpy.ops.export_scene.gltf(filepath=str(stem.with_suffix(".glb")),export_format="GLB",use_selection=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(stem.with_suffix(".blend")))
        for view,angle in (("front",0),("right",math.pi/2),("left",-math.pi/2),("back",math.pi)):
            camera.location=center+Vector((math.sin(angle),-math.cos(angle),.29))*radius*2
            camera.rotation_euler=(center-camera.location).to_track_quat("-Z","Y").to_euler()
            camera.data.ortho_scale=radius*1.32
            scene.render.filepath=str(folder/(view+".png"))
            bpy.ops.render.render(write_still=True)
        measurements[key]=dict(glb=str(stem.with_suffix(".glb").relative_to(out)),dimensions=list(hi-lo))
        print(key,"v02 ready",flush=True)
        for obj in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    with (out/"review.json").open("x",encoding="utf8") as out_file:
        json.dump(measurements,out_file,indent=2)


if __name__=="__main__":
    main()