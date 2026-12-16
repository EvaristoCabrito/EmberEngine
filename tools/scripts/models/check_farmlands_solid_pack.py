"""Audit every decoration used by the two Farmlands halves before publishing a 3D pack."""

import argparse
import json
import struct
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CONTENT = ROOT / 'content'
MAPS = ('farmlands-north002.json', 'farmlands006.json')
PREFIX = 'ember-farmfields-'
REPLACEMENTS = {
    'floor-connector': 'road-passage',
    'dungeon-exit': 'road-exit',
    'ember-polyhaven-tree-small-02': 'broadleaf',
    'ember-tavern-stone-hearth': 'stone-hearth',
}


def mesh_info(path):
    with path.open('rb') as stream:
        header = stream.read(20)
        magic, version, _, length, kind = struct.unpack('<4sIII4s', header)
        if (magic, version, kind) != (b'glTF', 2, b'JSON'):
            raise ValueError(f'Invalid GLB: {path}')
        return json.loads(stream.read(length))


def check_solid(path):
    document = mesh_info(path)
    materials = document.get('materials', [])
    primitives = [p for m in document['meshes'] for p in m['primitives']]
    for p in primitives:
        if materials[p['material']].get('alphaMode', 'OPAQUE') != 'OPAQUE':
            raise ValueError(f'Nonopaque material in {path}')
        bounds = document['accessors'][p['attributes']['POSITION']]
        if min(b - a for a, b in zip(bounds['min'], bounds['max'])) <= 0.001:
            raise ValueError(f'Flat mesh in {path}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('stage', type=Path)
    args = cli.parse_args()
    catalogue = json.loads((CONTENT / 'data/editor-catalog.json').read_bytes())
    counts = {}
    for filename in MAPS:
        draft = json.loads((CONTENT / 'maps/ember' / filename).read_bytes())['draft']
        counts[filename] = Counter(p['id'] for p in draft['decorations'])
    identifiers = sorted({key for row in counts.values() for key in row})
    report = {}
    for key in identifiers:
        entry = catalogue['decorations'][key]
        note = {'instances': {m: counts[m][key] for m in MAPS}}
        if key.startswith(PREFIX) or key in REPLACEMENTS:
            piece = REPLACEMENTS.get(key, key.removeprefix(PREFIX))
            file = args.stage / f'{"scarecrow-grim" if piece == "scarecrow" else piece}-solid-v01.glb'
            check_solid(file)
            note.update(state='solid replacement', file=file.name)
        elif entry.get('architecture'):
            note.update(state='existing engine geometry')
        elif entry.get('model'):
            url = entry['model']['file']
            path = CONTENT / ('models/' + url.removeprefix('/game/ember/') if url.startswith('/game/ember/')
                              else 'assets' + url)
            document = mesh_info(path)
            cutouts = [m.get('name', '') for m in document.get('materials', []) if m.get('alphaMode', 'OPAQUE') != 'OPAQUE']
            note.update(file=str(path.relative_to(CONTENT)),
                        state='inspect alpha geometry' if cutouts else 'existing opaque model')
            if cutouts:
                note['cutout_materials'] = cutouts
        else:
            note.update(state='needs 3D representation')
        report[key] = note
    with (args.stage / 'pack-audit.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    missing = [key for key, entry in report.items() if entry['state'] in ('inspect alpha geometry', 'needs 3D representation')]
    if missing:
        raise SystemExit(f'Unresolved decoration: {", ".join(missing)}')
    print(f'{len(report)} decoration types audited')
    for status, count in Counter(row['state'] for row in report.values()).items():
        print(f'{count} {status}')


if __name__ == '__main__':
    main()
