"""Shared tools of the Deep Ashen map generators (make_deep_ashen_forest_v12.py, make_deep_ashen_ravine_v3.py,
make_deep_ashen_root_sanctuary_v3.py): hex maths, landforms as terraces, trails, clearings, pieces laid apart, the wood filled
with trees, enemies spread, and the checks every one of those maps must pass before it is written.

A map here is the game's draft (content/maps/ember/<id><serial>.json "draft"): odd rows shifted right, x east, y south.
"""
import collections
import copy
import heapq
import json
import os
import random
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MAPS = os.path.join(ROOT, "content", "maps", "ember")
CATALOG = os.path.join(ROOT, "content", "data", "editor-catalog.json")
TREE = re.compile(r"(^|-)tree(-|$)")  # BattleExport.cpp: a tree blocks the hex its trunk stands on
ROTS = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5]
# The Deep Ashen kit v01 (tools/scripts/models/create_deep_ashen_kit_v01.py), id: (width, height) in hex radii. Its pieces draw only
# after the Cook: a map is written without them (write(kit=False)) and with them (kit=True) for the Cook's own revision, every
# other hex the same in both.
KIT = {
    "ember-deepashen-ember-stone": (1.7, 1.3), "ember-deepashen-rock-outcrop": (1.7, 2.4), "ember-deepashen-cairn": (1.0, 2.1),
    "ember-deepashen-charred-stumps": (1.6, 1.3), "ember-deepashen-bramble": (1.7, 1.6), "ember-deepashen-cult-totem": (1.6, 3.1),
    "ember-deepashen-lean-to": (1.7, 2.0), "ember-deepashen-hollow-ember-stump": (1.7, 1.7), "ember-deepashen-bridge-pier": (1.6, 1.9),
    "ember-deepashen-low-stones": (1.6, 0.7),
}
# The cairn (a trail marker) and the charred stumps were planned and left out at the user's word on seeing them (2026-12-09: "esse
# aqui nao precisa nao"; "nenhum dos dois, nem o tronco nem a pedra com cruz"). Their hexes stay empty: the maps already in play
# were laid out with them kept free, and stay hex for hex as they are.
LEFT_OUT = {"ember-deepashen-cairn", "ember-deepashen-charred-stumps"}
WORKS = ("floor-connector", "dungeon-exit")  # flat marks the game needs (a waypoint, the exit): the only pieces that are not 3D


def world(cell):
    """A hex's middle on the ground, in hex radii (odd rows shifted right)."""
    return 1.7320508 * (cell[0] + 0.5 * (cell[1] & 1)), 1.5 * cell[1]


def neighbors(c, r, cols, rows):
    odd = r & 1
    for dc, dr in ((-1, 0), (1, 0), (odd - 1, -1), (odd, -1), (odd - 1, 1), (odd, 1)):
        if 0 <= c + dc < cols and 0 <= r + dr < rows:
            yield c + dc, r + dr


def cube(c, r):
    x = c - (r - (r & 1)) // 2
    return x, -x - r, r


def hexdist(a, b):
    A, B = cube(*a), cube(*b)
    return max(abs(A[0] - B[0]), abs(A[1] - B[1]), abs(A[2] - B[2]))


