"""Register Hablock review models and write two new drafts, preserving collision tiles."""
from collections import Counter
from copy import deepcopy
import io
import json
from pathlib import Path
import runpy
import shutil
import struct
import time

from PIL import Image

ROOT=Path(__file__).resolve().parents[3]
CONTENT=ROOT/"content"
MAPS=CONTENT/"maps/ember"
LIBRARY=CONTENT/"models/hablock"
STAGE=ROOT/"build/meshes/hablock-pbr-review-v01"
BANNERS=ROOT/"build/meshes/hablock-heraldry-review-v03"
THRONES=ROOT/"build/meshes/hablock-thrones-review-v02"
READY=ROOT/"build/meshes/hablock-final-stage-v01"
N={"past":"interlude-castelo-hablock","present":"castelo-hablock"}

SIZES={
    "drawbridge-past": [(x,y) for y in range(4) for x in (0,1)],
    "drawbridge-present": [(x,y) for y in range(4) for x in (0,1)],
    "wall-walk-stairs-past":[(0,0),(0,1)],"wall-walk-stairs-present":[(0,0),(0,1)],
    "portcullis-past":[(0,0),(1,0)],"portcullis-present":[(0,0),(1,0)],
    "portcullis-crushed":[(0,0)],
    "balcony-railing-past":[(0,0),(1,0)],"balcony-railing-present":[(0,0),(1,0)],
    "fountain-past":[(0,0),(1,0)],"fountain-present":[(0,0),(1,0)],
    "gatehouse-collapsed":[(x,y) for y in range(7) for x in range(4)],
}
WALKABLE=("drawbridge","wall-walk-stairs","balcony-railing","roof-rubble","breach-edge",
          "gatehouse-collapsed","crypt-","stable-","chandelier-","banner-","portcullis-present","portcullis-crushed")
NAME={
    "portcullis":"Grade levadiça","drawbridge":"Ponte levadiça","wall-walk-stairs":"Escada do adarve",
    "balcony-railing":"Balaustrada real","gatehouse-collapsed":"Torre desabada","roof-rubble":"Entulho da abóbada",
    "breach-edge":"Extremidade da muralha rompida","crypt-hatch":"Laje da cripta","crypt-stairs":"Escada da cripta",
    "stable":"Baia","chandelier":"Lustre de ferro","throne":"Trono de Hablock","training":"Boneco de treino",
    "target":"Alvo de palha","fountain":"Fonte real","column":"Coluna gótica",
    "banner-post":"Estandarte no poste","banner-wall":"Estandarte de parede"
}


def jread(path):
    return json.loads(path.read_bytes())


def write_glb(doc,blob,path):
    meta=json.dumps(doc,ensure_ascii=False,separators=(",",":")).encode()
    meta+=b" "*((-len(meta))%4)
    with path.open("xb") as f:
        f.write(struct.pack("<4sII",b"glTF",2,28+len(meta)+len(blob)))
        f.write(struct.pack("<I4s",len(meta),b"JSON")+meta)
        f.write(struct.pack("<I4s",len(blob),b"BIN\x00")+blob)


def parts(normal,damaged,read_glb):
    for key in ("frame","lift"):
        doc,blob=read_glb(normal)
        pivot=next(i for i,n in enumerate(doc["nodes"]) if n.get("name")=="Portcullis lift")
        moving={pivot}
        pending=[pivot]
        for i in pending:
            for j in doc["nodes"][i].get("children",[]):
                if j not in moving:
                    moving.add(j)
                    pending.append(j)
        doc["nodes"][pivot]["translation"]=[0,0,0]
        keep=moving if key=="lift" else set(range(len(doc["nodes"])))-moving
        for i,n in enumerate(doc["nodes"]):
            if i not in keep:
                n.pop("mesh",None)
        doc.pop("animations",None)
        write_glb(doc,blob,READY/f"hablock-portcullis-{key}-v01.glb")
    doc,blob=read_glb(damaged)
    doc["nodes"]=[dict(n) for n in doc["nodes"]]
    for n in doc["nodes"]:
        pos=n.get("translation",[0,0,0])
        if pos[0]<.64:
            n.pop("mesh",None)
        else:
            n["translation"]=[pos[0]-1.732,pos[1],pos[2]]
    write_glb(doc,blob,READY/"hablock-portcullis-crushed-v01.glb")


