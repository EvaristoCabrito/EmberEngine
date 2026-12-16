"""Hablock, the Interlude's city, 25 years before it became the Ruins (docs/INTERLUDE.md § Step 3): the walled city the historical
party (Isolde, Salazar Jovem, Selene) walks, and the same city as the chapter's fight.

The user, 2026-12-11, of the first cut (60 x 45, the base tile everywhere, the houses as photographs standing up): "you should improve
on those first two hablock maps"; "add proper tiles and expand the city with actuall walls and not 2D houses".

  python -I tools/scripts/maps/make_interlude_city.py [--dry] [--fight-only]

Writes (never overwrites: the next serial of each id; the game plays the highest):
  content/maps/ember/interlude-city<NNN>.json          104 x 78, free roam: the three at the south gate, the townsfolk about, no foes;
                                                      the passage inside the north gate leads to the fight
  content/maps/ember/interlude-placeholder<NNN>.json   the same city as a rout mission: the party inside the north gate, the enemies
                                                      holding the avenue, the plaza and the temple's forecourt
  content/interlude/city-plan.json                     the geography (walls, gates, streets, plaza, districts, landmarks): the
                                                      present-day Ruins are laid over the same plan later
  build/hablock-city/planta.png                        the plan seen from above, on black (a check, not game art)

The city (odd-r hexes, x = column, y = row):
  wall      the muralha (the Monastery kit's rampart: open air, so the city inside it stays under the sky) on columns 2 / 101 and rows
            2 / 75, a torch every nine hexes, two four-hex gates on the avenue: south (the party's entry) and north (the passage out)
  streets   cobbles: the ring road inside the wall, the N-S avenue (cols 49-54), the E-W avenue (rows 37-41), the side streets
            (cols 25-27 / 76-78, rows 20-22 / 56-58)
  plaza     worn flagstones where the avenues cross (cols 42-61, rows 30-48): the saint's statue, benches, lamps, four trees
  NW        the market: the forge, the tavern, the shops and storehouses (the Inn's wall kit), the market square with its stalls
  NE        the noble quarter (the Watchtower's stone kit): the Salazar family's house facing its garden, the fine houses on grass,
            the north gate's guardhouse
  SW        the poor quarter (the Farmlands' plaster kit): small houses packed close on packed earth, the south gate's guardhouse
  SE        the temple (the Monastery kit): the nave with its pillars, pews, altar and sacristy behind a four-hex gate and a paved
            forecourt; the priests' houses beside it
Every house is built: walls, windows, a door that opens, a wall torch, its floor and its furniture, and the game roofs it
(roofedRooms: lit through its windows). ONLY 3D PIECES: a piece the catalogue does not mark 3D stops the script (the user: only the
characters are 2D). Ground: the set hablock-city-v01 (engine/world/GroundAssets.h) = cobbles on "nave", flagstones on "ruins", packed
earth on "plains"; planks (nave 91) in the timber houses, grass (plains 73) in the gardens and outside the wall.
Nobody of the party's own stands on the map as an NPC; each townsperson has a look of its own (the game shows one NPC per look).
Checks (monastery_lib): no piece on a wall, a person or another piece; every person and every door reachable on foot from the gate.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import CATALOG, MAPS, ROOT, Floor, cells_of, hwall, kit, ring  # noqa: E402

DRY = '--dry' in sys.argv
FIGHT_ONLY = '--fight-only' in sys.argv   # write only the fight's map (the city's own file of this plan already written)
COLS, ROWS = 104, 78
W, E, N, S = 2, 101, 2, 75                       # the muralha
AV_X, AV_Y = (49, 54), (37, 41)                  # the two avenues
SIDE_X, SIDE_Y = ((25, 27), (76, 78)), ((20, 22), (56, 58))
PLAZA = (42, 30, 61, 48)
MARKET_SQUARE = (28, 23, 41, 36)
TEMPLE = (80, 44, 96, 70)
GATE_X = 51                                      # a four-hex gate's own hex: it stands on 50 .. 53
GRASS, PLANKS = 73, 91
rng = random.Random(20261211)

INN = {'WALL': 'ember-arch-inn-wall', 'WINDOW': 'ember-arch-inn-window', 'TORCH': 'ember-arch-inn-sconce',
       'PORTAL': 'ember-arch-inn-doorway', 'DOOR': 'ember-arch-inn-door'}
KITS = {'market': INN, 'noble': kit('watchtower'), 'poor': kit('fazenda'), 'temple': kit('mosteiro')}
for name, k in KITS.items():
    for role in ('WALL', 'WINDOW', 'TORCH', 'PORTAL', 'DOOR'):
        if k[role] not in CATALOG:
            raise SystemExit(f'the {name} kit has no {role} ({k[role]})')
PARTY = set(json.load(open(os.path.join(ROOT, 'content', 'data', 'editor-catalog.json'), encoding='utf-8'))['heroes'])

LAMP, BENCH, STALL, STATUE, TREE = ('ember-city-street-lamp-v02', 'ember-city-bench', 'ember-city-market-stall', 'ember-mosteiro-saint-statue',
                                    'tree-3d-broadleaf')
BARREL, CRATE, SACKS, JARS, OPEN_BARREL, BUCKET, WINE = ('ember-props-barrel-v02', 'ember-props-crate-v02', 'ember-props-sacks-v02',
                                                         'ember-treasure-ceramic-jars', 'ember-treasure-open-barrel',
                                                         'ember-polyhaven-wooden-bucket', 'ember-polyhaven-wine-barrel-01')
BED, HEARTH, RUG, STOOL, CHAIR, SMALL_TABLE, LONG_TABLE, TABLE = ('ember-interior-simple-bed-v02', 'ember-tavern-stone-hearth',
                                                                  'ember-interior-worn-rug', 'ember-interior-stool', 'ember-tavern-chair-v04',
                                                                  'ember-tavern-table-small', 'ember-tavern-table-messhall', 'ember-tavern-table')
PANTRY, DRINKS, CABINET, RACK, CAULDRON, CANDELABRA, JUGS, COUNTER = ('ember-interior-pantry-shelf', 'ember-interior-drink-shelf',
                                                                      'ember-interior-kitchen-cabinet', 'ember-interior-barrel-rack-v02',
                                                                      'ember-interior-cauldron', 'ember-interior-table-candelabra',
                                                                      'ember-tavern-bottles-jugs', 'ember-tavern-counter')
SHOP_COUNTER, FARM_TABLE, LINEN, WASHSTAND, WHEEL, CRADLE = ('ember-farmhouse-shop-counter', 'ember-farmhouse-farm-table', 'ember-farmhouse-linen-chest',
                                                             'ember-farmhouse-washstand', 'ember-farmhouse-spinning-wheel', 'ember-farmhouse-cradle')
ANVIL, TUB, TOOLS, GRINDSTONE, FORGE, SMITHY = ('ember-farmhouse-anvil', 'ember-farmhouse-quench-tub', 'ember-farmhouse-tool-rack',
                                                'ember-farmhouse-grindstone', 'ember-fire-v02-forge', 'ember-fire-v02-smithy')
WEAPONS, SHIELDS, WORKBENCH, CHEST, FINE_CHEST = ('ember-treasure-weapon-rack-v02', 'ember-treasure-shield-stand-v02', 'ember-treasure-workbench-v02',
                                                  'ember-treasure-plain-chest', 'ember-polyhaven-treasure-chest')
GOTHIC_CABINET, BOOKSHELF = 'ember-polyhaven-gothiccabinet-01', 'ember-interior-bookshelf'
PILLAR, PEW, ALTAR, SHRINE, BRAZIER = ('ember-dungeon-pillar-v02', 'ember-mosteiro-pew', 'ember-dungeon-altar', 'ember-fire-v02-candle-shrine',
                                       'ember-fire-v02-brazier-tripod')
SHRUB, NETTLE, DANDELION, PERIWINKLE, HEDGE = ('ember-polyhaven-shrub-sorrel-01-a', 'ember-polyhaven-nettle-plant-medium-a', 'ember-polyhaven-dandelion-01-a',
                                               'ember-polyhaven-periwinkle-plant-01', 'ember-farmfields-hedge-run-solid')


def newest(map_id):
    serial = max(int(n[len(map_id):-5]) for n in os.listdir(MAPS) if n.startswith(map_id) and len(n) == len(map_id) + 8 and n[len(map_id):-5].isdigit())
    return json.load(open(os.path.join(MAPS, f'{map_id}{serial:03}.json'), encoding='utf-8'))['draft']


class City(Floor):
    """A Floor whose houses each wear their own wall kit (kit_at: wall hex -> kit); everything else is the Monastery kit's."""

    def __init__(self):
        super().__init__('interlude-city', COLS, ROWS, 'plains', 'mosteiro')
        self.kit_at = {}
        for k in KITS.values():
            self.arch |= {v for v in k.values() if v in CATALOG}
            self.open_pieces |= {k[r] for r in ('PORTAL', 'DOOR', 'GATE', 'RAMPART_GATE') if r in k and k[r] in CATALOG}

    def lay_walls(self):
        taken = set()
        for piece, x, y in self.openings:
            cells = cells_of(piece, x, y)
            for c in cells:
                if c not in self.walls:
                    raise SystemExit(f'{piece} at {x},{y}: {c} is not on a wall')
                if c in taken:
                    raise SystemExit(f'{piece} at {x},{y}: {c} already holds an opening')
            taken |= set(cells)
            self.decorations.append({'id': piece, 'x': x, 'y': y, 'rot': 0, 'wallOrientation': 'horizontal'})
            for c in cells:
                self.owner[c] = piece
        for c in (self.windows | self.torches) - self.walls:
            raise SystemExit(f'{c} marked as a window / torch is not on a wall')
        for (x, y) in sorted(self.walls - taken):
            k = self.kit_at.get((x, y), self.k)
            if (x, y) in self.ramparts:
                pid = k['RAMPART_TORCH'] if (x, y) in self.torches else k['RAMPART']
            else:
                pid = k['WINDOW'] if (x, y) in self.windows else k['TORCH'] if (x, y) in self.torches else k['WALL']
            vertical = (x, y - 1) in self.walls or (x, y + 1) in self.walls
            horizontal = (x - 1, y) in self.walls or (x + 1, y) in self.walls
            self.decorations.append({'id': pid, 'x': x, 'y': y, 'rot': 0, 'wallOrientation': 'horizontal' if horizontal or not vertical else 'vertical'})
            self.owner[(x, y)] = pid

    def show(self):   # (the plan's picture is drawn below instead of 78 lines of text)
        pass


