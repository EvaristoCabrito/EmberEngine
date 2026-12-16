"""Register reviewed tree meshes and write additive map revisions."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import time

ROOT=Path(__file__).resolve().parents[3]
CONTENT=ROOT/"content"
MAPS=CONTENT/"maps/ember"
LIB=CONTENT/"models/nature"
VIEWS=("three-quarter","front","base")
BARE={
 "ember-bosque-morto-v02-old-oak":"oak",
 "ember-bosque-morto-v02-broken-snag":"snag",
 "tree-3d-dead-oak-v02":"oak",
 "tree-3d-dead-oak":"beech",
 "tree-3d-dead-snag-v02":"snag",
 "tree-3d-dead-snag-ashen-bark-v01":"ash",
 "ember-wisp-revisited-giant-dead-oak-v02":"oak",
 "tree-3d-twisted-stump-deep-ashen-fungi-v03":"fungal",
 "ember-polyhaven-wisp-fir-tree-01-bare-v01":"fir",
 "ember-polyhaven-wisp-tree-small-02-bare-v01":"ash",
}
WISP={
 "wilds-twisted-tree":"wisp-alder",
 "ember-wisp-revisited-weeping-willow-v02":"wisp-willow",
 "ember-polyhaven-tree-small-02":"wisp-alder",
 "wilds-dead-oak":"oak",
 "dead-tree":"snag",
}
TITLE={"oak":"Carvalho morto","snag":"Árvore partida","ash":"Freixo morto","beech":"Faia morta",
       "fir":"Abeto morto","fungal":"Árvore com fungos","wisp-willow":"Salgueiro de Wisp","wisp-alder":"Amieiro de Wisp",
       "plains-oak":"Carvalho dos campos","plains-hawthorn":"Pilriteiro dos campos","forest-birch":"Bétulas do bosque"}


def load(path):
    return json.loads(path.read_bytes())


def write(path,data,compact=False):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=None if compact else 2,
                    separators=(",",":") if compact else None)+"\n",encoding="utf8")


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--leafy",action="store_true")
    args=cli.parse_args()
    bare=ROOT/"build/meshes/ashen-detailed-trees-v01-review"
    leafy=ROOT/"build/meshes/leafy-encounter-trees-v02-review"
    chosen_stage=leafy if args.leafy else bare
    stages=(bare,leafy) if args.leafy else (bare,)
    reports={}
    for stage in stages:
        for key,entry in load(stage/"review.json").items():
            folder=stage/key
            file=next(folder.glob("*.glb"))
            for view in (*VIEWS,"branch" if stage==leafy else "fork"):
                assert (folder/f"{view}.png").is_file(),(key,view)
            assert file.stat().st_size>20_000 and entry["triangles"]>12_000,key
            reports[key]=(file,entry)
    cat_path=CONTENT/"data/editor-catalog.json"
    model_path=CONTENT/"models/models.json"
    cat,models=load(cat_path),load(model_path)
    decor,ed=cat["decorations"],cat["editor"]
    active=load(MAPS.parent/"active.json")
    copies={}
    updates={}
    rows={}
    trunk_path=CONTENT/"tree-trunks.json"
    trunk_info=load(trunk_path)
    def add(key,old=None):
        source,report=reports[key]
        base_id="ember-"+source.stem
        ident=base_id if old is None else f"{base_id}-from-{old}"
        if ident in decor:
            return ident
        seed=decor[old or "tree-3d-dead-oak-v02"]
        source_height=seed.get("model",{}).get("height") if isinstance(seed.get("model"),dict) else seed.get("size",{}).get("h")
        height=(source_height or report["height"]) if old else report["height"]
        width=report["width"]*height/report["height"]
        assert seed["footprint"]==[{"dx":0,"dy":0}],(old,seed["footprint"])
        model=dict(model=ident,file="/game/ember/nature/"+source.name,height=height)
        info=ed["decorationInfo"].get(old or "tree-3d-dead-oak-v02",{"blocksByDefault":True})
        physical=bool(seed.get("model"))
        stands=bool(seed.get("standOn")) or (old is not None and not physical and not info["blocksByDefault"])
        block=bool(info["blocksByDefault"])
        title=TITLE[key]
        models["models"].append(dict(model,id=ident,name=title,kit="nature",width=width,
                                     footprint="one",section="Árvores",blocks=block,standOn=stands,triangles=report["triangles"]))
        decor[ident]=dict(deepcopy(seed),name=title,model3d="tree",model=model,
                          standOn=stands,size={"w":width,"h":height})
        ed["decoMeta"][ident]=dict(ed["decoMeta"].get("tree-3d-dead-oak-v02",{}),model3d="tree",props3d=True)
        ed["decorationInfo"][ident]=dict(info,section="Árvores",thumb="",tile=None)
        ed["architectureOrder"].append(ident)
        trunk_info["trunks"][ident]={"x":0,"z":0}
        for src in (source,source.with_suffix(".blend")):
            assert src.is_file(),src
            target=LIB/src.name
            if not target.exists():
                copies[target]=src
        return ident
    for key in load(chosen_stage/"review.json"):
        add(key)
    names=("wisp-forest","wisp-forest-2","wisp-forest-crossing") if args.leafy else (
        "bosque","ashen-forest-crossing","deep-ashen-forest")
    for name in names:
        source=MAPS/f"{name}{active[name]:03}.json"
        data=load(source)
        previous=data["draft"]
        draft=deepcopy(previous)
        count=Counter()
        for item in draft["decorations"]:
            old=item["id"]
            key=(WISP.get(old) or BARE.get(old)) if args.leafy else BARE.get(old)
            if key and decor.get(old,{}).get("footprint")==[{"dx":0,"dy":0}]:
                item["id"]=add(key,old)
                count[key]+=1
        assert count,name
        latest=max(int(p.stem[-3:]) for p in MAPS.glob(name+"[0-9][0-9][0-9].json"))
        serial=latest+1
        assert all(previous[k]==draft[k] for k in previous if k!="decorations")
        assert all({k:v for k,v in x.items() if k!="id"}=={k:v for k,v in y.items() if k!="id"}
                   for x,y in zip(previous["decorations"],draft["decorations"]))
        updates[MAPS/f"{name}{serial:03}.json"]=dict(data,serial=serial,draft=draft,savedAt=int(time.time()*1000))
        rows[name]={"serial":serial,"trees":sum(count.values()),"species":dict(count)}
    LIB.mkdir(parents=True,exist_ok=True)
    for dst,src in copies.items():
        with src.open("rb") as a,dst.open("xb") as b:
            shutil.copyfileobj(a,b)
    write(model_path,models)
    write(cat_path,cat,compact=True)
    write(trunk_path,trunk_info)
    for path,data in updates.items():
        with path.open("x",encoding="utf8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write("\n")
    print(json.dumps(rows,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()