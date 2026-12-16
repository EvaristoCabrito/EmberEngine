"""A Cripta Submersa: one dungeon map from the user's written brief (2026-12-11), built with the 3D pieces the game already has.

  python -I tools/scripts/maps/make_cripta_submersa.py [--dry] [--picture <png>]      (--picture: without -I, Pillow; black background)

South to north: Vestíbulo Quebrado (wide stairs down, dry antechamber) -> Nave Alagada (shallow water, two rows of piers, a dry
walkway down the middle) -> three ways on: Galeria Oeste (raised, open arches over the nave), the walkway, Câmara das Jaulas
(low, a bottleneck, a gated reliquary) -> Altar do Óculo (round, a dry platform inside a ring of shallow water, two side arches).

The rules it leans on (engine/world/BattleExport.cpp): a hex above level 0 is high ground (attack and height, 2 to walk); only
architecture blocks (a prop never does), so every pier is a lone wall piece; 'water' is never walked and never stops a shot.
SHALLOW is the flooded floor's terrain. Writes the next serial of the id (never an overwrite).
"""
import math
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from monastery_lib import Floor, base_draft, cells_of, CATALOG  # noqa: E402

ID, COLS, ROWS, LEVEL = 'cripta-submersa', 57, 62, 12
SHALLOW = 'shallowWater'  # the flooded floor: walked at 2 (content/data/battle-rules.json, engine/world/Board.cpp; added 2026-12-11 for this map)
DEEP = 'water'
WALL, FRAME, GATE = 'wall-3d-crypt', 'door-3d-frame', 'door-3d-steel'
PIER_BROKEN, CHAINS, CAGE = 'ember-crypt-cemetery-dark-pillar-v01', 'ember-dungeon-chains', 'ember-dungeon-iron-cage'
NICHE, RELIQUARY, CHEST, ALTAR = 'ember-forgotten-crypt-burial-niche', 'ember-ember-ancient-reliquary', 'ember-polyhaven-treasure-chest', 'ember-dungeon-altar'
BONES = ['ember-forgotten-crypt-ossuary-chest', 'ember-cemetery-funeral-ossuary-cabinet', 'ember-dungeon-bone-pile', 'ember-mausoleum-stone-urn']
RUBBLE = ['ember-flooded-ruins-fallen-masonry', 'ember-flooded-ruins-broken-arch']
MOSS = ['ember-polyhaven-rock-moss-set-02-rock08']  # the moss tufts (ember-polyhaven-moss-01-*) are 2 to 5 cm tall: not seen in the game; this mossy stone is one hexagon
PARTY = [('Kael', 'kaelFinal', 29, 58), ('Neera', 'neera', 30, 58), ('Voss', 'voss', 32, 58), ('Salazar', 'salazar', 33, 58)]

ALTAR_AT = (30.5, 12 * 0.866)  # the round chamber's centre, world units


def world(c, r):
    return c + 0.5 * (r & 1), r * 0.866


def neighbours(x, y):
    odd = y & 1
    for dx, dy in ((1, 0), (-1, 0), (odd, -1), (odd - 1, -1), (odd, 1), (odd - 1, 1)):
        if 0 <= x + dx < COLS and 0 <= y + dy < ROWS:
            yield x + dx, y + dy