f = City()
variants = [None] * (COLS * ROWS)
paved = set()      # streets and squares: no house stands on them
reserved = set()   # hexes kept clear: in front of and behind every door, under every person
built = []         # the houses' rectangles


def ground(x0, y0, x1, y1, tile, variant=None):
    for y in range(max(0, y0), min(ROWS - 1, y1) + 1):
        for x in range(max(0, x0), min(COLS - 1, x1) + 1):
            f.put(x, y, tile)
            variants[y * COLS + x] = variant


def pave(x0, y0, x1, y1, tile='nave'):
    ground(x0, y0, x1, y1, tile)
    paved.update((x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))


def prop(ident, x, y, within=None):
    """A 3D piece on free hexes (not a wall, a person's place, a door's way or another piece); False where it does not fit."""
    if not CATALOG[ident].get('model3d'):
        raise SystemExit(f'{ident} is not a 3D piece: only the characters are 2D')
    for c in cells_of(ident, x, y):
        if not (0 <= c[0] < COLS and 0 <= c[1] < ROWS) or c in f.owner or c in f.walls or c in reserved:
            return False
        if within and not (within[0] <= c[0] <= within[2] and within[1] <= c[1] <= within[3]):
            return False
    f.place(ident, x, y)
    return True


# ============================================================================================================ the ground
ground(0, 0, COLS - 1, ROWS - 1, 'plains', GRASS)                 # outside the wall: grass
ground(W, N, E, S, 'plains')                                      # inside: packed earth, until a street, a floor or a garden covers it
pave(W, N, E, N); pave(W, S, E, S); pave(W, N, W, S); pave(E, N, E, S)   # under the muralha
pave(W + 1, N + 1, E - 1, N + 3); pave(W + 1, S - 3, E - 1, S - 1)       # the ring road
pave(W + 1, N + 1, W + 3, S - 1); pave(E - 3, N + 1, E - 1, S - 1)
pave(AV_X[0], 0, AV_X[1], ROWS - 1)                                      # the N-S avenue, out of both gates to the board's edge
pave(W + 1, AV_Y[0], E - 1, AV_Y[1])                                     # the E-W avenue
for x0, x1 in SIDE_X:
    pave(x0, N + 1, x1, S - 1)
