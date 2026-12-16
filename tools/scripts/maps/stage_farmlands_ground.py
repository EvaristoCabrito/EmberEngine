"""Give the Farmlands' three plains tile versions their own photo grounds (they had no layer: the board drew the bare base green).
Only the two Farmlands maps use these versions; the maps themselves do not change. Shown after the next Cook.

  python -I tools/scripts/maps/stage_farmlands_ground.py
"""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GROUNDS = (  # (plains tile version, texture in content/ground, label)
    (44, 'farmlands-pasto-v01', 'Farmlands - pasto'),
    (46, 'farmlands-terra-lavrada-v01', 'Farmlands - terra lavrada'),
    (47, 'farmlands-estrada-v01', 'Farmlands - estrada'),
)


def main():
    board_path = ROOT / 'content/data/board.json'
    tiles = ROOT / 'content/assets/game/ground-variant-tiles'
    board_text = board_path.read_text(encoding='utf-8')
    board = json.loads(board_text)
    layers, variants = board['groundLayers'], board['groundVariantLayers']
    for variant, key, label in GROUNDS:
        if any(v['key'] == key or (v['terrain'], v['variant']) == ('plains', variant) for v in variants):
            raise ValueError(f'plains {variant} / {key} is already registered')
        source = ROOT / 'content/ground' / (key + '.png')
        target = tiles / (key + '.png')
        if not source.is_file():
            raise FileNotFoundError(source)
        index = len(board['groundLayerTerrains']) + 3 + len(variants)
        if index != len(layers) or index != board['groundLayerCount']:
            raise ValueError('Unexpected ground variant layout')
        if not target.exists():
            shutil.copyfile(source, target)
        layers.append({'index': index, 'key': key, 'relief': 0, 'color': '/game/ground-variant-tiles/' + key + '.png'})
        board['groundLayerCount'] = len(layers)
        variants.append({'key': key, 'terrain': 'plains', 'variant': variant, 'file': key + '.png', 'label': label, 'relief': 0})
        print(f'plains {variant}: {key}')
    if board_path.read_text(encoding='utf-8') != board_text:
        raise RuntimeError('Board configuration changed while staging')
    board_path.write_text(json.dumps(board, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
