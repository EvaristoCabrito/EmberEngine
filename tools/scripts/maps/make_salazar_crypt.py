"""Cripta de Salazar (Hablock): the four floors of the user's plan (C:\\EmberFiles\\Salazar's Tomb Maps, 2026-12-11; copies in
build/salazar-tomb-ref), built with the 3D pieces the game already has.

  python -I tools/scripts/maps/make_salazar_crypt.py 1|2|3|4|all [--dry] [--picture <png prefix>]   (--picture: without -I, Pillow)

Each floor's hexagons come from the plan's own drawing, read hex by hex by colour (salazar_crypt_plan/floorN.txt: '.' floor,
'~' water, anything else = not floor; the labels printed over the drawing left noise, cleaned below). Walls = every hexagon that
is not floor and touches floor (wall-3d-crypt). Objects, doors, stairs and enemies: the lists below, at the plan's coordinates.
What the game has no piece or rule for yet is in docs/SALAZAR_CRYPT_ARTIST_NOTES.md.
Writes the next serial of each id (never an overwrite).
"""
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import Floor, base_draft, ROOT  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WALL, FRAME, IRON, GATE, SECRET = 'wall-3d-crypt', 'door-3d-frame', 'door-3d-iron', 'door-3d-steel', 'secret-door-3d-hidden'
TORCH, BRAZIER, CANDLE = 'ember-fire-v02-torch-stand', 'Brazier3', 'ember-fire-v02-candle'
PILLAR, SARC, NICHE = 'ember-forgotten-crypt-fractured-pier', 'ember-mausoleum-ancestral-sarcophagus', 'ember-forgotten-crypt-burial-niche'
BONES = ['ember-forgotten-crypt-ossuary-chest', 'ember-cemetery-funeral-ossuary-cabinet', 'ember-mausoleum-stone-urn', 'ember-dungeon-bone-pile']
STATUE, ALTAR, CAGE, CHAINS, RUBBLE = 'ember-mosteiro-saint-statue', 'ember-dungeon-altar', 'ember-dungeon-iron-cage', 'ember-dungeon-chains', 'ember-city-rubble'
CHEST, KEY, TOMB = 'ember-polyhaven-treasure-chest', 'ember-smithsonian-bridge-ward-lock-key', 'ember-deep-vestibule-gable-tomb'
CLOSED = {IRON, GATE, SECRET}  # locks: shut until a Gazua opens them (the game has no key or lever rule yet)
ENEMY = {'M': ('Morto da Família', 'zombie2'), 'S': ('Sombra dos Salazar', 'apparition'), 'E': ('Espectro Sepulcral', 'emberedWraith'),
         'H': ('Horror Menor da Cripta', 'minorHorror'), 'B': ('Birolho das Galerias', 'birolhoLegs2'),
         'C': ('Cultista do Profanador', 'blackCultist'), 'G': ('Guarda Sepulcral', 'skeletonWarrior'), 'O': ('O Profanador', 'necromancer')}
PARTY = [('Kael', 'kaelFinal'), ('Neera', 'neera'), ('Voss', 'voss'), ('Salazar', 'salazar')]

