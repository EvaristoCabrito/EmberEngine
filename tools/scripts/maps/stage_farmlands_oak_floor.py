"""Register a new oak floor and stage its Farmlands revisions for the next Cook."""

import argparse
import json
import shutil
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
KEY = 'farmlands-oak-floor-v01'
TEXTURE = KEY + '.png'
VARIANT = 101


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('texture', type=Path)
    source = parser.parse_args().texture
    content = ROOT / 'content'
    board_path = content / 'data/board.json'
    maps = content / 'maps/ember'
    asset = content / 'assets/game/ground-variant-tiles' / TEXTURE
    manifest = ROOT / 'build/ground/farmlands-oak-floor-v01-publish.json'
    board_text = board_path.read_text(encoding='utf-8')
    board = json.loads(board_text)
    if any(v['key'] == KEY or (v['terrain'], v['variant']) == ('nave', VARIANT)
           for v in board['groundVariantLayers']):
        raise ValueError('Oak floor variant has already been registered')
    layers = board['groundLayers']
    index = len(board['groundLayerTerrains']) + 3 + len(board['groundVariantLayers'])
    if index != len(layers) or index != board['groundLayerCount']:
        raise ValueError('Unexpected ground variant layout')
    layers.append({'index': index, 'key': KEY, 'relief': 0, 'color': '/game/ground-variant-tiles/' + TEXTURE})
    board['groundLayerCount'] = len(layers)
    board['groundVariantLayers'].append({'key': KEY, 'terrain': 'nave', 'variant': VARIANT, 'file': TEXTURE,
                                         'label': 'Farmlands - piso de carvalho', 'relief': 0})

    active = json.loads((maps.parent / 'active.json').read_text(encoding='utf-8-sig'))
    plans = []
    for name in ('farmlands', 'farmlands-north'):
        revision = active[name]
        previous = maps / f'{name}{revision:03}.json'
        record = json.loads(previous.read_bytes())
        draft = record['draft']
        assert record['serial'] == revision and draft['id'] == name
        assert len(draft['tiles']) == len(draft['tileVariants'])
        floor_cells = [i for i, (tile, style) in enumerate(zip(draft['tiles'], draft['tileVariants']))
                       if (tile, style) == ('nave', 18)]
        if not floor_cells:
            raise ValueError(f'No farmhouse floors in {previous}')
        latest = max(int(p.stem[-3:]) for p in maps.glob(f'{name}[0-9][0-9][0-9].json'))
        serial = latest + 1
        for i in floor_cells:
            draft['tileVariants'][i] = VARIANT
        record.update(serial=serial, savedAt=int(time.time() * 1000))
        target = maps / f'{name}{serial:03}.json'
        job = {'map': name, 'previousRevision': revision, 'revision': serial,
               'file': target.relative_to(ROOT).as_posix(), 'assets': [f'ground/layer/{KEY}/color.tex']}
        plans.append((target, record, job, len(floor_cells)))

    collisions = [p for p in (asset, manifest, *(target for target, *_ in plans)) if p.exists()]
    if collisions:
        raise FileExistsError(collisions)
    with source.open('rb') as data, asset.open('xb') as output:
        shutil.copyfileobj(data, output)
    if board_path.read_text(encoding='utf-8') != board_text:
        raise RuntimeError('Board configuration changed while staging')
    board_path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for target, record, _, count in plans:
        with target.open('x', encoding='utf-8') as output:
            json.dump(record, output, ensure_ascii=False, separators=(',', ':'))
        print(f'{target.name}: {count} farmhouse floor hexes')
    with manifest.open('x', encoding='utf-8') as output:
        json.dump([job for _, _, job, _ in plans], output, indent=2)


if __name__ == '__main__':
    main()
