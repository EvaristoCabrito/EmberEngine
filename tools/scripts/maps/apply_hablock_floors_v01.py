"""Apply reviewed Hablock floor layers to new map serials without changing terrain."""
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[3]
MAPS = ROOT / "content/maps/ember"
ZONES = (
    ("courtyard", (36, 37, 49, 45), {"nave", "ruins"}),
    ("courtyard", (41, 59, 46, 66), {"nave", "ruins"}),
    ("throne-floor", (40, 9, 49, 18), {"nave"}),
    ("dais", (44, 9, 45, 10), {"nave"}),
    ("wall-walk", (10, 51, 37, 51), {"nave"}),
    ("wall-walk", (50, 51, 77, 51), {"nave"}),
    ("ember-stable", (71, 11, 75, 18), {"ember"}),
)
VARIANTS = {"past-courtyard": 9300, "present-courtyard": 9301,
            "throne-floor": 9302, "dais": 9303, "wall-walk": 9304, "ember-stable": 9305}


def main():
    plans=[]
    for era,key in (("past","interlude-castelo-hablock"),("present","castelo-hablock")):
        data=json.loads((MAPS/f"{key}001.json").read_bytes())
        target=MAPS/f"{key}002.json"
        if target.exists():
            raise FileExistsError(target)
        draft=data["draft"]
        assert (draft["cols"],draft["rows"])==(88,68)
        original=draft["tileVariants"][:]
        assert len(original)==len(draft["tiles"])==88*68
        for name,(x0,y0,x1,y1),types in ZONES:
            if name=="ember-stable" and era=="past":
                continue
            variant=VARIANTS[era+"-"+name if name=="courtyard" else name]
            for y in range(y0,y1+1):
                for x in range(x0,x1+1):
                    i=y*88+x
                    if draft["tiles"][i] not in types:
                        continue
                    if name in {"dais","wall-walk"} and draft["terrainElevations"][i]!=1:
                        continue
                    draft["tileVariants"][i]=variant
        data["serial"]=2
        data["savedAt"]=int(time.time()*1000)
        changes=sum(a!=b for a,b in zip(original,draft["tileVariants"]))
        assert changes>100
        plans.append((target,data,changes))
    for target,data,changes in plans:
        with target.open("x",encoding="utf8") as output:
            json.dump(data,output,ensure_ascii=False,indent=2)
            output.write("\n")
        print(target.name,changes,"hexes")


if __name__=="__main__":
    main()