pave(W + 1, SIDE_Y[0][0], E - 1, SIDE_Y[0][1])
pave(W + 1, SIDE_Y[1][0], SIDE_X[1][1], SIDE_Y[1][1])                    # (the southern side street ends at the temple's flank)
pave(*PLAZA, tile='ruins')
pave(*MARKET_SQUARE, tile='ruins')
pave(TEMPLE[0] - 1, AV_Y[1] + 1, TEMPLE[2] + 1, TEMPLE[1] - 1, tile='ruins')   # the temple's forecourt

# ============================================================================================================ the muralha
wall_ring = ring(W, N, E, S)
f.walls |= wall_ring
f.ramparts |= wall_ring
for piece_y in (N, S):
    f.opening(f.k['RAMPART_GATE'], GATE_X, piece_y)
gate_cells = {c for y in (N, S) for c in cells_of(f.k['RAMPART_GATE'], GATE_X, y)}
for i, c in enumerate(sorted(wall_ring - gate_cells)):
    if i % 9 == 4 and all(abs(c[0] - g[0]) > 2 or c[1] != g[1] for g in gate_cells):
        f.torches.add(c)


# ============================================================================================================ the houses
class House:
    def __init__(self, kind, x0, y0, w, h, door='S', floor='planks'):
        self.kind, self.k, self.door = kind, KITS[kind], door
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x0 + w - 1, y0 + h - 1
        self.inside = (x0 + 1, y0 + 1, self.x1 - 1, self.y1 - 1)
        cells = ring(x0, y0, self.x1, self.y1)
        f.walls |= cells
        for c in cells:
            f.kit_at[c] = self.k
        if floor == 'planks':
            ground(x0, y0, self.x1, self.y1, 'nave', PLANKS)
        else:
            ground(x0, y0, self.x1, self.y1, 'ruins')
        width = len(cells_of(self.k['DOOR'], 0, 0))
        dy = self.y1 if door == 'S' else y0
        dx = x0 + (w - width) // 2
        f.opening(self.k['DOOR'], dx, dy)
        doorway = {(dx + i, dy) for i in range(width)}
        for x, y in doorway:   # the way through the door: one hex outside, two inside, and their neighbours
            for step in (-1, 1, 2) if door == 'N' else (1, -1, -2):
                reserved.update({(x - 1, y + step), (x, y + step), (x + 1, y + step)})
        near = {(x + d, y) for x, y in doorway for d in (-1, 0, 1)}
        for x in range(x0 + 2, self.x1 - 1):
            for y in (y0, self.y1):
                if (x - x0) % 3 == 2 and (x, y) not in near:
                    f.windows.add((x, y))
        for y in range(y0 + 2, self.y1 - 1):
            if (y - y0) % 3 == 2:
                f.windows |= {(x0, y), (self.x1, y)}
        back = (x0 + w // 2, y0 if door == 'S' else self.y1)   # the torch on the wall across from the door
        back = back if back not in f.windows else (back[0] + 1, back[1])
        f.torches.add(back)
        built.append((x0, y0, self.x1, self.y1))

    def partition(self, y, portal_x):
        """A wall across the house on row y with a doorway in it (two hexes wide in the stone kits)."""
        cells = hwall(y, self.x0 + 1, self.x1 - 1)
        f.walls |= cells
        for c in cells:
            f.kit_at[c] = self.k
        f.opening(self.k['PORTAL'], portal_x, y)
        for x, _ in cells_of(self.k['PORTAL'], portal_x, y):
            reserved.update({(x + d, y + s) for d in (-1, 0, 1) for s in (-1, 1)})

    def put(self, ident, rx, ry):
        """A piece inside: rx from the west wall (negative: from the east wall), ry from the wall across from the door."""
        x = self.inside[0] + rx if rx >= 0 else self.inside[2] + 1 + rx
        y = (self.inside[1] + ry) if self.door == 'S' else (self.inside[3] - ry)
        return prop(ident, x, y, self.inside)

    def fill(self, *pieces):
        for ident, rx, ry in pieces:
            self.put(ident, rx, ry)


def clear(x0, y0, x1, y1):
    if any((x, y) in paved for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)):
        return False
    return all(x1 + 1 < bx0 or bx1 + 1 < x0 or y1 + 1 < by0 or by1 + 1 < y0 for bx0, by0, bx1, by1 in built)


