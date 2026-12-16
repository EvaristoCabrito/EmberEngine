"""Version both expanded Inn maps after the replacement furniture is registered."""
import argparse
from collections import Counter
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[3]
MAPS = ROOT / "content/maps/ember"

# Keys are source placements, values are the assets to register for this footprint.
REPLACEMENTS = {
    "ember-tavern-table-small": "mesa",
    "ember-tavern-table-messhall": "mesa-longa",
    "ember-polyhaven-gallinera-table": "mesa-lateral",
    "ember-tavern-chair-v02": "cadeira",
    "ember-tavern-chair-v04": "cadeira",
    "ember-polyhaven-gallinera-chair": "cadeira-decorativa",
    "ember-interior-long-bench-v02": "banco",
    "ember-polyhaven-painted-bench": "banco-curto",
    "ember-interior-stool": "banqueta",
    "ember-tavern-counter": "balcao",
    "ember-interior-simple-bed-v02": "cama",
    "ember-interior-bookshelf": "estante",
    "ember-polyhaven-wooden-bookshelf-worn": "estante-decorativa",
    "ember-interior-kitchen-cabinet": "armario-cozinha",
    "ember-interior-pantry-shelf": "despensa",
    "inn-herb-shelf": "despensa-decorativa",
    "inn-provisions-display": "despensa-decorativa",
    "ember-interior-drink-shelf": "prateleira-bebidas",
    "ember-interior-folding-screen": "biombo",
    "ember-interior-cloth-curtain": "cortina",
    "ember-polyhaven-treasure-chest": "bau-decorativo",
    "ember-treasure-iron-banded-chest": "bau",
    "ember-treasure-plain-chest": "bau",
    "ember-interior-barrel-rack-v02": "rack-barris",
    "ember-treasure-workbench-v02": "bancada",
    "ember-treasure-weapon-rack-v02": "suporte-armas",
    "ember-treasure-shield-stand-v02": "suporte-escudo",
}
SOURCES = ("estalagem013", "estalagem-andar-2011")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def compatible(source, target):
    return all(source.get(key) == target.get(key) for key in ("footprint", "blockingFootprint", "standOn", "light"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    tables = load(ROOT / "content/data/editor-catalog.json")
    catalog = tables["decorations"]
    editor = tables["editor"]
    planned = []
    blockers = set()
    for name in SOURCES:
        data = load(MAPS / f"{name}.json")
        counts = Counter()
        for decoration in data["draft"]["decorations"]:
            original = decoration["id"]
            if original not in REPLACEMENTS:
                continue
            replacement = REPLACEMENTS[original]
            if name == "estalagem-andar-2011":
                if replacement == "cama" and (decoration["x"] + decoration["y"]) % 3 == 0:
                    replacement = "cama-quarto"
                if replacement == "estante" and (decoration["x"] + decoration["y"]) % 3 == 0:
                    replacement = "armario"
            target = "ember-inn-furniture-" + replacement
            new = catalog.get(target)
            if not new or not new.get("model3d") or not new.get("model"):
                blockers.add(f"{target}: mesh not registered")
            else:
                info = editor["decorationInfo"]
                meta = editor["decoMeta"]
                identical = (
                    compatible(catalog[original], new)
                    and info[original]["blocksByDefault"] == info[target]["blocksByDefault"]
                    and meta[original].get("chest") == meta[target].get("chest")
                )
                if not identical:
                    blockers.add(f"{original} -> {target}: collision or interaction data differs")
            decoration["id"] = target
            counts[target] += 1
        serial = data["serial"]
        map_id = data["draft"]["id"]
        destination = MAPS / f"{map_id}{serial + 1:03}.json"
        if destination.exists():
            blockers.add(f"{destination}: already exists")
        data["serial"] = serial + 1
        data["savedAt"] = time.time_ns() // 1_000_000
        planned.append((destination, data))
        print(f"{destination.name}: {sum(counts.values())} placements, {len(counts)} replacement models")

    if blockers:
        for blocker in sorted(blockers):
            print(blocker)
        if args.write:
            raise SystemExit("Cannot save until every replacement is registered and compatible.")
    if args.write:
        for destination, data in planned:
            with destination.open("x", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")


if __name__ == "__main__":
    main()