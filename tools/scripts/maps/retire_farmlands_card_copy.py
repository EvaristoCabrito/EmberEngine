"""Remove only the recently generated Farmlands card copies after the solid maps are installed."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CONTENT = ROOT / 'content'
MODELS = CONTENT / 'models'
MAPS = CONTENT / 'maps/ember'
COPIES = ROOT / 'build/farmfields-photo-kit'
KEYS = ('vegetable-row', 'fence-run', 'stonewall-run', 'hedge-run', 'wildflowers-plot',
        'sheaves', 'scarecrow', 'scarecrow-grim', 'haystack')
IDS = {f'ember-farmfields-{key}' for key in KEYS}
OLD_MAPS = {'farmlands006.json': 'farmlands007.json', 'farmlands-north002.json': 'farmlands-north003.json'}


def read(path):
    return json.loads(path.read_bytes())


def retire():
    candidates = {f'{key}-v01.glb': f'{key}-v01.glb' for key in KEYS}
    candidates['farmfields-photo-kit-v01.blend'] = 'farmfields-kit-v01.blend'
    targets = [(MODELS / 'farmfields' / dst, COPIES / src) for dst, src in candidates.items()]
    for target, source in targets:
        if target.read_bytes() != source.read_bytes():
            raise ValueError(f'Card copy was modified: {target}')
    for old, new in OLD_MAPS.items():
        previous, updated = read(MAPS / old)['draft'], read(MAPS / new)['draft']
        if not any(d['id'] in IDS for d in previous['decorations']) or any(d['id'] in IDS for d in updated['decorations']):
            raise ValueError(f'The solid map has not replaced {old}')
        if {k: v for k, v in previous.items() if k != 'decorations'} != {k: v for k, v in updated.items() if k != 'decorations'}:
            raise ValueError(f'{old} changed outside the decoration list')
    for path in (CONTENT / 'maps').rglob('*.json'):
        if path.parent == MAPS and path.name in OLD_MAPS:
            continue
        source = path.read_bytes()
        if any(f'"{ident}"'.encode() in source for ident in IDS):
            raise ValueError(f'Another source map still uses a card copy: {path}')

    catalog_path = CONTENT / 'data/editor-catalog.json'
    models_path = MODELS / 'models.json'
    rules_path = CONTENT / 'data/battle-rules.json'
    catalog, models, rules = map(read, (catalog_path, models_path, rules_path))
    editor = catalog['editor']
    for ident in IDS:
        catalog['decorations'].pop(ident, None)
        editor['decoMeta'].pop(ident, None)
        editor['decorationInfo'].pop(ident, None)
        rules['decorations'].pop(ident, None)
    editor['architectureOrder'] = [ident for ident in editor['architectureOrder'] if ident not in IDS]
    rules['decorSets']['barricadeLike'] = [ident for ident in rules['decorSets']['barricadeLike'] if ident not in IDS]
    models['models'] = [row for row in models['models'] if row['id'] not in IDS]

    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    models_path.write_text(json.dumps(models, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    rules_path.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding='utf-8')
    for target, _ in targets:
        target.unlink()
        print('removed', target.name)
    for old in OLD_MAPS:
        (MAPS / old).unlink()
        print('removed', old)


if __name__ == '__main__':
    retire()