def poor_house(b):
    b.fill((BED, 0, 0), (HEARTH, -2, 0), (SMALL_TABLE, 0, 1), (STOOL, 2, 1), (rng.choice([BARREL, SACKS, CRATE]), -1, 2),
           (rng.choice([WASHSTAND, LINEN, WHEEL, CRADLE]), 0, 2), (CAULDRON, -1, 1))


def shop(b):
    b.fill((PANTRY, 0, 0), (DRINKS, 1, 0), (PANTRY, 2, 0), (RACK, -2, 0), (SHOP_COUNTER, 2, 2), (CRATE, 0, 1), (SACKS, -1, 1), (BARREL, -1, 2),
           (JARS, 0, 2), (rng.choice([CRATE, BARREL, SACKS, JARS]), 0, 3), (rng.choice([CRATE, WINE, OPEN_BARREL]), -1, 3), (CANDELABRA, 4, 0))


def fine_house(b):
    b.fill((BED, 0, 0), (BOOKSHELF, 2, 0), (HEARTH, 3, 0), (GOTHIC_CABINET, -2, 0), (LONG_TABLE, 2, 2), (CHAIR, 1, 1), (CHAIR, 3, 1), (RUG, -3, 1),
           (FINE_CHEST, -1, 2), (WASHSTAND, 0, 2), (CANDELABRA, -1, 1), (LINEN, 0, 3), (JARS, -1, 3))


def priest_house(b):
    b.fill((BED, 0, 0), (BED, 3, 0), (BOOKSHELF, 2, 0), (GOTHIC_CABINET, -2, 0), (FARM_TABLE, 2, 2), (STOOL, 1, 2), (SHRINE, -1, 2), (CHEST, 0, 2),
           (CANDELABRA, -1, 1), (WASHSTAND, 0, 3))


def pack(kind, block, widths, h, gap, furnish, floor='planks'):
    """Two rows of houses in a block: one along its north street (doors north), one along its south street (doors south)."""
    bx0, by0, bx1, by1 = block
    made = 0
    for side in ('N', 'S'):
        x, i = bx0, 0
        while bx1 - x + 1 >= 5:
            w = min(widths[i % len(widths)], bx1 - x + 1)
            y0 = by0 if side == 'N' else by1 - h + 1
            if clear(x, y0, x + w - 1, y0 + h - 1):
                furnish(House(kind, x, y0, w, h, side, floor))
                made, i, x = made + 1, i + 1, x + w + gap
            else:
                x += 1
    return made


