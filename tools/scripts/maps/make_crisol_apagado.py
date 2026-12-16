"""O Crisol Apagado: the underground forge-cathedral of the user's own description (2026-12-11: "Uma forja-catedral subterrânea
tomada por cinzas, construída ao redor de um grande fosso de escória ... pontes de ferro estreitas, desníveis bruscos entre o
anel superior e o fundo do fosso, e emboscadas vindas das bocas de forno").

  python -I tools/scripts/maps/make_crisol_apagado.py [--dry] [--picture <png prefix>]   (--picture: without -I, Pillow)

South to north, his five areas: the Pátio das Cinzas (level 0), the Fosso de Escória (level -1) with its two furnace mouths behind
iron gates, the Passarela Oeste (level 2, two hexagons wide, a low parapet on the pit's side), the Passarela Leste (level 2,
fallen in the middle: a rubble ramp down to the pit, iron steps up on the far side, the locked armoury off its south half) and
the Bigorna do Crisol (level 2, an octagon, low grates round it, the central stairs up from the pit).

How the heights are held (the game has no cliff rule: a unit walks between any two neighbour hexagons, whatever their heights;
every 3D object blocks the way and only walls and pillars stop shots; an archer on higher ground shoots over what stands lower):
two neighbour hexagons a unit can stand on never differ by more than half a level. Stairs and ramps are rows of half levels;
everywhere else a 3D piece stands on the upper edge (the parapets, the low grates, the rim's stones). The check below refuses
the map otherwise.

Built only with 3D pieces the game already has (only the characters are 2D). What the game has no piece or rule for yet is in
docs/CRISOL_APAGADO_ARTIST_NOTES.md. Writes the next serial of the id (never an overwrite).
"""
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import Floor, base_draft, cells_of  # noqa: E402

ID, COLS, ROWS = 'crisol-apagado', 52, 53
LEVEL = 12
PARTY = [('Kael', 'kaelFinal'), ('Neera', 'neera'), ('Voss', 'voss'), ('Salazar', 'salazar')]
PARTY_AT, EXIT_AT = [(23, 47), (24, 47), (25, 47), (26, 47)], (24, 49)

WALL, LOCKED = 'dungeon-3d-thick-basalt', 'door-3d-iron'
GATE = 'ember-polyhaven-large-iron-gate'  # three hexagons in a row; shut, and it opens for whoever comes near (the stage's model gate)
GRATE, CHAINS, STONES, MASONRY, RUBBLE = 'ember-interior-fireplace-grate', 'ember-dungeon-chains', 'ember-deepashen-low-stones', 'ember-flooded-ruins-fallen-masonry', 'ember-city-rubble'
PILLAR, EMBER, FORGE = 'ember-deepashen-sanctuary-pillar-stone-v01', 'ember-deepashen-ember-stone', 'ember-fire-v02-forge'
ANVIL, CRUCIBLE, TOOLS, CAGE = 'ember-farmhouse-anvil', 'ember-interior-cauldron', 'ember-farmhouse-tool-rack', 'ember-dungeon-iron-cage'
RACK, ARMS, CHEST, EXIT = 'ember-treasure-weapon-rack-v02', 'ember-watchtower-arms-rack-v02', 'ember-treasure-iron-banded-chest', 'dungeon-exit-single'

PIT, YARD, HIGH = -1.0, 0.0, 2.0
MIRROR = lambda x: 49 - x  # the hall's west half seen in its east half (the Bigorna's axis runs between columns 24 and 25)

# --- the plan -----------------------------------------------------------------------------------------------------------------
ANVIL_ROWS = {4: (21, 28), 5: (20, 29), 6: (19, 30), 7: (18, 31), 8: (18, 31), 9: (18, 31), 10: (18, 31), 11: (18, 31), 12: (18, 31),
              13: (19, 30), 14: (20, 29)}
