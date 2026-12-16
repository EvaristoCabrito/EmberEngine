"""Deep Ashen Forest 014 (Trilha das Cinzas): 011 made bigger, with a terrain that makes sense and the map's own ideas built.

014 over 012 (the user, 2026-12-09, playing 012): "menos arvores pelo amor de deus"; "arvore em cima de pedra olha que bosta";
"eu não quero saber de raizes penduradas dessa maneira retire todas essas arvores das bordas"; "não se usa mais objetos 2D no jogo
criar objetos 3D novos para os seus mapas ... as elevações são muito importantes só não fazer over the top como estavam"; "dont use
these kind of really old sprites anymore ... use Black Cultists instead".
  - a third of the trees, none where the ground changes level beside it, none within reach of another piece (ashen_tools);
  - 011's flat pieces are gone (the 2D chest is a 3D chest on the same hex); the Deep Ashen kit's 3D pieces take their place once
    cooked: this file is written without them, --cook writes the revisions the Cook list publishes (015: the other agent's
    mushroom tree; 016: that and the kit);
  - more high ground, still as terraces of 1 to 3: rises beside the trails and the places, so a height is worth taking;
  - the old cultist (classId cultist) is the Black Cultist (blackCultist).

The user, 2026-12-09: "pode melhorar todos os mapas de ashen forest a partir do mapa 2 ? estão bem feios bem nonsense bem
difíceis de navegar, mas isso não quer dizer abolir totalmente as elevações"; "lembre-se de sempre expandir nos mapas e nas
ideias iniciais de cada".

011 (60 x 48) is only read; it lies inside 012 (90 x 72) shifted 15 east and 12 south, with new wood all round it.
  - heights: 011 rises and falls on every hex, 0 to 12. 012 is flat ground with the landforms 011 had, as terraces of 1 to 3,
    carried on into the new wood: the north-west ridge, the dig's summit in the north-east, the knoll of the charcoal pits, and
    two low rises in the new south. One level a step at most.
  - trails (open ground wearing the map's road piece, GroundAssets.h "deep-ashen-trail-road-v01": pale loose ash, so the trail
    shows): the main trail, three hexes wide, from the arrival at the south edge through the burnt hollow and the gorge's passage
    in the middle of the wood (Tiago: "a passagem da garganta fica no meio da mata") to the exit at the north edge; branches, two
    wide, in loops; faint paths, one wide, to what is hidden.
  - the map's ideas as places: Tiago's trunk with the axe he dropped; the charcoal pits where Bento stands ("o que sobe destas
    covas"); three cold kilns with an ember still alive (the map's own fires); the false guards' camp and a second post east; the
    dig on the summit (Lia: "cavam um buraco no alto, a nordeste"), a hollow in the hill's top; the spider's nest in the west with
    what is left of those who took the wrong way; Lia's hideout off the trail in the north; the bare clearing where the earth is
    smooth; a forgotten shrine on the ridge and the missing burners' last camp, each with a chest.
  - enemies: 011's 17, spread, plus wanderers of the same kinds so no part of the bigger wood is empty; nobody near a waypoint,
    the exit or the arrival; at most two together.

    python -I tools/scripts/maps/make_deep_ashen_forest_v12.py
"""
import collections
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ashen_tools import KIT, TREE, ROTS, Maker, alone_count, hexdist, load, shifted  # noqa: E402

MAP, FROM, SERIAL = "deep-ashen-forest", 11, 14
FUNGI = {"tree-3d-twisted-stump-deep-ashen-bark-v02": "tree-3d-twisted-stump-deep-ashen-fungi-v03"}  # the Cook list's job of 12-09
COLS, ROWS, DX, DY = 90, 72, 15, 12
SEED = 20261209
ROAD, BED = "deep-ashen-trail-road-v01", 80

START, BACK, EXIT, WAY = (44, 67), (44, 70), (43, 1), (47, 35)
PARTY = [(43, 67), (45, 67), (44, 66), (46, 66), (42, 66), (47, 66)]
QUIET_WAY, QUIET_EXIT, QUIET_START = 6, 9, 10