BLOCK_X = {'A': (6, 24), 'B': (28, 48), 'C': (55, 75), 'D': (79, 97)}
BLOCK_Y = {1: (6, 19), 2: (23, 36), 3: (42, 55), 4: (59, 71)}


def block(name):
    (x0, x1), (y0, y1) = BLOCK_X[name[0]], BLOCK_Y[int(name[1])]
    return x0, y0, x1, y1


# --- the market (NW): the forge, the tavern, shops and storehouses, the market square
forge = House('market', 6, 6, 10, 7, 'N')
forge.fill((FORGE, 0, 0), (SMITHY, 2, 0), (TOOLS, 4, 0), (GRINDSTONE, -1, 0), (ANVIL, 1, 2), (TUB, 0, 2), (WORKBENCH, -2, 2), (WEAPONS, -1, 3),
           (BARREL, 0, 4), (CRATE, -1, 4))
tavern = House('market', 30, 13, 17, 7, 'S')
tavern.fill((DRINKS, 0, 0), (COUNTER, 1, 1), (DRINKS, 3, 0), (RACK, 5, 0), (WINE, 8, 0), (WINE, 9, 0), (HEARTH, -2, 0), (JUGS, 4, 0),
            (TABLE, 1, 3), (CHAIR, 0, 3), (CHAIR, 3, 3), (TABLE, 5, 3), (CHAIR, 4, 3), (TABLE, 10, 3), (CHAIR, 12, 3), (CHAIR, 9, 3),
            (LONG_TABLE, 11, 1), (STOOL, 9, 1), (STOOL, 13, 1), (CAULDRON, -3, 1), (BARREL, 0, 4), (BARREL, -1, 4))
houses = {'market': 2 + sum(pack('market', block(b), (9, 8, 8), 6, 3, shop) for b in ('A1', 'B1', 'A2', 'B2'))}

# --- the noble quarter (NE): the Salazar family's house and its garden, the north gate's guardhouse, the fine houses on grass
guard_north = House('noble', 55, 6, 8, 7, 'N', floor='stone')
manor = House('noble', 80, 6, 17, 9, 'S', floor='stone')
manor.partition(10, 86)
MANOR_BACK, MANOR_HALL = (81, 7, 95, 9), (81, 11, 95, 13)
for ident, x, y in ((BED, 81, 7), (GOTHIC_CABINET, 84, 7), (BED, 90, 7), (BOOKSHELF, 93, 7), (BOOKSHELF, 94, 7), (CRADLE, 83, 9), (WHEEL, 81, 9),
                    (FINE_CHEST, 95, 9), (WASHSTAND, 92, 9), (RUG, 88, 8)):
    prop(ident, x, y, MANOR_BACK)
for ident, x, y in ((HEARTH, 81, 11), (LONG_TABLE, 85, 12), (CHAIR, 84, 11), (CHAIR, 86, 13), (LONG_TABLE, 92, 12), (CHAIR, 91, 11), (CHAIR, 93, 13),
                    (GOTHIC_CABINET, 94, 11), (CANDELABRA, 83, 13), (WEAPONS, 95, 13), (SHIELDS, 81, 13), (RUG, 88, 12)):
    prop(ident, x, y, MANOR_HALL)
for name in ('C1', 'D1', 'C2', 'D2'):                     # the quarter stands on grass
    x0, y0, x1, y1 = block(name)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if (x, y) not in paved and not any(bx0 <= x <= bx1 and by0 <= y <= by1 for bx0, by0, bx1, by1 in built):
                variants[y * COLS + x] = GRASS
ground(88, 15, 89, 19, 'nave')                             # the stone path from the family's door to the street
houses['noble'] = 2 + sum(pack('noble', block(b), (10, 9), 6, 4, fine_house, floor='stone') for b in ('C1', 'C2', 'D2'))

# --- the temple (SE): the nave, the sacristy behind it, the priests' houses
tx0, ty0, tx1, ty1 = TEMPLE
temple = House('temple', tx0, ty0, tx1 - tx0 + 1, ty1 - ty0 + 1, 'N', floor='stone')
f.openings = [o for o in f.openings if not (o[0] == KITS['temple']['DOOR'] and o[2] == ty0)]   # its door is the kit's four-hex gate
f.opening(KITS['temple']['GATE'], 88, ty0)
f.windows -= set(cells_of(KITS['temple']['GATE'], 88, ty0)) | {(86, ty0), (91, ty0)}
for x in range(86, 92):
    reserved.update({(x, ty0 - 1), (x, ty0 + 1), (x, ty0 + 2)})
temple.partition(64, 88)
NAVE, SACRISTY = (tx0 + 1, ty0 + 1, tx1 - 1, 63), (tx0 + 1, 65, tx1 - 1, ty1 - 1)
for y in (48, 52, 56, 60):
    prop(PILLAR, 84, y, NAVE); prop(PILLAR, 92, y, NAVE)