def plan():
    """tile and level of every hexagon that is not rock: {(c, r): (tile, level)}; the lone piers; the doors."""
    g = {}

    def rect(c0, r0, c1, r1, tile='nave', level=0):
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                g[(c, r)] = (tile, level)

    # 5. Altar do Óculo: platform, ring of shallow water, dry floor out to the round wall
    for r in range(ROWS):
        for c in range(COLS):
            x, y = world(c, r)
            d = math.hypot(x - ALTAR_AT[0], y - ALTAR_AT[1])
            if d <= 9.0:
                g[(c, r)] = ('nave', 0) if d <= 3.3 or d > 5.6 else ('shallow', 0)
    rect(15, 11, 20, 13), rect(9, 8, 14, 14)      # west side arch: the passage and the room the reinforcements wait in
    rect(41, 11, 46, 13), rect(47, 8, 52, 14)     # east side arch
    rect(30, 23, 31, 25)                          # the throat between the altar and the nave (the walkway goes through)

    # 2. Nave Alagada
    rect(19, 26, 41, 45, 'shallow')
    rect(19, 26, 20, 45, 'deep')                    # the drowned trench under the gallery's arches: shots cross it, nobody does
    rect(30, 26, 31, 45)                          # the dry walkway
    rect(19, 46, 41, 47)                          # the dry aisle at the nave's south end
    piers = {(24, r) for r in (28, 32, 36, 40, 44)} | {(37, r) for r in (28, 32, 36, 40, 44)}

    # 3. Galeria Oeste: level 2, its arcade (column 18) open over the nave between piers
    rect(14, 16, 17, 46, level=2)
    for r in range(26, 46):
        if r % 3 == 2:
            piers.add((18, r))
        else:
            g[(18, r)] = ('nave', 2)
    g[(18, 46)] = ('nave', 1)                                         # the step up from the nave's south aisle
    g[(18, 17)], g[(19, 17)], g[(20, 17)], g[(21, 17)] = ('nave', 2), ('nave', 2), ('nave', 1), ('nave', 0)  # the way down to the altar

    # 4. Câmara das Jaulas: low and narrow, a bottleneck of fallen stone, the gated reliquary
    rect(43, 16, 49, 46)
    for c in (43, 44, 45, 48, 49):
        for r in (30, 31):
            g.pop((c, r))
    rect(39, 17, 42, 17)                          # the way to the altar
    rect(51, 22, 54, 26)                          # the reliquary

    # 1. Vestíbulo Quebrado: landing (level 3), three flights, the dry antechamber, the wide arch into the nave
    rect(25, 49, 36, 53)
    rect(29, 48, 32, 48)
    rect(27, 54, 34, 54, level=1), rect(27, 55, 34, 55, level=2), rect(27, 56, 34, 56, level=3)
    rect(26, 57, 35, 60, level=3)

    doors = {(21, 12): GATE, (40, 12): GATE, (22, 17): FRAME, (38, 17): FRAME, (42, 46): FRAME, (42, 36): FRAME, (50, 24): GATE}
    for d in doors:
        g[d] = ('nave', 0)
    for p in piers:
        g.setdefault(p, ('shallow', 0))
    return g, piers, doors


