"""Construtor de mapas de castelo (ao ar livre, muralhas do kit castle-3d-*), para o Castelo de Hablock em duas eras."""
import json
import os
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..'))
BOARD = json.load(open(os.path.join(REPO, 'content/data/board.json'), encoding='utf-8'))
CATALOG = json.load(open(os.path.join(REPO, 'content/data/editor-catalog.json'), encoding='utf-8'))
DECOS = CATALOG['decorations']
META = CATALOG['editor']['decoMeta']
TERRAIN = BOARD['terrain']
ARCH_BLOCK = {'wall', 'door', 'secretDoor'}


def footprint(ident, x, y):
    fp = (DECOS.get(ident) or {}).get('footprint') or [{'dx': 0, 'dy': 0}]
    if isinstance(fp, dict):
        fp = [fp]
    return [(x + f.get('dx', 0), y + f.get('dy', 0)) for f in fp]


def neighbours(x, y, cols, rows):
    odd = y & 1
    for dx, dy in ((1, 0), (-1, 0), (odd, -1), (odd - 1, -1), (odd, 1), (odd - 1, 1)):
        n = (x + dx, y + dy)
        if 0 <= n[0] < cols and 0 <= n[1] < rows:
            yield n


def blocks(ident):
    d = DECOS.get(ident) or {}
    if d.get('model3d') in ARCH_BLOCK or 'barricade' in ident:
        return True
    return bool((META.get(ident) or {}).get('chest'))


