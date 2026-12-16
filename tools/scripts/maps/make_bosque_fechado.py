"""Gera o mapa Bosque Fechado (48x36, combate de campo sem chefe, win: rout).

  python tools/scripts/maps/make_bosque_fechado.py
"""
import json
import math
import os
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..'))
MAPS_DIR = os.path.join(REPO, 'content/maps/ember')
MAP_ID = 'bosque-fechado'
W, H = 48, 36


def hex_dist_odd_r(x1, y1, x2, y2):
    q1 = x1 - (y1 - (y1 & 1)) // 2
    r1 = y1
    q2 = x2 - (y2 - (y2 & 1)) // 2
    r2 = y2
    dq = q1 - q2
    dr = r1 - r2
    return (abs(dq) + abs(dq + dr) + abs(dr)) // 2


def build():
    t = {(x, y): 'plains' for y in range(H) for x in range(W)}
    elev = {}

    # 1. Bordas: woods em tudo a ate 3 hexes da borda (colunas 0-2, 45-47; linhas 0-2, 33-35)
    for y in range(H):
        for x in range(W):
            if x <= 2 or x >= W - 3 or y <= 2 or y >= H - 3:
                t[(x, y)] = 'woods'

    # 2. Entrada ao sul (linhas 27-32, colunas 14-33): clareira de plains + tufos de woods
    for y in range(27, 33):
        for x in range(14, 34):
            t[(x, y)] = 'plains'
    for c in ((16, 28), (17, 28), (30, 28), (31, 29)):
        t[c] = 'woods'

    # 3. Ladeira oeste (colunas 4-12, linhas 10-26): faixa de hill com 4 hexes de largura subindo S->N
    #    e woods espalhado em 1 a cada 3 hexes
    for y in range(10, 27):
        # Faixa de 4 hexes de largura (colunas 6..9) subindo de sul para norte
        for x in range(6, 10):
            t[(x, y)] = 'hill'
            elev[(x, y)] = 1
        for x in range(4, 13):
            if (x + y) % 3 == 0 and t[(x, y)] != 'hill':
                t[(x, y)] = 'woods'
    # Garantir woods nos pontos dos 2 saplings da ladeira oeste
    t[(7, 14)] = 'woods'
    t[(9, 19)] = 'woods'

    # 4. Anel central: centro em (24,17), raio de 5 hexes, 2 hexes de espessura (dist 4 e 5 = woods, dist <= 3 = plains)
    cx, cy = 24, 17
    for y in range(H):
        for x in range(W):
            d = hex_dist_odd_r(x, y, cx, cy)
            if d <= 3:
                t[(x, y)] = 'plains'
            elif d in (4, 5):
                t[(x, y)] = 'woods'
    # 3 entradas de plains com 2 hexes de largura: sul (24,22), oeste (19,17), leste (29,17)
    for c in (
        (24, 22), (25, 22), (24, 21), (25, 21),  # sul
        (19, 17), (19, 16), (20, 17), (20, 16),  # oeste
        (29, 17), (29, 16), (28, 17), (28, 16),  # leste
    ):
        t[c] = 'plains'

    # 5. Ravina leste (colunas 36-42, linhas 8-26): corredor de plains com 3 hexes de largura (38..40),
    #    barricade dos dois lados (37 e 41), duas aberturas laterais em (36,14) e (36,21)
    for y in range(8, 27):
        for x in (38, 39, 40):
            t[(x, y)] = 'plains'
        t[(37, y)] = 'barricade'
        t[(41, y)] = 'barricade'
    for ay in (14, 21):
        t[(36, ay)] = 'plains'
        t[(37, ay)] = 'plains'

    # 6. Cabana caida (nordeste, (33..36, 5..8)): bloco de ruins 4x4 + barricade nos cantos (33,5) e (36,8)
    for y in range(5, 9):
        for x in range(33, 37):
            t[(x, y)] = 'ruins'
    t[(33, 5)] = 'barricade'
    t[(36, 8)] = 'barricade'

    # 7. Clareira das brasas (norte, (20..28, 3..8)): plains com 5 hexes de ember
    for y in range(3, 9):
        for x in range(20, 29):
            t[(x, y)] = 'plains'
    for c in ((23, 5), (24, 5), (25, 5), (24, 4), (24, 6)):
        t[c] = 'ember'

    # Garantir woods nos 4 pontos de random-hollow-pine-basin
    for c in ((8, 6), (40, 30), (12, 28), (34, 24)):
        t[c] = 'woods'

    # 8. Decoracoes (so pecas existentes em editor-catalog.json)
    decorations = [
        # Clareira das brasas
        {'id': 'ember-fire-campfire', 'x': 24, 'y': 5},
        {'id': 'ember-wisp-natural-01', 'x': 21, 'y': 6},
        {'id': 'ember-wisp-natural-02', 'x': 27, 'y': 6},
        {'id': 'ember-wisp-natural-03', 'x': 24, 'y': 3},
        # 4 pontos de woods (substituto real de random-hollow-pine-basin)
        {'id': 'wilds-hollow-tree-001', 'x': 8, 'y': 6},
        {'id': 'wilds-hollow-tree-001', 'x': 40, 'y': 30},
        {'id': 'wilds-hollow-tree-001', 'x': 12, 'y': 28},
        {'id': 'wilds-hollow-tree-001', 'x': 34, 'y': 24},
        # Wisps dentro do anel central
        {'id': 'ember-wisp-natural-04', 'x': 22, 'y': 15},
        {'id': 'ember-wisp-natural-05', 'x': 26, 'y': 19},
    ]

    player_spawns = [
        {'name': 'Hero 1', 'classId': 'kaelFinal', 'x': 21, 'y': 30, 'level': 4},
        {'name': 'Hero 2', 'classId': 'neera', 'x': 23, 'y': 30, 'level': 4},
        {'name': 'Hero 3', 'classId': 'voss', 'x': 25, 'y': 30, 'level': 4},
        {'name': 'Hero 4', 'classId': 'salazar', 'x': 22, 'y': 31, 'level': 4},
        {'name': 'Hero 5', 'classId': 'aldric', 'x': 24, 'y': 31, 'level': 4},
        {'name': 'Hero 6', 'classId': 'garam', 'x': 26, 'y': 31, 'level': 4},
    ]

    enemy_spawns = [
        # Anel central
        {'name': 'Lobo de Mordavia', 'classId': 'mordavianWolfFinal', 'x': 23, 'y': 16, 'level': 3},
        {'name': 'Lobo de Mordavia', 'classId': 'mordavianWolfFinal', 'x': 25, 'y': 16, 'level': 3},
        {'name': 'Lobo de Mordavia', 'classId': 'mordavianWolfFinal', 'x': 24, 'y': 18, 'level': 3},
        {'name': 'Javali', 'classId': 'boar', 'x': 22, 'y': 18, 'level': 4},
        {'name': 'Javali', 'classId': 'boar', 'x': 26, 'y': 18, 'level': 4},
        # Ladeira oeste
        {'name': 'Muda Carnivora', 'classId': 'sapling', 'x': 7, 'y': 14, 'level': 3},
        {'name': 'Muda Carnivora', 'classId': 'sapling', 'x': 9, 'y': 19, 'level': 3},
        # Ravina leste
        {'name': 'Muda Carnivora', 'classId': 'sapling', 'x': 39, 'y': 12, 'level': 3},
        {'name': 'Muda Carnivora', 'classId': 'sapling', 'x': 39, 'y': 20, 'level': 3},
        # Cabana caida
        {'name': 'Bruxa', 'classId': 'witch', 'x': 34, 'y': 6, 'level': 5},
        # Clareira das brasas
        {'name': 'Javali', 'classId': 'boar', 'x': 22, 'y': 4, 'level': 4},
        {'name': 'Javali', 'classId': 'boar', 'x': 26, 'y': 4, 'level': 4},
    ]

    base = json.load(open(os.path.join(MAPS_DIR, 'interlude-placeholder004.json'), encoding='utf-8'))['draft']
    draft = {k: v for k, v in base.items() if not isinstance(v, list)}
    n = W * H
    draft.update({
        'id': MAP_ID,
        'title': 'Bosque Fechado',
        'place': 'Bosque Fechado',
        'briefing': 'Um combate de campo no coração do Bosque Fechado: lobos e javalis cercam o anel central, mudas carnívoras guardam a ladeira oeste e a ravina leste, e uma bruxa observa da cabana caída sobre a clareira das brasas.',
        'objective': 'Derrote todos os inimigos',
        'cols': W,
        'rows': H,
        'hub': False,
        'explore': False,
        'autoTactics': True,
        'fog': False,
        'environment': 'outdoor',
        'win': 'rout',
        'timeOfDay': 'dusk',
        'tiles': [t[(i % W, i // W)] for i in range(n)],
        'tileVariants': [None] * n,
        'tileRots': [0] * n,
        'terrainElevations': [elev.get((i % W, i // W), 0) for i in range(n)],
        'waterLevels': [None] * n,
        'decorations': decorations,
        'elementalFx': [],
        'playerSpawns': player_spawns,
        'enemySpawns': enemy_spawns,
        'neutralSpawns': [],
    })

    out_path = os.path.join(MAPS_DIR, f'{MAP_ID}001.json')
    json.dump({'serial': 1, 'savedAt': int(time.time() * 1000), 'draft': draft},
              open(out_path, 'w', encoding='utf-8'), ensure_ascii=False)
    print('Wrote', out_path)


if __name__ == '__main__':
    build()
