"""Deep Ashen Root Sanctuary 004 (Santuário das Raízes): 002 made bigger and built from the map's own ideas.

004 over 003 (the user, 2026-12-09, playing it): "menos arvores pelo amor de deus"; "arvore em cima de pedra olha que bosta"; "eu não
quero saber de raizes penduradas dessa maneira retire todas essas arvores das bordas"; "não se usa mais objetos 2D no jogo criar
objetos 3D novos para os seus mapas ... as elevações são muito importantes só não fazer over the top como estavam"; "dont use these
kind of really old sprites anymore ... use Black Cultists instead". A third of the trees, none where the ground changes level
beside it, none within reach of another piece (ashen_tools); the Deep Ashen kit's 3D pieces at the map's places, drawn once
cooked: this file is written without them, --cook writes the revision the Cook list publishes; the cultists are Black Cultists.

The user, 2026-12-09: "pode melhorar todos os mapas de ashen forest a partir do mapa 2 ? estão bem feios bem nonsense bem
difíceis de navegar, mas isso não quer dizer abolir totalmente as elevações"; "lembre-se de sempre expandir nos mapas e nas
ideias iniciais de cada".

002 (36 x 30) is only read: heights 1 to 10 rising and falling on every hex, 15 pieces of which 10 are ids the catalog does not
have, 3 enemies. 003 (60 x 50):
  - the briefing: "Eda guarda a nascente sob as raízes. Acima dela, a Matriarca do Carvão..." - the spring is a pool of water
    with Eda beside it, the last seal round it (a ring of candle menhirs) and the altar of the old guardians ("há uma bolsa dos
    antigos guardiões sob o altar");
  - Eda: "ela se alimenta na clareira acima" - one mound in the middle of the map, terraces 1, 2, 3, its flat top the clearing
    where the Matriarch feeds (cages, bones, dead trees round it). 002 had a "stone stairs" piece: two ways up, each a trail
    between two pillars, from the spring's side and from the cultists' side;
  - the cultists' camp east of the mound; the graves of the old guardians on a low shelf in the north-west; the charred heart in
    the north-east; the guardians' store in the south-east; a way round the mound to the exit, so the party can leave without
    the fight ("o grupo pode recuar, explorar ou enfrentar a criatura");
  - trails of pale loose ash on the charred ground, root arches where a trail enters a place, enemies spread (3 -> 12), nobody
    near the waypoint, the exit or the arrival; the Matriarch alone on the top.

    python -I tools/scripts/maps/make_deep_ashen_root_sanctuary_v4.py
"""
import collections
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ashen_tools import KIT, ROTS, TREE, Maker, alone_count, hexdist, load  # noqa: E402

MAP, FROM, SERIAL = "deep-ashen-root-sanctuary", 2, 4
COLS, ROWS = 60, 50
SEED = 20261211
START, BACK, EXIT = (7, 44), (4, 46), (30, 2)
PARTY = [(6, 45), (8, 45), (7, 44), (9, 44), (6, 43), (8, 43)]
QUIET_WAY, QUIET_EXIT, QUIET_START = 6, 7, 9
MOUND, TOP = (30, 21), (30, 20)
SPRING = [(15, 31), (16, 32), (14, 33)]  # the pool: these hexes and the ones round them
EDA = (12, 36)
PLACES = {
    "arrival": ((7, 44), 2), "spring": ((12, 35), 2), "stairs-foot": ((22, 29), 1), "clearing-above": (TOP, 4), "east-foot": ((41, 22), 1),
    "cult-camp": ((47, 30), 3), "graves": ((11, 10), 3), "exit": ((30, 4), 2), "heart": ((49, 10), 3), "north-foot": ((30, 10), 1),
    "gallery-west": ((14, 22), 1), "south-hall": ((30, 40), 2), "store": ((51, 42), 2),
}
TRAILS = [
    ("arrival", "spring", 3), ("spring", "stairs-foot", 3), ("stairs-foot", "clearing-above", 2), ("clearing-above", "east-foot", 2),
    ("east-foot", "cult-camp", 2), ("clearing-above", "north-foot", 2), ("north-foot", "exit", 3), ("spring", "gallery-west", 1),
    ("gallery-west", "graves", 1), ("graves", "north-foot", 1), ("arrival", "south-hall", 2), ("south-hall", "cult-camp", 2),
    ("south-hall", "store", 1), ("cult-camp", "heart", 1), ("heart", "exit", 1), ("stairs-foot", "south-hall", 1),
]
SCATTER = ["ember-wisp-revisited-broken-stump", "ember-polyhaven-boulder-01", "ember-polyhaven-rock-moss-set-01-rock03", "ember-sketchfab-pine-log",
           "rocks-3d-grey-outcrop", "ember-polyhaven-rock-moss-set-02-rock07", "ember-wisp-revisited-uprooted-leaning-v03", "ember-sketchfab-pine-log-003"]