FLOORS = {
    1: dict(
        id='cripta-salazar-1', cols=56, rows=44, level=12, title='Cripta de Salazar — Andar -1: O Ossuário dos Salazar',
        place='O Ossuário dos Salazar',
        briefing='Sob Hablock, a cripta da família Salazar. A luz da superfície ainda entra pelos furos da abóbada; daqui para baixo, só o fogo que você levar.',
        objective='Explore o ossuário. A escada da Capela e o poço descem às Galerias dos Sarcófagos.',
        ambient=0.34, sun=0.12, painting=['cemiterio-cripta2-v02.jpg'], ground=('cemiterio-crypt-makeover-v01', 'cemiterio-piso-usuario-lajes-rachadas-v01.jpg'),
        doors=[(9, 8), (46, 8), (14, 11), (27, 11), (41, 11), (19, 22), (36, 22), (27, 33), (19, 37), (36, 37)],
        closed=[(SECRET, 46, 22)],
        connectors=[(50, 6, 'cripta-salazar-2', 'down', False), (5, 9, 'cripta-salazar-2', 'down', False)], exit=(27, 40),
        free=[(50, 5), (27, 39)],
        lights=[(2, 4), (8, 4), (47, 4), (53, 4), (10, 6), (45, 6), (10, 10), (45, 10), (48, 11), (52, 11), (20, 12), (35, 12), (2, 14), (8, 14),
                (47, 14), (53, 14), (48, 19), (20, 32), (35, 32), (20, 34), (35, 34), (22, 36), (33, 36), (20, 40), (35, 40)],
        bones=[(3, 5), (3, 12), (7, 13), (10, 14), (44, 14), (10, 18), (44, 18), (12, 21), (42, 21), (10, 26), (44, 26), (10, 30), (44, 30),
               (16, 33), (10, 35), (44, 35)],
        sarcophagi=[(49, 12)], chests=[(52, 13, 'base'), (50, 23, 'better')],
        pillars=[(23, 15), (32, 15), (23, 21), (32, 21), (23, 27), (32, 27)], niches=[(24, 39), (31, 39)],
        enemies=[('E', 51, 9), ('M', 5, 12), ('M', 25, 18), ('M', 30, 24), ('M', 27, 29), ('S', 14, 26), ('S', 41, 26)],
        party=[(25, 37), (26, 37), (29, 37), (30, 37)],
        sealed=[(49, 23)],  # the Relicário Oculto, behind the secret door
        not_floor=[(23, 41), (24, 41)],  # the exit's label printed under the Vestíbulo read as floor
    ),
    2: dict(
        id='cripta-salazar-2', cols=64, rows=48, level=12, title='Cripta de Salazar — Andar -2: As Galerias dos Sarcófagos',
        place='As Galerias dos Sarcófagos',
        briefing='Nenhuma luz da superfície chega aqui. Catacumbas a oeste, o grande salão dos sarcófagos a leste, e uma grade fechando a descida.',
        objective='Ache a argola de corrente na Câmara da Corrente e passe pela grade da Cripta dos Guardas.',
        ambient=0.16, sun=0.04, painting=['cemiterio-cripta2-fechada-v01.jpg'], ground=('cemiterio-crypt-makeover-v01', 'cemiterio-piso-usuario-lajes-rachadas-v01.jpg'),
        doors=[(12, 13), (29, 15), (12, 17)], closed=[(GATE, 44, 28)],
        connectors=[(44, 6, 'cripta-salazar-1', 'up', True), (12, 4, 'cripta-salazar-1', 'up', True), (44, 41, 'cripta-salazar-3', 'down', False)],
        free=[(44, 5), (44, 40)],
        lights=[(30, 4), (58, 4), (32, 5), (56, 5), (8, 7), (16, 7), (8, 12), (16, 12), (8, 18), (16, 18), (8, 24), (16, 24), (32, 26), (56, 26),
                (30, 27), (58, 27), (30, 29), (58, 29), (32, 40), (56, 40), (30, 42), (58, 42)],
        bones=[(9, 8)], chests=[(15, 8, 'better')],
        sarcophagi=[(34, 10), (38, 10), (42, 10), (46, 10), (50, 10), (54, 10), (34, 21), (38, 21), (42, 21), (46, 21), (50, 21), (54, 21), (12, 9), (40, 36)],
        pillars=[(36, 15), (40, 15), (48, 15), (52, 15)],
        niches=[(4, 8), (20, 8), (4, 12), (20, 12), (4, 20), (20, 20), (4, 24), (20, 24)],
        cages=[(9, 19), (15, 19), (9, 23), (32, 31), (56, 31)], lever=(12, 23),
        enemies=[('B', 44, 15), ('M', 5, 18), ('H', 19, 21), ('M', 36, 23), ('M', 52, 8), ('M', 12, 27), ('C', 40, 34), ('G', 48, 34), ('G', 44, 37)],
        party=[(10, 4), (14, 4), (10, 5), (14, 5)],
        sealed=[(44, 40)],  # the Cripta dos Guardas, behind the gate
    ),
    3: dict(
        id='cripta-salazar-3', cols=60, rows=46, level=13, title='Cripta de Salazar — Andar -3: A Cisterna dos Ossos',
        place='A Cisterna dos Ossos',
        briefing='Água parada no meio do salão e escuridão em volta. A porta de ferro ao sul só abre para quem tiver a chave guardada na Câmara do Relicário.',
        objective='Pegue a chave na Câmara do Relicário e abra a porta de ferro da Antecâmara do Túmulo.',
        ambient=0.11, sun=0.02, painting=['cemiterio-cripta2-fechada-v01.jpg'], ground=('cemiterio-ruins-makeover-v01', 'cemiterio-piso-usuario-pedra-juntas-umidas-v01.jpg'),
        doors=[(29, 9), (6, 11), (13, 18), (46, 18)], closed=[(SECRET, 23, 4), (IRON, 29, 31)],
        connectors=[(29, 5, 'cripta-salazar-2', 'up', True), (29, 39, 'cripta-salazar-4', 'down', False)], free=[(29, 4), (29, 38)],
        lights=[(24, 3), (35, 3), (24, 8), (35, 8), (15, 11), (44, 11), (3, 12), (12, 12), (47, 12), (56, 12), (49, 22), (52, 22), (3, 24), (12, 24),
                (47, 24), (56, 24), (15, 29), (44, 29), (24, 32), (35, 32), (24, 40), (35, 40)],
        bones=[(10, 13), (4, 14), (4, 18), (4, 22), (10, 23)], chests=[(6, 4, 'better')], key=(53, 18),
        altars=[(55, 13), (50, 14), (55, 23)], statues=[(54, 18), (25, 38), (34, 38)], pillars=[(17, 13), (42, 13), (17, 27), (42, 27)],
        niches=[(25, 34), (34, 34)], rubble=[(36, 28)],
        enemies=[('E', 30, 12), ('H', 17, 20), ('H', 42, 20), ('M', 8, 18), ('G', 51, 16), ('G', 51, 20), ('G', 27, 35), ('G', 32, 35)],
        party=[(27, 6), (28, 6), (31, 6), (32, 6)],
        sealed=[(29, 38)],  # the Antecâmara do Túmulo, behind the iron door (the Passagem Secreta is open from the Ossário: the secret door is its shortcut)
    ),
    4: dict(
        id='cripta-salazar-4', cols=48, rows=40, level=14, title='Cripta de Salazar — Andar -4: O Túmulo dos Salazar',
        place='O Túmulo dos Salazar',
        briefing='O fundo da cripta, no breu. O Profanador ergueu os mortos da família em volta do túmulo do patriarca.',
        objective='Derrote o Profanador e os mortos da família.',
        ambient=0.07, sun=0.0, painting=['cemiterio-cripta2-fechada-v01.jpg'], ground=('cemiterio-crypt-makeover-v01', 'cemiterio-piso-usuario-lajes-rachadas-v01.jpg'),
        doors=[(23, 8), (18, 16), (29, 16), (12, 22), (23, 22), (35, 22)], closed=[],
        connectors=[(23, 5, 'cripta-salazar-3', 'up', True)], free=[(23, 4)],
        lights=[(19, 3), (28, 3), (19, 7), (28, 7), (8, 12), (17, 12), (30, 12), (39, 12), (32, 13), (36, 13), (8, 21), (17, 21), (30, 21), (39, 21),
                (6, 23), (41, 23), (20, 28), (26, 28), (20, 34), (26, 34), (6, 35), (41, 35)],
        bones=[(34, 13)], chests=[(13, 13, 'best')], statues=[(9, 13), (38, 13), (23, 34)],
        niches=[(19, 10), (28, 10), (19, 13), (28, 13), (20, 15), (27, 15), (19, 19), (28, 19)],
        pillars=[(10, 26), (37, 26), (10, 33), (37, 33)], tombs=[(18, 31), (23, 31), (28, 31)],
        enemies=[('M', 21, 14), ('M', 26, 18), ('C', 10, 18), ('C', 37, 18), ('G', 23, 25), ('S', 17, 27), ('S', 29, 27), ('O', 23, 29)],
        party=[(21, 6), (22, 6), (25, 6), (26, 6)], sealed=[],
    ),
}