def add_catalog(key,source,dims,cat,models,copies):
    model_id="ember-"+source.stem
    title=NAME.get(key.rsplit("-",1)[0],NAME.get(key,key))
    title+= " · Ruína" if key.endswith("-present") else " · Hablock"
    width,height=max(dims[:2]),dims[2]
    offsets=SIZES.get(key,[(0,0)])
    size_name={((0,0),):"one",((0,0),(1,0)):"pair"}.get(tuple(offsets),"one")
    walk=key.startswith(WALKABLE)
    light=cat["decorations"]["ember-fire-chandelier"]["light"] if key=="chandelier-past" else None
    model={"model":model_id,"file":"/game/ember/hablock/"+source.name,"height":height}
    existing={o["id"] for o in models["models"]}
    if model_id in existing or model_id in cat["decorations"] or (LIBRARY/source.name).exists():
        raise FileExistsError(model_id)
    footprint=[{"dx":x,"dy":y} for x,y in offsets]
    models["models"].append(dict(model,id=model_id,name=title,kit="hablock",width=width,footprint=size_name,
                                 footprintOffsets=footprint,section="Castelo de Hablock",blocks=not walk,
                                 standOn=walk,light=light))
    decor=deepcopy(cat["decorations"]["ember-hablock-training-past-v02"])
    decor.update(name=title,model=model,footprint=footprint,blockingFootprint=[] if walk else None,
                 standOn=walk,light=light,size={"w":width,"h":height})
    cat["decorations"][model_id]=decor
    ed=cat["editor"]
    ed["decoMeta"][model_id]=dict(ed["decoMeta"]["ember-hablock-training-past-v02"])
    ed["decorationInfo"][model_id]=dict(section="Castelo de Hablock",tile=None,thumb="",blocksByDefault=not walk)
    ed["architectureOrder"].append(model_id)
    copies.append(source)
    return model_id


def replace_placements(era,ids,cat):
    name=N[era]
    dest=MAPS/f"{name}004.json"
    if dest.exists():
        raise FileExistsError(dest)
    data=jread(MAPS/f"{name}003.json")
    draft=data["draft"]
    deco=draft["decorations"]
    rows=draft["rows"]
    cols=draft["cols"]
    counts=Counter()

    def put(key,x,y,**kwargs):
        if not (0<=x<cols and 0<=y<rows) or draft["tiles"][y*cols+x]=="void":
            raise ValueError((key,x,y))
        deco.append(dict(kwargs,id=ids[key],x=x,y=y))
        counts[key]+=1

    def swap(key,x,y,old):
        item=next((d for d in deco if d["id"]==old and (d["x"],d["y"])==(x,y)),None)
        if item:
            item["id"]=ids[key]
            counts[key]+=1
        return bool(item)

    past=era=="past"
    swap("throne-"+era,44,9,"ember-polyhaven-woodenchair-01" if past else "city-broken-chair")
    swap("fountain-"+era,64,43,"wilds-fountain" if past else "wilds-broken-column")
    swap("crypt-hatch-past" if past else "crypt-stairs-present",20,9,
         "dungeon-tomb-relief" if past else "wilds-stone-steps")
    for y in (38,47):
        key="target-"+era
        if not swap(key,30,y,"ember-treasure-weapon-rack-v02" if past else "ember-dungeon-bone-pile"):
            put(key,30,y)
    for x in (41,48):
        for y in (11,14,17):
            if draft["tiles"][y*cols+x]=="column":
                put("column-past",x,y)
            elif not past:
                swap("column-present",x,y,"wilds-broken-column")
    for x in (25,63):
        put("wall-walk-stairs-"+era,x,50)
    put("drawbridge-"+era,43,53)
    for x in (53,55):
        put("balcony-railing-"+era,x,6)
    for x in (71,74):
        for y in (12,16,20):
            put("stable-"+era,x,y)
    for x,y in ((43,12),(46,12),(43,17),(46,17),(26,15)):
        if not swap("chandelier-"+era,x,y,"ember-fire-chandelier"):
            put("chandelier-"+era,x,y)
    for y in (34,46,52):
        left=[e for e in deco if (e["x"],e["y"])==(43,y) and e["id"]=="castle-3d-gate-open"]
        right=[e for e in deco if (e["x"],e["y"])==(44,y) and e["id"]=="castle-3d-gate-open"]
        if left and right:
            for e in left+right:
                deco.remove(e)
            put("portcullis-"+era,43,y)
        elif not past and y==52 and right:
            deco.remove(right[0])
            put("portcullis-crushed",44,52)
        else:
            raise ValueError(("unexpected gate",era,y))
    if past:
        for item in deco:
            if item["id"] in ("city-banner-post","city-gate-banner"):
                key="banner-"+("post" if item["id"]=="city-banner-post" else "wall")+"-past"
                item["id"]=ids[key]
                counts[key]+=1
    else:
        past_map=jread(MAPS/"interlude-castelo-hablock003.json")["draft"]
        occupied={(e["x"],e["y"]) for e in deco}
        for old in past_map["decorations"]:
            x,y=old["x"],old["y"]
            if old["id"] not in ("city-banner-post","city-gate-banner"):
                continue
            if (x,y) in occupied or draft["tiles"][y*cols+x]=="void":
                continue
            visual="banner-"+("post" if old["id"]=="city-banner-post" else "wall")+"-present"
            extra={k:v for k,v in old.items() if k not in {"id","x","y"}}
            put(visual,x,y,**extra)
            occupied.add((x,y))
        put("gatehouse-collapsed",38,47)
        put("roof-rubble",45,14)
        put("roof-rubble",9,21,rot=1)
        for x,y in ((79,27),(79,31),(68,26),(68,30),(32,21),(32,25)):
            put("breach-edge",x,y)
    data.update(serial=4,savedAt=int(time.time()*1000))
    return dest,data,counts