# name: (centre, radius of its clearing)
PLACES = {
    "arrival": ((44, 67), 2), "hollow": ((44, 43), 3), "passage": ((45, 35), 2), "north-bend": ((44, 25), 1), "gate": ((43, 7), 2),
    "exit": ((43, 2), 2), "camp": ((56, 31), 3), "dig": ((62, 22), 4), "pits": ((61, 38), 3), "iria": ((34, 39), 2),
    "kiln-west": ((25, 42), 2), "kiln-south": ((33, 52), 1), "kiln-east": ((67, 46), 2), "weaver": ((23, 30), 3),
    "felling": ((36, 50), 2), "den": ((25, 50), 2), "hideout": ((38, 23), 1), "shrine": ((9, 9), 2), "lost-camp": ((72, 60), 2),
    "smooth-earth": ((13, 58), 3), "east-post": ((80, 37), 2), "overlook": ((74, 11), 2),
}
TRAILS = [  # (from, to, width)
    ("arrival", "hollow", 3), ("hollow", "passage", 3), ("passage", "north-bend", 3), ("north-bend", "gate", 3), ("gate", "exit", 3),
    ("passage", "camp", 2), ("camp", "dig", 2), ("camp", "pits", 2), ("pits", "kiln-east", 2), ("kiln-east", "arrival", 2),
    ("hollow", "iria", 2), ("iria", "kiln-west", 2), ("iria", "weaver", 2), ("weaver", "north-bend", 2),
    ("arrival", "felling", 2), ("felling", "den", 2), ("den", "kiln-west", 2), ("felling", "kiln-south", 1),
    ("north-bend", "hideout", 1), ("weaver", "shrine", 1), ("kiln-east", "lost-camp", 1), ("den", "smooth-earth", 1),
    ("pits", "east-post", 1), ("dig", "overlook", 1),
]
# landforms in the new wood (centre, radius, top)
RISES = [((8, 8), 9, 3), ((75, 9), 11, 3), ((70, 30), 6, 2), ((74, 61), 7, 2), ((11, 62), 6, 1), ((84, 50), 5, 1), ((30, 4), 5, 1),
         # 014: heights beside the trails and the places
         ((30, 30), 6, 2), ((53, 52), 7, 2), ((35, 61), 6, 1), ((56, 12), 6, 2), ((17, 20), 7, 2), ((84, 23), 6, 2), ((57, 63), 5, 1),
         ((20, 68), 5, 1), ((50, 20), 5, 1), ((33, 14), 5, 2), ((8, 44), 6, 2), ((84, 66), 5, 2)]
# 011's enemies by their hex there -> where they stand now (the nearest hex that keeps the rules); True = one of a pair
MOVES = {
    (47, 6): ((74, 12), False), (44, 8): ((59, 27), False), (50, 9): ((67, 19), False), (46, 12): ((61, 23), True), (49, 12): ((63, 24), True),
    (38, 18): ((54, 30), True), (41, 17): ((57, 32), True), (43, 21): ((80, 38), False),
    (10, 37): ((25, 49), True), (9, 39): ((24, 51), True), (12, 38): ((18, 45), False),
    (12, 31): ((26, 43), False), (50, 35): ((66, 47), False), (9, 17): ((24, 29), False),
    (29, 30): ((43, 42), True), (31, 32): ((45, 44), True), (28, 33): ((39, 41), False),
}
WANDER_BLOCK = 18  # every part of the wood this size has an enemy
SCATTER = ["ember-sketchfab-pine-log", "ember-sketchfab-old-tree-stump", "ember-sketchfab-tree-trunk-scan", "ember-polyhaven-boulder-01",
           "ember-polyhaven-rock-moss-set-01-rock03", "ember-polyhaven-rock-moss-set-02-rock07", "ember-wisp-revisited-broken-stump",
           "ember-sketchfab-pine-log-003", "rocks-3d-grey-outcrop", "ember-polyhaven-rock-moss-set-02-rock11"]
SCATTERED = 36
ROCK = ["ember-polyhaven-rock-moss-set-02-rock11", "ember-polyhaven-boulder-01"]  # the smaller two: a ring of them does not touch
LITTER = ("wilds-mossy", "wilds-charred", "wilds-burnt", "wilds-bark", "wilds-dry", "wilds-bare", "wilds-root", "wilds-dead", "wilds-hollow",
          "wilds-exposed", "ember-polyhaven-rock", "ember-polyhaven-boulder", "rocks-3d", "ember-polyhaven-dead-tree-trunk")