def neighbours(x, y, cols, rows):
    odd = y & 1
    for dx, dy in ((1, 0), (-1, 0), (odd, -1), (odd - 1, -1), (odd, 1), (odd - 1, 1)):
        if 0 <= x + dx < cols and 0 <= y + dy < rows:
            yield x + dx, y + dy


def read_plan(n, spec):
    """The drawing's grid cleaned: the floor set, the water set."""
    cols, rows = spec['cols'], spec['rows']
    lines = open(os.path.join(HERE, 'salazar_crypt_plan', f'floor{n}.txt'), encoding='utf-8').read().split('\n')
    g = [[(lines[r][c] if c < len(lines[r]) else ' ') for c in range(cols)] for r in range(rows)]
    openings = set(spec['doors']) | {(x, y) for _, x, y in spec['closed']}
    on_floor = {(x, y) for x, y, *_ in spec['connectors']} | set(spec.get('free', [])) | ({spec['exit']} if spec.get('exit') else set())
    for r in range(rows):
        for c in range(cols):
            if (c, r) in openings:
                g[r][c] = 'W'
            elif (c, r) in on_floor or g[r][c] in 'DURSO':
                g[r][c] = '.'
    # the water: whole rows between its first and last hexagon (the label printed over the cistern broke some)
    for r in range(rows):
        xs = [c for c in range(cols) if g[r][c] == '~']
        for c in range(min(xs), max(xs) + 1) if xs else []:
            g[r][c] = '~'
    floorish = lambda c, r: 0 <= r < rows and 0 <= c < cols and g[r][c] in '.~'
    changed = True
    while changed:  # label noise inside a room: a short run of "not floor" with floor at both ends and above or below every hexagon
        changed = False
        for r in range(rows):
            c = 0
            while c < cols:
                if g[r][c] in '.~W':
                    c += 1
                    continue
                e = c
                while e < cols and g[r][e] not in '.~W':
                    e += 1
                if 0 < c and e < cols and g[r][c - 1] == '.' and g[r][e] == '.' and e - c <= 6 and \
                        all(floorish(x, r - 1) or floorish(x, r + 1) for x in range(c, e)):
                    for x in range(c, e):
                        g[r][x] = '.'
                    changed = True
                c = e
    for (x, y) in spec.get('not_floor', []):
        g[y][x] = ' '
    for (x, y) in spec.get('is_floor', []):
        g[y][x] = '.'
    floor = {(c, r) for r in range(rows) for c in range(cols) if g[r][c] == '.'}
    water = {(c, r) for r in range(rows) for c in range(cols) if g[r][c] == '~'}
    # keep only the floor joined to the party's (stray label pixels outside the rooms read as floor)
    start = spec['party'][0]
    seen, todo = {start}, deque([start])
    walk = floor | water | openings
    while todo:
        for nb in neighbours(*todo.popleft(), cols, rows):
            if nb in walk and nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return floor & seen, water & seen, openings


