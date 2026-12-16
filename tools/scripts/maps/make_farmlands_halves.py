"""Farmlands in two maps, from the artist's plan v5 (2026-12-10). The user: "o mapa da fazenda vai ser em duas partes como mostram as
plantas para não pesar tanto no PC"; "you should try and reproduce these two maps that go side by side to make it light to load".

  python -I tools/scripts/maps/make_farmlands_halves.py north|south [--dry] [--show]

The plan (farmlands_v5_layout.json beside this script, the artist's own numbers in metres, x from the west edge, y from the north
edge; 108 m x 384 m, the halves divided at y 192): the SOUTH half is the map `farmlands` (the one way in from outside is the road's
south end), the NORTH half is `farmlands-north`; the road joins them (a connector at the road's end on each).

Metres to hexes: 8 m across = 7 hexes (a wheat block is 7 hexes: the plan's lots are multiples of 8 m x 5 m), 1 m down = 1 row. A
half is 95 x 192 hexes, with 3 hexes of tall grass more all round (101 x 198). Each house keeps the size it has as a map of its own.

Everything of make_farmlands_farm.py holds: the houses built of their own wall kit with their furniture and people, roofedRooms,
no hex of meadow left bare (wheat blocks on the lots, pasture blocks over the rest, tall grass on the hills and along the rim), the
board's edge on the farm's level, only 3D pieces, nobody of the party as an NPC; WITHOUT THE CROP BLOCKS IN THE CATALOGUE NOTHING IS
WRITTEN. The plan's vegetable beds and wheat lots use the photographic Farmlands pieces.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import CATALOG, MAPS, Floor, ring, hwall, vwall  # noqa: E402

HALF = next((a for a in sys.argv[1:] if a in ('north', 'south')), None)
if not HALF:
    raise SystemExit(__doc__)
PLAN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'farmlands_v5_layout.json'), encoding='utf-8'))
MAP_ID, OTHER = ('farmlands-north', 'farmlands') if HALF == 'north' else ('farmlands', 'farmlands-north')
MARGIN = 3
Y0 = 0.0 if HALF == 'north' else PLAN['mapa']['divisa_y']
DEPTH = PLAN['mapa']['divisa_y']
COLS, ROWS = 2 * MARGIN + math.ceil(PLAN['mapa']['largura'] * 7 / 8), 2 * MARGIN + int(DEPTH)


def hx(xm):
    return MARGIN + xm * 7.0 / 8.0


def hy(ym):
    return MARGIN + ym - Y0


def near(v):
    return int(math.floor(v + 0.5))


def mine(ym):
    """A thing of the plan at this y stands on this half."""
    return Y0 <= ym < Y0 + DEPTH


KIT = 'fazenda'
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


f = Floor(MAP_ID, COLS, ROWS, 'plains', KIT)
variants = [MEADOW] * (COLS * ROWS)
levels = [0] * (COLS * ROWS)
flat = set()  # the worked ground, all on the farm's one level: the houses, the road, the paths, the lots


def ground(x0, y0, x1, y1, variant, tile='plains'):
    for y in range(max(0, y0), min(ROWS - 1, y1) + 1):
        for x in range(max(0, x0), min(COLS - 1, x1) + 1):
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
# The plan's six buildings (construcoes 1 .. 6), each with the house it is: (its own map, cols, rows with the void rim).
BUILT = {1: ('SMITH', 'farmlands-smith', 22, 16), 2: ('APOTHECARY', 'farmlands-apothecary', 22, 16), 3: ('STORE', 'farmlands-general-store', 22, 16),
         4: ('INN', 'farmlands-inn', 26, 18), 5: ('TAVERN', 'farmlands-tavern', 22, 16), 6: ('VILLAGERS', 'farmlands-villagers', 24, 17)}


def road_x(row):
    """The road's centre (a hex column) on this row, from the plan's centre line."""
    line = PLAN['estrada']['centro']
    ym = min(max(row - MARGIN + Y0 + 0.5, line[0][1]), line[-1][1])
    for (xa, ya), (xb, yb) in zip(line, line[1:]):
        if ya <= ym <= yb:
            return hx(xa + (xb - xa) * ((ym - ya) / (yb - ya) if yb > ya else 0.0))
    return hx(line[-1][0])


HOUSES, NAMED, LANES = [], {}, []
for b in PLAN['construcoes']:
    if not mine(b['y']):
        continue
    name, map_id, cols, rows = BUILT[b['id']]
    x0 = near(hx(b['x']) + (b['largura'] * 7.0 / 8.0 - (cols - 2)) / 2.0)   # its own width, centred on the plan's
    h = House(map_id, x0, near(hy(b['y'])), cols, rows)
    HOUSES.append(h)
    NAMED[name] = h
    LANES.append((h, near(hy(b['caminho']['pontos'][1][1]))))
# the road: five hexes wide along the plan's centre line, the whole length of the half, out to the board's two ends
top = PLAN['estrada']['centro'][0][1]
for row in range(ROWS):
    if row - MARGIN + Y0 + 0.5 < top:
        continue
    cx = near(road_x(row))
    ground(cx - 2, row, cx + 2, row, EARTH)
if HALF == 'north':   # the road's north end: the turning circle (no way out there)
    (tx, ty), tr = PLAN['estrada']['retorno_norte']['centro'], PLAN['estrada']['retorno_norte']['raio'] + 0.6
    for y in range(ROWS):
        for x in range(COLS):
            if ((x - hx(tx)) / (tr * 7 / 8)) ** 2 + ((y - hy(ty)) / tr) ** 2 <= 1.0:
                ground(x, y, x, y, EARTH)
for h, ly in LANES:   # each door's own path: south from the doorstep, then across to the road
    dx, dy = h.at(*h.door)
    ground(dx - 1, dy + 1, dx + 2, ly + 1, EARTH)
    rx = near(road_x(ly))
    ground(min(dx - 1, rx), ly - 1, max(dx + 2, rx), ly + 1, EARTH)
if HALF == 'south':   # the inn's yard (Ana, the bread lady)
    a = PLAN['patio_ana']
    YARD = (near(hx(a['x0'])), near(hy(a['y0'])), near(hx(a['x1'])), near(hy(a['y1'])) - 1)
    ground(*YARD, EARTH)

# The lots. Wheat: whole blocks of 7 x 5 hexes (the plan's 8 m x 5 m). A vegetable bed: one block of tilled soil.
BLOCK_W, BLOCK_H = 7, 5
WHEAT, BEDS, WHEAT_LOTS, dropped = [], [], [], 0
for lot in PLAN['lotes']:
    if not mine(lot['y']):
        continue
    x0, y0 = near(hx(lot['x'])), near(hy(lot['y']))
    wheat_blocks = []
    for by in range(near(lot['profundidade'] / 5.0)):
        for bx in range(near(lot['largura'] / 8.0)):
            bx0, by0 = x0 + bx * BLOCK_W, y0 + by * BLOCK_H
            cells = [(x, y) for y in range(by0, by0 + BLOCK_H) for x in range(bx0, bx0 + BLOCK_W)]
            if any(c in flat or not (0 <= c[0] < COLS and 0 <= c[1] < ROWS) for c in cells):
                dropped += 1   # (a block the road or a path runs through, by the rounding to hexes)
                continue
            (wheat_blocks if lot['cultura'] == 'trigo' else BEDS).append((bx0, by0))
    if wheat_blocks:
        WHEAT_LOTS.append(wheat_blocks)
        WHEAT.extend(wheat_blocks)
for bx0, by0 in WHEAT + BEDS:
    ground(bx0, by0, bx0 + BLOCK_W - 1, by0 + BLOCK_H - 1, SOIL)

# ---------------------------------------------------------------------------------------------- the outline and the relief
HILLS = [(hx(m['centro'][0]), hy(m['centro'][1]), m['semi_eixo_x'] * 7 / 8, m['semi_eixo_y']) for m in PLAN['morros'] if mine(m['centro'][1])]


def inside(x, y):
    """The board's own outline: the plan's rectangle with round corners and an uneven edge (never a ruled line)."""
    dx, dy, r = min(x, COLS - 1 - x), min(y, ROWS - 1 - y), 9.0
    d = r - math.hypot(r - dx, r - dy) if dx < r and dy < r else min(dx, dy)
    return d >= max(0.0, 1.2 + 0.8 * math.sin(x * 0.37) + 0.6 * math.sin(y * 0.29 + 1.3))


def level_at(x, y):
    lv = 0
    for cx, cy, rx, ry in HILLS:
        d = math.hypot((x - cx) / rx, (y - cy) / ry)
        lv = max(lv, 2 if d < 0.5 else 1 if d < 1.0 else 0)
    return lv


for y in range(ROWS):
    for x in range(COLS):
        if (x, y) in flat:
            continue
        if not inside(x, y):
            f.put(x, y, 'void')
            variants[y * COLS + x] = 0
        else:
            levels[y * COLS + x] = level_at(x, y)
for (x, y) in flat:   # a step never touches the farm's level-0 work
    for n in f.neighbours(x, y):
        if levels[n[1] * COLS + n[0]]:
            levels[n[1] * COLS + n[0]] = 0
rim = {(x, y) for y in range(ROWS) for x in range(COLS) if f.tiles[y * COLS + x] != 'void'
       and (len(list(f.neighbours(x, y))) < 6 or any(f.tiles[n[1] * COLS + n[0]] == 'void' for n in f.neighbours(x, y)))}
edge = set(rim)   # the plan's band of tall grass along the border, on the farm's level all the way round
for _ in range(5):
    edge |= {n for c in edge for n in f.neighbours(*c)}
for (x, y) in edge:
    levels[y * COLS + x] = 0
changed = True
while changed:   # never a drop of two levels between neighbours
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
SMITH, APOTHECARY, STORE, INN, VILLAGERS, TAVERN = (NAMED.get(n) for n in ('SMITH', 'APOTHECARY', 'STORE', 'INN', 'VILLAGERS', 'TAVERN'))
if SMITH:
    SMITH.windows(north=(4, 7, 14, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
    SMITH.torches(north=(9, 12), south=(8, 13), west=(6,), east=(6,))
if APOTHECARY:
    APOTHECARY.windows(north=(5, 10, 16), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
    APOTHECARY.torches(south=(8, 13), west=(6,), east=(6,))
if STORE:
    STORE.windows(north=(4, 10, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
    STORE.torches(south=(8, 13), west=(6,), east=(6,))
if INN:
    # the inn: two bedrooms behind the common room (a wall across the house, a wall between them, an open doorway into each)
    INN.walls(hwall(7, 1, 24) | vwall(12, 1, 7))
    INN.opening(5, 7)
    INN.opening(18, 7)
    INN.windows(north=(4, 8, 16, 20), south=(4, 8, 17, 21), west=(4, 10, 13), east=(4, 10, 13))
    INN.torches(north=(6, 22), south=(10, 15), inner=((3, 7), (9, 7), (15, 7), (22, 7), (12, 4)))
if VILLAGERS:
    VILLAGERS.windows(north=(4, 7, 15, 19), south=(4, 7, 16, 19), west=(4, 8, 12), east=(4, 8, 12))
    VILLAGERS.torches(south=(9, 14), west=(6, 10), east=(6, 10))
if TAVERN:
    TAVERN.windows(north=(4, 10, 17), south=(4, 7, 14, 17), west=(4, 8, 11), east=(4, 8, 11))
    TAVERN.torches(north=(7, 13), south=(8, 13), west=(6,), east=(6,))
f.lay_walls()

# ======================================================================================================== the interiors
if SMITH:
    p = SMITH.p
    p(FORGE, 10, 3)
    p(ANVIL, 9, 6); p(TUB, 12, 6); p(TOOLS, 6, 2); p(TOOLS, 15, 2); p(GRINDSTONE, 16, 6)
    p(WEAPONS, 3, 2); p(WEAPONS, 18, 2); p(WORKBENCH, 4, 6); p(SACKS, 13, 3); p(BUCKET, 8, 4)
    p(BARREL, 2, 12); p(BARREL, 3, 13); p(CRATE, 18, 13); p(CRATE, 19, 12); p(SACKS, 19, 9)
    SMITH.lanterns((3, 4), (18, 4), (6, 9), (15, 9))
    SMITH.people({'Duarte': (10, 5)}, look={'Duarte': 'peasant1'})
if APOTHECARY:
    p = APOTHECARY.p
    p(BOOKSHELF, 2, 3); p(BOOKSHELF, 19, 3)   # (the photographed cabinets)
    p(REMEDIES, 7, 2); p(REMEDIES, 8, 2); p(REMEDIES, 12, 2); p(REMEDIES, 13, 2)
    p(COUNTER, 10, 6); p(JUGS, 8, 6); p(STOOL, 13, 6)
    p(HERBS, 3, 7); p(HERBS, 5, 9); p(HERBS, 17, 7); p(CAULDRON, 16, 10); p(POT, 18, 10)
    p(SMALL_TABLE, 4, 12); p(STOOL, 6, 12); p(BARREL, 19, 13); p(SACKS, 2, 10)
    APOTHECARY.lanterns((7, 4), (14, 4), (7, 10), (14, 9))
    APOTHECARY.people({})
if STORE:
    p = STORE.p
    p(PANTRY, 6, 2); p(PANTRY, 8, 2); p(DRINKS, 13, 2); p(PANTRY, 15, 2)
    p(COUNTER, 10, 6)
    p(LONG_TABLE, 3, 9); p(LONG_TABLE, 16, 9)   # (the photographed provision tables)
    p(BARREL, 2, 2); p(BARREL, 3, 3); p(BARREL, 19, 2); p(RACK, 17, 4); p(CRATE, 2, 5); p(CRATE, 3, 6); p(SACKS, 19, 6)
    p(CRATE, 2, 13); p(SACKS, 4, 13); p(BARREL, 19, 13); p(CRATE, 17, 13); p(JUGS, 13, 7); p(BUCKET, 8, 7)
    STORE.lanterns((7, 4), (13, 4), (8, 11), (13, 11))
    STORE.people({'Bento': (10, 5)})
if INN:
    p = INN.p
    p(BED, 2, 3); p(BED, 8, 3); p(BED, 2, 5); p(CHEST, 5, 2); p(WASHSTAND, 10, 5); p(RUG, 5, 4)              # the west bedroom
    p(BED, 14, 3); p(BED, 21, 3); p(BED, 22, 5); p(CHEST, 18, 2); p(WASHSTAND, 14, 5); p(RUG, 18, 4)         # the east bedroom
    p(HEARTH, 11, 8); p(TABLE, 15, 11); p(LONG_TABLE, 4, 10); p(RACK, 21, 8); p(BARREL, 23, 9); p(DRINKS, 2, 8); p(STOOL, 9, 10); p(CHAIR, 14, 9)
    p(CRATE, 2, 14); p(SACKS, 23, 14); p(RUG, 12, 12)
    INN.lanterns((7, 5), (16, 5), (8, 13), (20, 13), (8, 9))
    INN.people({'Marta': (13, 10)}, look={'Marta': 'villagerF1'})
if VILLAGERS:
    p = VILLAGERS.p
    p(HEARTH, 10, 2); p(CAULDRON, 13, 3); p(POT, 9, 3); p(STOOL, 8, 4)
    p(TABLE, 10, 7); p(LONG_TABLE, 3, 11)
    p(WHEEL, 17, 5); p(CRADLE, 19, 8); p(CHEST, 20, 2); p(BED, 16, 2); p(WASHSTAND, 3, 2); p(HERBS, 5, 2)
    p(RUG, 11, 10); p(BARREL, 2, 6); p(SACKS, 21, 13); p(CRATE, 20, 13); p(STOOL, 16, 9)
    VILLAGERS.lanterns((4, 5), (19, 5), (8, 10), (15, 11))
    VILLAGERS.people({'O Sineiro': (6, 4), 'A Guardiã das Mariposas': (14, 5), 'O Escrevente': (14, 9), 'O Carvoeiro': (6, 8), 'Rui': (11, 9)})

    # The tavern: the one house that was never rebuilt (18 x 14, plaster ring, two photographed tables): here at the shops' size, with
    # the tavern kit's counter, tables and hearth; its one person as he was.
if TAVERN:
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
old = json.load(open(os.path.join(MAPS, 'farmlands002.json'), encoding='utf-8'))['draft']   # the field's own light, texts, party
soil = {(x, y) for bx0, by0 in WHEAT + BEDS for y in range(by0, by0 + BLOCK_H) for x in range(bx0, bx0 + BLOCK_W)}
if HALF == 'south':
    for s in old['neutralSpawns']:   # Ana, the bread lady: in the inn's yard, with her conversation
        if s['name'] not in PARTY:
            f.person(s['name'], s['classId'], YARD[0] + 4, YARD[1] + 1, s.get('level', 1), s.get('dialog'))
    f.place(PICNIC, YARD[0] + 15, YARD[1] + 1)
    f.place(BARREL, YARD[0] + 1, YARD[1]); f.place(CRATE, YARD[0] + 2, YARD[1]); f.place(SACKS, YARD[2] - 1, YARD[1])
OUTSIDE = {'SMITH': ((BARREL, 3), (CRATE, 4), (STUMP, 11), (BUCKET, 12)), 'APOTHECARY': ((SACKS, 9), (BUCKET, 10)),
           'STORE': ((BARREL, 5), (BARREL, 6), (CRATE, 8), (SACKS, 11)), 'INN': ((STUMP, 7), (BUCKET, 8)),
           'TAVERN': ((WINE, 5), (WINE, 6)), 'VILLAGERS': ((BARREL, 4), (BUCKET, 5), (STUMP, 12))}
for name, h in NAMED.items():   # what stands outside a working house (east of its east wall)
    for ident, y in OUTSIDE[name]:
        if h.at(h.cols, y) not in flat:
            h.p(ident, h.cols, y)


def level_ground(cells, rings):
    """Every hex within `rings` of the cells is on the board, on their own level, with no step beside it (never a tree at a drop),
    and none of it worked ground (never a tree in a field or on a lane)."""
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


# The plan's own trees, each at its place (the nearest hex of level meadow with no step beside it).
trees = 0
for t in PLAN['arvores']:
    if not mine(t['y']):
        continue
    ident = TREE_WIDE if t['raio_copa'] >= 3.4 else TREE
    tx, ty = near(hx(t['x'])), near(hy(t['y']))
    spots = sorted((math.hypot((x - tx) * 1.15, y - ty), x, y) for y in range(ty - 6, ty + 7) for x in range(tx - 6, tx + 7))
    for _, x, y in spots:
        cells = footprint(ident, x, y)
        if all(0 <= c[0] < COLS and 0 <= c[1] < ROWS for c in cells) and not any(c in f.owner or c in f.people for c in cells) \
                and level_ground(cells, 2 if ident == TREE_WIDE else 1):
            f.place(ident, x, y)
            trees += 1
            break
    else:
        raise SystemExit(f"no level meadow for the plan's tree at {t['x']}, {t['y']} m")

# The road's ends. South half: the one way out (south) and the passage to the north half; north half: the passage back.
exit_piece = next(d for d in old['decorations'] if d['id'] == 'dungeon-exit')
sy = ROWS - 8
if HALF == 'south':
    f.place('dungeon-exit', near(road_x(ROWS - 3)), ROWS - 3, **{k: v for k, v in exit_piece.items() if k not in ('id', 'x', 'y')})
    f.place('floor-connector', near(road_x(2)), 2, targetMapId=OTHER, connectorDirection='forward')
else:
    f.place('floor-connector', near(road_x(ROWS - 3)), ROWS - 3, targetMapId=OTHER, returnConnector=True)
sx = near(road_x(sy))
SPAWNS = ((sx, sy), (sx + 1, sy), (sx, sy + 1), (sx - 1, sy + 1))
for s, (x, y) in zip(old['playerSpawns'], SPAWNS):
    f.person(s['name'], s['classId'], x, y, s.get('level', 1), player=True)

# ============================================================================================================ the crops
WHEAT_FIELD, GRASS_FIELD, GRASS_PLOT, GRASS_ROW = ('ember-farmfields-wheat-field', 'ember-farmfields-pasture-field', 'ember-farmfields-pasture-plot',
                                                   'ember-farmfields-pasture-row')
TALL_FIELD, TALL_PLOT, TALL_ROW = 'ember-farmfields-tallgrass-field', 'ember-farmfields-tallgrass-plot', 'ember-farmfields-tallgrass-row'
VEGETABLE, FENCE, STONEWALL, HEDGE, FLOWERS, SHEAVES, SCARECROW, HAYSTACK = (
    'ember-farmfields-' + key for key in ('vegetable-row', 'fence-run', 'stonewall-run', 'hedge-run',
                                         'wildflowers-plot', 'sheaves', 'scarecrow' if HALF == 'north' else 'scarecrow-grim',
                                         'haystack'))
blocks = {ident: [] for ident in (WHEAT_FIELD, GRASS_FIELD, GRASS_PLOT, GRASS_ROW, TALL_FIELD, TALL_PLOT, TALL_ROW, VEGETABLE, FLOWERS)}
for bx0, by0 in WHEAT:
    blocks[WHEAT_FIELD].append((bx0 + BLOCK_W // 2, by0 + BLOCK_H // 2))
bed_rows = 0
for bx0, by0 in BEDS:
    for y in (by0, by0 + 2, by0 + 4):
        for x in (bx0 + 1, bx0 + 5):
            if (x, y) not in f.owner and (x, y) not in f.people:
                blocks[VEGETABLE].append((x, y))
                bed_rows += 1
dressed = set()
walls_and_rooms = set(f.walls) | {c for h in HOUSES for c in h.cells({(x, y) for x in range(1, h.cols - 1) for y in range(1, h.rows - 1)})}


def meadow(c):
    x, y = c
    return (0 <= x < COLS and 0 <= y < ROWS and f.tiles[y * COLS + x] == 'plains' and c not in flat and c not in walls_and_rooms
            and c not in dressed)


# Pasture over every stretch of meadow, the large blocks first; tall grass where nobody mows (the hills, the plan's band at the rim).
tall = 0
for (short, high), w, h in (((GRASS_FIELD, TALL_FIELD), BLOCK_W, BLOCK_H), ((GRASS_PLOT, TALL_PLOT), 3, 3), ((GRASS_ROW, TALL_ROW), 3, 1)):
    for y0 in range(0, ROWS - h + 1):
        for x0 in range(0, COLS - w + 1):
            cells = [(x, y) for y in range(y0, y0 + h) for x in range(x0, x0 + w)]
            anchor = (x0 + w // 2, y0 + h // 2)
            if not all(meadow(c) for c in cells) or len({lv(c) for c in cells}) > 1 or anchor in f.owner or anchor in f.people:
                continue
            wild = lv(anchor) > 0 or anchor in edge
            blocks[high if wild else short].append(anchor)
            tall += len(cells) if wild else 0
            dressed.update(cells)
bare = [(x, y) for y in range(ROWS) for x in range(COLS) if meadow((x, y))]
house_centres = [h.at(h.cols // 2, h.rows // 2) for h in HOUSES]


def near_house(cell):
    x, y = cell
    return min(math.hypot(x - hx, y - hy) for hx, hy in house_centres)


flower_plots = sorted(blocks[GRASS_PLOT], key=lambda c: (min(near_house(c), abs(c[0] - road_x(c[1])) + 8), c))
for anchor in flower_plots:
    if all(math.dist(anchor, other) >= 8 for other in blocks[FLOWERS]):
        blocks[GRASS_PLOT].remove(anchor)
        blocks[FLOWERS].append(anchor)
        if len(blocks[FLOWERS]) == 5:
            break

props = {ident: [] for ident in (FENCE, STONEWALL, HEDGE, SHEAVES, SCARECROW, HAYSTACK)}
reserved = set(f.owner) | set(f.people) | {a for anchors in blocks.values() for a in anchors}
used = set()


def place_prop(ident, x, y, along=None, over_soil=False):
    # Check the visible span in addition to the catalogue's one-cell footprint.
    offsets = range(-1, 2) if along else (0,)
    cells = {(x + (d if along == 'x' else 0), y + (d if along == 'y' else 0)) for d in offsets}
    if any(not (0 <= a < COLS and 0 <= b < ROWS) or f.tiles[b * COLS + a] != 'plains'
           or (a, b) in walls_and_rooms or (a, b) in reserved or (a, b) in used
           or variants[b * COLS + a] not in ((MEADOW, SOIL) if over_soil else (MEADOW,))
           or lv((a, b)) != lv((x, y)) for a, b in cells):
        return False
    props[ident].append((x, y, 1 if along == 'y' else 0))
    used.update(cells)
    return True


wheat_edges = []
for lot in WHEAT_LOTS:
    cells = {(x, y) for bx, by in lot for y in range(by, by + BLOCK_H) for x in range(bx, bx + BLOCK_W)}
    ys = sorted({y for _, y in cells})
    road_edge = {y: min((x for x, row in cells if row == y), key=lambda x: abs(x - road_x(y))) for y in ys}
    wheat_edges.extend((x, y) for y, x in road_edge.items())
    for i, y in enumerate(ys[1:-1]):
        if i % 7 not in (0, 3):
            continue
        x = road_edge[y]
        if all(road_edge.get(row) == x for row in (y - 1, y + 1)):
            place_prop(FENCE, x, y, along='y', over_soil=True)

for h in HOUSES:
    for x, y in (h.at(h.cols + 2, dy) for dy in (4, 8, 12)):
        if place_prop(STONEWALL, x, y, along='y'):
            break
for bx, by in BEDS:
    for x, y in ((bx + 3, by - 1), (bx + 3, by + BLOCK_H)):
        if place_prop(HEDGE, x, y, along='x'):
            break
    if len(props[HEDGE]) == 3:
        break
for ident in (SHEAVES, HAYSTACK):
    for x, y in sorted(wheat_edges, key=lambda c: (abs(c[0] - road_x(c[1])), near_house(c), c)):
        if all(math.dist((x, y), (px, py)) >= 12 for key in (SHEAVES, HAYSTACK) for px, py, _ in props[key]):
            place_prop(ident, x, y, over_soil=True)
            if len(props[ident]) == 2:
                break

largest_lot = max(WHEAT_LOTS, key=len)
cx = sum(x for x, _ in largest_lot) / len(largest_lot) + BLOCK_W // 2
cy = sum(y for _, y in largest_lot) / len(largest_lot) + BLOCK_H // 2
interior = [(x, y) for bx, by in largest_lot for y in range(by + 1, by + BLOCK_H - 1) for x in range(bx + 1, bx + BLOCK_W - 1)]
for x, y in sorted(interior, key=lambda c: math.hypot(c[0] - cx, c[1] - cy)):
    if place_prop(SCARECROW, x, y, over_soil=True):
        break
empty = [ident for ident, placements in {**props, VEGETABLE: blocks[VEGETABLE], FLOWERS: blocks[FLOWERS]}.items() if not placements]
if empty:
    raise SystemExit(f'{HALF}: no clear location for {", ".join(empty)}')

waiting = [ident for ident in (*blocks, *props) if ident not in CATALOG]
for ident, anchors in blocks.items():
    if ident in CATALOG:
        for x, y in anchors:
            f.place(ident, x, y)
for ident, positions in props.items():
    if ident in CATALOG:
        for x, y, rot in positions:
            f.place(ident, x, y, rot=rot)

# ============================================================================================================== checks
f.arch.update((FENCE, STONEWALL, HEDGE, HAYSTACK))
seen = f.check(SPAWNS[0])
for h in HOUSES:
    inside_cells = [h.at(x, y) for x in range(2, h.cols - 2) for y in range(2, h.rows - 2)]
    walked = sum(1 for c in inside_cells if c in seen)
    if walked < len(inside_cells) * 0.6:
        raise SystemExit(f'{h.id}: only {walked} of {len(inside_cells)} hexes inside can be walked to')
    for c in h.cells(ring(1, 1, h.cols - 2, h.rows - 2)):
        if lv(c):
            raise SystemExit(f"{h.id}: its wall at {c} is not on the farm's level")
for d in f.decorations:
    if d['id'] in ('floor-connector', 'dungeon-exit') and (d['x'], d['y']) not in seen:
        raise SystemExit(f"the {d['id']} at {d['x']},{d['y']} cannot be walked to")
for (x, y) in seen:
    if f.tiles[y * COLS + x] == 'void':
        raise SystemExit(f'walked onto the void at {x},{y}')
for (x, y) in rim:
    if lv((x, y)):
        raise SystemExit(f"the board's edge at {x},{y} is not on the farm's level")
land = sum(1 for t in f.tiles if t != 'void')
raised = sum(1 for i, t in enumerate(f.tiles) if t != 'void' and levels[i])
lights = sum(1 for d in f.decorations if d['id'] in (LANTERN, HEARTH, FORGE, f.k['TORCH']))
wheat = len(WHEAT) * BLOCK_W * BLOCK_H
crop_pieces = sum(len(v) for v in blocks.values())
print(f'{MAP_ID} ({HALF} half): {COLS} x {ROWS}, {land} hexes of land, {raised} raised ({100 * raised // land} %), {len(HOUSES)} houses '
      f'({", ".join(NAMED)}), {len(f.windows)} windows, {len(f.openings)} doorways, {lights} lamps and fires, {trees} trees, '
      f'{len(f.neutrals)} people, {len(seen)} hexes reachable')
print(f'crops: {len(WHEAT)} wheat blocks ({wheat} hexes, {100 * wheat // land} % of the land; {dropped} blocks dropped by the rounding), '
      f'{len(BEDS)} vegetable beds ({bed_rows} vegetable rows), {len(blocks[GRASS_FIELD])} pasture blocks + {len(blocks[GRASS_PLOT])} plots + '
      f'{len(blocks[GRASS_ROW])} rows, {len(blocks[TALL_FIELD])} + {len(blocks[TALL_PLOT])} + {len(blocks[TALL_ROW])} of tall grass '
      f'({tall} hexes; {len(dressed)} hexes of grass in all), {len(bare)} hexes of meadow no block covers ({100 * len(bare) // land} %); '
      f'{crop_pieces} crop pieces + {len(f.decorations) - (0 if waiting else crop_pieces)} others')
print('new farm pieces:', {ident.removeprefix('ember-farmfields-'): len(anchors) for ident, anchors in
                          {VEGETABLE: blocks[VEGETABLE], FLOWERS: blocks[FLOWERS], **props}.items()})
looks, names = [n['classId'] for n in f.neutrals], [n['name'] for n in f.neutrals]
if len(set(looks)) != len(looks) or len(set(names)) != len(names):
    raise SystemExit(f'two people with one look or one name (the game would show only the first): {sorted(looks)} {sorted(names)}')
if PARTY & set(names):
    raise SystemExit(f"the party's own people as NPCs: {sorted(PARTY & set(names))}")
flat2d = [d['id'] for d in f.decorations if d['id'] not in ('floor-connector', 'dungeon-exit') and not CATALOG[d['id']].get('model3d')]
if flat2d:
    raise SystemExit(f'2D pieces on the map: {sorted(set(flat2d))}')

if '--picture' in sys.argv:   # the half drawn from above, 6 px a hex, to set beside the artist's plan (needs Pillow: run without -I)
    from PIL import Image
    S = 6
    img = Image.new('RGB', (COLS * S + S // 2, ROWS * S), (16, 16, 16))
    px = img.load()
    kind = {}
    for ident, w, h in ((WHEAT_FIELD, 7, 5), (GRASS_FIELD, 7, 5), (GRASS_PLOT, 3, 3), (GRASS_ROW, 3, 1), (TALL_FIELD, 7, 5),
                         (TALL_PLOT, 3, 3), (TALL_ROW, 3, 1), (VEGETABLE, 3, 1), (FLOWERS, 3, 3)):
        colour = {WHEAT_FIELD: (214, 170, 70), VEGETABLE: (45, 125, 70), FLOWERS: (186, 113, 131)}.get(
            ident, (62, 96, 44) if 'tallgrass' in ident else (104, 150, 62))
        for ax, ay in blocks[ident]:
            for y in range(ay - h // 2, ay + h // 2 + 1):
                for x in range(ax - w // 2, ax + w // 2 + 1):
                    kind[(x, y)] = colour
    for y in range(ROWS):
        for x in range(COLS):
            i, c = y * COLS + x, (x, y)
            if f.tiles[i] == 'void':
                continue
            colour = kind.get(c, (150, 110, 70) if variants[i] == EARTH else (92, 66, 44) if variants[i] == SOIL else (120, 96, 70) if variants[i] == PLANKS else (150, 190, 110))
            if levels[i]:
                colour = tuple(max(0, v - 22 * levels[i]) for v in colour)
            if c in f.owner and c not in kind and f.owner[c] in f.arch:
                colour = (40, 40, 48)
            elif c in f.owner and f.owner[c] in (TREE, TREE_WIDE):
                colour = (20, 60, 24)
            elif f.owner.get(c) in ('floor-connector', 'dungeon-exit'):
                colour = (255, 60, 60)
            if c in f.people:
                colour = (255, 255, 255)
            for yy in range(S):
                for xx in range(S):
                    px[x * S + xx + (S // 2 if y & 1 else 0), y * S + yy] = colour
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    props_colours = {FENCE: (128, 92, 63), STONEWALL: (182, 181, 177), HEDGE: (22, 61, 39),
                     SHEAVES: (255, 222, 115), SCARECROW: (54, 33, 57), HAYSTACK: (239, 162, 68)}
    for ident, positions in props.items():
        for x, y, rot in positions:
            px0, py0 = x * S + (S if y & 1 else S // 2), y * S + S // 2
            if ident in (FENCE, STONEWALL, HEDGE):
                dx, dy = (0, S) if rot else (S, 0)
                draw.line((px0 - dx, py0 - dy, px0 + dx, py0 + dy), fill=props_colours[ident], width=3)
            else:
                draw.ellipse((px0 - 2, py0 - 2, px0 + 2, py0 + 2), fill=props_colours[ident])
    for d in f.decorations:
        if d['id'] in ('floor-connector', 'dungeon-exit'):
            for yy in range(-S, 2 * S):
                for xx in range(-S, 2 * S):
                    px[min(img.size[0] - 1, max(0, d['x'] * S + xx)), min(img.size[1] - 1, max(0, d['y'] * S + yy))] = (255, 60, 60)
    img.save(sys.argv[sys.argv.index('--picture') + 1])
if '--dry' in sys.argv:
    if '--show' in sys.argv:
        f.show()
    if waiting:
        print('NOT IN THE CATALOGUE YET (the map is written only with them):', ', '.join(waiting))
elif waiting:
    raise SystemExit('a Farmlands without its crops is not written: build and register ' + ', '.join(waiting) +
                     ' (create_farmfields_kit_v01.py, register_farmfields_kit_v01.py)')
else:
    draft = {k: v for k, v in old.items() if k != 'squareTiles'}
    texts = dict(title='Farmlands: Campos do Norte', place='Campos cultivados e pequenas casas',
                 briefing='A estrada segue para o norte entre os trigais: a ferraria de Duarte, a botica de Lia e o armazém dos campos.',
                 objective='Siga a estrada e visite as casas.') if HALF == 'north' else {}
    f.write(draft, seen, tileVariants=variants, terrainElevations=levels, locationId='farm', baseTile='plains',
            environment='outdoor', roofedRooms=True, win=old.get('win', 'rout'), hub=old.get('hub', False), explore=old.get('explore', True), **texts)