for y in range(49, 60, 2):
    prop(PEW, 86, y, NAVE); prop(PEW, 90, y, NAVE)
for ident, x, y in ((ALTAR, 88, 62), (SHRINE, 82, 62), (SHRINE, 94, 62), (BRAZIER, 85, 46), (BRAZIER, 92, 46),
                    (SHRINE, 82, 54), (SHRINE, 94, 54)):
    prop(ident, x, y, NAVE)
for ident, x, y in ((GOTHIC_CABINET, 81, 65), (BOOKSHELF, 84, 65), (BOOKSHELF, 85, 65), (BED, 93, 65), (FARM_TABLE, 86, 68), (STOOL, 85, 68), (CHEST, 95, 69),
                    (SHRINE, 81, 69), (CANDELABRA, 92, 68), (WASHSTAND, 95, 67)):
    prop(ident, x, y, SACRISTY)
houses['temple'] = 1 + sum(pack('temple', block(b), (10, 9), 6, 3, priest_house, floor='stone') for b in ('C3', 'C4'))

# --- the poor quarter (SW): the south gate's guardhouse, the small houses packed close
guard_south = House('noble', 41, 65, 8, 7, 'S', floor='stone')
for g in (guard_north, guard_south):
    g.fill((WEAPONS, 0, 0), (SHIELDS, 1, 0), (BED, -2, 0), (BED, -2, 2), (SMALL_TABLE, 1, 2), (STOOL, 0, 2), (CHEST, 0, 4), (BARREL, -1, 4))
houses['poor'] = sum(pack('poor', block(b), (6, 7, 6), 5, 2, poor_house) for b in ('A3', 'B3', 'A4', 'B4'))

# ============================================================================================================ the people
SPAWN = (51, 72)
party_city = [('Isolde', 'conjurer', 51, 72, 1), ('Salazar Jovem', 'crusader', 50, 73, 5), ('Selene', 'conjurer', 53, 72, 1)]
party_fight = [('Isolde', 'conjurer', 51, 7, 1), ('Salazar Jovem', 'crusader', 50, 8, 5), ('Selene', 'conjurer', 53, 7, 1)]
folk = [('Padeira', 'breadLady', 33, 27), ('Mercador', 'travelingMerchant', 37, 31), ('Aldeã', 'villagerF1', 47, 35), ('Mudinho', 'mudinho', 56, 44),
        ('Camponês', 'peasant1', 26, 48), ('Lenhador', 'woodsman', 14, 57), ('Carvoeiro', 'charcoalBurner', 12, 4), ('Bêbado', 'beberrao', 41, 21),
        ('Velha da Sopa', 'soupLady', 36, 57), ('Curandeiro Ancião', 'oldHealer', 88, 60), ('Louca da Vela', 'crazyLady', 84, 42),
        ('Cliente Suspeito', 'shadyPatron', 44, 17), ('Soldado', 'soldier', 48, 73), ('Piqueiro', 'pikeman', 56, 4), ('Capitão', 'captain', 62, 4)]
foes = [('Besteiro', 'baseCrossbowman', 50, 26), ('Besteiro', 'baseCrossbowman', 53, 26), ('Cultista Ancestral', 'cultistV2', 52, 33),
        ('Zumbi', 'zombie', 47, 43), ('Zumbi', 'zombie', 56, 43), ('Cão de guerra', 'wardog2', 70, 39), ('Cultista Ancestral', 'cultistV2', 88, 42)]
PASSAGE = (52, 3)
if len({c for _, c, _, _ in folk}) != len(folk) or len({n for n, _, _, _ in folk}) != len(folk):
    raise SystemExit('two townspeople share a name or a look: the game would show only one of them')
if PARTY & {n for n, _, _, _ in folk}:
    raise SystemExit('somebody of the party stands on the map as an NPC')
reserved.update({(x, y) for _, _, x, y, _ in party_city + party_fight} | {(x, y) for _, _, x, y in folk + foes} | {PASSAGE})

# ============================================================================================================ the streets' dressing
px0, py0, px1, py1 = PLAZA
# (the plaza's saint statue and the other ten were taken out of the game at the user's word, 2026-12-12)
for x, y in ((47, 33), (56, 33), (47, 45), (56, 45), (45, 39), (58, 39)):
    prop(BENCH, x, y)
for x, y in ((px0, py0), (px1, py0), (px0, py1), (px1, py1), (48, 36), (55, 36), (48, 42), (55, 42)):
    prop(LAMP, x, y)
for x, y in ((44, 32), (59, 32), (44, 46), (59, 46)):
    prop(TREE, x, y)
for y in range(8, S - 2, 7):                               # lamps down the avenue's two kerbs
    if not py0 <= y <= py1:
        prop(LAMP, AV_X[0], y); prop(LAMP, AV_X[1], y)
