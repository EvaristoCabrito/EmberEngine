"""O Salão Afundado: the vast sunken gothic hall of the user's own description (2026-12-11: "Vast sunken gothic dungeon hall ...
massive weathered dark grey stone pillars with ribbed arches ... cracked flagstone floor partially flooded with shallow black
reflective water, rusted iron chains and empty hanging cages ... fallen masonry and damp moss along the walls ... faint cold
shafts of pale light leaking through narrow ceiling fractures ... no torches or firelight ... no people, no monsters").

  python -I tools/scripts/maps/make_sunken_hall.py [--dry] [--picture <png prefix>]   (--picture: without -I, Pillow)

One hall, built only with 3D pieces the game already has (only the characters are 2D). No torch, brazier or candle anywhere and
no enemy: his words. The flooded floor is `shallowWater` (walked at 2: content/data/battle-rules.json, engine/world/Board.cpp, in
the game since the Sandbox.exe of 2026-12-11 10:41 PM): shallow water the party wades, the pillars standing in it.
The game has no 3D piece yet for: chains and cages hanging from the vault (the ones here stand on the floor), moss on the
walls (the 3D moss pieces are 2 to 5 cm, invisible: mossy rocks stand in), the ribbed arches between the pillars.
The user, same day: "juntar esse mapa com o sunken ruins que esta em andamento em paralelo" = this hall joins the dungeon another
chat is building ("A Cripta Submersa", map cripta-submersa): this hall is the dungeon's entrance, in The Sunken Ruins (location
`dungeon`); the only way out to the world is here, the way down is the passage in the apse.
Writes the next serial of the id (never an overwrite).
"""
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import Floor, base_draft, cells_of  # noqa: E402

ID, COLS, ROWS = 'salao-afundado', 46, 38
WALL, PIER = 'ember-arch-gothic-wall', 'ember-arch-gothic-pier'
PILLAR, FLOOD_PIER = 'ember-dungeon-pillar', 'ember-flooded-ruins-waterline-pier'
CHAINS, CAGE = 'ember-dungeon-chains', 'ember-dungeon-iron-cage'
RUBBLE, MASONRY, ARCH = 'ember-city-rubble', 'ember-flooded-ruins-fallen-masonry', 'ember-flooded-ruins-broken-arch'
MOSS = ['ember-polyhaven-rock-moss-set-02-rock08', 'ember-polyhaven-rock-moss-set-02-rock12', 'ember-polyhaven-rock-moss-set-02-rock09']
EXIT = 'dungeon-exit-single'
SHALLOW = 'shallowWater'  # drawn as a thin sheet of the ground set's water over a shallow bed; no elevation, no water level
PARTY = [('Kael', 'kaelFinal'), ('Neera', 'neera'), ('Voss', 'voss'), ('Salazar', 'salazar')]
LEVEL = 12

# the hall (x 3..42, y 4..31), the apse at its head (north) and the vestibule at its foot (south) with the way out
HALL, APSE, VESTIBULE = (3, 4, 42, 31), (17, 2, 28, 3), (20, 32, 25, 35)
EXIT_AT, PARTY_AT = (22, 35), [(21, 33), (22, 33), (23, 33), (24, 33)]
# the way down, at the head of the apse: this hall is the dungeon's entrance, A Cripta Submersa lies below (its Vestíbulo Quebrado;
# that map's passage back up is at its hexagon 31,60: tools/scripts/maps/make_cripta_submersa.py, another chat's)
DOWN_AT, DOWN_TO = (22, 2), 'cripta-submersa'
# four rows of pillars down the hall, every fourth row of hexagons (all on even rows: straight lines on the odd-r grid)
PILLARS = [(x, y) for x in (10, 17, 28, 35) for y in (6, 10, 14, 18, 22, 26, 30)]
WALL_PIERS_X, WALL_PIERS_Y = (10, 17, 28, 35), (6, 10, 14, 18, 22, 26, 30)  # the wall's pilasters, in line with the pillars
# the flooded parts: (centre x, centre y, radius x, radius y) in hexagons; the north-east quarter sits lowest
POOLS = [(33.0, 11.0, 7.6, 5.4), (8.0, 22.0, 4.2, 5.2), (22.5, 17.0, 3.6, 2.4)]
PUDDLES = [(14, 8), (15, 8), (26, 27), (27, 27), (26, 28), (38, 24), (38, 25), (12, 29), (13, 29)]
# where the vault has come down (the fractures the pale light leaks through): rubble (2 hexagons) with fallen blocks round it
FALLS = [dict(rubble=(21, 9), blocks=[(20, 8), (23, 10), (22, 8)], arch=(24, 8)),
         dict(rubble=(13, 18), blocks=[(12, 17), (15, 19), (13, 20)], arch=(15, 17)),
         dict(rubble=(31, 25), blocks=[(30, 24), (33, 26), (31, 27)], arch=(33, 24))]
