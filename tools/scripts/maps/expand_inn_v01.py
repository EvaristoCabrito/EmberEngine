"""Expand both Inn floors by four rows at each outer wall, producing new map serials."""
import argparse
from collections import deque
from copy import deepcopy
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[3]
MAPS = ROOT / "content/maps/ember"
ADD = 4
WALL = "ember-arch-inn-wall"
ARCH = "ember-arch-inn-"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fill(start, available):
    seen = {start}
    todo = deque([start])
    while todo:
        x, y = todo.popleft()
        odd = y & 1
        neighbours = ((x - 1, y), (x + 1, y), (x + odd - 1, y - 1), (x + odd, y - 1),
                      (x + odd - 1, y + 1), (x + odd, y + 1))
        for pos in neighbours:
            if pos in available and pos not in seen:
                seen.add(pos)
                todo.append(pos)
    return seen


def walkable(draft):
    blocked = {(d["x"], d["y"]) for d in draft["decorations"]
               if d["id"].startswith(ARCH) and "door" not in d["id"]}
    width = draft["cols"]
    return {(i % width, i // width) for i, tile in enumerate(draft["tiles"]) if tile != "void"} - blocked


def expand(source, upstairs, catalog):
    result = deepcopy(source)
    draft = result["draft"]
    original = source["draft"]
    width, height = draft["cols"], draft["rows"]
    first, last = 1, height - 2
    old_wall_rows = {
        y: sorted(d["x"] for d in original["decorations"] if d["y"] == y
                  and d["id"].startswith(ARCH) and d.get("wallOrientation") == "vertical")
        for y in (first, last)
    }
    for xs in old_wall_rows.values():
        if xs[0] != 0 or xs[-1] != width - 1:
            raise ValueError("Expected an enclosed exterior and vertical partitions.")

    def new_y(y):
        if y == 0:
            return 0
        return y + (2 * ADD if y == height - 1 else ADD)

    for field in ("tiles", "tileVariants", "tileRots"):
        if len(draft[field]) != width * height:
            raise ValueError(f"Unexpected grid length: {field}")
        rows = [draft[field][y * width:(y + 1) * width] for y in range(height)]
        extended = [rows[0], *([rows[first]] * ADD), *rows[1:-1], *([rows[last]] * ADD), rows[-1]]
        draft[field] = [item for row in extended for item in row]
    draft["rows"] = height + 2 * ADD
    for field in ("decorations", "playerSpawns", "neutralSpawns", "enemySpawns", "elementalFx"):
        for item in draft.get(field, []):
            item["y"] = new_y(item["y"])

    for old_y, ys in ((first, range(1, 1 + ADD)), (last, range(height + ADD - 1, height + 2 * ADD - 1))):
        xs = old_wall_rows[old_y]
        for y in ys:
            draft["decorations"].extend(
                {"id": WALL, "x": x, "y": y, "rot": 0, "wallOrientation": "vertical"} for x in xs
            )
        inside_y = ys[0] + 1 if old_y == first else ys[-1] - 1
        for index, (left, right) in enumerate(zip(xs, xs[1:])):
            if upstairs:
                furnishing = ("ember-interior-bookshelf", "ember-tavern-chair-v04",
                              "ember-treasure-plain-chest", "ember-interior-stool")
            else:
                furnishing = ("ember-polyhaven-painted-bench", "ember-tavern-chair-v04",
                              "ember-interior-stool", "ember-interior-stool")
            for ident, x in ((furnishing[index % len(furnishing)], left + 2),
                             (furnishing[(index + 1) % len(furnishing)], right - 2)):
                definition = catalog[ident]
                footprint = definition["footprint"]
                if not definition.get("model3d") or not all(left < x + h["dx"] < right for h in footprint):
                    raise ValueError(f"{ident}: furniture crosses a partition.")
                if len({x + h["dx"] for h in footprint}) >= right - left - 4:
                    raise ValueError(f"{ident}: furniture closes the new band.")
                draft["decorations"].append({"id": ident, "x": x, "y": inside_y, "rot": 0 if old_y == first else 2})

    before = walkable(original)
    after = walkable(draft)
    spawn = original["playerSpawns"][0]
    accessible = fill((spawn["x"], spawn["y"]), before)
    new_accessible = fill((spawn["x"], new_y(spawn["y"])), after)
    if any((x, new_y(y)) not in new_accessible for x, y in accessible):
        raise ValueError("The expansion isolated floor cells that used to be accessible.")
    for field in ("playerSpawns", "neutralSpawns", "enemySpawns"):
        for old, new in zip(original.get(field, []), draft.get(field, [])):
            if (new["x"], new["y"] - ADD) != (old["x"], old["y"]):
                raise ValueError("A spawn moved relative to the middle of the building.")
    for entry in draft["decorations"]:
        if entry["id"] in {"inn-stairs-up", "inn-stairs-down", "floor-connector"}:
            if (entry["x"], entry["y"]) not in new_accessible:
                raise ValueError("A stair or connector became inaccessible.")
    for item in draft["decorations"]:
        if item["id"].startswith(ARCH):
            variant = item["id"] + "-v02"
            if variant not in catalog:
                raise ValueError(f"Missing architecture variant: {variant}")
            item["id"] = variant
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    active = read(MAPS.parent / "active.json")
    catalog = read(ROOT / "content/data/editor-catalog.json")["decorations"]
    planned = []
    for upstairs, ident in enumerate(("estalagem", "estalagem-andar-2")):
        serial = active[ident]
        source = read(MAPS / f"{ident}{serial:03}.json")
        revision = expand(source, upstairs, catalog)
        revision["serial"] = serial + 1
        revision["savedAt"] = time.time_ns() // 1_000_000
        destination = MAPS / f"{ident}{serial + 1:03}.json"
        if destination.exists():
            raise FileExistsError(destination)
        d = revision["draft"]
        print(f"{destination.name}: {d['cols']} x {d['rows']}; {len(d['decorations'])} decorations")
        planned.append((destination, revision))
    if args.write:
        for destination, revision in planned:
            with destination.open("x", encoding="utf-8") as stream:
                json.dump(revision, stream, ensure_ascii=False, indent=2)
                stream.write("\n")


if __name__ == "__main__":
    main()