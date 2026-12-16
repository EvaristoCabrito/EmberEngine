"""Farmlands, rethought (2026-12-09; the user: "O mapa farmlands precisa muito ser repensado, não era melhor construir casa de
verdade similar a como temos os mapas das torres mas dessa vez com a área externa totalmente acessível, dentro das casas não ficaria
molhado nem cairia neve, chuva ou cinzas"; and to the plan of six houses, the tavern among them: "pode sim").

  python -I tools/scripts/maps/make_farmlands_village.py [--dry]

Writes the next serial of `farmlands` in content/maps/ember (never an overwrite; `--dry` runs the checks and prints the plan only).

What the Farmlands were: a 60 x 42 field with five photographs of houses standing on it, each with a connector into a map of its
own (farmlands-smith, -apothecary, -general-store, -inn, -villagers; the old -tavern). What they are now: one open map, 102 x 72,
with the six houses BUILT on it out of their own wall kit (`ember-arch-fazenda-*`), each at the size it had as a map of its own and
with the furniture and the people (and their conversations) it had there; nothing is loaded to walk in. The ground round every
house is walked: two dirt streets, the lanes between the houses, the square, the tilled plots to the south, pasture and a ridge to
the north, a knoll to the south-east.

The draft is `"environment": "outdoor"` + `"roofedRooms": true` (Board.h MapDraft::roofedRooms; MapStage openGround): the hexes the
walls enclose are rooms under a roof, lit through their windows and doorways like the tower's floors; rain, snow and ash end on the
roofs, and the floors inside never get wet or white. Outside, the weather falls and lies as on any outdoor map.

One level under every house and street (the roof slabs share one height: MapStage buildRoof); the relief is round them, as a few
clear terraces. Only 3D pieces (the user, 2026-12-09: "não se usa mais objetos 2D no jogo"): the photographed beds, tables and
cabinets the houses had are the kit's 3D ones here; the wheat and the hay of "Farmlands Revisited" exist only as 2D and are left out.
Few trees, none beside a step in the ground.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import CATALOG, MAPS, Floor, ring, hwall, vwall  # noqa: E402

KIT = 'fazenda'
COLS, ROWS = 102, 72
MEADOW, SOIL, EARTH, PLANKS = 44, 46, 47, 18  # plains: meadow, tilled soil, packed earth; nave: the farm's planks

ANVIL, TUB, TOOLS, GRINDSTONE = 'ember-farmhouse-anvil', 'ember-farmhouse-quench-tub', 'ember-farmhouse-tool-rack', 'ember-farmhouse-grindstone'
COUNTER, REMEDIES, HERBS, TABLE = 'ember-farmhouse-shop-counter', 'ember-farmhouse-remedy-shelf', 'ember-farmhouse-herb-rack', 'ember-farmhouse-farm-table'
WHEEL, CRADLE, LANTERN, WASHSTAND, CHEST = ('ember-farmhouse-spinning-wheel', 'ember-farmhouse-cradle', 'ember-farmhouse-oil-lantern',
                                            'ember-farmhouse-washstand', 'ember-farmhouse-linen-chest')
FORGE = 'farmland-photographic-013-forge'  # (a 3D piece despite its name: the fire kit's forge)
BARREL, CRATE, SACKS, RACK = 'ember-props-barrel-v02', 'ember-props-crate-v02', 'ember-props-sacks-v02', 'ember-interior-barrel-rack-v02'
BED, HEARTH, RUG, STOOL, CHAIR = ('ember-interior-simple-bed-v02', 'ember-tavern-stone-hearth', 'ember-interior-worn-rug', 'ember-interior-stool',
                                  'ember-tavern-chair-v04')
PANTRY, DRINKS, CAULDRON, SMALL_TABLE, JUGS, POT = ('ember-interior-pantry-shelf', 'ember-interior-drink-shelf', 'ember-interior-cauldron',
                                                    'ember-tavern-table-small', 'ember-tavern-bottles-jugs', 'ember-interior-iron-pot')
WEAPONS, WORKBENCH, BUCKET = 'ember-treasure-weapon-rack-v02', 'ember-treasure-workbench-v02', 'ember-polyhaven-wooden-bucket'
# the 3D pieces standing where the houses had photographs (2D): the long table, the worn bookshelf, the kit's bed
LONG_TABLE, BOOKSHELF = 'ember-tavern-table-messhall', 'ember-polyhaven-wooden-bookshelf-worn'
TAVERN_COUNTER, TAVERN_TABLE, WINE = 'ember-tavern-counter', 'ember-tavern-table', 'ember-polyhaven-wine-barrel-01'
TREE, TREE_WIDE, STUMP, ROCK, BOULDER, PICNIC = ('tree-3d-broadleaf', 'ember-polyhaven-tree-small-02', 'ember-sketchfab-old-tree-stump',
                                                 'ember-polyhaven-rock-moss-set-02-rock08', 'ember-polyhaven-boulder-01',
                                                 'ember-polyhaven-wooden-picnic-table')


# The party's own people (the heroes and their other versions): never an NPC on a map (the user, 2026-12-10, of the inn's five guests,
# who were the party's Neera, Voss, Salazar, Aldric and Malrec: "como assim o mesmo cara que tá no meu grupo com outro sprite").
PARTY = set(json.load(open(os.path.join(os.path.dirname(MAPS), '..', 'data', 'editor-catalog.json'), encoding='utf-8'))['heroes'])


def newest(map_id):
    serial = max(int(f[len(map_id):-5]) for f in os.listdir(MAPS) if f.startswith(map_id) and len(f) == len(map_id) + 8 and f[len(map_id):-5].isdigit())
    return json.load(open(os.path.join(MAPS, f'{map_id}{serial:03}.json'), encoding='utf-8'))['draft']


f = Floor('farmlands', COLS, ROWS, 'plains', KIT)
variants = [MEADOW] * (COLS * ROWS)
levels = [0] * (COLS * ROWS)
flat = set()  # the hexes that stay on the village's level: the houses, the streets, the plots


def ground(x0, y0, x1, y1, variant, tile='plains'):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            f.put(x, y, tile)
            variants[y * COLS + x] = variant
            flat.add((x, y))


class House:
    """One house on the board, in the coordinates it had as a map of its own (cols x rows with a void rim: its outer ring on
    1 .. cols-2 / 1 .. rows-2, its doorway in the south wall), moved so that ring's north-west corner stands on (x, y)."""

    def __init__(self, map_id, x, y, cols, rows):
        self.id, self.cols, self.rows = map_id, cols, rows
        self.dx, self.dy = x - 1, y - 1
        self.old = newest(map_id)
        ground(x, y, x + cols - 3, y + rows - 3, PLANKS, 'nave')
        f.walls |= self.cells(ring(1, 1, cols - 2, rows - 2))
        self.door = (cols // 2 - 1, rows - 2)
        self.opening(*self.door)

    def at(self, x, y):
        return x + self.dx, y + self.dy

    def cells(self, cells):
        return {self.at(x, y) for x, y in cells}

    def opening(self, x, y):
        f.opening(f.k['PORTAL'], *self.at(x, y))

    def walls(self, cells):
        f.walls |= self.cells(cells)

    def windows(self, north=(), south=(), west=(), east=()):
        f.windows |= self.cells({(x, 1) for x in north} | {(x, self.rows - 2) for x in south} | {(1, y) for y in west} |
                                {(self.cols - 2, y) for y in east})

    def torches(self, north=(), south=(), west=(), east=(), inner=()):
        f.torches |= self.cells({(x, 1) for x in north} | {(x, self.rows - 2) for x in south} | {(1, y) for y in west} |
                                {(self.cols - 2, y) for y in east} | set(inner))

    def p(self, ident, x, y, **extra):
        return f.place(ident, *self.at(x, y), **extra)

    def lanterns(self, *cells):
        for x, y in cells:
            self.p(LANTERN, x, y)

    def people(self, where, look=None, rename=None):
        """The house's own people, each with the conversation it had in the house's own map, at its place (`where`: name -> hex).
        The game shows one NPC per name and per look on a map (BattleExport.cpp uniqueNeutralNpcSpawns): with every house on one
        board the smith hid the charcoal burner, the innkeeper hid the moth keeper and the store's Bento hid the tavern's. `look`
        (name -> classId) gives a shopkeeper who had borrowed a villager's look one of its own; `rename` (name -> name) the second
        of two people of one name, in his conversation's speaker lines too."""
        left = dict(where)
        for s in self.old['neutralSpawns']:
            if s['name'] in PARTY:   # (the user, 2026-12-10: "NENHUM ALIADO NO MAPA": nobody of the party's own stands on a map as an NPC)
                continue
            x, y = left.pop(s['name'])
            name = (rename or {}).get(s['name'], s['name'])
            dialog = s.get('dialog')
            if dialog and name != s['name']:
                dialog = json.loads(json.dumps(dialog))
                for line in dialog.get('lines', []):
                    if line.get('speaker') == s['name']:
                        line['speaker'] = name
            f.person(name, (look or {}).get(s['name'], s['classId']), *self.at(x, y), s.get('level', 1), dialog)
        if left:
            raise SystemExit(f'{self.id}: no such person in the house: {sorted(left)}')


# ============================================================================================================ the plan
# The upper street (y 28-31) with the smith, the villagers' house and the apothecary on its north side, their doors on it; the
# store, the inn and the tavern south of the square, their doors on the lower lane (y 57-59); lanes between the houses and round
# the village; the road south to the way out.
SMITH = House('farmlands-smith', 10, 12, 22, 16)             # x 10-29, y 12-25
VILLAGERS = House('farmlands-villagers', 40, 12, 24, 17)     # x 40-61, y 12-26
APOTHECARY = House('farmlands-apothecary', 72, 12, 22, 16)   # x 72-91, y 12-25
STORE = House('farmlands-general-store', 10, 40, 22, 16)     # x 10-29, y 40-53
INN = House('farmlands-inn', 39, 40, 26, 18)                 # x 39-62, y 40-55
TAVERN = House('farmlands-tavern', 72, 40, 22, 16)           # x 72-91, y 40-53
HOUSES = (SMITH, VILLAGERS, APOTHECARY, STORE, INN, TAVERN)

STREETS = ((5, 28, 96, 31),    # the upper street
           (8, 57, 94, 59),    # the lower lane
           (5, 28, 7, 59), (33, 28, 35, 59), (66, 28, 68, 59), (94, 28, 96, 59),  # the lanes between the houses and at the ends
           (49, 60, 52, 70),   # the road south, to the way out
           (36, 32, 65, 38))   # the square
for x0, y0, x1, y1 in STREETS:
    ground(x0, y0, x1, y1, EARTH)
# the doorsteps: packed earth from each door to its street
for h in HOUSES:
    dx, dy = h.at(*h.door)
    street = 28 if dy < 28 else 57
    ground(dx - 1, dy + 1, dx + 2, street, EARTH)
PLOTS = ((16, 61, 24, 66), (26, 61, 34, 66), (36, 61, 46, 66), (56, 61, 68, 66), (70, 61, 78, 66))  # the tilled plots
for x0, y0, x1, y1 in PLOTS:
    ground(x0, y0, x1, y1, SOIL)

# ---------------------------------------------------------------------------------------------- the outline and the relief
CX, CY = (COLS - 1) / 2, (ROWS - 1) / 2


def inside(x, y):
    """The board's own outline: a rounded field (never the rectangle's corners), a little uneven along its edge."""
    u, v = (x - CX) / (COLS / 2), (y - CY) / (ROWS / 2)
    wobble = 0.035 * math.sin(x * 0.31) + 0.03 * math.sin(y * 0.43 + 1.7)
    return abs(u) ** 4 + abs(v) ** 4 <= 0.93 + wobble


def level_at(x, y):
    """The ridge along the north (three terraces), its shoulders down the west and the east side, and a knoll at each southern
    corner; the village itself on one level."""
    lv = 0
    if y < 10.0 + 1.2 * math.sin(x / 9.0):
        lv = 1
    if y < 6.5 + 1.2 * math.sin(x / 7.0 + 1.0):
        lv = 2
    if y < 3.2 + 0.8 * math.sin(x / 6.0 + 2.0):
        lv = 3
    for cx, cy, rx, ry, top in ((90, 66, 12.0, 6.5, 2), (10, 66, 11.0, 6.0, 2), (2, 22, 5.5, 12.0, 2), (100, 22, 5.5, 12.0, 2),
                                (1, 46, 4.0, 9.0, 1), (101, 46, 4.0, 9.0, 1)):
        d = math.hypot((x - cx) / rx, (y - cy) / ry)
        if d < 1.0:
            lv = max(lv, 1)
        if d < 0.55 and top > 1:
            lv = max(lv, 2)
    return lv


for y in range(ROWS):
    for x in range(COLS):
        if not inside(x, y):
            if (x, y) in flat:
                raise SystemExit(f'the village reaches the edge at {x},{y}')
            f.put(x, y, 'void')
            variants[y * COLS + x] = 0
        elif (x, y) not in flat:
            levels[y * COLS + x] = level_at(x, y)
# a step never touches the village's level-0 work: one ring of level ground round every flat hex
for (x, y) in flat:
    for n in f.neighbours(x, y):
        if levels[n[1] * COLS + n[0]]:
            levels[n[1] * COLS + n[0]] = 0


# ... and never a drop of two levels between neighbours: every terrace steps down one level at a time
changed = True
while changed:
    changed = False
    for y in range(ROWS):
        for x in range(COLS):
            i = y * COLS + x
            if f.tiles[i] == 'void' or not levels[i]:
                continue
            low = min((levels[n[1] * COLS + n[0]] for n in f.neighbours(x, y) if f.tiles[n[1] * COLS + n[0]] != 'void'), default=levels[i])
            if levels[i] > low + 1:
                levels[i] = low + 1
                changed = True


def lv(c):
    return levels[c[1] * COLS + c[0]]


# ============================================================================================================ the walls
SMITH.windows(north=(4, 7, 14, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
SMITH.torches(north=(9, 12), south=(8, 13), west=(6,), east=(6,))
APOTHECARY.windows(north=(5, 10, 16), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
APOTHECARY.torches(south=(8, 13), west=(6,), east=(6,))
STORE.windows(north=(4, 10, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
STORE.torches(south=(8, 13), west=(6,), east=(6,))
# the inn: two bedrooms behind the common room (a wall across the house, a wall between them, an open doorway into each)
INN.walls(hwall(7, 1, 24) | vwall(12, 1, 7))
INN.opening(5, 7)
INN.opening(18, 7)
INN.windows(north=(4, 8, 16, 20), south=(4, 8, 17, 21), west=(4, 10, 13), east=(4, 10, 13))
INN.torches(north=(6, 22), south=(10, 15), inner=((3, 7), (9, 7), (15, 7), (22, 7), (12, 4)))
VILLAGERS.windows(north=(4, 7, 15, 19), south=(4, 7, 16, 19), west=(4, 8, 12), east=(4, 8, 12))
VILLAGERS.torches(south=(9, 14), west=(6, 10), east=(6, 10))
TAVERN.windows(north=(4, 10, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
TAVERN.torches(north=(7, 13), south=(8, 13), west=(6,), east=(6,))
f.lay_walls()

# ======================================================================================================== the interiors
# Each as in its own map (make_farmhouses.py), hex for hex; where a photograph (2D) stood, the kit's 3D piece.
p = SMITH.p
p(FORGE, 10, 3)
p(ANVIL, 9, 6); p(TUB, 12, 6); p(TOOLS, 6, 2); p(TOOLS, 15, 2); p(GRINDSTONE, 16, 6)
p(WEAPONS, 3, 2); p(WEAPONS, 18, 2); p(WORKBENCH, 4, 6); p(SACKS, 13, 3); p(BUCKET, 8, 4)
p(BARREL, 2, 12); p(BARREL, 3, 13); p(CRATE, 18, 13); p(CRATE, 19, 12); p(SACKS, 19, 9)
SMITH.lanterns((3, 4), (18, 4), (6, 9), (15, 9))
SMITH.people({'Duarte': (10, 5)}, look={'Duarte': 'peasant1'})

p = APOTHECARY.p
p(BOOKSHELF, 2, 3); p(BOOKSHELF, 19, 3)   # (the photographed cabinets)
p(REMEDIES, 7, 2); p(REMEDIES, 8, 2); p(REMEDIES, 12, 2); p(REMEDIES, 13, 2)
p(COUNTER, 10, 6); p(JUGS, 8, 6); p(STOOL, 13, 6)
p(HERBS, 3, 7); p(HERBS, 5, 9); p(HERBS, 17, 7); p(CAULDRON, 16, 10); p(POT, 18, 10)
p(SMALL_TABLE, 4, 12); p(STOOL, 6, 12); p(BARREL, 19, 13); p(SACKS, 2, 10)
APOTHECARY.lanterns((7, 4), (14, 4), (7, 10), (14, 9))
APOTHECARY.people({})

p = STORE.p
p(PANTRY, 6, 2); p(PANTRY, 8, 2); p(DRINKS, 13, 2); p(PANTRY, 15, 2)
p(COUNTER, 10, 6)
p(LONG_TABLE, 3, 9); p(LONG_TABLE, 16, 9)   # (the photographed provision tables)
p(BARREL, 2, 2); p(BARREL, 3, 3); p(BARREL, 19, 2); p(RACK, 17, 4); p(CRATE, 2, 5); p(CRATE, 3, 6); p(SACKS, 19, 6)
p(CRATE, 2, 13); p(SACKS, 4, 13); p(BARREL, 19, 13); p(CRATE, 17, 13); p(JUGS, 13, 7); p(BUCKET, 8, 7)
STORE.lanterns((7, 4), (13, 4), (8, 11), (13, 11))
STORE.people({'Bento': (10, 5)})

p = INN.p
p(BED, 2, 3); p(BED, 8, 3); p(BED, 2, 5); p(CHEST, 5, 2); p(WASHSTAND, 10, 5); p(RUG, 5, 4)              # the west bedroom
p(BED, 14, 3); p(BED, 21, 3); p(BED, 22, 5); p(CHEST, 18, 2); p(WASHSTAND, 14, 5); p(RUG, 18, 4)         # the east bedroom
p(HEARTH, 11, 8); p(TABLE, 15, 11); p(LONG_TABLE, 4, 10); p(RACK, 21, 8); p(BARREL, 23, 9); p(DRINKS, 2, 8); p(STOOL, 9, 10); p(CHAIR, 14, 9)
p(CRATE, 2, 14); p(SACKS, 23, 14); p(RUG, 12, 12)
INN.lanterns((7, 5), (16, 5), (8, 13), (20, 13), (8, 9))
INN.people({'Marta': (13, 10)}, look={'Marta': 'villagerF1'})

p = VILLAGERS.p
p(HEARTH, 10, 2); p(CAULDRON, 13, 3); p(POT, 9, 3); p(STOOL, 8, 4)
p(TABLE, 10, 7); p(LONG_TABLE, 3, 11)
p(WHEEL, 17, 5); p(CRADLE, 19, 8); p(CHEST, 20, 2); p(BED, 16, 2); p(WASHSTAND, 3, 2); p(HERBS, 5, 2)
p(RUG, 11, 10); p(BARREL, 2, 6); p(SACKS, 21, 13); p(CRATE, 20, 13); p(STOOL, 16, 9)
VILLAGERS.lanterns((4, 5), (19, 5), (8, 10), (15, 11))
VILLAGERS.people({'O Sineiro': (6, 4), 'A Guardiã das Mariposas': (14, 5), 'O Escrevente': (14, 9), 'O Carvoeiro': (6, 8), 'Rui': (11, 9)})

# The tavern: the one house that was never rebuilt (18 x 14, plaster ring, two photographed tables): here at the shops' size, with
# the tavern kit's counter, tables and hearth; its one person as he was.
p = TAVERN.p
p(DRINKS, 5, 2); p(DRINKS, 6, 2); p(RACK, 8, 2); p(HEARTH, 15, 2); p(WINE, 2, 2); p(WINE, 19, 2); p(BARREL, 18, 3)
p(TAVERN_COUNTER, 9, 5); p(JUGS, 12, 5); p(STOOL, 9, 7); p(STOOL, 11, 7)
p(TAVERN_TABLE, 4, 8); p(CHAIR, 3, 8); p(CHAIR, 6, 8)
p(TAVERN_TABLE, 15, 8); p(CHAIR, 14, 8); p(CHAIR, 17, 8)
p(LONG_TABLE, 5, 11); p(STOOL, 3, 11); p(STOOL, 7, 11)
p(SMALL_TABLE, 15, 11); p(STOOL, 14, 11); p(STOOL, 17, 11)
p(CRATE, 2, 13); p(SACKS, 19, 13)
TAVERN.lanterns((4, 5), (17, 5), (8, 10), (13, 10))
TAVERN.people({'Bento': (10, 4)}, rename={'Bento': 'Beberrão'})

# ============================================================================================================ outdoors
# the field as it was before the houses were built on it (serial 002: Ana, the party, the way out, the light, the texts); never the
# newest, which is this script's own output from the second run on
old = json.load(open(os.path.join(MAPS, 'farmlands002.json'), encoding='utf-8'))['draft']
for s in old['neutralSpawns']:   # Ana, the bread lady: on the square, with her conversation
    f.person(s['name'], s['classId'], 47, 35, s.get('level', 1), s.get('dialog'))
f.place(PICNIC, 54, 35)
f.place(BARREL, 37, 33); f.place(CRATE, 38, 33); f.place(SACKS, 64, 37)
# by the houses: what stands outside a working house
f.place(BARREL, 31, 14); f.place(CRATE, 31, 15); f.place(STUMP, 31, 22); f.place(BUCKET, 31, 23)      # the smith's yard
f.place(SACKS, 93, 20); f.place(BUCKET, 93, 21)                                                        # the apothecary's
f.place(BARREL, 8, 44); f.place(BARREL, 8, 45); f.place(CRATE, 8, 47); f.place(SACKS, 8, 50)           # the store's
f.place(STUMP, 64, 46); f.place(BUCKET, 64, 47)                                                        # the inn's
f.place(WINE, 93, 44); f.place(WINE, 93, 45); f.place(PICNIC, 81, 37)                                  # the tavern's


def level_ground(cells, rings):
    """Every hex within `rings` of the cells is on the board, on their own level, with no step beside it (never a tree at a drop)."""
    seen, edge = set(cells), set(cells)
    for _ in range(rings):
        nxt = set()
        for c in edge:
            near = list(f.neighbours(*c))
            if len(near) < 6:
                return False
            nxt |= set(near)
        edge = nxt - seen
        seen |= nxt
    base = lv(next(iter(cells)))
    return all(f.tiles[c[1] * COLS + c[0]] == 'plains' and lv(c) == base and c not in flat for c in seen)


def footprint(ident, x, y):
    fp = CATALOG[ident].get('footprint') or [{'dx': 0, 'dy': 0}]
    return [(x + c.get('dx', 0), y + c.get('dy', 0)) for c in fp]


# Few trees (the user, 2026-12-09: "menos árvores pelo amor de deus"), each on level ground with no step beside it, well apart:
# the candidates are a coarse grid over the open land, a little off the grid by the hex's own numbers (the same map every run).
trees, stood = 0, []
order = sorted(((x * 7919 + y * 104729) % 9973, x, y) for y in range(1, ROWS - 1) for x in range(2, COLS - 2))
for n, (_, x, y) in enumerate(order):
    if trees >= 22:
        break
    ident = TREE_WIDE if trees % 4 == 3 else TREE
    cells = footprint(ident, x, y)
    if not all(0 <= c[0] < COLS and 0 <= c[1] < ROWS for c in cells) or any(c in f.owner or c in f.people for c in cells):
        continue
    if not level_ground(cells, 2 if ident == TREE_WIDE else 1) or any(math.hypot((x - tx) * 1.73, (y - ty) * 1.5) < 15.0 for tx, ty in stood):
        continue
    f.place(ident, x, y)
    stood.append((x, y))
    trees += 1
rocks = 0
for _, x, y in order[::-1]:
    if rocks >= 7:
        break
    ident = BOULDER if rocks % 3 == 2 else ROCK
    cells = footprint(ident, x, y)
    if not all(0 <= c[0] < COLS and 0 <= c[1] < ROWS for c in cells) or any(c in f.owner or c in f.people for c in cells):
        continue
    if lv(cells[0]) == 0 or not level_ground(cells, 1) or any(math.hypot((x - tx) * 1.73, (y - ty) * 1.5) < 9.0 for tx, ty in stood):
        continue
    f.place(ident, x, y)
    stood.append((x, y))
    rocks += 1

# the way out and the party on the road south
for d in old['decorations']:
    if d['id'] == 'dungeon-exit':
        f.place('dungeon-exit', 50, 70, **{k: v for k, v in d.items() if k not in ('id', 'x', 'y')})
SPAWNS = ((50, 66), (51, 66), (50, 67), (49, 67))
for s, (x, y) in zip(old['playerSpawns'], SPAWNS):
    f.person(s['name'], s['classId'], x, y, s.get('level', 1), player=True)

# ============================================================================================================== checks
seen = f.check(SPAWNS[0])
for h in HOUSES:
    inside_cells = [h.at(x, y) for x in range(2, h.cols - 2) for y in range(2, h.rows - 2)]
    walked = sum(1 for c in inside_cells if c in seen)
    if walked < len(inside_cells) * 0.6:
        raise SystemExit(f'{h.id}: only {walked} of {len(inside_cells)} hexes inside can be walked to')
    for c in h.cells(ring(1, 1, h.cols - 2, h.rows - 2)):
        if lv(c):
            raise SystemExit(f'{h.id}: its wall at {c} is not on the village level')
for (x, y) in seen:
    if f.tiles[y * COLS + x] == 'void':
        raise SystemExit(f'walked onto the void at {x},{y}')
land = sum(1 for t in f.tiles if t != 'void')
raised = sum(1 for i, t in enumerate(f.tiles) if t != 'void' and levels[i])
lights = sum(1 for d in f.decorations if d['id'] in (LANTERN, HEARTH, FORGE, f.k['TORCH']))
print(f'farmlands: {COLS} x {ROWS} (was {old["cols"]} x {old["rows"]}), {land} hexes of land, {raised} raised ({100 * raised // land} %), '
      f'{len(HOUSES)} houses, {len(f.windows)} windows, {len(f.openings)} doorways, {lights} lamps and fires, {trees} trees, '
      f'{len(f.neutrals)} people, {len(seen)} hexes reachable')
looks, names = [n['classId'] for n in f.neutrals], [n['name'] for n in f.neutrals]
if len(set(looks)) != len(looks) or len(set(names)) != len(names):
    raise SystemExit(f'two people with one look or one name (the game would show only the first): {sorted(looks)} {sorted(names)}')
flat2d = [d['id'] for d in f.decorations if d['id'] not in ('floor-connector', 'dungeon-exit') and not CATALOG[d['id']].get('model3d')]
if flat2d:
    raise SystemExit(f'2D pieces on the map: {sorted(set(flat2d))}')

if '--dry' in sys.argv:
    f.show()
else:
    draft = {k: v for k, v in old.items() if k != 'squareTiles'}
    f.write(draft, seen, tileVariants=variants, terrainElevations=levels, locationId='farm', baseTile='plains',
            environment='outdoor', roofedRooms=True, win=old.get('win', 'rout'), hub=old.get('hub', False), explore=old.get('explore', True))
