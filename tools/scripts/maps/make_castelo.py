"""Castelo de Hablock em duas eras sobre a MESMA planta: 25 anos atrás (Interlúdio) e no presente (arruinado).

  python3 tools/scripts/maps/make_castelo.py        -> grava content/maps/ember/{interlude-castelo-hablock,castelo-hablock}001.json
  python3 tools/scripts/maps/make_castelo.py ascii  -> imprime as duas plantas em ASCII
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
from castle_lib import REPO, CastleMap  # noqa: E402

MAPS_DIR = os.path.join(REPO, 'content/maps/ember')
W, H = 88, 68
PAST_ID, PRESENT_ID = 'interlude-castelo-hablock', 'castelo-hablock'

OUTER, THICK, TOWER = 'castle-3d-battlement', 'castle-3d-thick', 'castle-3d-thick-tower'
INNER = 'wall-3d-castle'
RUIN, THICK_RUIN = 'castle-3d-ruined', 'castle-3d-thick-ruined'
GATE_OPEN, GATE = 'castle-3d-gate-open', 'castle-3d-gate'
FRAME, DOOR, SECRET = 'door-3d-frame', 'door-3d-reinforced', 'secret-door-3d-hidden'

CHANGES = [
    {'id': 'C1', 'kind': 'colapso', 'name': 'Torre Oeste do portão desabada',
     'what': 'a torre oeste do portão caiu sobre a passagem: metade da passagem e uma folha do portão viraram entulho; '
             'sobra uma fresta de 1 hex no portão externo',
     'cells': [(42, 47), (42, 48), (42, 49), (42, 50), (42, 51), (43, 49), (43, 50), (43, 51), (43, 52)],
     'past': 'open', 'present': 'wall'},
    {'id': 'C2', 'kind': 'entulho', 'name': 'Viela Oeste soterrada',
     'what': 'o telhado do Quartel caiu na Viela Oeste: o corredor antigo entre o Pátio do Poço e o Pátio de Treino '
             'está bloqueado',
     'cells': [(9, 20), (9, 21), (9, 22)], 'past': 'open', 'present': 'wall'},
    {'id': 'C3', 'kind': 'brecha', 'name': 'Brecha na Muralha Leste',
     'what': 'a muralha externa leste caiu: da Berma Leste se entra direto no Pátio Leste (rota nova de flanco)',
     'cells': [(79, 28), (79, 29), (79, 30)], 'past': 'wall', 'present': 'open'},
    {'id': 'C4', 'kind': 'brecha', 'name': 'Brecha na Muralha Interna',
     'what': 'a muralha interna abriu ao lado do Arsenal: do Pátio Leste se chega ao Pátio de Honra sem passar '
             'pelo Portão Interno',
     'cells': [(68, 27), (68, 28), (68, 29)], 'past': 'wall', 'present': 'open'},
    {'id': 'C5', 'kind': 'colapso', 'name': 'Parede da Cozinha desabada',
     'what': 'a parede oeste da Cozinha da Torre de Menagem ruiu: entrada nova do lado oeste do Pátio de Honra direto para dentro da torre',
     'cells': [(32, 22), (32, 24)], 'past': 'wall', 'present': 'open'},
    {'id': 'C6', 'kind': 'colunas', 'name': 'Colunas tombadas no Salão do Trono',
     'what': 'duas das seis colunas do Salão do Trono tombaram (linhas de visão abertas, cobertura perdida)',
     'cells': [(41, 14), (48, 11)], 'past': 'column', 'present': 'open'},
    {'id': 'C7', 'kind': 'entulho', 'name': 'Teto caído no Salão do Trono',
     'what': 'blocos do teto no meio do salão: cobertura nova diante do trono',
     'cells': [(45, 14), (46, 14)], 'past': 'open', 'present': 'wall'},
    {'id': 'C8', 'kind': 'porta', 'name': 'Poterna soterrada',
     'what': 'a poterna leste (porta reforçada) sumiu sob a muralha caída',
     'cells': [(79, 14)], 'past': 'door', 'present': 'wall'},
    {'id': 'C9', 'kind': 'porta', 'name': 'Porta do Arsenal arrombada',
     'what': 'a porta reforçada do Arsenal foi arrombada: hoje é só o vão',
     'cells': [(63, 20)], 'past': 'door', 'present': 'open'},
    {'id': 'C10', 'kind': 'colapso', 'name': 'Varanda Real despencou',
     'what': 'metade da Varanda Real caiu no penhasco: a ponta leste virou abismo',
     'cells': [(56, 5), (56, 6), (57, 5), (57, 6)], 'past': 'mixed', 'present': 'void'},
]


def structure(era):
    P = era == 'passado'
    m = CastleMap(PAST_ID if P else PRESENT_ID, W, H)
    ground = 'plains' if P else 'ruins'
    m.fill(1, 8, W - 2, H - 2, 'plains')
    m.fill(2, 58, 6, 64, 'woods')
    m.fill(76, 59, 85, 65, 'woods')
    m.fill(1, 9, 3, 18, 'woods')
    m.fill(84, 36, 86, 46, 'woods')
    m.fill(10, 53, 77, 56, 'water')
    m.fill(43, 53, 44, H - 2, 'nave')
    m.fill(41, 59, 46, H - 2, 'nave')
    m.fill(9, 9, 78, 51, ground)
    m.fill(43, 35, 44, 51, 'nave')
    m.fill(36, 37, 51, 45, 'nave')
    m.fill(53, 37, 77, 49, 'woods' if P else 'ruins')
    m.fill(56, 40, 74, 46, 'plains' if P else 'ruins')
    m.fill(60, 37, 61, 49, 'nave')
    m.fill(20, 9, 67, 33, 'nave' if P else 'ruins')
    m.wall_rect(19, 8, 68, 34, THICK)
    m.wall_rect(8, 8, 79, 52, OUTER)
    for c in ((8, 8), (79, 8), (8, 52), (79, 52)):
        m.blob(*c, TOWER)
    for c in ((19, 34), (68, 34), (41, 34), (46, 34)):
        m.blob(*c, TOWER)
    for x in (43, 44):
        m.open_(x, 34, GATE_OPEN)
    m.solid(38, 47, 41, 53, TOWER)
    m.solid(46, 47, 49, 53, TOWER)
    m.fill(42, 47, 45, 51, 'nave')
    for x in (41, 42, 45, 46):
        m.wall(x, 46, THICK)
    for x in (43, 44):
        m.open_(x, 46, GATE_OPEN)
    m.wall(42, 52, TOWER)
    m.wall(45, 52, TOWER)
    for x in (43, 44):
        m.open_(x, 52, GATE_OPEN)
    m.fill(10, 51, 37, 51, 'nave')
    m.fill(50, 51, 77, 51, 'nave')
    m.raise_([(x, 51) for x in list(range(10, 38)) + list(range(50, 78))])
    m.wall_rect(10, 13, 18, 31, THICK)
    m.fill(11, 14, 17, 30, 'nave')
    m.open_(14, 13, FRAME)
    m.open_(14, 31, FRAME)
    m.open_(19, 10, SECRET, lockId='HB-S1', secret=True)
    m.wall(20, 13, THICK)
    m.fill(20, 9, 20, 12, 'nave')
    m.wall_rect(21, 8, 31, 20, THICK)
    m.open_(21, 11, SECRET, lockId='HB-S2', secret=True)
    m.open_(26, 20, FRAME)
    m.open_(25, 20, FRAME)
    m.wall_rect(32, 8, 57, 26, THICK)
    m.wall_line([(38, y) for y in range(9, 20)] + [(51, y) for y in range(9, 20)] + [(x, 20) for x in range(33, 57)]
                + [(40, y) for y in range(21, 26)] + [(49, y) for y in range(21, 26)], INNER)
    m.fill(33, 9, 56, 25, 'nave')
    for c in ((41, 11), (41, 14), (41, 17), (48, 11), (48, 14), (48, 17)):
        m.cells([c], 'column')
    m.raise_([(44, 9), (45, 9), (44, 10), (45, 10)])
    for x in (44, 45):
        m.open_(x, 26, GATE_OPEN)
        m.open_(x, 20, FRAME)
    for c in ((38, 14), (51, 14), (40, 23), (49, 23), (32, 23), (57, 23), (35, 20), (54, 20)):
        m.open_(*c, FRAME)
    m.wall_rect(51, 4, 57, 8, OUTER)
    m.fill(52, 5, 56, 7, 'nave')
    m.open_(54, 8, FRAME)
    m.raise_([(x, y) for x in range(52, 57) for y in range(5, 8)])
    m.wall_rect(59, 8, 68, 20, THICK)
    m.fill(60, 9, 67, 19, 'nave')
    m.open_(63, 20, DOOR, lockId='HB-ARSENAL', lockpick=True)
    m.wall_rect(69, 8, 77, 24, THICK)
    m.fill(70, 9, 76, 23, 'plains' if P else 'ruins')
    m.open_(72, 24, FRAME)
    m.open_(73, 24, FRAME)
    m.open_(79, 14, DOOR, lockId='HB-POTERNA', lockpick=True)

    R = m.room
    R('ES', 'Estrada de Hablock', [(41, 57, 46, 66)], 'fora')
    R('EP', 'Esplanada', [(1, 57, 40, 66), (47, 57, 86, 66)], 'fora')
    R('PF', 'Ponte do Fosso', [(43, 53, 44, 56)], 'fora', 'ponte')
    R('BO', 'Berma Oeste', [(1, 8, 7, 56)], 'fora')
    R('BL', 'Berma Leste', [(80, 8, 86, 56)], 'fora')
    R('CP', 'Casa do Portão', [(42, 47, 45, 51)], 'patio-externo')
    R('AD', 'Adarve Sul (elevado)', [(10, 51, 37, 51), (50, 51, 77, 51)], 'patio-externo', 'adarve')
    R('PT', 'Pátio de Treino', [(9, 35, 34, 50)], 'patio-externo')
    R('PA', 'Praça de Armas', [(35, 35, 52, 45)], 'patio-externo')
    R('JF', 'Jardim da Fonte', [(53, 35, 78, 50)], 'patio-externo')
    R('PP', 'Pátio do Poço', [(9, 9, 18, 12)], 'patio-externo')
    R('VO', 'Viela Oeste', [(9, 13, 9, 34)], 'patio-externo', 'viela')
    R('QU', 'Quartel', [(11, 14, 17, 30)], 'quartel')
    R('VL', 'Viela Leste', [(78, 9, 78, 24)], 'patio-externo', 'viela')
    R('EB', 'Estábulos', [(70, 9, 76, 23)], 'estabulos')
    R('PL', 'Pátio Leste', [(69, 25, 78, 34)], 'patio-externo')
    R('CS', 'Passagem Secreta', [(20, 9, 20, 12)], 'segredo', 'segredo')
    R('CA', 'Capela', [(22, 9, 30, 19)], 'capela')
    R('PH', 'Pátio de Honra', [(20, 21, 31, 33), (32, 27, 57, 33), (58, 21, 67, 33)], 'patio-interno')
    R('BI', 'Biblioteca', [(33, 9, 37, 19)], 'torre')
    R('ST', 'Salão do Trono', [(39, 9, 50, 19)], 'torre')
    R('AR', 'Aposentos Reais', [(52, 9, 56, 19)], 'torre')
    R('VR', 'Varanda Real', [(52, 5, 56, 7)], 'torre', 'varanda')
    R('CZ', 'Cozinha', [(33, 21, 39, 25)], 'torre')
    R('VE', 'Vestíbulo', [(41, 21, 48, 25)], 'torre')
    R('SG', 'Sala da Guarda', [(50, 21, 56, 25)], 'torre')
    R('AS', 'Arsenal', [(60, 9, 67, 19)], 'arsenal')

    if not P:
        apply_changes(m)
    return m


def apply_changes(m):
    for c in CHANGES[0]['cells']:
        m.wall(*c, THICK_RUIN)
    m.solid(38, 47, 41, 53, THICK_RUIN)
    for c in CHANGES[1]['cells']:
        m.wall(*c, RUIN)
    for c in CHANGES[2]['cells']:
        m.unwall(*c, 'ruins')
    for c in ((79, 27), (79, 31), (79, 26), (79, 32)):
        m.wall(*c, RUIN)
    for c in CHANGES[3]['cells']:
        m.unwall(*c, 'ruins')
    for c in ((68, 26), (68, 30)):
        m.wall(*c, THICK_RUIN)
    for c in CHANGES[4]['cells']:
        m.unwall(*c, 'ruins')
    m.unwall(32, 23, 'ruins')
    for c in ((32, 21), (32, 25)):
        m.wall(*c, THICK_RUIN)
    for c in CHANGES[5]['cells']:
        m.cells([c], 'ruins')
    for c in CHANGES[6]['cells']:
        m.wall(*c, RUIN)
    m.wall(79, 14, THICK_RUIN)
    m.open_(63, 20, FRAME)
    for c in ((56, 5), (56, 6), (57, 5), (57, 6)):
        m.unwall(*c, 'void')
    for c in ((57, 4), (57, 7), (56, 4)):
        m.wall(*c, RUIN)
    rng = random.Random(20261212)
    for (x, y), p in sorted(m.walls.items()):
        r = rng.random()
        if p == OUTER and r < 0.38:
            m.walls[(x, y)] = RUIN
        elif p == THICK and r < 0.22:
            m.walls[(x, y)] = THICK_RUIN
        elif p == TOWER and r < 0.18:
            m.walls[(x, y)] = THICK_RUIN
        elif p == INNER and r < 0.25:
            m.walls[(x, y)] = RUIN


def dress_past(m):
    P = m.prop
    for y in range(58, 66, 3):
        P('ember-city-street-lamp', 41, y)
        P('ember-city-street-lamp', 46, y)
    P('city-banner-post', 42, 57)
    P('city-banner-post', 45, 57)
    for c in ((3, 59), (5, 61), (2, 63), (78, 60), (81, 62), (84, 60), (79, 64), (83, 64), (2, 11), (3, 15), (85, 38), (85, 43)):
        P('tree-3d-broadleaf', *c)
    P('light-wall-torch', 42, 47)
    P('light-wall-torch', 45, 47)
    P('city-gate-banner', 40, 45)
    P('city-gate-banner', 47, 45)
    for x in (14, 20, 26, 32, 55, 61, 67, 73):
        P('city-banner-post', x, 51)
    P('ember-watchtower-signal-brazier-v01', 10, 51)
    P('ember-watchtower-signal-brazier-v01', 77, 51)
    P('wilds-knight-statue', 41, 37)
    P('wilds-knight-statue', 46, 37)
    for c in ((36, 37), (51, 37), (36, 45), (51, 45)):
        P('city-banner-post', *c)
    P('ember-city-bench', 38, 41)
    P('ember-city-bench', 49, 41)
    for c in ((12, 38), (12, 41), (12, 44), (12, 47)):
        P('ember-watchtower-arms-rack-v01', *c)
    for c in ((30, 38), (30, 47)):
        P('ember-treasure-weapon-rack-v02', *c)
    for c in ((16, 49), (17, 49), (33, 49)):
        P('ember-polyhaven-wooden-barrels-01', *c)
    P('ember-polyhaven-wooden-crate', 18, 49)
    P('city-banner-post', 21, 36)
    P('city-banner-post', 21, 49)
    P('wilds-fountain', 64, 43)
    for c in ((57, 41), (71, 41), (57, 45), (71, 45)):
        P('ember-city-bench', *c)
    for c in ((54, 38), (58, 38), (66, 38), (70, 38), (74, 38), (54, 48), (58, 48), (66, 48), (70, 48), (74, 48), (76, 43)):
        P('tree-3d-broadleaf', *c)
    for i, c in enumerate(((62, 41), (67, 41), (62, 45), (67, 45), (55, 43), (73, 43))):
        P('ember-polyhaven-flower-stinkkruid-' + 'abcd'[i % 4], *c)
    P('wilds-ivy-statue', 64, 40)
    P('city-well', 13, 10)
    P('ember-polyhaven-wooden-barrels-01', 17, 9)
    for y in (15, 18, 21, 24, 27):
        P('ember-interior-simple-bed-v02', 11, y)
        P('ember-interior-simple-bed-v02', 16, y)
    P('ember-tavern-table-messhall', 14, 22)
    P('ember-watchtower-arms-rack-v01', 13, 30)
    P('chest-medium', 17, 30)
    P('city-covered-wagon', 71, 21)
    for c in ((71, 10), (74, 10), (71, 14), (74, 14)):
        P('city-stone-trough-fountain', *c)
    P('ember-farmhouse-tool-rack', 76, 18)
    P('ember-polyhaven-wooden-barrels-01', 76, 22)
    P('tree-3d-broadleaf', 72, 31)
    P('ember-city-bench', 75, 27)
    P('ember-dungeon-altar', 25, 10)
    P('ember-mosteiro-saint-statue', 22, 9)
    P('ember-mosteiro-saint-statue', 30, 9)
    for y in (13, 15, 17):
        P('ember-mosteiro-pew', 23, y)
        P('ember-mosteiro-pew', 28, y)
    P('ember-fire-candle-shrine', 23, 10)
    P('ember-fire-candle-shrine', 28, 10)
    P('ember-fire-chandelier', 26, 15)
    P('dungeon-tomb-relief', 20, 9, label='laje da cripta (fechada)')
    P('city-well', 26, 28)
    for c in ((23, 23), (29, 31), (62, 24), (65, 31), (22, 31), (35, 31), (54, 31)):
        P('tree-3d-broadleaf', *c)
    P('wilds-knight-statue', 42, 27)
    P('wilds-knight-statue', 47, 27)
    for c in ((33, 28), (56, 28), (39, 32), (50, 32)):
        P('ember-city-street-lamp', *c)
    P('ember-polyhaven-woodenchair-01', 44, 9, setPiece='Trono de Hablock')
    P('city-banner-post', 39, 9)
    P('city-banner-post', 50, 9)
    for y in (12, 15, 18):
        P('ember-interior-worn-rug', 44, y)
    for c in ((43, 12), (46, 12), (43, 17), (46, 17)):
        P('ember-fire-chandelier', *c)
    for c in ((39, 19), (50, 19)):
        P('light-wall-torch', *c)
    for y in (9, 11, 13, 15, 17):
        P('ember-interior-bookshelf', 33, y)
        P('ember-polyhaven-wooden-bookshelf-worn', 37, y)
    P('ember-polyhaven-wooden-table-02', 35, 13)
    P('ember-polyhaven-brass-candleholder-01', 35, 15)
    P('ember-polyhaven-gothicbed-01', 53, 10)
    P('ember-interior-cloth-curtain', 55, 12)
    P('ember-polyhaven-woodenchair-01', 53, 16)
    P('chest-large', 56, 18)
    P('ember-interior-fireplace-grate', 34, 21)
    P('ember-farmhouse-farm-table', 36, 24)
    P('ember-interior-pantry-shelf', 39, 21)
    P('ember-polyhaven-wooden-barrels-01', 33, 25)
    P('wilds-knight-statue', 41, 21)
    P('wilds-knight-statue', 48, 21)
    P('ember-fire-torch-stand', 42, 25)
    P('ember-fire-torch-stand', 47, 25)
    P('ember-watchtower-command-table-v01', 53, 22)
    P('ember-watchtower-arms-rack-v02', 56, 21)
    P('ember-interior-long-bench-v02', 52, 25)
    P('city-banner-post', 52, 5)
    P('city-banner-post', 56, 5)
    for c in ((60, 9), (62, 9), (64, 9), (66, 9)):
        P('ember-treasure-weapon-rack-v02', *c)
    for c in ((60, 13), (60, 16), (67, 13), (67, 16)):
        P('ember-watchtower-arms-rack-v02', *c)
    P('chest-large', 63, 12)
    P('ember-polyhaven-wooden-crate', 65, 18)


def dress_present(m):
    P, T = m.prop, m.try_prop
    for y in (58, 64):
        P('ember-city-street-lamp', 41, y)
    P('dead-tree', 46, 61)
    P('city-broken-barrel', 42, 57)
    for c in ((3, 59), (5, 61), (2, 63), (78, 60), (81, 62), (84, 60), (79, 64), (83, 64), (2, 11), (3, 15), (85, 38), (85, 43)):
        P('tree-3d-dead-oak' if (c[0] + c[1]) % 2 else 'ember-bosque-morto-v02-broken-snag', *c)
    for c in ((12, 58), (24, 60), (33, 63), (55, 59), (66, 63), (72, 58), (5, 30), (83, 20)):
        P('wilds-dry-bush', *c)
    for c in ((36, 46), (39, 45), (40, 43), (44, 50), (45, 48)):
        T('cave-stone-rubble', *c)
    P('ember-city-rubble', 37, 44)
    P('ember-city-rubble', 81, 29)
    P('ember-city-rubble', 75, 28)
    P('cave-stone-rubble', 80, 31)
    P('ember-city-rubble', 64, 28)
    P('cave-stone-rubble', 67, 30)
    for x in (14, 26, 61, 73):
        P('city-broken-barrel', x, 51)
    P('ember-watchtower-signal-brazier-v02', 77, 51)
    P('wilds-broken-column', 41, 37)
    P('wilds-ivy-statue', 46, 37)
    P('city-broken-chair', 38, 41)
    P('ember-dungeon-bone-pile', 49, 41)
    P('wilds-broken-wheel', 12, 38)
    P('ember-watchtower-arms-rack-v01', 12, 44)
    P('ember-dungeon-bone-pile', 30, 38)
    P('dungeon-bones', 22, 46)
    P('city-broken-pottery', 16, 49)
    P('torture-pillory', 26, 40)
    P('wilds-broken-column', 64, 43, setPiece='Fonte partida')
    P('city-broken-pottery', 66, 44)
    for c in ((54, 38), (58, 38), (66, 38), (70, 38), (74, 38), (54, 48), (58, 48), (66, 48), (70, 48), (74, 48), (76, 43)):
        P('tree-3d-dead-oak' if c[0] % 8 == 2 else 'wilds-dead-sapling' if c[1] == 48 and c[0] < 70 else 'ember-bosque-morto-v02-broken-snag', *c)
    for c in ((62, 41), (67, 45), (55, 43), (72, 44)):
        P('wilds-dead-fern-pile', *c)
    P('wilds-ivy-statue', 64, 40)
    P('city-well', 13, 10)
    P('ember-city-rubble', 11, 23)
    P('ember-city-rubble', 14, 18)
    for y in (15, 27):
        P('ember-interior-simple-bed-v02', 16, y)
    P('city-broken-chair', 14, 25)
    P('chest-medium', 17, 30)
    P('dungeon-bones', 12, 28)
    m.cells([(x, y) for x in range(71, 76) for y in range(11, 19) if (x + y) % 3 != 0], 'ember')
    P('city-covered-wagon', 71, 21)
    for c in ((70, 10), (76, 12), (70, 20), (75, 20)):
        P('wilds-burnt-branch-pile', *c)
    P('wilds-broken-wheel', 74, 22)
    P('tree-3d-dead-snag', 72, 31)
    P('wilds-broken-cross', 25, 10)
    P('ember-mosteiro-saint-statue', 22, 9)
    P('ember-mosteiro-pew', 23, 15)
    P('ember-mosteiro-pew', 28, 17)
    P('city-broken-chair', 28, 13)
    P('ember-fire-candle-menhir-slate-v03', 23, 10)
    P('ember-fire-candle-menhir-slate-v03', 28, 10)
    P('wilds-stone-steps', 20, 9, label='degraus que descem à cripta (stub)')
    P('city-well', 26, 28)
    P('city-gallows-cages', 34, 30)
    P('city-gallows-cages2', 38, 30)
    P('city-gallows-2', 51, 30)
    for c in ((23, 23), (29, 31), (62, 24), (65, 31), (22, 31), (54, 31)):
        P('tree-3d-dead-oak', *c)
    P('wilds-broken-column', 42, 27)
    P('wilds-knight-statue', 47, 27)
    P('dungeon-bones', 30, 25)
    P('city-broken-chair', 44, 9, setPiece='Trono partido')
    P('ember-wisp-revisited-broken-crown', 45, 9)
    P('wilds-broken-column', 41, 14)
    P('wilds-broken-column', 48, 11)
    P('ember-city-rubble', 43, 15)
    P('ember-fire-incense-burner', 42, 10)
    P('ember-fire-incense-burner', 47, 10)
    P('torture-chain-pile', 46, 17)
    P('dungeon-bones', 40, 18)
    for y in (9, 15):
        P('ember-polyhaven-wooden-bookshelf-worn', 37, y)
    P('city-broken-pottery', 35, 12)
    P('ember-polyhaven-gothicbed-01', 53, 10)
    P('chest-large', 56, 18)
    P('ember-city-rubble', 33, 23)
    P('city-broken-barrel', 36, 21)
    P('ember-treasure-open-barrel', 38, 25)
    P('dungeon-bones', 53, 23)
    P('ember-wisp-revisited-ash-leaf-tile', 54, 5)
    P('ember-treasure-weapon-rack-v02', 62, 9)
    P('ice-broken-shield', 64, 14)
    P('ice-weapon-pile', 61, 17)
    P('locked-chest', 66, 10)
    P('city-broken-barrel', 66, 18)


def people_past(m):
    for name, cls, x, y, lv in (('Isolde', 'conjurer', 43, 64, 1), ('Salazar Jovem', 'crusader', 44, 63, 5),
                                ('Selene', 'conjurer', 44, 65, 1)):
        m.person('player', name, cls, x, y, lv)
    for name, cls, x, y, extra in (('Besteiro', 'baseCrossbowman', 34, 51, {}), ('Besteiro', 'baseCrossbowman', 53, 51, {}),
                                   ('Cultista Branco', 'cultistV2', 44, 44, {}), ('Cultista Branco', 'cultistV2', 39, 39, {}),
                                   ('Zumbi', 'zombie', 24, 43, {}), ('Zumbi', 'zombie', 62, 39, {}),
                                   ('Sacerdote Negro', 'blackCultist', 44, 30, {'guaranteedDrop': True})):
        m.person('enemy', name, cls, x, y, None, **extra)
    for name, cls, x, y in (('Capitão da Guarda', 'captain', 44, 22), ('Guarda', 'soldier', 54, 24),
                            ('Clérigo da Capela', 'cleric', 26, 12), ('Cozinheira', 'villagerF1', 37, 22),
                            ('Cavalariço', 'peasant1', 73, 17)):
        m.person('neutral', name, cls, x, y)


def people_present(m):
    for name, cls, x, y in (('Kael', 'kaelFinal', 43, 64), ('Neera', 'neera', 44, 63), ('Voss', 'voss', 44, 65),
                            ('Salazar', 'salazar', 42, 63)):
        m.person('player', name, cls, x, y, 15)
    for name, cls, x, y, lv, extra in (
            ('Besteiro Salteador', 'brigandCrossbowman', 30, 51, 6, {}), ('Besteiro Salteador', 'brigandCrossbowman', 57, 51, 6, {}),
            ('Zumbi', 'zombie2', 44, 43, 5, {}), ('Zumbi', 'zombie2', 40, 39, 5, {}), ('Zumbi', 'zombie2', 20, 42, 5, {}),
            ('Zumbi', 'zombie2', 66, 40, 6, {}), ('Espectro em Brasa', 'emberedWraith', 73, 21, 6, {}),
            ('Espectro em Brasa', 'emberedWraith', 74, 30, 6, {}), ('Aparição', 'apparition', 26, 12, 7, {}),
            ('Aparição', 'apparition', 35, 14, 7, {}), ('Carrasco', 'punisher', 36, 29, 7, {}),
            ('Zumbi da Guarda', 'zombie2', 43, 16, 6, {}),
            ('O Necromante de Hablock', 'necromancer', 45, 10, 9, {'guaranteedDrop': True})):
        m.person('enemy', name, cls, x, y, lv, **extra)


def base_draft():
    b = json.load(open(os.path.join(REPO, 'content/maps/ember/interlude-placeholder004.json'), encoding='utf-8'))['draft']
    return {k: v for k, v in b.items() if not isinstance(v, list)}


def build(era):
    m = structure(era)
    if era == 'passado':
        dress_past(m)
        people_past(m)
    else:
        dress_present(m)
        people_present(m)
    return m


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'ascii':
        for era in ('passado', 'presente'):
            print(era)
            print(build(era).ascii())
        return
    base = base_draft()
    past, present = build('passado'), build('presente')
    common = {'hub': False, 'explore': False, 'autoTactics': True, 'fog': False, 'environment': 'outdoor', 'win': 'rout', 'music': ''}
    p1 = past.write(MAPS_DIR, base, **common, index=2, locationId='ruins', timeOfDay='day',
                    title='O Castelo de Hablock, 25 anos antes', place='Castelo de Hablock',
                    briefing='O castelo em toda a sua glória: estandartes nas ameias, a ponte baixada, o portão aberto. '
                             'Os cultistas que tomaram a cidade chegaram antes: besteiros no adarve, mortos no Pátio de '
                             'Treino e o Sacerdote Negro diante da Torre de Menagem. A guarda resiste lá dentro.',
                    objective='Derrote todos os inimigos')
    p2 = present.write(MAPS_DIR, base, **common, index=13, locationId='hablock', timeOfDay='dusk',
                       sunIntensity=1.3, ambientIntensity=0.8, mistIntensity=0.22, mistType='mist3', bloomIntensity=1.1,
                       wispIntensity=0.12, wispColor=16733986,
                       title='Castelo de Hablock', place='Castelo de Hablock — Ruínas',
                       briefing='Vinte e cinco anos depois: a torre oeste do portão desabou sobre a passagem, a muralha '
                                'leste tem uma brecha, os estábulos ainda ardem em brasa e o Salão do Trono perdeu duas '
                                'colunas. Saqueadores vigiam o adarve; mortos e espectros guardam o pátio; no trono partido, '
                                'o Necromante de Hablock.',
                       objective='Derrote todos os inimigos')
    print(p1, p2)


if __name__ == '__main__':
    main()