STAIRS = {15: 1.5, 16: 1.0, 17: 0.5, 18: 0.0, 19: -0.5}  # the central stairs, columns 24 and 25, from the Bigorna down to the pit
WEST_STRIP = {35: 0.0, 34: 0.5, 33: 1.0, 32: 1.5, **{y: HIGH for y in range(11, 32)}}  # columns 5 and 6: the rim, the stairs, the deck
EAST_STRIP = {35: 0.0, 34: 0.5, 33: 1.0, 32: 1.5, 31: HIGH, 30: HIGH, 29: HIGH, 28: HIGH,  # the rim, the stairs, the south deck
              27: 1.5, 26: 1.0, 25: 0.5, 24: 0.0, 23: -0.5,  # the rubble ramp down
              22: PIT, 21: PIT, 20: PIT,  # where the bridge fell: the pit's floor
              19: -0.5, 18: 0.0, 17: 0.5, 16: 1.0, 15: 1.5,  # the iron steps up
              14: HIGH, 13: HIGH, 12: HIGH, 11: HIGH}  # the north deck
EAST_OPEN = (20, 21, 22)  # the rows where the fallen bridge has no parapet: the way between it and the pit
RAMP = [(x, 36) for x in range(22, 28)]  # the way down from the courtyard's rim into the pit, half a level
FURNACES = [13, 36]  # each mouth's middle column: the gate on row 36, the chamber on rows 37 to 39, walls round it
ARMOURY, ARMOURY_DOOR = (46, 28, 49, 32), (45, 30)

COLUMNS = [(12, 42), (18, 42), (31, 42), (37, 42), (12, 46), (18, 46), (31, 46), (37, 46)]  # the courtyard's basalt columns
YARD_PROPS = [(STONES, 8, 41), (STONES, 9, 45), (STONES, 41, 43), (STONES, 40, 47), (STONES, 15, 48), (STONES, 34, 48),
              (MASONRY, 16, 44), (MASONRY, 31, 40), (ANVIL, 34, 44)]
EMBERS = [(12, 18), (20, 16), (29, 16), (36, 17), (10, 24), (18, 22), (24, 24), (30, 21), (38, 25), (15, 28), (27, 27), (22, 31),
          (34, 30), (17, 33), (31, 33)]  # the cracks with live coal in the pit's floor: the hall's amber light
PIT_PROPS = [(MASONRY, 14, 22), (MASONRY, 33, 23), (MASONRY, 21, 27), (MASONRY, 28, 20), (MASONRY, 19, 30), (MASONRY, 30, 29),
             (RUBBLE, 39, 21), (STONES, 9, 31), (STONES, 40, 32), (STONES, 25, 33),
             (CHAINS, 11, 35), (CHAINS, 15, 35), (CHAINS, 34, 35), (CHAINS, 38, 35)]  # the chains beside each furnace mouth
EAST_COVER = [(CAGE, 44, 30), (MASONRY, 43, 28), (MASONRY, 44, 26), (MASONRY, 43, 24), (MASONRY, 44, 21), (CHAINS, 44, 16), (MASONRY, 43, 13)]
ANVIL_PROPS = [(CRUCIBLE, 24, 9), (ANVIL, 22, 8), (ANVIL, 27, 10), (ANVIL, 21, 11), (TOOLS, 22, 5), (CHAINS, 28, 6)]  # the chains: the crane's lever
ARMOURY_PROPS = [(RACK, 47, 28), (RACK, 49, 28), (ARMS, 46, 32), (ARMS, 48, 32)]
ARMOURY_CHEST = (49, 30, 'better')