def main():
    d0 = load(MAP, FROM)
    d = copy.deepcopy(d0)
    m = Maker(COLS, ROWS, SEED)
    C0, R0 = d0["cols"], d0["rows"]
    old_cell = lambda cell: (cell[0] - DX, cell[1] - DY)
    in_old = lambda cell: 0 <= cell[0] - DX < C0 and 0 <= cell[1] - DY < R0

    # ---- heights ----
    old = [float(v or 0) for v in d0["terrainElevations"]]
    for cell in m.cells:
        if not in_old(cell):
            continue
        c, r = old_cell(cell)
        around = [old[n[1] * C0 + n[0]] for n in __import__("ashen_tools").neighbors(c, r, C0, R0)]
        s = (old[r * C0 + c] * 2 + sum(around)) / (2 + len(around))
        m.level[cell] = 3 if s >= 11.4 else 2 if s >= 10.0 else 1 if s >= 8.9 else 0
    for centre, radius, top in RISES:
        m.blob(centre, radius, top)
    for centre, radius in ((START, 6), (EXIT, 5), (WAY, 3), (PLACES["hollow"][0], 4), (PLACES["smooth-earth"][0], 3)):
        m.flatten(centre, radius)
    # the dig: a hollow in the summit's top
    dig = [cell for cell in m.cells if hexdist(cell, PLACES["dig"][0]) <= 3]
    for cell in dig:
        m.level[cell] = 1
    m.settle(least=24, keep=dig)

    # ---- trails and clearings ----
    for name, (centre, radius) in PLACES.items():
        m.place(name, centre, radius)
    for a, b, width in TRAILS:
        m.path(a, b, width)
    m.trail.update(cell for cell in m.cells if hexdist(cell, WAY) <= 1 or hexdist(cell, BACK) <= 1)
    m.reserved = {cell for cell in m.cells if hexdist(cell, WAY) <= 1 or hexdist(cell, BACK) <= 1 or hexdist(cell, EXIT) <= 2}
    m.reserved.update(PARTY)

    # ---- 011's pieces, shifted ----
    npcs = shifted(d0["neutralSpawns"], DX, DY)
    for n in npcs:
        if n["name"].startswith("Lia"):
            n["x"], n["y"] = PLACES["hideout"][0]  # hidden off the trail
    for n in npcs:
        m.taken.add((n["x"], n["y"]))
    removed_trees, moved, later, old_trees, flat_out = 0, 0, [], [], collections.Counter()
    for p in shifted(d0["decorations"], DX, DY):
        here = m.footprint(p["id"], (p["x"], p["y"]))
        if p["id"] == "dungeon-exit":
            p["x"], p["y"] = EXIT
        elif p["id"] == "floor-connector" and p.get("targetMapId") == "ashen-forest-crossing":
            p["x"], p["y"] = BACK
        elif p["id"] == "cave-webbed-chest":  # the 2D chest: a 3D one on its hex
            p = {"id": "ember-polyhaven-treasure-chest", "x": p["x"], "y": p["y"], "chestTier": "base"}
        elif m.is_tree(p["id"]):
            if any(cell in m.open_ground or cell in m.reserved for cell in here):
                removed_trees += 1
            else:
                old_trees.append(p)
            continue
        elif p["id"].startswith(LITTER) and any(cell in m.trail or cell in m.reserved for cell in here):
            later.append(p)
            continue
        if not m.keep(p, check=p["id"] not in ("dungeon-exit", "floor-connector") and "chest" not in p["id"]):
            flat_out[p["id"]] += 1
    for p in old_trees:  # after everything else of 011: a tree stays only on level ground and clear of the other pieces
        if not m.keep(p, check=True):
            removed_trees += 1
    for p in later:  # litter lying on a trail: beside it
        if not m.decs.get(p["id"], {}).get("model3d"):
            flat_out[p["id"]] += 1
            continue
        spots = sorted((cell for cell in m.cells if hexdist(cell, (p["x"], p["y"])) <= 5), key=lambda cell: (hexdist(cell, (p["x"], p["y"])), m.noise[cell]))
        spot = next((s for s in spots if all(m.inside(x) and x not in m.taken and x not in m.open_ground and x not in m.reserved for x in m.footprint(p["id"], s))), None)
        if spot:
            p["x"], p["y"] = spot
            m.keep(p)
            moved += 1
    fx = shifted(d0["elementalFx"], DX, DY)
    for f in fx:
        m.taken.add((f["x"], f["y"]))

    # ---- the map's ideas as places (3D pieces only, never piled) ----
    P = lambda name: PLACES[name][0]
    chest_model = next(p for p in d0["decorations"] if p["id"] == "ember-polyhaven-treasure-chest")
    chest = lambda target: m.lay("ember-polyhaven-treasure-chest", target, "clearing", gap=1, **{k: v for k, v in chest_model.items() if k not in ("id", "x", "y")})
    # the gorge's passage and the way out: an arch of dead roots over the trail (a landmark seen from afar)
    m.lay("ember-wisp-revisited-root-arch-v02", (46, 35), "off-trail", exact=True)
    m.lay("ember-wisp-revisited-root-arch-v02", P("gate"), "off-trail", exact=True)
    # Tiago's trunk: the tree he was about to cut, the axe he dropped, what he had already cut
    m.lay("ember-wisp-revisited-giant-dead-oak-v02", (38, 49), "off-trail", reach=7, gap=1, must=False)
    m.lay("ember-polyhaven-wooden-axe-03", (37, 50), "clearing", reach=3)
    m.lay("ember-sketchfab-pine-log-002", (34, 49), "clearing", reach=4, rot=0.5)
    m.lay("ember-sketchfab-old-tree-stump", (35, 52), "clearing", reach=4)
    # the charcoal pits: three rings of stone, the sacks and the tools
    for k, pit in enumerate(((59, 37), (63, 36), (62, 40))):
        for j, n in enumerate(m.nb(pit)[::2]):
            m.lay(ROCK[(k + j) % len(ROCK)], n, "off-trail", reach=3, gap=0, rot=ROTS[(k * 3 + j) % 8])
        m.taken.add(pit)
    m.lay("ember-props-sacks-v02", (60, 39), "clearing", reach=4)
    m.lay("ember-polyhaven-rusted-spade", (64, 38), "clearing", reach=4)
    m.lay("ember-polyhaven-wooden-bucket", (58, 39), "clearing", reach=4)
    m.lay("ember-sketchfab-pine-log-004", (63, 41), "off-trail", reach=4, rot=1.5)
    # the three cold kilns with an ember still alive: stones round each fire, cut wood beside
    for k, f in enumerate(fx):
        cell = (f["x"], f["y"])
        if hexdist(cell, P("dig")) <= 4:
            continue
        for j, n in enumerate(m.nb(cell)[1::2]):
            m.lay(ROCK[(k + j + 2) % len(ROCK)], n, "off-trail", reach=3, gap=0, rot=ROTS[(k + j * 3) % 8])
        m.lay("ember-sketchfab-pine-log-005", cell, "off-trail", reach=6, gap=1, rot=ROTS[k % 8])
    # the false guards: lookout posts at the camp and a second post east
    m.lay("ember-ashen-lookout", (53, 31), "off-trail", reach=3, rot=2)
    m.lay("ember-ashen-lookout", (80, 36), "clearing", reach=3, rot=2)
    m.lay("ember-props-crate-v02", (81, 38), "clearing", reach=3)
    m.lay("ember-watchtower-arms-rack-v02", (79, 38), "clearing", reach=3)
    # the dig: the tools and the crates of what they took out
    m.lay("ember-polyhaven-picke-dirty-01", (60, 21), "clearing", reach=4)
    m.lay("ember-polyhaven-rusted-spade", (63, 20), "clearing", reach=4)
    m.lay("ember-props-crate-v02", (59, 23), "clearing", reach=4)
    m.lay("ember-props-crate-v02", (65, 24), "clearing", reach=4)
    # the spider's nest: what is left of those who took the wrong way
    m.lay("ember-polyhaven-kite-shield", (21, 31), "clearing", reach=4)
    m.lay("ember-polyhaven-wooden-handle-saber", (25, 28), "clearing", reach=4)
    m.lay("ember-dungeon-bone-pile", (20, 28), "clearing", reach=4)
    m.lay("ember-dungeon-bone-pile", (24, 32), "clearing", reach=4)
    # Lia's hideout: rocks round her
    m.lay("ember-polyhaven-boulder-01", (36, 22), "wood", reach=3, gap=1)
    m.lay("rocks-3d-grey-outcrop", (38, 21), "wood", reach=3, gap=1)
    # the burnt hollow
    for target in ((41, 44), (46, 41), (47, 45)):
        m.lay("ember-wisp-revisited-broken-stump", target, "clearing", reach=3)
    # hidden: the forgotten shrine on the ridge, the missing burners' last camp
    m.lay("ember-dungeon-altar", P("shrine"), "clearing", reach=2)
    for target in ((7, 8), (11, 8), (9, 11)):
        m.lay("ember-fire-candle-menhir-slate-v03", target, "off-trail", reach=3, gap=1)
    chest((10, 10))
    for pid, target in (("ember-props-crate-v02", (71, 59)), ("ember-props-sacks-v02", (73, 61)), ("ember-polyhaven-wooden-bucket", (70, 61)),
                        ("ember-polyhaven-wooden-axe", (74, 59)), ("ember-dungeon-bone-pile", (72, 62)),
                        ("ember-polyhaven-wooden-barrels-01-barrel01", (74, 61))):
        m.lay(pid, target, "clearing", reach=4, gap=1)
    chest((72, 59))

    # ---- the Deep Ashen kit (3D pieces made for these maps; drawn after the Cook) ----
    K = lambda key, target, ground="off-trail", reach=4, **extra: m.lay("ember-deepashen-" + key, target, ground, reach=reach, gap=1, **extra)
    for k, name in enumerate(("north-bend", "iria", "felling", "den", "pits", "kiln-east", "camp", "weaver", "gate")):
        K("cairn", P(name), reach=5, rot=ROTS[k % 8])          # a marker where trails meet
    for name in ("camp", "east-post", "dig"):
        K("cult-totem", P(name), "clearing")                    # the false guards' sign
    for name in ("hideout", "lost-camp", "camp", "felling"):
        K("lean-to", P(name), reach=5, rot=1)                    # a shelter of branches
    K("hollow-ember-stump", P("hollow"), "clearing", reach=3)   # the burnt hollow's heart, still alive
    K("hollow-ember-stump", P("kiln-south"), reach=4)
    K("ember-stone", P("overlook"), "clearing", reach=3)
    K("ember-stone", P("smooth-earth"), reach=6)
    step_top = lambda cell: m.level[cell] > 0 and any(m.level[n] < m.level[cell] for n in m.nb(cell))
    step_foot = lambda cell: any(m.level[n] > m.level[cell] for n in m.nb(cell))
    kit_lying = (m.scatter(["ember-deepashen-rock-outcrop"], 26, gap=3, where=step_top)   # rock showing where the ground steps up
                 + m.scatter(["ember-deepashen-low-stones"], 22, gap=3, where=step_foot)
                 + m.scatter(["ember-deepashen-charred-stumps", "ember-deepashen-bramble"], 60, gap=2))

    # ---- units ----
    d["playerSpawns"] = [{**copy.deepcopy(d0["playerSpawns"][i]), "x": x, "y": y} for i, (x, y) in enumerate(PARTY)]
    d["neutralSpawns"] = npcs
    d["elementalFx"] = fx
    quiet = lambda cell: (hexdist(cell, WAY) > QUIET_WAY and hexdist(cell, BACK) > QUIET_WAY and hexdist(cell, EXIT) > QUIET_EXIT
                          and hexdist(cell, START) > QUIET_START and all(hexdist(cell, (n["x"], n["y"])) > 2 for n in npcs))
    enemies, where = [], []
    for e in d0["enemySpawns"]:
        target, pair = MOVES[(e["x"], e["y"])]
        e = copy.deepcopy(e)
        e["x"], e["y"] = m.stand(target, where, quiet, pair=pair)
        enemies.append(e)
        where.append((e["x"], e["y"]))
    kinds = [next(e for e in d0["enemySpawns"] if e["classId"] == c and e["name"] == n) for c, n in
             (("mordavianWolfFinal", "Lobo de Cinza"), ("emberedWraith", "Espectro de Brasa"), ("sapling", "Muda Calcinada"),
              ("cultist", "Cultista das Cinzas"), ("baseCrossbowman", "Vigia da Mata"))]
    wanderers = 0
    for br in range(0, ROWS, WANDER_BLOCK):
        for bc in range(0, COLS, WANDER_BLOCK):
            block = [(c, r) for r in range(br, min(br + WANDER_BLOCK, ROWS)) for c in range(bc, min(bc + WANDER_BLOCK, COLS))]
            if any(w in block for w in where):
                continue
            spots = [cell for cell in block if cell not in m.taken and cell not in m.reserved and quiet(cell) and cell not in m.trail
                     and all(hexdist(cell, w) > 6 for w in where) and min(cell[0], cell[1], COLS - 1 - cell[0], ROWS - 1 - cell[1]) >= 2]
            if not spots:
                continue
            cell = m.rng.choice(spots)
            e = copy.deepcopy(kinds[wanderers % len(kinds)])
            e["x"], e["y"] = cell
            enemies.append(e)
            where.append(cell)
            m.taken.add(cell)
            wanderers += 1
    for e in enemies:
        if e["classId"] == "cultist":
            e["classId"], e["useClassSprite"] = "blackCultist", True  # the old few-frame cultist is for NPCs only now
    d["enemySpawns"] = enemies

    # ---- the wood ----
    tree_models = [p for p in d0["decorations"] if TREE.search(p["id"]) and (m.decs.get(p["id"]) or {}).get("model3d")
                   and len(m.decs[p["id"]].get("footprint") or [1]) == 1]  # a fallen trunk three hexes long is not planted as a tree
    units = where + [(n["x"], n["y"]) for n in npcs] + PARTY
    planted = m.fill_trees(tree_models, wood_per_tree=30, units=units)
    scattered = m.scatter(SCATTER, SCATTERED)

    # ---- the draft ----
    d["cols"], d["rows"] = COLS, ROWS
    d["tiles"], d["tileVariants"] = m.tiles(BED)
    d["terrainElevations"] = [float(m.level[cell]) for cell in m.cells]
    d["decorations"] = m.pieces
    d["emberRoad"] = ROAD
    for key in ("tileRots",):
        if key in d:
            d[key] = [0] * (COLS * ROWS)

    # ---- checks ----
    goals = {name: centre for name, (centre, _) in PLACES.items()}
    goals.update({"the gorge's waypoint": WAY, "the way back": BACK, "the exit": EXIT})
    chests = [(p["x"], p["y"]) for p in m.pieces if "chest" in p["id"]]
    touching = m.check(START, goals, where + [(n["x"], n["y"]) for n in npcs], chests, {p["id"] for p in d0["decorations"]})
    for cell in where:
        if not quiet(cell):
            raise SystemExit(f"an enemy at {cell} is too close to a waypoint, the exit, the arrival or an NPC")
    alone = alone_count(where)
    if any(k > 1 for k in alone):
        raise SystemExit(f"enemies in a group of three: {dict(alone)}")
    if sorted(e["name"] for e in enemies[:len(d0["enemySpawns"])]) != sorted(e["name"] for e in d0["enemySpawns"]):
        raise SystemExit("011's enemies are not all here")
    if len(chests) != sum(1 for p in d0["decorations"] if "chest" in p["id"]) + 2:
        raise SystemExit("the chests are not 011's plus two")

    out = m.write(d, MAP, SERIAL)
    if "--cook" in sys.argv:
        print("cook revisions:", os.path.basename(m.write(d, MAP, SERIAL + 1, swap=FUNGI)), os.path.basename(m.write(d, MAP, SERIAL + 2, kit=True, swap=FUNGI)))
    lv0 = collections.Counter(int(v or 0) for v in d0["terrainElevations"])
    lv = collections.Counter(m.level.values())
    tiles = collections.Counter(d["tiles"])
    print(f"{os.path.basename(out)}: {COLS} x {ROWS} (011: {C0} x {R0})")
    print(f"  heights 011 {dict(sorted(lv0.items()))}")
    print(f"  heights 014 {dict(sorted(lv.items()))}: high ground {100 * sum(v for k, v in lv.items() if k) // len(m.cells)}%")
    print(f"  flat pieces of 011 left out: {dict(flat_out)}")
    print(f"  kit pieces (in the Cook's revision only): {dict(collections.Counter(p['id'] for p in m.pieces if p['id'] in KIT))}; pieces reaching into another: {m.reaching()}")
    print(f"  tiles {dict(tiles)}; trail hexes {len(m.trail)}; clearing hexes off the trails {len(m.clearing - m.trail)}")
    print(f"  trees: {removed_trees} taken off trails and clearings, {planted} planted, {len(m.tree_cells)} in all (011: {sum(1 for p in d0['decorations'] if TREE.search(p['id']))})")
    print(f"  litter moved off a trail {moved}; things lying in the wood {scattered}; pieces {len(d0['decorations'])} -> {len(m.pieces)}; pieces on the same hex {touching}")
    print(f"  places {len(PLACES)}; chests {len(chests)}")
    print(f"  enemies {len(d0['enemySpawns'])} -> {len(enemies)} ({wanderers} wanderers): alone {alone[0]}, in a pair {alone[1]}")
    for o, e in zip(d0["enemySpawns"], enemies):
        print(f"    {e['name']}: {(o['x'] + DX, o['y'] + DY)} -> {(e['x'], e['y'])}")


if __name__ == "__main__":
    main()