for x in range(8, E - 2, 7):
    if not px0 <= x <= px1:
        prop(LAMP, x, AV_Y[0]); prop(LAMP, x, AV_Y[1])
mx0, my0, mx1, my1 = MARKET_SQUARE
for y in (25, 29, 33):
    for x in (30, 34, 38):
        prop(STALL, x, y)
for _ in range(26):
    prop(rng.choice([BARREL, CRATE, SACKS, JARS, OPEN_BARREL, WINE]), rng.randint(mx0, mx1), rng.randint(my0, my1), MARKET_SQUARE)
for x, y in ((mx0, my0), (mx1, my0), (mx0, my1), (mx1, my1)):
    prop(BRAZIER, x, y)
for x, y in ((86, 43), (91, 43)):                          # the forecourt
    prop(BRAZIER, x, y)
# the Salazar garden: hedges along the street, two trees, benches and flowers either side of the path
for x in range(80, 97):
    if x not in (87, 88, 89, 90):
        prop(HEDGE, x, 19)
for ident, x, y in ((TREE, 83, 17), (TREE, 94, 17), (BENCH, 86, 16), (BENCH, 91, 16)):
    prop(ident, x, y)

YARD = {'market': [BARREL, CRATE, SACKS, JARS, WINE, OPEN_BARREL, BUCKET], 'poor': [BARREL, SACKS, CRATE, OPEN_BARREL, BUCKET, SHRUB, NETTLE, DANDELION, NETTLE],
        'noble': [PERIWINKLE, PERIWINKLE, SHRUB, DANDELION, BENCH, PERIWINKLE], 'temple': [PERIWINKLE, SHRUB, SHRINE, DANDELION, PERIWINKLE]}
DISTRICT = {'A1': 'market', 'B1': 'market', 'A2': 'market', 'B2': 'market', 'C1': 'noble', 'D1': 'noble', 'C2': 'noble', 'D2': 'noble',
            'A3': 'poor', 'B3': 'poor', 'A4': 'poor', 'B4': 'poor', 'C3': 'temple', 'C4': 'temple', 'D3': 'temple', 'D4': 'temple'}