ENEMIES = [  # (name, class, x, y, level above the map's)
    # the opening: a light skirmish on the courtyard's north side
    ('Morto em Brasa', 'emberedZombie', 19, 38, 0), ('Morto em Brasa', 'emberedZombie', 30, 38, 0), ('Rastreador de Cinzas', 'ashesCrawler', 24, 38, 0),
    # the middle: the Passarela Oeste held from above, the pit's floor held on foot
    ('Cultista da Forja', 'blackCultist', 5, 24, 0), ('Cultista da Forja', 'blackCultist', 6, 18, 0), ('Bruxa de Fogo', 'witch', 6, 28, 0),
    ('Vanguarda de Brasa', 'emberedVanguard', 20, 24, 0), ('Vanguarda de Brasa', 'emberedVanguard', 29, 24, 0), ('Penitente Acorrentado', 'chainBoundPenitent', 24, 22, 0),
    # the climax: the Bigorna
    ('Guardião do Crisol', 'emberedVanguard', 25, 8, 1), ('Vanguarda de Brasa', 'emberedVanguard', 21, 9, 0), ('Vanguarda de Brasa', 'emberedVanguard', 28, 9, 0),
    ('Bruxa de Fogo', 'witch', 24, 6, 0), ('Penitente Acorrentado', 'chainBoundPenitent', 25, 12, 0),
    # the reinforcements: shut inside the two furnace mouths, two rows behind the gate (the gate opens for anyone within a hexagon
    # of it: an enemy standing right behind it would hold it open from the first moment)
    ('Morto em Brasa', 'emberedZombie', 12, 38, 0), ('Penitente Acorrentado', 'chainBoundPenitent', 13, 38, 0), ('Morto em Brasa', 'emberedZombie', 14, 38, 0),
    ('Morto em Brasa', 'emberedZombie', 35, 38, 0), ('Penitente Acorrentado', 'chainBoundPenitent', 36, 38, 0), ('Morto em Brasa', 'emberedZombie', 37, 38, 0),
]
TWO_HEXAGONS = {'ashesCrawler'}  # a body of two: its own hexagon and the one east of it


def neighbours(x, y):
    odd = y & 1
    for dx, dy in ((1, 0), (-1, 0), (odd, -1), (odd - 1, -1), (odd, 1), (odd - 1, 1)):
        if 0 <= x + dx < COLS and 0 <= y + dy < ROWS:
            yield x + dx, y + dy


def plan():
    """Every floor hexagon: its level, its ground, and the part of the hall it belongs to; the parapets' hexagons."""
    level, tile, part, parapet = {}, {}, {}, {}

    def lay(cell, lv, ground, name):
        level[cell], tile[cell], part[cell] = lv, ground, name

    # the Pátio das Cinzas: a firm slab trail up the middle, loose ash beside it, deep ash dunes along the two edges
    for y in range(40, 50):
        for x in range(7, 43):
            if y > 47 and (x < 9 or x > 40):
                continue
            wave = (y * 7) % 3
            ground = 'nave' if 21 <= x <= 28 else 'woods' if x <= 10 + wave or x >= 39 - wave else 'plains'
            lay((x, y), YARD, ground, 'yard')
    # the rim between the courtyard and the pit (the upper ring's south side)
    for y in range(36, 40):
        for x in range(5, 45):
            lay((x, y), YARD, 'nave', 'rim')
    for cell in RAMP:
        lay(cell, -0.5, 'nave', 'ramp')
    # the Fosso de Escória
    for y in range(14, 36):
        for x in range(8, 42):
            lay((x, y), PIT, 'plains', 'pit')
    for y in EAST_OPEN:
        lay((42, y), PIT, 'plains', 'pit')
    # the two walkways: the strip along each side wall, then east / west along rows 11 and 12 to the Bigorna
    for y, lv in WEST_STRIP.items():
        for x in (5, 6):
            lay((x, y), lv, 'nave', 'rim' if y == 35 else 'west')
        parapet[(7, y)] = lv
    for y, lv in EAST_STRIP.items():
        for x in (43, 44):
            lay((x, y), lv, 'plains' if lv == PIT else 'nave', 'rim' if y == 35 else 'pit' if lv == PIT else 'east')
        if y not in EAST_OPEN:
            parapet[(42, y)] = lv
    for y in (11, 12):
        for x in range(7, 18):
            lay((x, y), HIGH, 'nave', 'west')
            lay((MIRROR(x), y), HIGH, 'nave', 'east')
    for x in range(7, 19):
        parapet[(x, 13)] = HIGH
        parapet[(MIRROR(x), 13)] = HIGH
    for cell in ((7, 11), (7, 12), (42, 11), (42, 12)):
        parapet.pop(cell, None)  # the corner where the strip turns: deck, not parapet
    # the Bigorna do Crisol
    for y, (x0, x1) in ANVIL_ROWS.items():
        for x in range(x0, x1 + 1):
            lay((x, y), HIGH, 'nave', 'anvil')
    # the central stairs, a balustrade down each side
    for y, lv in STAIRS.items():
        for x in (24, 25):
            lay((x, y), lv, 'nave', 'stairs')
        parapet[(23, y)] = lv
        if y < 19:
            parapet[(26, y)] = lv
    # the furnace mouths: the gate's three hexagons and the chamber behind, at the pit's level, walled into the rim
    not_floor = set()
    for mx in FURNACES:
        for y in (36, 37, 38, 39):
            for x in (mx - 1, mx, mx + 1):
                lay((x, y), PIT, 'nave', 'gate' if y == 36 else 'furnace')
            not_floor |= {(mx - 2, y), (mx + 2, y)}
        not_floor |= {(x, 40) for x in range(mx - 2, mx + 3)}
    # the armoury off the Passarela Leste
    x0, y0, x1, y1 = ARMOURY
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            lay((x, y), HIGH, 'nave', 'armoury')
    for cell, lv in parapet.items():
        lay(cell, lv, 'plains' if lv == PIT else 'nave', 'parapet')
    for cell in not_floor:
        level.pop(cell, None), tile.pop(cell, None), part.pop(cell, None)
    return level, tile, part, set(parapet)


