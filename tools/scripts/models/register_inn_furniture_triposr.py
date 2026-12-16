"""Register reviewed Inn furniture and separate beds, without cooking or selecting maps."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import runpy
import shutil

ROOT = Path(__file__).resolve().parents[3]
CONTENT = ROOT / "content"
KIT = "inn-furniture"
PREFIX = "ember-inn-furniture-"
STAGES = (
    ROOT / "build/meshes/inn-furniture-triposr-v01-review",
    ROOT / "build/meshes/inn-furniture-extras-triposr-v01-review",
)
OFFSETS = {1: ("one", [0]), 2: ("pair", [0, 1]), 3: ("triple", [-1, 0, 1])}
SHARED_MESH = {
    "bau-decorativo": "bau",
    "despensa-decorativa": "despensa",
    "cadeira-decorativa": "cadeira",
    "estante-decorativa": "estante",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data, *, compact=False):
    dump = json.dumps(data, ensure_ascii=False, separators=(",", ":") if compact else None,
                      indent=None if compact else 2)
    path.write_text(dump + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="register only after reviewing the renders")
    args = parser.parse_args()
    catalog_path = CONTENT / "data/editor-catalog.json"
    models_path = CONTENT / "models/models.json"
    library = CONTENT / "models" / KIT
    catalog, models = read(catalog_path), read(models_path)
    editor = catalog["editor"]
    decor = catalog["decorations"]
    existing = {entry["id"] for entry in models["models"]}
    replacements = runpy.run_path(str(ROOT / "tools/scripts/maps/replace_inn_furniture_v01.py"))["REPLACEMENTS"]
    originals = defaultdict(list)
    for source, key in replacements.items():
        originals[key].append(source)
    originals["armario"].append("ember-interior-bookshelf")
    originals["cama-quarto"].append("ember-interior-simple-bed-v02")
    verify = runpy.run_path(str(ROOT / "tools/scripts/models/register_farmlands_triposr.py"))["verified_glb"]

    reports = {}
    files = {}
    for stage in STAGES:
        for key, report in read(stage / "review.json").items():
            if key in reports:
                raise ValueError(f"Duplicate model: {key}")
            for angle in range(4):
                if not (stage / key / f"preview_{angle}.png").is_file():
                    raise FileNotFoundError(f"{key}: missing preview {angle}")
            glb = stage / "models" / report["glb"]
            verify(glb)
            for asset in (glb, glb.with_suffix(".blend"), glb.with_name(glb.stem + "-color.png")):
                if not asset.is_file() or (library / asset.name).exists() or asset.name in files:
                    raise ValueError(f"Missing or conflicting asset: {asset}")
                files[asset.name] = asset
            reports[key] = (glb, report)

    entries = dict(reports)
    for alias, key in SHARED_MESH.items():
        entries[alias] = reports[key]
    if originals.keys() - entries.keys():
        raise ValueError(f"Missing replacement models: {sorted(originals.keys() - entries.keys())}")
    for key, (glb, report) in entries.items():
        ident = PREFIX + key
        if ident in decor or ident in existing:
            raise FileExistsError(ident)
        name = report["label"]
        width, _, height = report["size"]
        footprint, offsets = OFFSETS[report["footprint"]]
        cells = [{"dx": dx, "dy": 0} for dx in offsets]
        candidates = originals[key]
        source_id = candidates[0] if candidates else "ember-interior-simple-bed-v02"
        base = decor[source_id]
        info = editor["decorationInfo"][source_id]
        meta = editor["decoMeta"][source_id]
        if candidates and any(decor[item]["footprint"] != cells or
                              editor["decorationInfo"][item]["blocksByDefault"] != info["blocksByDefault"]
                              for item in candidates):
            raise ValueError(f"{ident}: footprint or blocking differs from the source.")
        model = {"model": ident, "file": f"/game/ember/{KIT}/{glb.name}", "height": height}
        models["models"].append(dict(model, id=ident, name=name, kit=KIT, width=width, footprint=footprint,
                                     section="Estalagem", blocks=info["blocksByDefault"],
                                     triangles=report["triangles"]))
        decor[ident] = dict(base, name=name, footprint=cells, model3d="prop", model=model,
                           size={"w": width, "h": height})
        editor["decoMeta"][ident] = dict(meta, model3d="prop", props3d=True, art="")
        editor["decorationInfo"][ident] = dict(info, section="Estalagem", thumb="", tile=None)
        editor["architectureOrder"].append(ident)

    print(f"{len(reports)} meshes, {len(entries)} catalog entries. Validated; no cook.")
    if args.write:
        library.mkdir(parents=True, exist_ok=True)
        for filename, source in files.items():
            with source.open("rb") as src, (library / filename).open("xb") as dest:
                shutil.copyfileobj(src, dest)
        write(models_path, models)
        write(catalog_path, catalog, compact=True)


if __name__ == "__main__":
    main()