for name, kind in DISTRICT.items():                         # the yards between the houses: never bare
    x0, y0, x1, y1 = block(name)
    free = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
            if (x, y) not in paved and not any(bx0 <= x <= bx1 and by0 <= y <= by1 for bx0, by0, bx1, by1 in built)]
    rng.shuffle(free)
    for x, y in free[:max(4, len(free) // 9)]:
        prop(rng.choice(YARD[kind]), x, y)
for name in ('C1', 'C2', 'D2'):                             # one tree in each fine block's garden
    x0, y0, x1, y1 = block(name)
    spots = [(x, y) for y in range(y0 + 6, y1 - 5) for x in range(x0 + 1, x1) if (x, y) not in paved]
    rng.shuffle(spots)
    next((s for s in spots if prop(TREE, *s)), None)
rim = [(x, y) for y in range(ROWS) for x in range(COLS) if (x < W or x > E or y < N or y > S) and (x, y) not in paved]
rng.shuffle(rim)
for x, y in rim[:len(rim) // 7]:                            # the grass outside the wall
    prop(rng.choice([SHRUB, NETTLE, DANDELION, PERIWINKLE]), x, y)

# ============================================================================================================ the checks and the files
f.lay_walls()
f.place('floor-connector', *PASSAGE, targetMapId='interlude-castelo-hablock', connectorId='HB-CIDADE-NORTE')
for name, class_id, x, y, level in party_city:
    f.person(name, class_id, x, y, level, player=True)
for name, class_id, x, y in folk:
    f.person(name, class_id, x, y, 1)
seen = f.check(SPAWN)
if PASSAGE not in seen:
    raise SystemExit('the passage cannot be reached from the south gate')
for name, _, x, y in foes:   # (before anything is written: a foe on a wall or a piece stops the script)
    if (x, y) in f.owner or (x, y) not in seen:
        raise SystemExit(f'the foe {name} at {x},{y} stands on {f.owner.get((x, y), "a hex nobody reaches")}')
flat = [d for d in f.decorations if d['id'] != 'floor-connector' and not CATALOG[d['id']].get('model3d')]
if flat:
    raise SystemExit(f'pieces that are not 3D: {sorted({d["id"] for d in flat})}')

from collections import Counter  # noqa: E402
count = Counter(d['id'] for d in f.decorations)
walls = sum(n for i, n in count.items() if i in f.arch)
print(f'{COLS} x {ROWS}: {sum(houses.values())} houses {houses}, {walls} wall pieces, {len(f.decorations) - walls} other 3D pieces, '
      f'{len(f.windows)} windows, {len(folk)} townspeople, {len(seen)} hexes reachable from the south gate')

# the plan seen from above, on black
try:
    from PIL import Image, ImageDraw
    C = 9
    img = Image.new('RGB', (COLS * C + C // 2 + 2, ROWS * C + 2), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    KIT_COLOUR = {id(KITS['market']): (190, 120, 60), id(KITS['noble']): (170, 170, 190), id(KITS['poor']): (225, 215, 190), id(KITS['temple']): (150, 150, 150)}
    for y in range(ROWS):
        for x in range(COLS):
            t, v = f.tiles[y * COLS + x], variants[y * COLS + x]
            colour = ((52, 120, 48) if v == GRASS else (120, 78, 42) if v == PLANKS else (86, 88, 94) if t == 'nave' else (150, 146, 136) if t == 'ruins'
                      else (112, 96, 76))
            px, py = x * C + (C // 2 if y & 1 else 0) + 1, y * C + 1
            draw.rectangle([px, py, px + C - 2, py + C - 2], fill=colour)
            i = f.owner.get((x, y))
            if i in f.arch:
                opening = i in f.open_pieces
                window = i in {k['WINDOW'] for k in KITS.values()}
                colour = (255, 220, 0) if opening else (90, 200, 255) if window else KIT_COLOUR.get(id(f.kit_at.get((x, y))), (70, 70, 70))
                draw.rectangle([px, py, px + C - 2, py + C - 2], fill=colour)
            elif i and i != 'floor-connector':
                draw.rectangle([px + 2, py + 2, px + C - 4, py + C - 4], fill=(240, 240, 240) if i != TREE else (0, 70, 0))
            if (x, y) in f.people:
                draw.ellipse([px + 1, py + 1, px + C - 3, py + C - 3], fill=(230, 40, 40))
    os.makedirs(os.path.join(ROOT, 'build', 'hablock-city'), exist_ok=True)
    img.save(os.path.join(ROOT, 'build', 'hablock-city', 'planta.png'))
except ImportError:
    pass

if DRY:
    raise SystemExit(0)


def fields(old, explore):
    return dict(tileVariants=list(variants), locationId=old.get('locationId', 'ruins'), baseTile='plains', environment='outdoor', roofedRooms=True,
                emberTiles='hablock-city-v01', win='rout', hub=False, explore=explore, fog=False, timeOfDay=old.get('timeOfDay', 'day'))


old_city = newest('interlude-city')
if not FIGHT_ONLY:
    f.write(old_city, seen, **fields(old_city, True))

# the fight: the same city, the party inside the north gate, the enemies on the avenue, the plaza and the temple's forecourt
f.id = 'interlude-placeholder'
f.decorations = [d for d in f.decorations if d['id'] != 'floor-connector']
f.people, f.players, f.neutrals, f.enemies = {}, [], [], []
for name, class_id, x, y, level in party_fight:
    f.person(name, class_id, x, y, level, player=True)
reach = f.reach((51, 7), unlock=True)
for name, class_id, x, y in foes:
    if not any(n in reach for n in f.neighbours(x, y)):
        raise SystemExit(f'the party cannot reach {name} at {x},{y}')
    f.person(name, class_id, x, y, 1, enemy=True)
for s in f.enemies:
    s.pop('level', None)   # (the fight's foes take the mission's level, as before)
old_fight = newest('interlude-placeholder')
f.write(old_fight, reach, **fields(old_fight, False))

plan = {
    'format': 'ember-city-plan-1', 'cols': COLS, 'rows': ROWS,
    'walls': {'west': W, 'east': E, 'north': N, 'south': S, 'southGate': sorted(cells_of(f.k['RAMPART_GATE'], GATE_X, S)),
              'northGate': sorted(cells_of(f.k['RAMPART_GATE'], GATE_X, N)), 'passage': list(PASSAGE)},
    'streets': {'ringRoad': {'west': W + 1, 'east': E - 1, 'north': N + 1, 'south': S - 1, 'width': 3}, 'avenueNS': list(AV_X), 'avenueEW': list(AV_Y),
                'sideStreetsCols': [list(s) for s in SIDE_X], 'sideStreetsRows': [list(s) for s in SIDE_Y]},
    'plaza': list(PLAZA),
    'districts': {'market': [6, 6, 48, 36], 'noble': [55, 6, 97, 36], 'poor': [6, 42, 48, 71], 'temple': [55, 42, 97, 71]},
    'landmarks': {'plazaStatue': [51, 34], 'marketSquare': list(MARKET_SQUARE), 'forge': [6, 6, 15, 12], 'tavern': [30, 13, 46, 19],
                  'salazarHouse': [80, 6, 96, 14], 'salazarGarden': [80, 15, 96, 19], 'temple': list(TEMPLE), 'templeForecourt': [79, 42, 97, 43],
                  'guardhouseNorth': [55, 6, 62, 12], 'guardhouseSouth': [41, 65, 48, 71]},
}
json.dump(plan, open(os.path.join(ROOT, 'content', 'interlude', 'city-plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote content/interlude/city-plan.json')
