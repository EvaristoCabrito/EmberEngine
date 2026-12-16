"""Install the rendered Farmlands solid pack and save both new map revisions."""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CONTENT = ROOT / 'content'
sys.path.insert(0, str(CONTENT.parent / 'tools/scripts/models'))
from check_farmlands_solid_pack import check_solid, mesh_info

MAPS = CONTENT / 'maps/ember'
ASSETS = CONTENT / 'models/farmfields'


def read(path):
    return json.loads(path.read_bytes())


def write(path, data, *, compact=False, newline=True):
    formatted = json.dumps(data, ensure_ascii=False, indent=None if compact else 2,
                           separators=(',', ':') if compact else None)
    path.write_text(formatted + ('\n' if newline else ''), encoding='utf-8')


def verify_waypoints(before, after, replacements, entries):
    old = [p for p in before if p['id'] in ('floor-connector', 'dungeon-exit')]
    for marker in old:
        new = {**marker, 'id': replacements[marker['id']]}
        assert new in after
        rule = entries[new['id']]['rule']
        expected = 'connector' if marker['id'] == 'floor-connector' else 'dungeon'
        assert rule['exitKind'] == expected


def publish(stage):
    plan = read(stage / 'solid-catalogue-proposal.json')
    replacements, entries = plan['replaces'], plan['entries']
    paths = {
        'models': CONTENT / 'models/models.json',
        'catalogue': CONTENT / 'data/editor-catalog.json',
        'rules': CONTENT / 'data/battle-rules.json',
    }
    texts = {key: path.read_bytes() for key, path in paths.items()}
    models, catalog, rules = (json.loads(texts[k]) for k in ('models', 'catalogue', 'rules'))
    editor = catalog['editor']
    add_files = {}
    for ident, item in entries.items():
        if ident in catalog['decorations'] or any(m['id'] == ident for m in models['models']):
            raise FileExistsError(ident)
        decoration, info = item['decoration'], item['editorInfo']
        model = decoration['model']
        filename = Path(model['file']).name
        check_solid(stage / filename)
        add_files[filename] = stage / filename
        doc = mesh_info(stage / filename)
        triangles = sum(doc['accessors'][p['indices']]['count'] // 3 for mesh in doc['meshes']
                        for p in mesh['primitives'] if 'indices' in p)
        model_row = {'id': ident, 'name': decoration['name'], 'kit': 'farmfields', 'model': model['model'],
                     'file': model['file'], 'height': model['height'], 'width': decoration['size']['w'],
                     'footprint': 'one' if len(decoration['footprint']) == 1 else 'pair',
                     'section': info['section'], 'blocks': info['blocksByDefault'], 'triangles': triangles}
        if decoration.get('light'):
            model_row['light'] = decoration['light']
        models['models'].append(model_row)
        catalog['decorations'][ident] = decoration
        editor['decorationInfo'][ident] = info
        editor['architectureOrder'].append(ident)
        editor['decoMeta'][ident] = {
            'model3d': 'prop', 'exitKind': decoration['exitKind'], 'props3d': True, 'rockStyle': False,
            'thickWall': False, 'doorStyle': None, 'wallTexture': None, 'solidHouse': False,
            'solidCart': False, 'solidRock': False, 'chest': False, 'manual': True, 'art': '',
        }
        if item['rule']:
            rules['decorations'][ident] = {**item['rule'], 'model3d': 'prop'}
        if item['blocksInBattle']:
            rules['decorSets']['barricadeLike'].append(ident)
    if len(entries) != 19:
        raise ValueError('Incomplete Farmlands solid pack')

    old_names = {'farmlands-north': 'farmlands-north002.json', 'farmlands': 'farmlands006.json'}
    for filename in plan['maps']:
        proposal = read(stage / filename)['draft']
        old = read(MAPS / old_names[proposal['id']])['draft']
        verify_waypoints(old['decorations'], proposal['decorations'], replacements, entries)
        mapped = [{**p, 'id': replacements.get(p['id'], p['id'])} for p in old['decorations']]
        if proposal != {**old, 'decorations': mapped}:
            raise ValueError(f'Draft contains changes outside the 3D replacement: {filename}')
        if any(d['id'] not in catalog['decorations'] for d in mapped):
            raise ValueError(f'Unknown decoration in {filename}')

    collisions = [p for p in [*(ASSETS / f for f in add_files), *(MAPS / f for f in plan['maps'])] if p.exists()]
    if collisions or any(paths[k].read_bytes() != texts[k] for k in paths):
        raise FileExistsError(f'Existing target or changed catalogue: {collisions}')
    for filename, source in add_files.items():
        with source.open('rb') as data, (ASSETS / filename).open('xb') as output:
            shutil.copyfileobj(data, output)
    write(paths['models'], models)
    write(paths['catalogue'], catalog, compact=True)
    write(paths['rules'], rules, newline=False)
    for filename in plan['maps']:
        with (stage / filename).open('rb') as data, (MAPS / filename).open('xb') as output:
            shutil.copyfileobj(data, output)
        print('saved', filename)
    print(f'{len(add_files)} solid GLBs registered')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    publish(parser.parse_args().stage)