SCATTERED = 16


def main():
    d0 = load(MAP, FROM)
    forest = load("deep-ashen-forest", 11)  # the same wood: its trees and its kinds of enemy
    d = copy.deepcopy(d0)
    m = Maker(COLS, ROWS, SEED)

    # ---- heights: the mound, the graves' shelf, a low rise south-east ----
    m.blob(MOUND, 10, 3)
    m.blob((10, 9), 7, 2)
    m.blob((50, 43), 6, 1)
    m.blob((51, 9), 8, 2)   # 004: the charred heart on a height of its own, and two low rises beside the ways round the mound
    m.blob((12, 22), 5, 1)
    m.blob((30, 42), 6, 1)
    m.blob((46, 20), 4, 1)
    top = [cell for cell in m.cells if hexdist(cell, TOP) <= 4]
    for cell in top:
        m.level[cell] = 3  # the clearing above: flat
    for centre in SPRING:
        m.water.add(centre)
        m.water.update(m.nb(centre))
    wet = set(m.water) | {n for cell in m.water for n in m.nb(cell)}
    for cell in wet:
        m.level[cell] = 0
    for centre, radius in ((START, 5), (EXIT, 5), (EDA, 3)):
        m.flatten(centre, radius)
    m.settle(least=16, keep=set(top) | wet)

    # ---- places and trails ----
    for name, (centre, radius) in PLACES.items():
        m.place(name, centre, radius)
    for a, b, width in TRAILS:
        m.path(a, b, width)
    m.path("arrival", BACK, 2)
    m.path("exit", EXIT, 2)
    m.trail.update(n for goal in (BACK, EXIT) for n in m.nb(goal))
    m.reserved = {cell for goal in (BACK, EXIT) for cell in [goal] + m.nb(goal)} | set(PARTY)

    # ---- 002's pieces: the waypoint and the exit (10 of the other 13 are ids the catalog does not have: they drew nothing) ----
    dropped, replaced = [], []
    for p in copy.deepcopy(d0["decorations"]):
        if p["id"] == "floor-connector":
            p["x"], p["y"] = BACK
            m.keep(p)
        elif p["id"] == "dungeon-exit":
            p["x"], p["y"] = EXIT
            m.keep(p)
        elif p["id"] not in m.decs:
            dropped.append(p["id"])
        else:
            replaced.append(p["id"])  # 002's own trees: the new wood is planted with the same kinds
    npc = copy.deepcopy(d0["neutralSpawns"])
    npc[0]["x"], npc[0]["y"] = EDA
    m.taken.add(EDA)

    P = lambda name: PLACES[name][0]
    chest = lambda target, tier: m.lay("ember-polyhaven-treasure-chest", target, "clearing", gap=1, chestTier=tier)
    # the spring under the roots: the last seal round the pool, the old guardians' altar, a root arch over the way in
    for target in ((12, 30), (18, 29), (19, 33), (17, 35), (11, 33), (15, 28)):
        m.lay("ember-fire-candle-menhir-slate-v03", target, "off-trail", reach=3, gap=1)
    m.lay("ember-dungeon-altar", (9, 34), "off-trail", reach=3, gap=1)
    m.lay("ember-ember-ancient-reliquary", (9, 36), "off-trail", reach=3, gap=1)
    m.lay("ember-fire-v02-incense-burner", (14, 37), "off-trail", reach=3, gap=1)
    m.lay("ember-wisp-revisited-root-arch-v02", (10, 39), "off-trail", reach=2, gap=1)
    # the two ways up to the clearing above: each between two pillars
    for target in ((21, 27), (23, 31), (40, 20), (42, 24)):
        m.lay("ember-dungeon-pillar", target, "off-trail", reach=2, gap=1)
    # the clearing above, where she feeds
    for target, pid in (((27, 18), "ember-dungeon-iron-cage"), ((33, 22), "ember-dungeon-iron-cage"), ((28, 22), "ember-dungeon-bone-pile"),
                        ((33, 18), "ember-dungeon-bone-pile"), ((30, 23), "ember-dungeon-bone-pile"), ((26, 21), "ember-wisp-revisited-uprooted-leaning-v03"),
                        ((34, 20), "ember-wisp-revisited-giant-dead-oak-v02"), ((30, 16), "ember-wisp-revisited-uprooted-leaning-v02")):
        m.lay(pid, target, "off-trail", reach=6, gap=1, must="wisp-revisited" not in pid)
    # the cultists' camp
    for target, pid in (((45, 29), "ember-fire-v02-brazier-tripod"), ((49, 31), "ember-fire-v02-brazier-tripod"), ((47, 28), "ember-fire-v02-campfire"),
                        ((49, 28), "ember-props-crate-v02"), ((45, 32), "ember-props-sacks-v02"), ((48, 33), "ember-dungeon-iron-cage"),
                        ((44, 30), "ember-fire-v02-incense-burner")):
        m.lay(pid, target, "clearing", reach=4, gap=1)
    # the graves of the old guardians
    for target in ((9, 9), (12, 8), (13, 11), (10, 12), (8, 11)):
        m.lay("ember-deep-vestibule-gable-tomb", target, "clearing", reach=3, gap=1)
    m.lay("ember-mosteiro-saint-statue", (11, 7), "off-trail", reach=3, gap=1)
    m.lay("ember-fire-v02-candle-shrine", (14, 9), "off-trail", reach=3, gap=1)
    m.lay("ember-wisp-revisited-root-arch-v02", (13, 14), "off-trail", reach=3, gap=1)
    chest((11, 10), "better")
    # the charred heart
    for target in ((47, 9), (51, 9), (49, 12), (50, 7)):
        m.lay("ember-wisp-revisited-broken-stump", target, "clearing", reach=3, gap=1)
    # the guardians' store
    for target, pid in (((50, 41), "ember-props-crate-v02"), ((52, 43), "ember-polyhaven-wooden-barrels-01-barrel01"), ((50, 44), "ember-props-sacks-v02")):
        m.lay(pid, target, "clearing", reach=3, gap=1)
    chest((52, 41), "better")
    # the way out
    m.lay("ember-wisp-revisited-root-arch-v02", (30, 6), "off-trail", reach=2, gap=1)

    # ---- the Deep Ashen kit (3D pieces made for these maps; drawn after the Cook) ----
    K = lambda key, target, ground="off-trail", reach=4, **extra: m.lay("ember-deepashen-" + key, target, ground, reach=reach, gap=1, **extra)
    K("hollow-ember-stump", P("heart"), "clearing", reach=2)    # the charred heart itself
    K("cult-totem", P("cult-camp"), "clearing")
    K("cult-totem", (30, 12), reach=4)                           # the cultists' mark on the way to the exit
    K("lean-to", P("cult-camp"), "clearing", rot=1)
    K("lean-to", P("store"), "clearing", rot=2)
    K("ember-stone", P("south-hall"), "clearing")
    K("ember-stone", (27, 20), reach=3)                          # in the clearing above
    for k, name in enumerate(("stairs-foot", "east-foot", "north-foot", "gallery-west", "south-hall", "graves")):
        K("cairn", P(name), reach=5, rot=ROTS[k % 8])           # a marker where trails meet
    step_top = lambda cell: m.level[cell] > 0 and any(m.level[n] < m.level[cell] for n in m.nb(cell))
    step_foot = lambda cell: any(m.level[n] > m.level[cell] for n in m.nb(cell)) and cell not in m.water
    kit_lying = (m.scatter(["ember-deepashen-rock-outcrop"], 16, gap=3, where=step_top)   # rock showing where the ground steps up
                 + m.scatter(["ember-deepashen-low-stones"], 12, gap=3, where=step_foot)
                 + m.scatter(["ember-deepashen-charred-stumps", "ember-deepashen-bramble"], 22, gap=2))

    # ---- units ----
    d["playerSpawns"] = [{**copy.deepcopy(d0["playerSpawns"][i]), "x": x, "y": y} for i, (x, y) in enumerate(PARTY)]
    d["neutralSpawns"] = npc
    quiet = lambda cell: (hexdist(cell, BACK) > QUIET_WAY and hexdist(cell, EXIT) > QUIET_EXIT and hexdist(cell, START) > QUIET_START and hexdist(cell, EDA) > 4)
    kind = lambda name: {**copy.deepcopy(next(e for e in forest["enemySpawns"] if e["name"] == name)), "level": 10}
    cultist = lambda: copy.deepcopy(d0["enemySpawns"][1])
    plan = [
        (copy.deepcopy(d0["enemySpawns"][0]), TOP, False),
        (copy.deepcopy(d0["enemySpawns"][1]), (24, 28), False), (copy.deepcopy(d0["enemySpawns"][2]), (41, 23), False),
        (cultist(), (46, 30), True), (cultist(), (48, 31), True), (cultist(), (31, 11), False),
        (kind("Muda Calcinada"), (48, 10), True), (kind("Muda Calcinada"), (50, 11), True), (kind("Muda Calcinada"), (40, 38), False),
        (kind("Espectro de Brasa"), (12, 11), False), (kind("Espectro de Brasa"), (30, 40), False), (kind("Tecelã das Cinzas"), (51, 43), False),
    ]
    enemies, where = [], []
    for e, target, pair in plan:
        e["x"], e["y"] = m.stand(target, where, quiet, pair=pair, apart=4 if e["name"].startswith("A Matriarca") else 3)
        enemies.append(e)
        where.append((e["x"], e["y"]))
    for e in enemies:
        if e["classId"] == "cultist":
            e["classId"], e["useClassSprite"] = "blackCultist", True  # the old few-frame cultist is for NPCs only now
    d["enemySpawns"] = enemies

    # ---- the dead wood between the trails ----
    tree_models = [{k: v for k, v in p.items() if k not in ("x", "y")} for p in forest["decorations"]
                   if TREE.search(p["id"]) and (m.decs.get(p["id"]) or {}).get("model3d") and len(m.decs[p["id"]].get("footprint") or [1]) == 1]
    planted = m.fill_trees(tree_models, wood_per_tree=30, units=where + [EDA] + PARTY)
    scattered = m.scatter(SCATTER, SCATTERED)

    # ---- the draft ----
    d["cols"], d["rows"] = COLS, ROWS
    d["tiles"], d["tileVariants"] = m.tiles()
    d["tileRots"] = [0] * (COLS * ROWS)
    d["terrainElevations"] = [float(m.level[cell]) for cell in m.cells]
    d["decorations"] = m.pieces

    # ---- checks ----
    goals = {name: centre for name, (centre, _) in PLACES.items()}
    goals.update({"the way back to the gorge": BACK, "the exit": EXIT})
    chests = [(p["x"], p["y"]) for p in m.pieces if "chest" in p["id"]]
    m.check(START, goals, where + [EDA], chests, set())
    for cell in where:
        if not quiet(cell):
            raise SystemExit(f"an enemy at {cell} is too close to the waypoint, the exit, the arrival or Eda")
    alone = alone_count(where)
    if any(k > 1 for k in alone):
        raise SystemExit(f"enemies in a group of three: {dict(alone)}")
    if m.level[where[0]] != 3:
        raise SystemExit("the Matriarch is not on the top of the mound")
    # the exit is reached without crossing the clearing above
    saved = set(m.taken)
    around = m.reach(START, set(m.cells) - set(top))
    if EXIT not in around and not any(n in around for n in m.nb(EXIT)):
        raise SystemExit("the exit is reached only through the clearing above")

    out = m.write(d, MAP, SERIAL)
    if "--cook" in sys.argv:
        print("cook revision:", os.path.basename(m.write(d, MAP, SERIAL + 1, kit=True)))
    lv0 = collections.Counter(int(v or 0) for v in d0["terrainElevations"])
    lv = collections.Counter(m.level.values())
    print(f"{os.path.basename(out)}: {COLS} x {ROWS} (002: {d0['cols']} x {d0['rows']})")
    print(f"  heights 002 {dict(sorted(lv0.items()))}")
    print(f"  heights 004 {dict(sorted(lv.items()))}")
    print(f"  high ground {100 * sum(v for k, v in lv.items() if k) // len(m.cells)}%; trees {sum(1 for p in m.pieces if m.is_tree(p['id']))}; pieces reaching into another: {m.reaching()}")
    print(f"  kit pieces (in the Cook's revision only): {dict(collections.Counter(p['id'] for p in m.pieces if p['id'] in KIT))}")
    print(f"  tiles {dict(collections.Counter(d['tiles']))}; trail hexes {len(m.trail)}; water hexes {len(m.water)}")
    print(f"  pieces {len(d0['decorations'])} -> {len(m.pieces)} ({planted} trees planted, {scattered} lying in the wood)")
    print(f"  002's ids not in the catalog, left out: {sorted(set(dropped))}; 002's own trees, replanted: {replaced}")
    print(f"  places {len(PLACES)}; chests {len(chests)}")
    print(f"  enemies {len(d0['enemySpawns'])} -> {len(enemies)}: alone {alone[0]}, in a pair {alone[1]}")
    for e in enemies:
        print(f"    {e['name']} ({e['classId']}, level {e.get('level')}) at {(e['x'], e['y'])}, height {m.level[(e['x'], e['y'])]}")


if __name__ == "__main__":
    main()