HOLES = [  # Luz da cripta: the six holes of the painting cemiterio-cripta2-v02.jpg (u, v measured there), each on a floor hexagon here
    ('desabamento', 30, 12, 4.0, 0.51, 0.695, 'the broken oculus over the altar platform'),
    ('oculo', 30, 36, 3.4, 0.5, 0.621, 'the nave, over the walkway'),
    ('oculo', 26, 36, 2.8, 0.35, 0.641, 'the nave, west water'),
    ('oculo', 35, 36, 2.8, 0.657, 0.641, 'the nave, east water'),
    ('oculo', 22, 36, 2.6, 0.175, 0.598, 'the nave, under the gallery'),
    ('oculo', 39, 36, 2.6, 0.825, 0.598, 'the nave, east wall'),
]
PROPS = dict(
    niches=[(25, 51), (36, 51), (14, 22), (14, 30), (14, 38), (49, 20), (49, 38), (25, 6), (36, 6), (23, 17), (38, 8)],
    bones=[(26, 49), (35, 53), (15, 18), (16, 44), (44, 18), (48, 44), (44, 26), (27, 4), (34, 20), (11, 9), (50, 13), (52, 26)],
    rubble=[(25, 53), (36, 49), (21, 27), (40, 44), (22, 44), (39, 27), (46, 29), (43, 32), (49, 45), (24, 8), (37, 17), (16, 16)],
    moss=[(19, 47), (41, 47), (27, 49), (34, 49), (21, 45), (40, 26), (43, 46), (49, 16), (43, 22), (17, 24), (14, 45), (23, 15), (38, 15), (29, 2), (32, 22), (51, 22)],
    cages=[(44, 20), (48, 23), (44, 28), (48, 34), (44, 39), (48, 42)],
    chains=[(46, 19), (47, 40)],
)
# The two rules the brief asks for (written into the game 2026-12-11 on the user's word, "pode adicionar essa regras sim"):
# the pieces marked to fall (a decoration's "topple": Battle::Lock kind "topple") and the gates that open mid-fight ("reinforcements").
# The cracked pier: the crypt's tall masonry pillar (4.2 high) in the water beside the walkway; pushed by a hero beside it ("Derrubar")
# or swept by a spell, it falls east and lies on five hexes as a dry bridge towards the Câmara das Jaulas' side door (42, 36).
CRACKED_PIER = (32, 36)
BRIDGE = [(32, 36), (33, 36), (34, 36), (35, 36), (36, 36)]
# The hanging chain: it stands south of the bottleneck (the side the party comes from); released, the two cages hanging over the gap
# (46..47, 30) drop and close the low way.
HANGING_CHAIN = (48, 32)
DROP = [(46, 30), (47, 30)]
# The reinforcements: the two side arches of the altar are shut gates until the Guardião do Óculo (30, 10) is at half his life (or dead).
REINFORCE_GATES = [(21, 12), (40, 12)]
BOSS = (30, 10)
RELIQUARY_GATE = (50, 24)
ENEMIES = [  # (name, class, c, r, boss)
    ('Morto Afogado', 'zombie2', 27, 34, False), ('Morto Afogado', 'zombie2', 34, 40, False), ('Guarda do Ossuário', 'skeletonWarrior', 30, 39, False),
    ('Cultista da Galeria', 'blackCultist', 16, 31, False), ('Cultista da Galeria', 'blackCultist', 17, 37, False),
    ('Guarda do Ossuário', 'skeletonWarrior', 31, 28, False),
    ('Horror das Jaulas', 'minorHorror', 46, 27, False), ('Morto Afogado', 'zombie2', 45, 35, False),
    ('Guardião do Óculo', 'necromancer', 30, 10, True), ('Guarda do Ossuário', 'skeletonWarrior', 27, 13, False),
    ('Guarda do Ossuário', 'skeletonWarrior', 34, 13, False), ('Sombra do Ossuário', 'apparition', 30, 4, False),
    # the reinforcements: they wait at the back of the two side rooms and come in through the side arches
    ('Guarda do Ossuário', 'skeletonWarrior', 10, 12, False), ('Sombra do Ossuário', 'apparition', 11, 10, False),
    ('Guarda do Ossuário', 'skeletonWarrior', 51, 12, False), ('Sombra do Ossuário', 'apparition', 50, 14, False),
]