def build(dry_run, picture):
    level, tile, part, parapet = plan()
    floor = set(level)
    f = Floor(ID, COLS, ROWS, base_tile='void')
    for cell in floor:
        f.put(*cell, tile[cell])
    walls = {(c, r) for r in range(ROWS) for c in range(COLS) if (c, r) not in floor and (c, r) != ARMOURY_DOOR
             and any(nb in floor for nb in neighbours(c, r))}
    solid = walls | {ARMOURY_DOOR}
    for (x, y) in sorted(walls):
        f.put(x, y, 'nave')  # floor under the walls
        f.decorations.append({'id': WALL, 'x': x, 'y': y, 'blocksPath': True,
                              'wallOrientation': 'horizontal' if (x - 1, y) in solid or (x + 1, y) in solid else 'vertical'})
        f.owner[(x, y)] = WALL
    f.put(*ARMOURY_DOOR, 'nave')
    f.decorations.append({'id': LOCKED, 'x': ARMOURY_DOOR[0], 'y': ARMOURY_DOOR[1], 'rot': 1})
    f.owner[ARMOURY_DOOR] = LOCKED

    blocking = set()  # the hexagons a 3D object stands on (every 3D object blocks the way)

    def put(ident, x, y, **extra):
        for c in cells_of(ident, x, y):
            if c not in floor:
                raise SystemExit(f'{ID}: {ident} at {x},{y} is not on the floor at {c}')
        f.place(ident, x, y, blocksPath=True, **extra)
        blocking.update(cells_of(ident, x, y))

    # the parapets and balustrades: a low iron grate on every hexagon, chains every fourth (the walkway hangs from them)
    for i, (x, y) in enumerate(sorted(parapet)):
        put(CHAINS if i % 4 == 3 else GRATE, x, y)
    # the furnace mouths: the gate across each, the fire at the back of the chamber
    for mx in FURNACES:
        f.place(GATE, mx, 36, rot=0)
        put(FORGE, mx, 39)
    for (x, y) in COLUMNS:
        put(PILLAR, x, y)
    for group in (YARD_PROPS, PIT_PROPS, EAST_COVER, ANVIL_PROPS, ARMOURY_PROPS):
        for ident, x, y in group:
            put(ident, x, y)
    for (x, y) in EMBERS:
        put(EMBER, x, y)
    f.place(CHEST, ARMOURY_CHEST[0], ARMOURY_CHEST[1], chestTier=ARMOURY_CHEST[2])
    blocking.add(ARMOURY_CHEST[:2])
    f.place(EXIT, *EXIT_AT)

    bodies = set()
    for name, cls, x, y, plus in ENEMIES:
        for c in ([(x, y), (x + 1, y)] if cls in TWO_HEXAGONS else [(x, y)]):
            if c not in floor or c in blocking or c in bodies:
                raise SystemExit(f'{ID}: {name} at {x},{y} has no free floor at {c}')
            bodies.add(c)
        f.person(name, cls, x, y, level=LEVEL + plus, enemy=True)
    for (name, cls), (x, y) in zip(PARTY, PARTY_AT):
        f.person(name, cls, x, y, level=LEVEL, player=True)

    # the edges that would let a unit walk off a height: a rim or Bigorna hexagon above a lower one gets a low piece on it
    gates = {c for mx in FURNACES for c in cells_of(GATE, mx, 36)}
    standable = lambda c: c in floor and c not in blocking
    edge_pieces = {'rim': [GRATE, STONES, GRATE, MASONRY], 'anvil': [GRATE, GRATE, CHAINS]}
    added = 0
    for cell in sorted(floor):
        if not standable(cell) or part[cell] not in edge_pieces or cell in f.people or cell in gates:
            continue
        if any(standable(nb) and level[cell] - level[nb] > 0.5 for nb in neighbours(*cell)):
            kinds = edge_pieces[part[cell]]
            put(kinds[added % len(kinds)], *cell)
            added += 1

    # the checks
    leaks = [(c, nb) for c in sorted(floor) if standable(c) for nb in neighbours(*c) if standable(nb) and level[c] - level[nb] > 0.5]
    if leaks:
        raise SystemExit(f'{ID}: a unit could walk off a height at {leaks[:12]} ({len(leaks)} pairs)')

    def reach(unlock):
        seen, todo = {PARTY_AT[0]}, deque([PARTY_AT[0]])
        while todo:
            for nb in neighbours(*todo.popleft()):
                if nb not in seen and standable(nb) or (unlock and nb == ARMOURY_DOOR and nb not in seen):
                    seen.add(nb)
                    todo.append(nb)
        return seen

    opened, shut = reach(True), reach(False)
    beside = lambda cell, seen: cell in seen or any(nb in seen for nb in neighbours(*cell))
    for name, cls, x, y, _ in ENEMIES:
        if (x, y) not in opened:
            raise SystemExit(f'{ID}: {name} at {x},{y} cannot be reached')
    for cell in [EXIT_AT, ARMOURY_DOOR, ARMOURY_CHEST[:2], (28, 6)]:
        if not beside(cell, opened):
            raise SystemExit(f'{ID}: {cell} cannot be reached')
    if any(c in shut for c in floor if part[c] == 'armoury'):
        raise SystemExit(f'{ID}: the armoury is open without its door')
    for p in PARTY_AT:
        if p not in shut:
            raise SystemExit(f'{ID}: the party hexagon {p} is cut off')
    unreached = sorted(c for c in floor if standable(c) and c not in opened)
    if unreached:
        raise SystemExit(f'{ID}: floor nobody can reach: {unreached}')
    # no enemy stands within a hexagon of a furnace gate (it would be open before the fight)
    for name, cls, x, y, _ in ENEMIES:
        if any(abs(x - gx) <= 1 and abs(y - gy) <= 1 for (gx, gy) in gates):
            raise SystemExit(f'{ID}: {name} at {x},{y} holds a furnace gate open')
    print(f'{ID}: {len(floor)} floor, {len(walls)} walls, {len(f.decorations)} pieces ({added} put on the edges), {len(f.enemies)} enemies, '
          f'reachable {len(shut)} (door shut) / {len(opened)} (open)')

    if picture:
        draw(level, part, walls, f, picture)
    if dry_run:
        show(level, part, walls, f)
        return
    n = COLS * ROWS
    elevations = [0.0] * n
    for (x, y), lv in level.items():
        elevations[y * COLS + x] = lv
    for (x, y) in solid:  # a wall stands on the highest floor it touches
        elevations[y * COLS + x] = max(level[nb] for nb in neighbours(x, y) if nb in floor)
    base = base_draft('cemetery-ground-deep-crypt-4004')
    for k in ('decorations', 'enemySpawns', 'playerSpawns', 'neutralSpawns', 'waterLevels', 'waterVersion', 'groundImage'):
        base.pop(k, None)
    f.write(base, shut, title='O Crisol Apagado', place='O Crisol Apagado',
            briefing='Uma forja-catedral subterrânea tomada por cinzas, erguida em volta de um grande fosso de escória. Pontes de ferro '
                     'estreitas cruzam o alto; no fundo, só as rachaduras de brasa e as bocas de forno ainda dão luz.',
            objective='Atravesse o fosso ou as passarelas e tome a Bigorna do Crisol.',
            index=13, win='rout', hub=False, explore=False, fog=True, environment='indoor', timeOfDay='darkNight',
            sunIntensity=0.05, ambientIntensity=0.2, wispIntensity=0.12, wispSpeed=0.3, wispColor=0xFF9A3C,
            locationId='', baseTile='nave', baseVariant=0, emberTiles='deep-ashen-v01', terrainElevations=elevations)