def main():
    model_path=CONTENT/"models/models.json"
    cat_path=CONTENT/"data/editor-catalog.json"
    cat,models=jread(cat_path),jread(model_path)
    helpers=runpy.run_path(str(ROOT/"tools/scripts/models/pack_hablock_pbr_v01.py"))
    read_glb,pack=helpers["read_glb"],helpers["pack"]
    specs=jread(STAGE/"review.json")
    READY.mkdir(parents=True,exist_ok=False)
    straw=LIBRARY.parent/"textures/hablock-straw-v01.png"
    for key in ("banner-post-past","banner-post-present","banner-wall-past","banner-wall-present","throne-past","throne-present"):
        folder=(BANNERS if key.startswith("banner") else THRONES)/key
        assert all((folder/f"{view}.png").is_file() for view in ("front","right","left","back")),folder
        source,=folder.glob("*.glb")
        out=READY/f"hablock-{key}-v{2 if key.startswith('banner') else 6:02}.glb"
        pack(source,out,straw)
        doc,_=read_glb(out)
        if not key.startswith("banner"):
            dimensions=specs[key]["dimensions"]
        else:
            dimensions=[.96,.39,2.79 if "post" in key else 1.63]
        specs[key]=dict(glb=out.name,preview=str(folder),dimensions=dimensions,heraldry=True)
    parts(STAGE/specs["portcullis-past"]["glb"],STAGE/specs["portcullis-present"]["glb"],read_glb)
    specs["portcullis-crushed"]=dict(glb="hablock-portcullis-crushed-v01.glb",
                                      dimensions=specs["portcullis-present"]["dimensions"],split=True)
    ids={};copies=[]
    for key,entry in specs.items():
        if key.startswith("training"):
            continue
        source=(READY if entry.get("heraldry") or entry.get("split") else STAGE)/entry["glb"]
        doc,_=read_glb(source)
        for mat in doc["materials"]:
            p=mat["pbrMetallicRoughness"]
            assert all((p.get("baseColorTexture"),p.get("metallicRoughnessTexture"),mat.get("normalTexture"),mat.get("occlusionTexture"))),key
        ids[key]=add_catalog(key,source,entry["dimensions"],cat,models,copies)
    plans=[replace_placements(era,ids,cat) for era in ("past","present")]
    copies.extend(READY/f"hablock-portcullis-{piece}-v01.glb" for piece in ("frame","lift"))
    assert all(not (LIBRARY/p.name).exists() for p in copies)
    for src in copies:
        with src.open("rb") as a,(LIBRARY/src.name).open("xb") as b:
            shutil.copyfileobj(a,b)
    for dst,data,counts in plans:
        with dst.open("x",encoding="utf8") as output:
            json.dump(data,output,ensure_ascii=False,indent=2)
            output.write("\n")
        print(dst.name,sum(counts.values()),dict(counts))
    model_path.write_text(json.dumps(models,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    cat_path.write_text(json.dumps(cat,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")


if __name__=="__main__":
    main()