class CastleMap:
    def __init__(self, map_id, cols, rows):
        self.id, self.cols, self.rows = map_id, cols, rows
        self.t = {(x, y): 'void' for y in range(rows) for x in range(cols)}
        self.elev = {}
        self.walls = {}
        self.openings = {}
        self.props, self.owner, self.people = [], {}, {}
        self.players, self.enemies, self.neutrals = [], [], []
        self.rooms = {}
        self.notes = []

    def fill(self, x0, y0, x1, y1, terr):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if (x, y) in self.t:
                    self.t[(x, y)] = terr

    def cells(self, cells, terr):
        for c in cells:
            self.t[c] = terr

    def raise_(self, cells, h=1):
        for c in cells:
            self.elev[c] = h

    def wall(self, x, y, piece):
        self.openings.pop((x, y), None)
        self.walls[(x, y)] = piece
        if self.t[(x, y)] in ('void', 'water'):
            self.t[(x, y)] = 'nave'

    def wall_rect(self, x0, y0, x1, y1, piece):
        for x in range(x0, x1 + 1):
            self.wall(x, y0, piece)
            self.wall(x, y1, piece)
        for y in range(y0, y1 + 1):
            self.wall(x0, y, piece)
            self.wall(x1, y, piece)

    def wall_line(self, cells, piece):
        for c in cells:
            self.wall(*c, piece)

    def solid(self, x0, y0, x1, y1, piece):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.wall(x, y, piece)

    def blob(self, cx, cy, piece):
        self.wall(cx, cy, piece)
        for n in neighbours(cx, cy, self.cols, self.rows):
            self.wall(*n, piece)

    def unwall(self, x, y, terr):
        self.walls.pop((x, y), None)
        self.openings.pop((x, y), None)
        self.t[(x, y)] = terr

    def open_(self, x, y, piece, terr='nave', **fields):
        self.walls.pop((x, y), None)
        d = {'id': piece, 'x': x, 'y': y}
        d.update(fields)
        self.openings[(x, y)] = d
        self.t[(x, y)] = terr
        return d

    def room(self, rid, name, rects, zone, kind='room'):
        self.rooms[rid] = {'name': name, 'rects': [list(r) for r in rects], 'zone': zone, 'kind': kind}

    def walkable(self, c):
        if c not in self.t or c in self.walls:
            return False
        o = self.openings.get(c)
        if o and blocks(o['id']):
            return False
        if not TERRAIN[self.t[c]].get('passable'):
            return False
        return True

    def _check(self, cells, ident, allow_blocked=False):
        for c in cells:
            if c not in self.t:
                raise SystemExit(f'{self.id}: {ident} em {c} fora do tabuleiro')
            if not allow_blocked and not self.walkable(c):
                raise SystemExit(f'{self.id}: {ident} em {c} não está em chão andável ({self.t[c]})')
            if c in self.walls or c in self.openings:
                raise SystemExit(f'{self.id}: {ident} em {c} cai sobre muralha/porta')
            if c in self.owner:
                raise SystemExit(f'{self.id}: {ident} em {c} cai sobre {self.owner[c]}')
            if c in self.people:
                raise SystemExit(f'{self.id}: {ident} em {c} cai sobre {self.people[c]}')

    def can_place(self, ident, x, y, allow_blocked=False):
        try:
            self._check(footprint(ident, x, y), ident, allow_blocked)
            return True
        except SystemExit:
            return False

    def prop(self, ident, x, y, allow_blocked=False, **extra):
        cells = footprint(ident, x, y)
        self._check(cells, ident, allow_blocked)
        d = {'id': ident, 'x': x, 'y': y}
        d.update(extra)
        self.props.append(d)
        for c in cells:
            self.owner[c] = ident
        return d

    def try_prop(self, ident, x, y, **extra):
        if self.can_place(ident, x, y):
            return self.prop(ident, x, y, **extra)
        return None

    def person(self, side, name, class_id, x, y, level=None, **extra):
        c = (x, y)
        if not self.walkable(c) or c in self.owner or c in self.people:
            raise SystemExit(f'{self.id}: {name} em {c} não cabe ({self.t.get(c)}, {self.owner.get(c) or self.people.get(c)})')
        self.people[c] = name
        s = {'name': name, 'classId': class_id, 'x': x, 'y': y}
        if level is not None:
            s['level'] = level
        s.update(extra)
        {'player': self.players, 'enemy': self.enemies, 'neutral': self.neutrals}[side].append(s)
        return s

    def build(self):
        n = self.cols * self.rows
        tiles = [self.t[(i % self.cols, i // self.cols)] for i in range(n)]
        elev = [self.elev.get((i % self.cols, i // self.cols), 0) for i in range(n)]
        line = set(self.walls) | set(self.openings)
        decos = []
        for (x, y) in sorted(self.walls, key=lambda c: (c[1], c[0])):
            horiz = (x - 1, y) in line or (x + 1, y) in line
            vert = (x, y - 1) in line or (x, y + 1) in line
            decos.append({'id': self.walls[(x, y)], 'x': x, 'y': y,
                          'wallOrientation': 'horizontal' if horiz or not vert else 'vertical'})
        for (x, y), d in sorted(self.openings.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            horiz = (x - 1, y) in line and (x + 1, y) in line
            d = dict(d)
            d['rot'] = 0 if horiz else 1
            d['wallOrientation'] = 'horizontal' if horiz else 'vertical'
            decos.append(d)
        decos += self.props
        return tiles, elev, decos

    def draft(self, base, **fields):
        tiles, elev, decos = self.build()
        n = self.cols * self.rows
        d = dict(base)
        d.update(fields)
        d.update({'id': self.id, 'cols': self.cols, 'rows': self.rows, 'tiles': tiles, 'tileVariants': [None] * n,
                  'tileRots': [0] * n, 'terrainElevations': elev, 'waterLevels': [None] * n,
                  'decorations': decos, 'elementalFx': [], 'playerSpawns': self.players,
                  'enemySpawns': self.enemies, 'neutralSpawns': self.neutrals})
        return d

    def write(self, out_dir, base, **fields):
        os.makedirs(out_dir, exist_ok=True)
        for f in os.listdir(out_dir):
            if f.startswith(self.id) and f[len(self.id):-5].isdigit():
                os.remove(os.path.join(out_dir, f))
        path = os.path.join(out_dir, f'{self.id}001.json')
        json.dump({'serial': 1, 'savedAt': int(time.time() * 1000), 'draft': self.draft(base, **fields)},
                  open(path, 'w', encoding='utf-8'), ensure_ascii=False)
        return path

    def ascii(self):
        rows = []
        for y in range(self.rows):
            s = ' ' if y & 1 else ''
            for x in range(self.cols):
                c = (x, y)
                ch = {'void': ' ', 'water': '~', 'plains': '.', 'nave': ',', 'woods': 'w', 'ruins': ':', 'column': 'O',
                      'ember': '*', 'door': 'D', 'barricade': 'B'}.get(self.t[c], '?')
                if c in self.walls:
                    p = self.walls[c]
                    ch = 'T' if 'tower' in p else 'R' if 'ruin' in p else '#'
                if c in self.openings:
                    p = self.openings[c]['id']
                    ch = 'S' if 'secret' in p else 'G' if 'gate' in p else 'd' if 'reinforced' in p else '|'
                if c in self.owner:
                    ch = 'p'
                if c in self.people:
                    ch = '@'
                if self.elev.get(c) and ch in '.,:':
                    ch = '^'
                s += ch
            rows.append(f'{y:2} ' + s)
        hdr = '   ' + ''.join(str(x // 10) for x in range(self.cols)) + '\n   ' + ''.join(str(x % 10) for x in range(self.cols))
        return hdr + '\n' + '\n'.join(rows)