MARKS = {WALL: '#', LOCKED: 'K', GATE: 'G', GRATE: '=', CHAINS: 'c', STONES: ',', MASONRY: 'm', RUBBLE: 'r', PILLAR: 'O', EMBER: '*', FORGE: 'F',
         ANVIL: 'a', CRUCIBLE: 'U', TOOLS: 't', CAGE: 'j', RACK: 'w', ARMS: 'w', CHEST: '$', EXIT: '<'}


def show(level, part, walls, f):
    g = [[' '] * COLS for _ in range(ROWS)]
    for (x, y), lv in level.items():
        g[y][x] = {-1.0: '_', -0.5: '-', 0.0: '.', 0.5: '1', 1.0: '2', 1.5: '3', 2.0: ':'}[lv]
    for d in f.decorations:
        for (x, y) in cells_of(d['id'], d['x'], d['y']):
            g[y][x] = MARKS.get(d['id'], '?')
    for (x, y), who in f.people.items():
        g[y][x] = 'P' if who in ('Kael', 'Neera', 'Voss', 'Salazar') else 'e'
    print('    ' + ''.join(f'{(c // 10) % 10} ' for c in range(COLS)))
    print('    ' + ''.join(f'{c % 10} ' for c in range(COLS)))
    for y in range(ROWS):
        print(f'{y:3d} ' + (' ' if y & 1 else '') + ' '.join(g[y]))


