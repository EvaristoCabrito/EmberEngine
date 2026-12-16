"""Deep Ashen Ravine 004 (Garganta do Carvão): 002 made bigger and built from the map's own ideas.

004 over 003 (the user, 2026-12-09, playing it): "menos arvores pelo amor de deus"; "arvore em cima de pedra olha que bosta"; "eu não
quero saber de raizes penduradas dessa maneira retire todas essas arvores das bordas"; "não se usa mais objetos 2D no jogo criar
objetos 3D novos para os seus mapas ... as elevações são muito importantes só não fazer over the top como estavam"; "dont use these
kind of really old sprites anymore ... use Black Cultists instead". A third of the trees, none where the ground changes level
beside it, none within reach of another piece (ashen_tools); the Deep Ashen kit's 3D pieces at the map's places, drawn once
cooked: this file is written without them, --cook writes the revision the Cook list publishes; the cultists are Black Cultists.

The user, 2026-12-09: "pode melhorar todos os mapas de ashen forest a partir do mapa 2 ? estão bem feios bem nonsense bem
difíceis de navegar, mas isso não quer dizer abolir totalmente as elevações"; "lembre-se de sempre expandir nos mapas e nas
ideias iniciais de cada".

002 (38 x 32) is only read: heights 1 to 12 rising and falling on every hex, 15 pieces of which 9 are ids the catalog does not
have, 3 enemies. 003 (64 x 52) is a gorge that reads as one:
  - the two walls of the gorge along the north and the south edges, terraces of 1 to 4, one level a step; the floor between them
    flat (0), with one low rise where the cultists' post stands over the crossing;
  - a stream along the floor (002 had a "log over stream" piece at its centre): water, nobody walks it. It splits the map into
    the south bank (the arrival, Dário, the cracked stone, the opened kilns, the wolves' den) and the north bank (the post, the
    broken kiln, the cold camp, the roots that hide the passage to the sanctuary);
  - Dário: "o tronco central é o caminho firme" - the crossing in the middle, trunks laid over the water, three hexes wide; the
    old bridge east of it is a ruin ("meu irmão atravessou a ponte sorrindo; só o machado dele voltou"): its piers on both banks
    and the axe; a second, narrow crossing of stones far east; "pode contornar o posto pelas árvores": a faint path round the
    post, west, along the foot of the north wall;
  - Bento (map 2): "os vigias carregaram três caixas de lá, mas largaram tudo perto do tronco": three crates by the trunk;
  - the three sealed embers of the quest "deep-ashen-embers" each at its landmark: the cracked stone in the south, the trunk in
    the centre, the broken kiln in the north. Their hexes live in content/data/overworld.json and overworld-half.json
    (/tables/quests/deep-ashen-embers/pickups): this script writes the new hexes there (002's were (12,24), (18,16), (28,7)).
  - trails of pale loose ash on the charred ground (the map's own tile set shows them), enemies spread (3 -> 12), nobody near a
    waypoint or the arrival.

    python -I tools/scripts/maps/make_deep_ashen_ravine_v4.py
"""
import collections
import copy
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ashen_tools import KIT, ROOT, ROTS, TREE, Maker, alone_count, hexdist, load  # noqa: E402

MAP, FROM, SERIAL = "deep-ashen-ravine", 2, 4
COLS, ROWS = 64, 52
SEED = 20261210
START, BACK, SANCT = (6, 45), (3, 47), (59, 5)
PARTY = [(5, 46), (7, 46), (6, 45), (8, 45), (5, 44), (7, 44)]
QUIET_WAY, QUIET_START = 6, 9
STREAM = [(0, 23), (12, 25), (22, 28), (30, 26), (38, 23), (46, 22), (54, 25), (63, 27)]
POOLS = [(22, 28), (46, 22)]
PICKUPS = {"brasa-pedra": (21, 40), "brasa-tronco": (31, 30), "brasa-forno": (47, 13)}
PLACES = {
    "arrival": ((6, 45), 2), "dario": ((12, 40), 1), "stone": ((20, 40), 2), "trunk-south": ((30, 31), 2), "trunk-north": ((30, 21), 2),
    "post": ((37, 15), 3), "kiln": ((47, 12), 2), "passage": ((58, 9), 2), "bridge-south": ((46, 27), 2), "bridge-north": ((46, 18), 2),
    "ford-south": ((55, 30), 1), "ford-north": ((55, 21), 1), "kilns": ((40, 35), 3), "den": ((51, 39), 2), "cold-camp": ((12, 14), 3),
    "west-bend": ((20, 18), 1),
}
TRAILS = [
    ("arrival", "dario", 2), ("dario", "stone", 2), ("stone", "trunk-south", 3), ("trunk-south", "trunk-north", 3), ("trunk-north", "post", 3),
    ("post", "kiln", 2), ("kiln", "passage", 3), ("trunk-south", "kilns", 2), ("kilns", "bridge-south", 2), ("kilns", "den", 1),
    ("bridge-south", "ford-south", 2), ("ford-south", "ford-north", 1), ("ford-north", "passage", 2), ("bridge-north", "post", 1),
    ("bridge-north", "ford-north", 1), ("trunk-north", "west-bend", 1), ("west-bend", "cold-camp", 1), ("cold-camp", "kiln", 1), ("den", "ford-south", 1),
]
ROCK = ["ember-polyhaven-rock-moss-set-02-rock11", "ember-polyhaven-boulder-01"]  # the smaller two: a ring of them does not touch
SCATTER = ["ember-sketchfab-pine-log", "ember-polyhaven-boulder-01", "ember-polyhaven-rock-moss-set-01-rock03", "ember-wisp-revisited-broken-stump",
           "rocks-3d-grey-outcrop", "ember-polyhaven-rock-moss-set-02-rock07", "ember-sketchfab-pine-log-003", "ember-polyhaven-namaqualand-boulder"]