def build(n, dry, picture):
    spec = FLOORS[n]
    cols, rows = spec['cols'], spec['rows']
    floor, water, openings = read_plan(n, spec)
    f = Floor(spec['id'], cols, rows, base_tile='void')
    for (x, y) in floor:
        f.put(x, y, 'nave')
    for (x, y) in water:
        f.put(x, y, 'water')
    for (x, y) in openings:
        f.put(x, y, 'nave')
    walls = {(c, r) for r in range(rows) for c in range(cols) if (c, r) not in floor and (c, r) not in water and (c, r) not in openings
             and any(nb in floor or nb in water for nb in neighbours(c, r, cols, rows))}
    solid = walls | openings

    def orientation(x, y):
        return 'horizontal' if (x - 1, y) in solid or (x + 1, y) in solid else 'vertical'

    for (x, y) in sorted(walls):
        f.decorations.append({'id': WALL, 'x': x, 'y': y, 'blocksPath': True, 'wallOrientation': orientation(x, y)})
        f.owner[(x, y)] = WALL
    closed = {(x, y): piece for piece, x, y in spec['closed']}
    for (x, y) in sorted(openings):
        piece = closed.get((x, y), FRAME)
        d = {'id': piece, 'x': x, 'y': y, 'rot': 0, 'wallOrientation': 'horizontal'} if orientation(x, y) == 'horizontal' else {'id': piece, 'x': x, 'y': y, 'rot': 1}
        f.decorations.append(d)
        f.owner[(x, y)] = piece

    blocking = set()  # the hexagons a 3D object stands on (every 3D object blocks the way)

    def put(ident, x, y, **extra):
        if (x, y) not in floor:
            raise SystemExit(f"{spec['id']}: {ident} at {x},{y} is not on the floor")
        d = f.place(ident, x, y, **extra)
        from monastery_lib import cells_of
        blocking.update(cells_of(ident, x, y))
        return d

    corner = lambda x, y: sum(1 for nb in neighbours(x, y, cols, rows) if nb in walls) >= 3
    for i, (x, y) in enumerate(spec['lights']):
        put(TORCH if corner(x, y) else BRAZIER if i % 2 else CANDLE, x, y, blocksPath=True)
    for i, (x, y) in enumerate(spec.get('bones', [])):
        put(BONES[i % len(BONES)], x, y, blocksPath=True)
    for key, piece in (('sarcophagi', SARC), ('pillars', PILLAR), ('niches', NICHE), ('statues', STATUE), ('altars', ALTAR), ('rubble', RUBBLE), ('tombs', TOMB)):
        for (x, y) in spec.get(key, []):
            put(piece, x, y, blocksPath=True)
    for (x, y) in spec.get('cages', []):
        put(CAGE, x, y, blocksPath=True)
    if spec.get('lever'):
        put(CHAINS, *spec['lever'], blocksPath=True)
    if spec.get('key'):
        put(KEY, *spec['key'])
    for (x, y, tier) in spec.get('chests', []):
        put(CHEST, x, y, chestTier=tier)
    for (x, y, target, direction, back) in spec['connectors']:
        extra = {'targetMapId': target, 'connectorDirection': direction}
        if back:
            extra['returnConnector'] = True
        f.place('floor-connector', x, y, **extra)
    if spec.get('exit'):
        f.place('dungeon-exit-single', *spec['exit'])
    for letter, x, y in spec['enemies']:
        name, cls = ENEMY[letter]
        f.person(name, cls, x, y, level=spec['level'] + (1 if letter in 'BO' else 0), enemy=True)
    for (name, cls), (x, y) in zip(PARTY, spec['party']):
        f.person(name, cls, x, y, level=spec['level'], player=True)

    # the checks: everything reached with the locks open; what the plan seals stays sealed with them shut
    def reach(unlock):
        stop = walls | blocking | water | {c for c, p in closed.items() if not unlock}
        start = spec['party'][0]
        seen, todo = {start}, deque([start])
        while todo:
            for nb in neighbours(*todo.popleft(), cols, rows):
                if nb not in seen and nb not in stop and (nb in floor or nb in openings):
                    seen.add(nb)
                    todo.append(nb)
        return seen

    opened, shut = reach(True), reach(False)
    beside = lambda cell, seen: cell in seen or any(nb in seen for nb in neighbours(*cell, cols, rows))
    for letter, x, y in spec['enemies']:
        if not beside((x, y), opened):
            raise SystemExit(f"{spec['id']}: enemy {letter} at {x},{y} cannot be reached")
    targets = [(x, y) for x, y, *_ in spec['connectors']] + [(x, y) for x, y, _ in spec.get('chests', [])] + list(openings) + \
              [c for c in (spec.get('lever'), spec.get('key'), spec.get('exit')) if c]
    for cell in targets:
        if not beside(cell, opened):
            raise SystemExit(f"{spec['id']}: {cell} cannot be reached")
    for cell in spec['sealed']:
        if cell in shut:
            raise SystemExit(f"{spec['id']}: {cell} should be behind a lock and is not")
    for p in spec['party']:
        if p not in shut:
            raise SystemExit(f"{spec['id']}: the party hexagon {p} is cut off")
    unreached = [c for c in floor if c not in opened and c not in blocking]
    print(f"{spec['id']}: {len(floor)} floor, {len(water)} water, {len(walls)} walls, {len(openings)} doors, {len(f.decorations)} pieces, "
          f"{len(f.enemies)} enemies, reachable {len(shut)} (locks shut) / {len(opened)} (open), floor never reached {len(unreached)} {sorted(unreached)[:12]}")

    if picture:
        draw(spec, floor, water, walls, openings, closed, f, picture)
    if dry:
        show(spec, floor, water, walls, openings, closed, f)
        return
    n_cells = cols * rows
    elevations = [0] * n_cells
    levels = [None] * n_cells
    for (x, y) in water:
        elevations[y * cols + x], levels[y * cols + x] = -1, -0.5
    base = base_draft('cemetery-ground-deep-crypt-4004')
    for k in ('decorations', 'enemySpawns', 'playerSpawns', 'neutralSpawns', 'waterLevels', 'waterVersion'):
        base.pop(k, None)
    fields = dict(title=spec['title'], place=spec['place'], briefing=spec['briefing'], objective=spec['objective'], index=13,
                  win='rout' if n == 4 else 'escape', hub=False, explore=False, fog=True, environment='indoor', timeOfDay='darkNight',
                  sunIntensity=spec['sun'], ambientIntensity=spec['ambient'], locationId='hablock', baseTile='nave', baseVariant=0,
                  emberTiles=spec['ground'][0], groundImage=spec['ground'][1], terrainElevations=elevations)
    if water:
        fields.update(waterVersion='v4', waterLevels=levels)
    f.write(base, shut, **fields)


