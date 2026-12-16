"""Pack missing PBR images in additive versions of the Hablock GLBs."""
import io
import json
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image, ImageFilter

ROOT=Path(__file__).resolve().parents[3]
ARCH=ROOT/"build/meshes/hablock-architecture-v01-review"
PROPS=ROOT/"build/meshes/hablock-props-v02-review"
OUT=ROOT/"build/meshes/hablock-pbr-review-v01"


def read_glb(path):
    with path.open("rb") as f:
        magic,version,total=struct.unpack("<4sII",f.read(12))
        assert magic==b"glTF" and version==2
        n,kind=struct.unpack("<I4s",f.read(8))
        assert kind==b"JSON"
        doc=json.loads(f.read(n))
        n,kind=struct.unpack("<I4s",f.read(8))
        assert kind==b"BIN\x00"
        return doc,bytearray(f.read(n))


def image(doc,blob,texture):
    index=doc["textures"][texture]["source"]
    attachment=doc["images"][index]
    view=doc["bufferViews"][attachment["bufferView"]]
    start=view.get("byteOffset",0)
    return Image.open(io.BytesIO(blob[start:start+view["byteLength"]])).convert("RGB")


def append_png(doc,blob,picture,label):
    temp=io.BytesIO()
    picture.save(temp,format="PNG")
    blob.extend(b"\0"*((-len(blob))%4))
    payload=temp.getvalue()
    view=len(doc["bufferViews"])
    doc["bufferViews"].append({"buffer":0,"byteOffset":len(blob),"byteLength":len(payload)})
    blob.extend(payload)
    picture_id=len(doc["images"])
    doc["images"].append({"name":label,"mimeType":"image/png","bufferView":view})
    texture_id=len(doc["textures"])
    doc["textures"].append({"name":label,"source":picture_id})
    return {"index":texture_id}


def pack(path,destination,straw):
    doc,blob=read_glb(path)
    updated=[]
    for material in doc["materials"]:
        p=material.setdefault("pbrMetallicRoughness",{})
        name=material.get("name","material")
        if all((p.get("baseColorTexture"),p.get("metallicRoughnessTexture"),material.get("normalTexture"),material.get("occlusionTexture"))):
            continue
        if p.get("baseColorTexture"):
            texture=p["baseColorTexture"]
            albedo=image(doc,blob,texture["index"])
        else:
            factor=p.pop("baseColorFactor",[.8,.8,.8,1])
            if "straw" in name.lower() or "target rings" in name.lower():
                albedo=Image.open(straw).convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
                if "rings" in name:
                    albedo=albedo.point(lambda v:int(.32*v))
            else:
                rgb=tuple(round(255*min(1,max(0,v))**(1/2.2)) for v in factor[:3])
                albedo=Image.new("RGB",(64,64),rgb)
            p["baseColorTexture"]=append_png(doc,blob,albedo,name+" albedo")
        if "normalTexture" not in material:
            g=np.asarray(albedo.convert("L").resize((512,512)),dtype=np.float32)/255
            dy,dx=np.gradient(g)
            normal=np.stack((-dx*2.3,-dy*2.3,np.ones_like(dx)),axis=2)
            normal/=np.linalg.norm(normal,axis=2,keepdims=True)
            material["normalTexture"]=append_png(doc,blob,Image.fromarray(np.uint8((normal*.5+.5)*255)),name+" normal")
        if "metallicRoughnessTexture" not in p:
            g=np.asarray(albedo.convert("L").resize((256,256)),dtype=np.float32)/255
            rough=p.get("roughnessFactor",.85)
            metal=p.get("metallicFactor",0)
            vals=np.clip(rough+(float(np.median(g))-g)*.17,0,1)
            tex=np.stack((np.ones_like(vals),vals,np.full_like(vals,metal)),axis=2)
            p["roughnessFactor"]=1
            p["metallicFactor"]=1
            p["metallicRoughnessTexture"]=append_png(doc,blob,Image.fromarray(np.uint8(tex*255)),name+" roughness / metal")
        if "occlusionTexture" not in material:
            raw=albedo.convert("L").resize((512,512),Image.Resampling.LANCZOS)
            smooth=np.asarray(raw.filter(ImageFilter.GaussianBlur(7)),dtype=np.float32)
            fine=np.asarray(raw,dtype=np.float32)
            ao=np.uint8(np.clip(1+(fine-smooth)/255*.65,.68,1)*255)
            material["occlusionTexture"]=append_png(doc,blob,Image.fromarray(ao).convert("RGB"),name+" cavity occlusion")
        updated.append(name)
    blob.extend(b"\0"*((-len(blob))%4))
    doc["buffers"][0]["byteLength"]=len(blob)
    metadata=json.dumps(doc,separators=(",",":"),ensure_ascii=False).encode()
    metadata+=b" "*((-len(metadata))%4)
    size=12+8+len(metadata)+8+len(blob)
    with destination.open("xb") as f:
        f.write(struct.pack("<4sII",b"glTF",2,size))
        f.write(struct.pack("<I4s",len(metadata),b"JSON")+metadata)
        f.write(struct.pack("<I4s",len(blob),b"BIN\x00")+blob)
    return updated


def main():
    straw=Path(sys.argv[1])
    OUT.mkdir(parents=True,exist_ok=False)
    reports={}
    for stage in (ARCH,PROPS):
        source=json.loads((stage/"review.json").read_bytes())
        for key,entry in source.items():
            old=stage/entry["glb"]
            version=2 if stage==ARCH else 3
            destination=OUT/f"hablock-{key}-v{version:02}.glb"
            changes=pack(old,destination,straw)
            reports[key]={"glb":destination.name,"preview":str(old.parent.relative_to(ROOT)),
                          "dimensions":entry.get("dimensions",entry.get("dimensions_xyz")),
                          "materials_completed":changes}
    (OUT/"review.json").write_text(json.dumps(reports,indent=2,ensure_ascii=False),encoding="utf8")
    print(len(reports),"GLBs with all four material channels")


if __name__=="__main__":
    main()