SCATTERED = 18


def main():
    d0 = load(MAP, FROM)
    forest = load("deep-ashen-forest", 11)  # the same wood: its trees, its chest, its kinds of enemy
    d = copy.deepcopy(d0)
    m = Maker(COLS, ROWS, SEED)

    # ---- the gorge: two walls, a floor, a stream ----
    for (c, r) in m.cells:
        north = 8 + 2.5 * math.sin(c / 7.0) + 1.5 * math.sin(c / 3.1 + 1.0) + (m.soft((c, r)) - 0.5) * 2
        south = 7 + 2.5 * math.sin(c / 6.0 + 2.0) + 1.5 * math.sin(c / 2.7) + (m.soft((c, r)) - 0.5) * 2
        h = max((north - r) / 1.6, (r - (ROWS - 1 - south)) / 1.6)
        m.level[(c, r)] = min(4, math.ceil(h)) if h > 0 else 0
    m.blob((37, 14), 5, 1)  # the post's rise over the crossing
    m.blob((25, 36), 4, 1)  # 004: two low knolls on the south bank, a height over each trail
    m.blob((57, 37), 4, 1)
    m.stream(STREAM, POOLS)
    ledge = [cell for cell in m.cells if hexdist(cell, START) <= 3 or hexdist(cell, BACK) <= 1]
    for cell in ledge:
        m.level[cell] = 1  # the arrival: a ledge of the south wall, the trail goes down from it
    m.flatten(SANCT, 3)   # the passage: a notch in the north wall
    m.flatten((58, 8), 2)
    wet = set(m.water) | {n for cell in m.water for n in m.nb(cell)}
    for cell in wet:
        m.level[cell] = 0
    m.settle(least=12, keep=set(ledge) | wet)

    # ---- places, crossings, trails ----
    for name, (centre, radius) in PLACES.items():
        m.place(name, centre, radius)
    whole_stream = set(m.water)
    m.ford(PLACES["trunk-south"][0], PLACES["trunk-north"][0], 3)
    m.ford(PLACES["ford-south"][0], PLACES["ford-north"][0], 1)
    for a, b, width in TRAILS:
        m.path(a, b, width)
    m.path("passage", SANCT, 2)
    m.path("arrival", BACK, 2)
    m.trail.update(n for goal in (SANCT, BACK) for n in m.nb(goal) if n not in m.water)
    m.reserved = {cell for goal in (SANCT, BACK) for cell in [goal] + m.nb(goal)} | set(PARTY) | set(PICKUPS.values())
    for cell in PICKUPS.values():
        m.clearing.add(cell)

    # ---- 002's pieces: the trees and the two waypoints (the other 9 are ids the catalog does not have: they drew nothing) ----
    dropped = []
    for p in copy.deepcopy(d0["decorations"]):
        if p["id"] == "floor-connector":
            p["x"], p["y"] = SANCT if p.get("targetMapId") == "deep-ashen-root-sanctuary" else BACK
            m.keep(p)
        elif p["id"] not in m.decs:
            dropped.append(p["id"])
    npc = copy.deepcopy(d0["neutralSpawns"])
    npc[0]["x"], npc[0]["y"] = PLACES["dario"][0]
    m.taken.add(PLACES["dario"][0])

    P = lambda name: PLACES[name][0]
    chest_model = next(p for p in forest["decorations"] if p["id"] == "ember-polyhaven-treasure-chest")
    chest = lambda target, tier: m.lay("ember-polyhaven-treasure-chest", target, "clearing", gap=1, chestTier=tier)
    assert "chestTier" in chest_model
    # Dário's hiding place: rocks between him and the gorge
    m.lay("ember-polyhaven-boulder-01", (13, 38), "off-trail", reach=3, gap=1)
    m.lay("rocks-3d-grey-outcrop", (10, 39), "off-trail", reach=3, gap=1)
    m.lay("ember-polyhaven-wooden-axe", (11, 41), "off-trail", reach=3, gap=1)
    # the cracked stone in the south: two halves with the ember's hex between them
    m.lay("ember-polyhaven-namaqualand-boulder", (18, 41), "off-trail", reach=3, gap=0)
    m.lay("rocks-3d-grey-outcrop", (22, 41), "off-trail", reach=3, gap=0)
    m.lay("ember-polyhaven-coast-rocks", (20, 43), "off-trail", reach=3, gap=1)
    # the trunk in the centre: trunks laid over the water, the three crates the lookouts dropped
    m.lay("ember-sketchfab-pine-log", (30, 26), exact=True, rot=1)
    m.lay("ember-sketchfab-pine-log-003", (31, 26), exact=True, rot=1)
    m.lying += [(30, 26), (31, 26)]
    for target in ((28, 31), (32, 32), (29, 33)):
        m.lay("ember-props-crate-v02", target, "off-trail", reach=3, gap=1)
    # the cultists' post over the crossing
    m.lay("ember-ashen-lookout", (36, 16), "clearing", reach=3, rot=1)
    m.lay("ember-fire-v02-brazier-tripod", (35, 14), "clearing", reach=3)
    m.lay("ember-fire-v02-brazier-tripod", (39, 16), "clearing", reach=3)
    m.lay("ember-fire-v02-campfire", (37, 13), "clearing", reach=3)
    m.lay("ember-props-crate-v02", (39, 13), "clearing", reach=3)
    m.lay("ember-props-sacks-v02", (35, 12), "off-trail", reach=3)
    m.lay("ember-watchtower-arms-rack-v02", (40, 14), "off-trail", reach=3)
    for target in ((33, 18), (36, 19), (40, 18)):
        m.lay("ember-defenses-stake-barricade", target, "wood", reach=3, gap=1)
    # the broken kiln in the north
    m.stone_ring(P("kiln"), ROCK, 1)
    m.lay("ember-dungeon-pillar", (48, 10), "off-trail", reach=3, gap=0)
    m.lay("ember-flooded-ruins-fallen-masonry", (45, 11), "off-trail", reach=3, gap=0)
    m.lay("ember-flooded-ruins-fallen-masonry", (49, 12), "off-trail", reach=3, gap=0)
    m.lay("ember-polyhaven-rusted-spade", (45, 13), "off-trail", reach=3, gap=1)
    # the old bridge: its piers on both banks, the masonry that fell, the brother's axe on the far side
    for target, pid in (((46, 24), "ember-flooded-ruins-broken-arch"), ((48, 25), "ember-flooded-ruins-waterline-pier"), ((44, 25), "ember-flooded-ruins-fallen-masonry"),
                        ((46, 20), "ember-flooded-ruins-broken-arch"), ((44, 20), "ember-flooded-ruins-waterline-pier"), ((48, 19), "ember-flooded-ruins-fallen-masonry")):
        m.lay(pid, target, "off-trail", reach=3, gap=1)
    m.lay("ember-polyhaven-wooden-axe-03", (47, 17), "clearing", reach=3, gap=1)
    # the roots that hide the passage to the sanctuary
    m.lay("ember-wisp-revisited-root-arch-v02", (58, 8), exact=True)
    m.lay("ember-wisp-revisited-uprooted-leaning-v03", (55, 8), "wood", reach=7, gap=1, must=False)
    m.lay("ember-wisp-revisited-uprooted-leaning-v02", (61, 9), "wood", reach=7, gap=1, must=False)
    m.lay("ember-wisp-revisited-giant-dead-oak-v02", (56, 5), "wood", reach=7, gap=1, must=False)
    # the kilns the cultists opened (south bank)
    for k, kiln in enumerate(((38, 34), (42, 34), (40, 37))):
        m.stone_ring(kiln, ROCK, k)
    m.lay("ember-polyhaven-picke-dirty-01", (41, 36), "clearing", reach=3, gap=0)
    m.lay("ember-props-sacks-v02", (38, 36), "clearing", reach=3, gap=0)
    # the wolves' den
    m.lay("ember-dungeon-bone-pile", (50, 40), "clearing", reach=3)
    m.lay("ember-dungeon-bone-pile", (53, 38), "off-trail", reach=3)
    m.lay("ember-polyhaven-boulder-01", (52, 41), "off-trail", reach=3, gap=1)
    chest((51, 40), "base")
    # the burners' camp, cold for weeks (north bank, west)
    for pid, target in (("ember-props-crate-v02", (11, 13)), ("ember-props-sacks-v02", (13, 15)), ("ember-polyhaven-wooden-barrels-01-barrel01", (14, 13)),
                        ("ember-polyhaven-wooden-bucket", (10, 15)), ("ember-sketchfab-pine-log-002", (12, 16)), ("ember-polyhaven-wooden-axe", (13, 12))):
        m.lay(pid, target, "clearing", reach=4, gap=1)
    chest((11, 15), "better")

    # ---- the Deep Ashen kit (3D pieces made for these maps; drawn after the Cook) ----
    K = lambda key, target, ground="off-trail", reach=4, **extra: m.lay("ember-deepashen-" + key, target, ground, reach=reach, gap=1, **extra)
    K("ember-stone", (20, 41), reach=2)                          # the cracked stone itself, the ember in its split
    for target in ((45, 26), (48, 27), (45, 19), (48, 18)):
        K("bridge-pier", target)                                 # what stands of the old bridge
    K("cult-totem", P("post"), "clearing")
    K("cult-totem", P("kilns"), "clearing")
    K("lean-to", P("cold-camp"), "clearing", rot=1)
    K("lean-to", (13, 41), reach=3, rot=2)                       # Dário's hiding place
    K("hollow-ember-stump", P("kilns"), reach=5)
    for k, name in enumerate(("west-bend", "ford-south", "ford-north", "dario", "bridge-north", "den")):
        K("cairn", P(name), reach=5, rot=ROTS[k % 8])           # a marker where trails meet
    step_top = lambda cell: m.level[cell] > 0 and any(m.level[n] < m.level[cell] for n in m.nb(cell))
    step_foot = lambda cell: any(m.level[n] > m.level[cell] for n in m.nb(cell)) and cell not in m.water
    kit_lying = (m.scatter(["ember-deepashen-rock-outcrop"], 16, gap=3, where=step_top)   # rock showing where the ground steps up
                 + m.scatter(["ember-deepashen-low-stones"], 12, gap=3, where=step_foot)
                 + m.scatter(["ember-deepashen-charred-stumps", "ember-deepashen-bramble"], 24, gap=2))

    # ---- units ----
    d["playerSpawns"] = [{**copy.deepcopy(d0["playerSpawns"][i]), "x": x, "y": y} for i, (x, y) in enumerate(PARTY)]
    d["neutralSpawns"] = npc
    quiet = lambda cell: (hexdist(cell, BACK) > QUIET_WAY and hexdist(cell, SANCT) > QUIET_WAY and hexdist(cell, START) > QUIET_START
                          and hexdist(cell, P("dario")) > 3)
    kind = lambda name: copy.deepcopy(next(e for e in forest["enemySpawns"] if e["name"] == name))
    cultist = lambda: copy.deepcopy(d0["enemySpawns"][0])
    plan = [
        (copy.deepcopy(d0["enemySpawns"][0]), (36, 15), True), (copy.deepcopy(d0["enemySpawns"][1]), (38, 16), True),
        (copy.deepcopy(d0["enemySpawns"][2]), (51, 38), True), ({**kind("Lobo de Cinza"), "level": 8}, (52, 40), True),
        (cultist(), (48, 13), False), (cultist(), (46, 17), False), ({**kind("Vigia da Mata"), "level": 8}, (32, 19), False),
        ({**kind("Lobo de Cinza"), "level": 8}, (13, 13), False), (kind("Espectro de Brasa"), (45, 28), False), (kind("Espectro de Brasa"), (41, 35), False),
        ({**kind("Muda Calcinada"), "level": 8}, (24, 34), False), ({**kind("Muda Calcinada"), "level": 8}, (17, 20), False), ({**kind("Muda Calcinada"), "level": 8}, (58, 34), False),
    ]
    enemies, where = [], []
    for e, target, pair in plan:
        e["x"], e["y"] = m.stand(target, where, quiet, pair=pair)
        enemies.append(e)
        where.append((e["x"], e["y"]))
    for e in enemies:
        if e["classId"] == "cultist":
            e["classId"], e["useClassSprite"] = "blackCultist", True  # the old few-frame cultist is for NPCs only now
    d["enemySpawns"] = enemies

    # ---- the wood ----
    tree_models = [{k: v for k, v in p.items() if k not in ("x", "y")} for p in forest["decorations"]
                   if TREE.search(p["id"]) and (m.decs.get(p["id"]) or {}).get("model3d") and len(m.decs[p["id"]].get("footprint") or [1]) == 1]
    planted = m.fill_trees(tree_models, wood_per_tree=30, units=where + [P("dario")] + PARTY)
    scattered = m.scatter(SCATTER, SCATTERED)

    # ---- the draft ----
    d["cols"], d["rows"] = COLS, ROWS
    d["tiles"], d["tileVariants"] = m.tiles()
    d["tileRots"] = [0] * (COLS * ROWS)
    d["terrainElevations"] = [float(m.level[cell]) for cell in m.cells]
    d["decorations"] = m.pieces

    # ---- checks ----
    goals = {name: centre for name, (centre, _) in PLACES.items()}
    goals.update({"the way back to the forest": BACK, "the passage to the sanctuary": SANCT, **PICKUPS})
    chests = [(p["x"], p["y"]) for p in m.pieces if "chest" in p["id"]]
    m.check(START, goals, where + [P("dario")], chests, set())
    blocked = m.blocked()
    for name, cell in PICKUPS.items():
        if cell in blocked or cell in m.water or any((p["x"], p["y"]) == cell for p in m.pieces):
            raise SystemExit(f"{name} at {cell} is not a free hex")
    for cell in where:
        if not quiet(cell):
            raise SystemExit(f"an enemy at {cell} is too close to a waypoint, the arrival or Dário")
    alone = alone_count(where)
    if any(k > 1 for k in alone):
        raise SystemExit(f"enemies in a group of three: {dict(alone)}")
    # the stream splits the gorge: with the two crossings closed, the north bank cannot be reached
    saved, m.water = m.water, whole_stream
    if SANCT in m.reach(START):
        raise SystemExit("the stream does not split the gorge: the north bank is reached without a crossing")
    m.water = saved

    out = m.write(d, MAP, SERIAL)
    if "--cook" in sys.argv:
        print("cook revision:", os.path.basename(m.write(d, MAP, SERIAL + 1, kit=True)))
    # the quest's embers at their new hexes
    for name in ("overworld.json", "overworld-half.json"):
        path = os.path.join(ROOT, "content", "data", name)
        text = open(path, encoding="utf-8", newline="").read()
        for pid, (x, y) in PICKUPS.items():
            text, n = re.subn(r'("id":\s*"' + pid + r'",\s*"name":\s*"[^"]*",\s*"x":\s*)\d+(,\s*"y":\s*)\d+', lambda k: f"{k.group(1)}{x}{k.group(2)}{y}", text)
            if n != 1:
                raise SystemExit(f"{name}: {pid} found {n} times")
        open(path, "w", encoding="utf-8", newline="").write(text)

    lv0 = collections.Counter(int(v or 0) for v in d0["terrainElevations"])
    lv = collections.Counter(m.level.values())
    print(f"{os.path.basename(out)}: {COLS} x {ROWS} (002: {d0['cols']} x {d0['rows']})")
    print(f"  heights 002 {dict(sorted(lv0.items()))}")
    print(f"  heights 004 {dict(sorted(lv.items()))}")
    print(f"  high ground {100 * sum(v for k, v in lv.items() if k) // len(m.cells)}%; trees {sum(1 for p in m.pieces if m.is_tree(p['id']))}; pieces reaching into another: {m.reaching()}")
    print(f"  kit pieces (in the Cook's revision only): {dict(collections.Counter(p['id'] for p in m.pieces if p['id'] in KIT))}")
    print(f"  tiles {dict(collections.Counter(d['tiles']))}; trail hexes {len(m.trail)}; water hexes {len(m.water)}")
    print(f"  pieces {len(d0['decorations'])} -> {len(m.pieces)} ({planted} trees planted, {scattered} lying in the wood); 002's ids not in the catalog, left out: {sorted(set(dropped))}")
    print(f"  places {len(PLACES)}; chests {len(chests)}; embers {PICKUPS}")
    print(f"  enemies {len(d0['enemySpawns'])} -> {len(enemies)}: alone {alone[0]}, in a pair {alone[1]}")
    for e in enemies:
        print(f"    {e['name']} ({e['classId']}, level {e.get('level')}) at {(e['x'], e['y'])}")


if __name__ == "__main__":
    main()