def draw(level, part, walls, f, prefix):
    """The plan seen from above, on black (never grey): the brighter the floor, the higher."""
    from PIL import Image, ImageDraw
    import math
    s = 16
    dx, dy = math.sqrt(3) * s, 1.5 * s
    im = Image.new('RGB', (int(dx * (COLS + 1.5)), int(dy * (ROWS + 1.5))), (0, 0, 0))
    dr = ImageDraw.Draw(im)
    centre = lambda c, r: (dx * (c + 0.5 * (r & 1) + 1), dy * (r + 1))

    def hexagon(c, r, colour, k=1.0):
        cx, cy = centre(c, r)
        dr.polygon([(cx + k * s * math.cos(math.radians(60 * i - 30)), cy + k * s * math.sin(math.radians(60 * i - 30))) for i in range(6)],
                   fill=colour, outline=(0, 0, 0))
    for (c, r), lv in level.items():
        t = (lv + 1.0) / 3.0
        ash = part[(c, r)] == 'yard'
        hexagon(c, r, (int(70 + 150 * t), int(52 + 130 * t), int(40 + (120 if ash else 90) * t)))
    colours = {WALL: (40, 60, 110), LOCKED: (230, 190, 40), GATE: (250, 120, 30), GRATE: (120, 200, 220), CHAINS: (60, 220, 240), STONES: (110, 110, 90),
               MASONRY: (200, 90, 60), RUBBLE: (200, 90, 60), PILLAR: (245, 245, 250), EMBER: (255, 160, 20), FORGE: (255, 60, 20), ANVIL: (190, 190, 255),
               CRUCIBLE: (255, 255, 120), TOOLS: (160, 120, 200), CAGE: (160, 120, 200), RACK: (160, 120, 200), ARMS: (160, 120, 200), CHEST: (250, 220, 60),
               EXIT: (70, 220, 90)}
    for d in f.decorations:
        for (c, r) in cells_of(d['id'], d['x'], d['y']):
            hexagon(c, r, colours.get(d['id'], (255, 0, 255)), 1.0 if d['id'] in (WALL, LOCKED) else 0.6)
    for (c, r), who in f.people.items():
        cx, cy = centre(c, r)
        dr.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(60, 120, 255) if who in ('Kael', 'Neera', 'Voss', 'Salazar') else (230, 30, 30))
    out = f'{prefix}-{ID}.png'
    im.save(out)
    print('picture', out)


if __name__ == '__main__':
    args = sys.argv[1:]
    build('--dry' in args, args[args.index('--picture') + 1] if '--picture' in args else None)