def build(dry, picture):
    g, piers, doors = plan()
    f = Floor(ID, COLS, ROWS, base_tile='void')
    terrain = {'nave': 'nave', 'shallow': SHALLOW, 'deep': DEEP}
    for (c, r), (kind, _) in g.items():
        f.put(c, r, terrain[kind])
    floor = {p for p, (t, _) in g.items() if t == 'nave'} - set(doors)
    shallow = {p for p, (t, _) in g.items() if t == 'shallow'} - piers
    deep = {p for p, (t, _) in g.items() if t == 'deep'} - piers
    walls = {(c, r) for r in range(ROWS) for c in range(COLS) if (c, r) not in g and any(nb in g for nb in neighbours(c, r))}
    solid = walls | set(doors) | piers

    def orientation(x, y):
        return 'horizontal' if (x - 1, y) in solid or (x + 1, y) in solid else 'vertical'

    for (x, y) in sorted(walls | piers):
        f.decorations.append({'id': WALL, 'x': x, 'y': y, 'blocksPath': True, 'wallOrientation': orientation(x, y)})
        f.owner[(x, y)] = WALL
    for (x, y), piece in sorted(doors.items()):
        d = {'id': piece, 'x': x, 'y': y, 'rot': 0, 'wallOrientation': 'horizontal'} if orientation(x, y) == 'horizontal' else {'id': piece, 'x': x, 'y': y, 'rot': 1}
        f.decorations.append(d)
        f.owner[(x, y)] = piece

    def put(ident, x, y, wet=False, **extra):
        if (x, y) not in floor and not (wet and (x, y) in shallow):
            raise SystemExit(f'{ID}: {ident} at {x},{y} is not on the {"floor or the shallows" if wet else "dry floor"}')
        if (x, y) in shallow:  # a piece standing in the water (Floor.place refuses every water tile)
            cells = cells_of(ident, x, y)
            if any(c in f.owner or (c not in shallow and c not in floor) for c in cells):
                raise SystemExit(f'{ID}: {ident} at {x},{y} does not fit: {cells}')
            d = dict({'id': ident, 'x': x, 'y': y}, **extra)
            f.decorations.append(d)
            for c in cells:
                f.owner[c] = ident
            return d
        return f.place(ident, x, y, **extra)

    for i, (x, y) in enumerate(PROPS['niches']):
        put(NICHE, x, y, blocksPath=True)
    for i, (x, y) in enumerate(PROPS['bones']):
        put(BONES[i % len(BONES)], x, y, blocksPath=True)
    for i, (x, y) in enumerate(PROPS['rubble']):
        put(RUBBLE[i % len(RUBBLE)], x, y, wet=True, blocksPath=True)
    for i, (x, y) in enumerate(PROPS['moss']):
        put(MOSS[i % len(MOSS)], x, y, wet=True)
    for (x, y) in PROPS['cages']:
        put(CAGE, x, y, blocksPath=True)
    for (x, y) in PROPS['chains']:
        put(CHAINS, x, y, blocksPath=True)
    put(CHAINS, *HANGING_CHAIN, blocksPath=True,
        topple={'effect': 'block', 'cells': [list(c) for c in DROP], 'model': CAGE, 'text': 'A corrente se solta: as jaulas caem e fecham a passagem.'})
    for (x, y) in DROP:
        put(CAGE, x, y)  # hanging over the gap: no blocksPath, the passage is open until they drop
    put(PIER_BROKEN, *CRACKED_PIER, wet=True, blocksPath=True,
        topple={'effect': 'bridge', 'cells': [list(c) for c in BRIDGE], 'text': 'O pilar trincado tomba sobre a água: uma ponte seca.'})
    for c in BRIDGE[1:]:
        if c in f.owner or c not in shallow:
            raise SystemExit(f'{ID}: the fallen pier has no room at {c}')
    put(ALTAR, 31, 12, blocksPath=True)
    put(RELIQUARY, 53, 24, blocksPath=True)
    put(CHEST, 53, 22, chestTier='better')
    # The way in is the other chat's hall, O Salão Afundado (the user there, 2026-12-11: "juntar esse mapa com o sunken ruins que esta em
    # andamento em paralelo"): its apse comes down to this landing; the way out to the world is that hall's own exit.
    f.place('floor-connector', 31, 60, targetMapId='salao-afundado', connectorDirection='up', returnConnector=True)
    for name, cls, x, y, boss in ENEMIES:
        if cls not in CATALOG_CLASSES:
            raise SystemExit(f'{ID}: unknown class {cls}')
        f.person(name, cls, x, y, level=LEVEL + (1 if boss else 0), enemy=True)
    for name, cls, x, y in PARTY:
        f.person(name, cls, x, y, level=LEVEL, player=True)

    # the checks: on foot from the party's landing, the gate shut and open; the water walked only if SHALLOW is not 'water'
    wade = shallow if SHALLOW != 'water' else set()
    chest = {(53, 22)}

    def reach(unlock, shut_gates=None):
        gates = {d for d, p in doors.items() if p == GATE} if shut_gates is None else set(shut_gates)
        stop = walls | piers | chest | (gates if not unlock else set())
        start = PARTY[0][2:]
        seen, todo = {start}, deque([start])
        while todo:
            for nb in neighbours(*todo.popleft()):
                if nb not in seen and nb not in stop and (nb in floor or nb in doors or nb in wade):
                    seen.add(nb)
                    todo.append(nb)
        return seen

    opened, shut = reach(True), reach(False)
    beside = lambda cell, seen: cell in seen or any(nb in seen for nb in neighbours(*cell))
    for name, cls, x, y, _ in ENEMIES:
        if (x, y) in shallow and not wade:
            continue  # stands in the water: reached by shots and spells until the shallows are walked
        if not beside((x, y), opened):
            raise SystemExit(f'{ID}: {name} at {x},{y} cannot be reached')
    for cell in list(doors) + [(53, 22), (53, 24), (31, 60), (30, 12)]:
        if not beside(cell, opened):
            raise SystemExit(f'{ID}: {cell} cannot be reached')
    if (53, 24) in shut or (52, 24) in shut:
        raise SystemExit(f'{ID}: the reliquary is open without the gate')
    # the reinforcements stay behind their gates until the rule opens them, and nothing else of the map is shut with them
    before = reach(False, REINFORCE_GATES)
    behind = [(name, x, y) for name, cls, x, y, _ in ENEMIES if (x, y) not in before]
    if sorted((x, y) for _, x, y in behind) != sorted([(10, 12), (11, 10), (51, 12), (50, 14)]):
        raise SystemExit(f'{ID}: behind the reinforcement gates: {behind}')
    if BOSS in [(x, y) for _, x, y in behind] or BOSS not in [(x, y) for _, _, x, y, boss in ENEMIES if boss]:
        raise SystemExit(f'{ID}: the boss the gates watch is not at {BOSS}')
    # the chain can be pushed from the south side, and the low way really closes: with the cages down the chamber's north is cut
    if not any(nb in before and nb[1] > DROP[0][1] for nb in neighbours(*HANGING_CHAIN)):
        raise SystemExit(f'{ID}: nobody can stand beside the hanging chain from the south')
    if any(c not in floor for c in DROP) or not any(nb in floor for nb in neighbours(*CRACKED_PIER)):
        raise SystemExit(f'{ID}: the cages or the pier are off the floor')
    for t, c, r, *_ in HOLES:
        if (c, r) not in g:
            raise SystemExit(f'{ID}: the light hole at {c},{r} falls on rock')
    dry_unreached = sorted(c for c in floor if c not in opened and c not in f.owner)
    print(f'{ID}: {len(floor)} dry floor, {len(shallow)} shallow water, {len(deep)} deep water, {len(walls)} walls, {len(piers)} piers, {len(doors)} doors, '
          f'{len(f.decorations)} pieces, {len(f.enemies)} enemies; reached on foot {len(shut)} (gate shut) / {len(opened)} (open); '
          f'dry floor never reached {len(dry_unreached)} {dry_unreached[:12]}; SHALLOW = {SHALLOW}')

    if picture:
        draw(g, walls, piers, doors, f, picture)
    if dry:
        show(g, walls, piers, doors, f)
        return
    n = COLS * ROWS
    elevations = [0] * n
    for (c, r), (_, level) in g.items():
        elevations[r * COLS + c] = level
    base = base_draft('cemetery-ground-deep-crypt-4004')
    for k in ('decorations', 'enemySpawns', 'playerSpawns', 'neutralSpawns', 'waterLevels', 'waterVersion'):
        base.pop(k, None)
    f.write(base, shut, title='A Cripta Submersa', place='O ossuário afundado', index=13,
            briefing='Um ossuário antigo que afundou sob água escura. Nenhuma tocha: só a luz pálida que desce pelas rachaduras do teto e pelo óculo quebrado do altar.',
            objective='Atravesse a Nave Alagada e derrote o Guardião do Óculo. Os reforços entram pelos dois arcos laterais do altar.',
            win='rout', hub=False, explore=False, fog=True, environment='indoor', timeOfDay='darkNight', sunIntensity=0.12, ambientIntensity=0.34,
            wispIntensity=0.0, locationId='dungeon', baseTile='nave', baseVariant=0, emberTiles='cemiterio-ruins-makeover-v01',
            groundImage='cemiterio-piso-usuario-pedra-juntas-umidas-v01.jpg', terrainElevations=elevations,
            reinforcements=[{'boss': list(BOSS), 'hpBelow': 0.5, 'open': [list(c) for c in REINFORCE_GATES],
                             'text': 'Os portões dos arcos laterais se abrem: reforços entram no altar!'}])