def hexline(a, b):
    """The hexes from a to b, each one beside the one before."""
    ax, ay, az = cube(*a)
    bx, by, bz = cube(*b)
    n = hexdist(a, b)
    out = []
    for i in range(n + 1):
        t = i / max(n, 1)
        x, y, z = ax + (bx - ax) * t + 1e-6, ay + (by - ay) * t + 2e-6, az + (bz - az) * t - 3e-6
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy > dz:
            ry = -rx - rz
        else:
            rz = -rx - ry
        out.append((rx + (rz - (rz & 1)) // 2, rz))
    return out


def load(map_id, serial):
    return json.load(open(os.path.join(MAPS, f"{map_id}{serial:03}.json"), encoding="utf-8"))["draft"]


class Maker:
    def __init__(self, cols, rows, seed):
        self.C, self.R = cols, rows
        self.rng = random.Random(seed)
        self.decs = json.load(open(CATALOG, encoding="utf-8"))["decorations"]
        self.cells = [(c, r) for r in range(rows) for c in range(cols)]
        self.noise = {cell: self.rng.random() for cell in self.cells}
        self.level = {cell: 0 for cell in self.cells}
        self.trail, self.clearing, self.water = set(), set(), set()
        self.pieces, self.taken, self.reserved = [], set(), set()
        self.tree_cells = set()
        self.lying = []      # where the pieces that are not trees lie: nothing is piled
        self.shapes = []     # every standing piece as a circle on the ground (x, y, radius, tree): none reaches into another
        self.added = []      # the pieces this version adds
        self.places = {}

    # ---- hexes ----
    def nb(self, cell):
        return list(neighbors(cell[0], cell[1], self.C, self.R))

    def inside(self, cell):
        return 0 <= cell[0] < self.C and 0 <= cell[1] < self.R

    def idx(self, cell):
        return cell[1] * self.C + cell[0]

    def soft(self, cell):
        around = self.nb(cell)
        return (self.noise[cell] + sum(self.noise[n] for n in around)) / (1 + len(around))

    # ---- landforms ----
    def blob(self, centre, radius, top, floor=0):
        """A rise: `top` levels at its heart, one level less each ring outward, its outline uneven."""
        for cell in self.cells:
            dist = hexdist(cell, centre) + (self.soft(cell) - 0.5) * 3.0
            if dist > radius:
                continue
            lv = max(floor, min(top, int(top * (1.0 - dist / (radius + 0.01)) * 1.6 + 1)))
            self.level[cell] = max(self.level[cell], lv)

    def flatten(self, centre, radius, to=0):
        for cell in self.cells:
            if hexdist(cell, centre) <= radius:
                self.level[cell] = to

    def settle(self, least=20, keep=()):
        """No speck of high ground, one level a step at most, no lone hex over or under all its neighbours. `keep`: hexes whose
        level is set by hand and stays."""
        keep = set(keep)
        seen = set()
        for cell in self.cells:
            if self.level[cell] == 0 or cell in seen:
                continue
            comp, todo = [], [cell]
            seen.add(cell)
            while todo:
                x = todo.pop()
                comp.append(x)
                for n in self.nb(x):
                    if self.level[n] > 0 and n not in seen:
                        seen.add(n)
                        todo.append(n)
            if len(comp) < least and not (set(comp) & keep):
                for x in comp:
                    self.level[x] = 0
        changed = True
        while changed:
            changed = False
            for cell in self.cells:
                low = min(self.level[n] for n in self.nb(cell))
                if self.level[cell] > low + 1:
                    if cell in keep:  # the hand-set hex stays: its neighbours rise to meet it
                        for n in self.nb(cell):
                            if self.level[n] < self.level[cell] - 1 and n not in keep:
                                self.level[n] = self.level[cell] - 1
                                changed = True
                    else:
                        self.level[cell] = low + 1
                        changed = True
        for _ in range(2):
            for cell in self.cells:
                if cell in keep:
                    continue
                around = [self.level[n] for n in self.nb(cell)]
                if all(a < self.level[cell] for a in around):
                    self.level[cell] = max(around)
                elif all(a > self.level[cell] for a in around):
                    self.level[cell] = min(around)

    # ---- water ----
    def stream(self, points, pools=()):
        """Water two hexes wide along the points, wider at the pools: nobody walks it (battle-rules.json: water is not passable)."""
        for a, b in zip(points, points[1:]):
            for cell in hexline(a, b):
                for x in (cell, (cell[0] + 1, cell[1])):
                    if self.inside(x):
                        self.water.add(x)
        for p in pools:
            self.water.add(p)
            self.water.update(self.nb(p))

    def ford(self, a, b, wide):
        """A crossing: the water between a and b turned to open ground, `wide` hexes across."""
        for cell in hexline(a, b):
            for x in [cell] + ([(cell[0] + 1, cell[1])] if wide >= 2 else []) + ([(cell[0] - 1, cell[1])] if wide >= 3 else []):
                if self.inside(x):
                    self.water.discard(x)
                    self.trail.add(x)

    def stone_ring(self, cell, rocks, k=0, start=0):
        """Stones round a hex (a kiln, a pit): every other hex round it, the hex itself left empty."""
        for j, n in enumerate(self.nb(cell)[start::2]):
            self.lay(rocks[(k + j) % len(rocks)], n, "off-trail", reach=3, gap=0, rot=ROTS[(k * 3 + j) % 8])
        self.taken.add(cell)

    # ---- trails and clearings ----
    def route(self, a, b, avoid=()):
        avoid = set(avoid)
        cost = lambda n: 1.0 + 1.6 * self.soft(n)
        best, prev, heap = {a: 0.0}, {}, [(0.0, 0.0, a)]
        while heap:
            _, g, x = heapq.heappop(heap)
            if x == b:
                break
            if g > best[x]:
                continue
            for n in self.nb(x):
                if n in avoid or n in self.water:
                    continue
                edge = min(n[0], n[1], self.C - 1 - n[0], self.R - 1 - n[1])
                step = cost(n) + (1.2 if self.level[n] != self.level[x] else 0.0) + (3.0 if edge < 1 else 0.0) - (0.6 if n in self.trail else 0.0)
                if g + step < best.get(n, 1e9):
                    best[n] = g + step
                    prev[n] = x
                    heapq.heappush(heap, (g + step + hexdist(n, b) * 0.85, g + step, n))
        path, x = [b], b
        while x != a:
            x = prev[x]
            path.append(x)
        return path[::-1]

    def place(self, name, centre, radius):
        self.places[name] = (centre, radius)
        for cell in self.cells:
            dist = hexdist(cell, centre)
            if (dist <= radius - 1 or (dist == radius and self.noise[cell] < 0.6)) and cell not in self.water:
                self.clearing.add(cell)

    def path(self, a, b, width, avoid=()):
        pa = self.places[a][0] if isinstance(a, str) else a
        pb = self.places[b][0] if isinstance(b, str) else b
        cells = self.route(pa, pb, avoid)
        flat = abs(pa[0] - pb[0]) >= abs(pa[1] - pb[1])  # mostly east-west: widened downward, else eastward
        for (c, r) in cells:
            self.trail.add((c, r))
            if width >= 2:
                side = (c + (r & 1), r + 1) if flat else (c + 1, r)
                if self.inside(side) and side not in self.water:
                    self.trail.add(side)
            if width >= 3:
                self.trail.update(n for n in self.nb((c, r)) if n not in self.water)
        return cells

    @property
    def open_ground(self):
        return self.trail | self.clearing

    # ---- pieces ----
    def footprint(self, pid, cell):
        return [(cell[0] + f["dx"], cell[1] + f["dy"]) for f in (self.decs.get(pid) or {}).get("footprint") or [{"dx": 0, "dy": 0}]]

    def size(self, pid):
        if pid in KIT:
            return KIT[pid]
        box = (self.decs.get(pid) or {}).get("size") or {}
        return float(box.get("w") or 0), float(box.get("h") or 0)

    def is_tree(self, pid):
        """A tree to the eye: the game's own (its id says tree: it blocks its hex) and the Wisp kit's great dead ones."""
        return bool(TREE.search(pid)) or ("wisp-revisited" in pid and "arch" not in pid and self.size(pid)[1] >= 4.5)

    def shape(self, pid, cell):
        """The piece as a circle on the ground; None for what lies flat on it (a leaf tile). A tree counts by its trunk and
        roots, not by a crown high above."""
        w, h = self.size(pid)
        if not (self.decs.get(pid) or {}).get("model3d") and pid not in KIT or h < 0.15 or w <= 0:
            return None
        spots = [world(x) for x in self.footprint(pid, cell)]
        tree = self.is_tree(pid)
        return (sum(x for x, _ in spots) / len(spots), sum(y for _, y in spots) / len(spots), min(w / 2, 1.8) if tree else w / 2, tree)

    def clear(self, pid, cell):
        """No other piece within reach of this one (two trees may stand closer: their crowns meet)."""
        me = self.shape(pid, cell)
        if not me:
            return True
        for x, y, r, tree in self.shapes:
            if (me[0] - x) ** 2 + (me[1] - y) ** 2 < ((me[2] + r) * (0.5 if me[3] and tree else 0.9)) ** 2:
                return False
        return True

    def tree_ok(self, pid, cell):
        """A tree stands on level ground: every hex its roots reach is at its own level and dry (the user, 2026-12-09, a tree on
        the edge of a step: "eu não quero saber de raizes penduradas dessa maneira retire todas essas arvores das bordas")."""
        ring = set(self.nb(cell))
        if len(ring) < 6:
            return False
        if self.size(pid)[0] > 6:
            ring |= {n for x in ring for n in self.nb(x)}
        return all(self.level[n] == self.level[cell] and n not in self.water for n in ring)

    def keep(self, piece, check=False):
        """A piece of the map before, kept (already shifted to the new board). Never a flat one (the user, 2026-12-09: "não se
        usa mais objetos 2D no jogo"): only the marks the game needs. With `check`, kept only where it reaches into no other
        piece, and a tree only on level ground. Returns whether it stays."""
        pid = piece["id"]
        if pid not in WORKS and not (self.decs.get(pid) or {}).get("model3d"):
            return False
        if check and (not self.clear(pid, (piece["x"], piece["y"])) or (self.is_tree(pid) and not self.tree_ok(pid, (piece["x"], piece["y"])))):
            return False
        me = self.shape(pid, (piece["x"], piece["y"]))
        if me:
            self.shapes.append(me)
        self.pieces.append(piece)
        here = self.footprint(piece["id"], (piece["x"], piece["y"]))
        self.taken.update(here)
        if TREE.search(piece["id"]):
            self.tree_cells.add((piece["x"], piece["y"]))
        elif piece["id"] not in ("ember-wisp-revisited-ash-leaf-tile", "ember-wisp-revisited-rooted-soil-tile", "ember-wisp-revisited-leaf-litter-tile"):
            self.lying.append((piece["x"], piece["y"]))
        return True

    def fits(self, pid, cell, ground, gap):
        here = self.footprint(pid, cell)
        blocks = bool(TREE.search(pid)) or "chest" in pid or "barricade" in pid
        for x in here:
            if not self.inside(x) or x in self.taken or x in self.reserved or x in self.water:
                return False
            if blocks and x in self.trail:
                return False  # what blocks a hex never stands on a trail
            if ground == "clearing" and x not in self.clearing:
                return False
            if ground == "wood" and x in self.open_ground:
                return False
            if ground == "off-trail" and x in self.trail:
                return False
        if self.is_tree(pid) and not self.tree_ok(pid, cell):
            return False
        return all(hexdist(cell, o) > gap for o in self.lying) and self.clear(pid, cell)

    def lay(self, pid, target, ground="off-trail", reach=6, gap=2, exact=False, must=True, **extra):
        """A piece at the free hex nearest `target` that keeps `gap` hexes from every other piece that is not a tree."""
        if pid not in KIT:
            if pid not in self.decs:
                raise SystemExit(f"{pid} is not in the catalog")
            if not self.decs[pid].get("model3d"):
                raise SystemExit(f"{pid} is a flat piece: only 3D pieces are added")
        spots = [target] if exact else sorted((cell for cell in self.cells if hexdist(cell, target) <= reach), key=lambda cell: (hexdist(cell, target), self.noise[cell]))
        if not exact:  # a full place: beside the clearing first, then one hex closer to the other pieces (never on the same hex)
            loose = "off-trail" if ground == "clearing" else ground
            for ground, gap in ((ground, gap), (loose, gap), (loose, min(gap, 1)), (loose, 0)):
                if any(self.fits(pid, cell, ground, gap) for cell in spots):
                    break
        for cell in spots:
            if exact or self.fits(pid, cell, ground, gap):
                piece = {"id": pid, "x": cell[0], "y": cell[1], **extra}
                self.pieces.append(piece)
                self.added.append(piece)
                self.taken.update(self.footprint(pid, cell))
                me = self.shape(pid, cell)
                if me:
                    self.shapes.append(me)
                if TREE.search(pid):
                    self.tree_cells.add(cell)
                else:
                    self.lying.append(cell)
                return piece
        if not must:  # a great tree with no level ground near: left out
            return None
        raise SystemExit(f"no room for {pid} near {target}")

    def fill_trees(self, models, wood_per_tree=26, block=6, units=()):
        """Trees in the wood between the trails, block by block, few (the user, 2026-12-09: "menos arvores pelo amor de deus"):
        none beside another tree, beside a unit, on open ground, on a reserved hex, within reach of another piece ("arvore em
        cima de pedra olha que bosta") or where the ground changes level beside it (tree_ok)."""
        units = list(units)
        planted = 0
        for br in range(0, self.R, block):
            for bc in range(0, self.C, block):
                cells = [(c, r) for r in range(br, min(br + block, self.R)) for c in range(bc, min(bc + block, self.C))]
                wood = [cell for cell in cells if cell not in self.open_ground and cell not in self.water]
                want = round(len(wood) / wood_per_tree) - sum(1 for cell in cells if cell in self.tree_cells)
                for cell in sorted(wood, key=lambda cell: self.soft(cell)):
                    if want <= 0:
                        break
                    if cell in self.taken or cell in self.reserved or any(n in self.tree_cells for n in self.nb(cell)):
                        continue
                    if any(hexdist(cell, u) <= 1 for u in units):
                        continue
                    model = copy.deepcopy(self.rng.choice(models))
                    if not self.tree_ok(model["id"], cell) or not self.clear(model["id"], cell):
                        continue
                    model["x"], model["y"] = cell
                    self.pieces.append(model)
                    self.added.append(model)
                    self.tree_cells.add(cell)
                    self.taken.add(cell)
                    self.shapes.append(self.shape(model["id"], cell))
                    planted += 1
                    want -= 1
        return planted

    def scatter(self, ids, count, gap=3, where=None):
        """Pieces lying in the wood, apart; `where` narrows the hexes (the foot of a step, say)."""
        near = {n for cell in self.open_ground for n in self.nb(cell)}
        pool = [cell for cell in self.cells if cell not in self.open_ground and cell not in near and (where is None or where(cell))]
        self.rng.shuffle(pool)
        done = 0
        for cell in pool:
            if done >= count:
                break
            pid = ids[done % len(ids)]
            if not self.fits(pid, cell, "wood", gap):
                continue
            self.lay(pid, cell, exact=True, rot=self.rng.choice(ROTS))
            done += 1
        return done

    # ---- units ----
    def stand(self, target, others, quiet, reach=8, pair=False, apart=3):
        """The free hex nearest `target` where a unit keeps the rules: outside the quiet zones, and alone (nobody within
        `apart` hexes), or with exactly one other when `pair`."""
        spots = sorted((cell for cell in self.cells if hexdist(cell, target) <= reach), key=lambda cell: (hexdist(cell, target), self.noise[cell]))
        for cell in spots:
            if cell in self.taken or cell in self.reserved or cell in self.water or not quiet(cell):
                continue
            close = [o for o in others if hexdist(o, cell) <= apart]
            if len(close) > (1 if pair else 0):
                continue
            if any(sum(1 for q in others if q != o and hexdist(q, o) <= apart) >= 1 for o in close):
                continue  # the one beside already has a companion
            self.taken.add(cell)
            return cell
        raise SystemExit(f"no hex for a unit near {target}")

    # ---- the map ----
    def blocked(self):
        out = set(self.water)
        for p in self.pieces:
            if TREE.search(p["id"]) or "chest" in p["id"]:
                out.add((p["x"], p["y"]))
            elif "barricade" in p["id"]:
                out.update(self.footprint(p["id"], (p["x"], p["y"])))
        return out

    def reach(self, start, only=None):
        blocked = self.blocked()
        seen, todo = {start}, [start]
        while todo:
            x = todo.pop()
            for n in self.nb(x):
                if n not in seen and n not in blocked and (only is None or n in only):
                    seen.add(n)
                    todo.append(n)
        return seen

    def check(self, start, goals, units, chests, original_ids):
        for cell in self.cells:
            if any(abs(self.level[cell] - self.level[n]) > 1 for n in self.nb(cell)):
                raise SystemExit(f"a step of more than one level at {cell}")
        blocked = self.blocked()
        if blocked & self.trail:
            raise SystemExit(f"something blocks a trail at {sorted(blocked & self.trail)[:6]}")
        for p in self.pieces:
            if p["id"] not in self.decs and p["id"] not in KIT:
                raise SystemExit(f"{p['id']} is not in the catalog")
        flat = sorted({p["id"] for p in self.pieces if p["id"] not in KIT and p["id"] not in WORKS and not self.decs[p["id"]].get("model3d")})
        if flat:
            raise SystemExit(f"flat pieces on the map: {flat}")
        for p in self.pieces:
            if self.is_tree(p["id"]) and not self.tree_ok(p["id"], (p["x"], p["y"])):
                raise SystemExit(f"a tree where the ground changes level at {(p['x'], p['y'])}")
        touching = 0
        for i, a in enumerate(self.lying):
            for b in self.lying[i + 1:]:
                if a == b:
                    touching += 1
        everywhere = self.reach(start)
        on_trails = self.reach(start, self.open_ground)
        ok = lambda cell, where: cell in where or any(n in where for n in self.nb(cell))
        for name, cell in goals.items():
            if not ok(cell, on_trails):
                raise SystemExit(f"no trail reaches {name} at {cell}")
        for cell in units:
            if not ok(cell, everywhere):
                raise SystemExit(f"the unit at {cell} cannot be reached")
        for cell in chests:
            if not any(n in everywhere for n in self.nb(cell)):
                raise SystemExit(f"the chest at {cell} cannot be reached")
        return touching

    def tiles(self, bed=None):
        tiles, variants = [], []
        for cell in self.cells:
            if cell in self.water:
                tiles.append("water")
                variants.append(0)
            elif cell in self.open_ground:
                tiles.append("plains")
                variants.append(bed if bed is not None else 0)
            else:
                tiles.append("hill" if self.level[cell] > 0 else "woods")
                variants.append(0)
        return tiles, variants

    def reaching(self):
        """How many pairs of standing pieces reach into each other (two trees: only when their trunks would)."""
        n = 0
        for i, (x, y, r, tree) in enumerate(self.shapes):
            for (x2, y2, r2, tree2) in self.shapes[i + 1:]:
                if (x - x2) ** 2 + (y - y2) ** 2 < ((r + r2) * (0.5 if tree and tree2 else 0.9)) ** 2 - 1e-6:
                    n += 1
        return n

    def write(self, draft, map_id, serial, kit=False, swap=None):
        """`kit`: with the Deep Ashen kit's pieces (else left out: not cooked yet). `swap`: ids changed for others (a model
        another agent's Cook job brings)."""
        draft = dict(draft)
        draft["decorations"] = [{**p, "id": (swap or {}).get(p["id"], p["id"])} for p in draft["decorations"]
                                if p["id"] not in LEFT_OUT and (kit or p["id"] not in KIT)]
        out = os.path.join(MAPS, f"{map_id}{serial:03}.json")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"serial": serial, "savedAt": int(time.time() * 1000), "draft": draft}, ensure_ascii=False, indent=2))
        return out


def shifted(items, dx, dy):
    out = copy.deepcopy(items)
    for x in out:
        x["x"] += dx
        x["y"] += dy
    return out


def alone_count(cells, apart=3):
    return collections.Counter(sum(1 for o in cells if o != c and hexdist(o, c) <= apart) for c in cells)