BLOCKS_BY_WALL = [(4, 6), (41, 17), (4, 13), (40, 30), (30, 4), (15, 31), (6, 31), (36, 4)]
FLOOD_PIERS = [(25, 9), (27, 15), (37, 16), (11, 19), (6, 27), (25, 19)]  # broken piers at the water's edge
CHAIN_AT = [(18, 10), (27, 6), (18, 18), (27, 18), (18, 26), (27, 26)]  # beside the nave's pillars
CAGE_AT = [(11, 14), (34, 22), (11, 26), (16, 30), (29, 22)]
MOSS_AT = [(3, 9), (41, 21), (3, 29), (41, 28), (8, 4), (38, 31), (19, 2), (26, 2)]


def neighbours(x, y):
    odd = y & 1
    for dx, dy in ((1, 0), (-1, 0), (odd, -1), (odd - 1, -1), (odd, 1), (odd - 1, 1)):
        if 0 <= x + dx < COLS and 0 <= y + dy < ROWS:
            yield x + dx, y + dy


def plan():
    inside = lambda box, x, y: box[0] <= x <= box[2] and box[1] <= y <= box[3]
    room = {(x, y) for y in range(ROWS) for x in range(COLS) if any(inside(b, x, y) for b in (HALL, APSE, VESTIBULE))}
    dry = set(PILLARS)  # a pillar stands on its own stone, in the water or out of it
    water = set()
    for (cx, cy, rx, ry) in POOLS:
        for (x, y) in room:
            px = x + 0.5 * (y & 1)
            if ((px - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0 and inside(HALL, x, y):
                water.add((x, y))
    water |= set(PUDDLES)
    water -= dry
    return room - water, water


def build(dry_run, picture):
    floor, water = plan()
    f = Floor(ID, COLS, ROWS, base_tile='void')
    for (x, y) in floor:
        f.put(x, y, 'nave')
    for (x, y) in water:
        f.put(x, y, SHALLOW)
    walls = {(c, r) for r in range(ROWS) for c in range(COLS) if (c, r) not in floor and (c, r) not in water
             and any(nb in floor or nb in water for nb in neighbours(c, r))}
    for (x, y) in sorted(walls):
        pier = (y in (HALL[1] - 1, HALL[3] + 1) and x in WALL_PIERS_X) or (x in (HALL[0] - 1, HALL[2] + 1) and y in WALL_PIERS_Y)
        horizontal = (x - 1, y) in walls or (x + 1, y) in walls
        f.decorations.append({'id': PIER if pier else WALL, 'x': x, 'y': y, 'rot': 0, 'blocksPath': True,
                              'wallOrientation': 'horizontal' if horizontal else 'vertical'})
        f.owner[(x, y)] = PIER if pier else WALL

    blocking = set()  # the hexagons a 3D object stands on (every 3D object blocks the way)

    def put(ident, x, y, **extra):
        for c in cells_of(ident, x, y):
            if c not in floor:
                raise SystemExit(f'{ID}: {ident} at {x},{y} is not on the floor at {c}')
        f.place(ident, x, y, blocksPath=True, **extra)
        blocking.update(cells_of(ident, x, y))

    for (x, y) in PILLARS:
        put(PILLAR, x, y)
    for (x, y) in FLOOD_PIERS:
        put(FLOOD_PIER, x, y)
    for fall in FALLS:
        put(RUBBLE, *fall['rubble'])
        for cell in fall['blocks']:
            put(MASONRY, *cell)
        put(ARCH, *fall['arch'])
    for (x, y) in BLOCKS_BY_WALL:
        put(MASONRY, x, y)
    for (x, y) in CHAIN_AT:
        put(CHAINS, x, y)
    for (x, y) in CAGE_AT:
        put(CAGE, x, y)
    for i, (x, y) in enumerate(MOSS_AT):
        put(MOSS[i % len(MOSS)], x, y)
    f.place(EXIT, *EXIT_AT)
    f.place('floor-connector', *DOWN_AT, targetMapId=DOWN_TO, connectorDirection='down')
    for (name, cls), (x, y) in zip(PARTY, PARTY_AT):
        f.person(name, cls, x, y, level=LEVEL, player=True)

    # the checks: every hexagon of the hall, dry or flooded, is reached on foot from the party, and so are the ways out and down
    stop = walls | blocking
    seen, todo = {PARTY_AT[0]}, deque([PARTY_AT[0]])
    while todo:
        for nb in neighbours(*todo.popleft()):
            if nb not in seen and nb not in stop and (nb in floor or nb in water):
                seen.add(nb)
                todo.append(nb)
    for cell, what in ((EXIT_AT, 'way out'), (DOWN_AT, 'way down')):
        if cell not in seen:
            raise SystemExit(f'{ID}: the {what} at {cell} cannot be reached')
    for p in PARTY_AT:
        if p not in seen:
            raise SystemExit(f'{ID}: the party hexagon {p} is cut off')
    unreached = sorted(c for c in floor | water if c not in seen and c not in blocking)
    if unreached:
        raise SystemExit(f'{ID}: floor nobody can reach: {unreached}')
    print(f'{ID}: {len(floor)} floor, {len(water)} water, {len(walls)} walls, {len(f.decorations)} pieces, reachable {len(seen)}')

    if picture:
        draw(floor, water, walls, f, picture)
    if dry_run:
        show(floor, water, walls, f)
        return
    base = base_draft('cemetery-ground-deep-crypt-4004')
    for k in ('decorations', 'enemySpawns', 'playerSpawns', 'neutralSpawns', 'waterLevels', 'waterVersion', 'terrainElevations'):
        base.pop(k, None)
    f.write(base, seen, title='O Salão Afundado', place='Salão gótico afundado',
            briefing='Um salão gótico imenso, afundado sob a terra. Pilares de pedra sustentam arcos que somem na sombra; água negra e '
                     'parada cobre parte do piso rachado. Correntes e jaulas vazias, alvenaria caída, musgo úmido nas paredes. '
                     'Nenhuma tocha: só a luz fria que vaza pelas rachaduras do teto.',
            objective='Atravesse o salão. Na abside, ao norte, desce-se para a Cripta Submersa.', index=13, win='rout', hub=False, explore=True, fog=True, environment='indoor',
            timeOfDay='darkNight', sunIntensity=0.12, ambientIntensity=0.34, locationId='dungeon', baseTile='nave', baseVariant=0,
            emberTiles='cemiterio-ruins-makeover-v01', groundImage='cemiterio-piso-usuario-pedra-juntas-umidas-v01.jpg')


def marks(f):
    return {PILLAR: 'O', FLOOD_PIER: 'o', CHAINS: 'c', CAGE: 'j', RUBBLE: 'r', MASONRY: 'm', ARCH: 'a', EXIT: '<', 'floor-connector': '>', PIER: '+', WALL: '#',
            **{m: 'g' for m in MOSS}}


def show(floor, water, walls, f):
    g = [[' '] * COLS for _ in range(ROWS)]
    for (x, y) in floor: g[y][x] = '.'
    for (x, y) in water: g[y][x] = '~'
    mk = marks(f)
    for d in f.decorations:
        for (x, y) in cells_of(d['id'], d['x'], d['y']):
            g[y][x] = mk.get(d['id'], '?')
    for (x, y) in f.people:
        g[y][x] = 'P'
    print('    ' + ''.join(str((c // 10) % 10) for c in range(COLS)))
    print('    ' + ''.join(str(c % 10) for c in range(COLS)))
    for y in range(ROWS):
        print(f'{y:3d} ' + (' ' if y & 1 else '') + ' '.join(g[y]))


def draw(floor, water, walls, f, prefix):
    """The plan seen from above, on black (never grey)."""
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
    for (c, r) in floor: hexagon(c, r, (150, 140, 128))
    for (c, r) in water: hexagon(c, r, (30, 70, 110))
    colours = {WALL: (70, 52, 40), PIER: (120, 84, 56), PILLAR: (235, 235, 240), FLOOD_PIER: (190, 200, 215), CHAINS: (60, 200, 220), CAGE: (230, 190, 40),
               RUBBLE: (200, 90, 60), MASONRY: (200, 90, 60), ARCH: (240, 130, 90), EXIT: (70, 200, 90), 'floor-connector': (255, 80, 200), **{m: (60, 150, 60) for m in MOSS}}
    for d in f.decorations:
        for (c, r) in cells_of(d['id'], d['x'], d['y']):
            hexagon(c, r, colours.get(d['id'], (255, 0, 255)), 1.0 if d['id'] in (WALL, PIER) else 0.6)
    for (c, r) in f.people:
        cx, cy = centre(c, r)
        dr.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(60, 120, 255))
    out = f'{prefix}-{ID}.png'
    im.save(out)
    print('picture', out)


if __name__ == '__main__':
    args = sys.argv[1:]
    build('--dry' in args, args[args.index('--picture') + 1] if '--picture' in args else None)