def show(spec, floor, water, walls, openings, closed, f):
    cols, rows = spec['cols'], spec['rows']
    g = [[' '] * cols for _ in range(rows)]
    for (x, y) in floor: g[y][x] = '.'
    for (x, y) in water: g[y][x] = '~'
    for (x, y) in walls: g[y][x] = '#'
    for (x, y) in openings: g[y][x] = {IRON: 'K', GATE: 'G', SECRET: 'S'}.get(closed.get((x, y)), 'D')
    for d in f.decorations:
        if d['id'] not in (WALL, FRAME, IRON, GATE, SECRET):
            g[d['y']][d['x']] = {'floor-connector': '>', 'dungeon-exit-single': '<', CHEST: 'c', KEY: 'k', TORCH: 't', BRAZIER: 't', CANDLE: 't'}.get(d['id'], 'o')
    for (x, y), who in f.people.items():
        g[y][x] = 'P' if who in ('Kael', 'Neera', 'Voss', 'Salazar') else 'e'
    print('    ' + ''.join(str((c // 10) % 10) for c in range(cols)))
    print('    ' + ''.join(str(c % 10) for c in range(cols)))
    for y in range(rows):
        print(f'{y:3d} ' + ''.join(g[y]))


def draw(spec, floor, water, walls, openings, closed, f, prefix):
    from PIL import Image, ImageDraw
    import math
    cols, rows, s = spec['cols'], spec['rows'], 16
    dx, dy = math.sqrt(3) * s, 1.5 * s
    im = Image.new('RGB', (int(dx * (cols + 1.5)), int(dy * (rows + 1.5))), (15, 15, 20))
    dr = ImageDraw.Draw(im)
    centre = lambda c, r: (dx * (c + 0.5 * (r & 1) + 1), dy * (r + 1))
    def hexagon(c, r, colour, k=1.0):
        cx, cy = centre(c, r)
        dr.polygon([(cx + k * s * math.cos(math.radians(60 * i - 30)), cy + k * s * math.sin(math.radians(60 * i - 30))) for i in range(6)], fill=colour, outline=(40, 40, 44))
    for (c, r) in floor: hexagon(c, r, (150, 140, 128))
    for (c, r) in water: hexagon(c, r, (40, 86, 120))
    for (c, r) in walls: hexagon(c, r, (42, 36, 32))
    for (c, r) in openings: hexagon(c, r, {IRON: (230, 190, 40), GATE: (210, 70, 50), SECRET: (140, 110, 210)}.get(closed.get((c, r)), (205, 168, 104)))
    colours = {TORCH: (255, 140, 30), BRAZIER: (255, 140, 30), CANDLE: (255, 200, 90), CHEST: (240, 200, 40), KEY: (250, 220, 60), 'floor-connector': (70, 170, 80),
               'dungeon-exit-single': (70, 170, 80), PILLAR: (70, 70, 74), SARC: (120, 80, 45), TOMB: (120, 80, 45), NICHE: (125, 125, 135), STATUE: (220, 220, 226),
               ALTAR: (100, 66, 36), CAGE: (60, 60, 70), CHAINS: (60, 200, 220), RUBBLE: (90, 86, 80)}
    for d in f.decorations:
        if d['id'] in (WALL, FRAME, IRON, GATE, SECRET):
            continue
        hexagon(d['x'], d['y'], colours.get(d['id'], (228, 220, 196)), 0.55)
    for (c, r), who in f.people.items():
        cx, cy = centre(c, r)
        dr.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(40, 100, 230) if who in ('Kael', 'Neera', 'Voss', 'Salazar') else (200, 30, 30))
    out = f"{prefix}-{spec['id']}.png"
    im.save(out)
    print('picture', out)


if __name__ == '__main__':
    args = sys.argv[1:]
    which = [1, 2, 3, 4] if args[0] == 'all' else [int(args[0])]
    picture = args[args.index('--picture') + 1] if '--picture' in args else None
    for n in which:
        build(n, '--dry' in args, picture)