CATALOG_CLASSES = set()


def load_classes():
    import json
    from monastery_lib import ROOT
    cat = json.load(open(os.path.join(ROOT, 'content', 'data', 'editor-catalog.json'), encoding='utf-8'))
    CATALOG_CLASSES.update(cat['editor']['classOrder'])


def marks(g, walls, piers, doors, f):
    m = {}
    for p, (t, level) in g.items():
        m[p] = ('.' if level == 0 else str(level)) if t == 'nave' else '~' if t == 'shallow' else '='
    for p in walls: m[p] = '#'
    for p in piers: m[p] = 'I'
    for p, piece in doors.items(): m[p] = 'G' if piece == GATE else 'D'
    for d in f.decorations:
        if d['id'] not in (WALL, FRAME, GATE):
            m[(d['x'], d['y'])] = {CHEST: 'c', PIER_BROKEN: 'X', CHAINS: 'h', CAGE: 'j', 'floor-connector': '<', ALTAR: 'A', RELIQUARY: 'R'}.get(d['id'], 'o')
    for (x, y), who in f.people.items():
        m[(x, y)] = 'P' if who in ('Kael', 'Neera', 'Voss', 'Salazar') else 'e'
    return m


def show(g, walls, piers, doors, f):
    m = marks(g, walls, piers, doors, f)
    print('    ' + ''.join(str((c // 10) % 10) for c in range(COLS)))
    print('    ' + ''.join(str(c % 10) for c in range(COLS)))
    for y in range(ROWS):
        print(f'{y:3d} ' + (' ' if y & 1 else '') + ''.join(m.get((c, y), ' ') for c in range(COLS)))


def draw(g, walls, piers, doors, f, out):
    from PIL import Image, ImageDraw
    s = 14
    dx, dy = math.sqrt(3) * s, 1.5 * s
    im = Image.new('RGB', (int(dx * (COLS + 1.5)), int(dy * (ROWS + 1.5))), (0, 0, 0))  # black: never a grey check picture
    dr = ImageDraw.Draw(im)
    centre = lambda c, r: (dx * (c + 0.5 * (r & 1) + 1), dy * (r + 1))

    def hexagon(c, r, colour, k=1.0):
        cx, cy = centre(c, r)
        dr.polygon([(cx + k * s * math.cos(math.radians(60 * i - 30)), cy + k * s * math.sin(math.radians(60 * i - 30))) for i in range(6)], fill=colour, outline=(0, 0, 0))

    for (c, r), (t, level) in g.items():
        hexagon(c, r, (150 + 22 * level, 140 + 22 * level, 128 + 12 * level) if t == 'nave' else (36, 96, 140) if t == 'shallow' else (12, 40, 86))
    for (c, r) in walls: hexagon(c, r, (70, 52, 40))
    for (c, r) in piers: hexagon(c, r, (230, 230, 236))
    for (c, r), piece in doors.items(): hexagon(c, r, (210, 70, 50) if piece == GATE else (240, 190, 60))
    colours = {CHEST: (250, 220, 40), PIER_BROKEN: (255, 60, 200), CHAINS: (60, 220, 230), CAGE: (20, 20, 30), 'floor-connector': (60, 200, 90),
               ALTAR: (130, 60, 200), RELIQUARY: (250, 220, 40), NICHE: (96, 90, 110)}
    for d in f.decorations:
        if d['id'] not in (WALL, FRAME, GATE):
            hexagon(d['x'], d['y'], colours.get(d['id'], (60, 150, 60) if 'moss' in d['id'] else (104, 96, 84)), 0.5)
    for t, c, r, radius, *_ in HOLES:
        cx, cy = centre(c, r)
        k = radius * dx
        dr.ellipse([cx - k, cy - k, cx + k, cy + k], outline=(255, 255, 255), width=2)
    for (c, r), who in f.people.items():
        cx, cy = centre(c, r)
        dr.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(60, 130, 255) if who in ('Kael', 'Neera', 'Voss', 'Salazar') else (235, 30, 30))
    im.save(out)
    print('picture', out)


if __name__ == '__main__':
    args = sys.argv[1:]
    load_classes()
    build('--dry' in args, args[args.index('--picture') + 1] if '--picture' in args else None)
