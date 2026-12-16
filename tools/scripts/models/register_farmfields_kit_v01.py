"""Put the Farmlands' fields kit v01 (create_farmfields_kit_v01.py) in the game's lists.

  python -I tools/scripts/models/register_farmfields_kit_v01.py

content/models/models.json and content/data/editor-catalog.json gain `ember-farmfields-<name>` (section Fazenda), with the measures
the build wrote in build/models-tmp/farmfields/manifest.json. Only these ids are touched. Idempotent.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / 'content/models/models.json'
CATALOG = ROOT / 'content/data/editor-catalog.json'
MANIFEST = Path(os.environ.get('FARMFIELDS_OUT') or ROOT / 'build/models-tmp/farmfields') / 'manifest.json'
BATTLE_RULES = ROOT / 'content/data/battle-rules.json'
FOOTPRINTS = {'one': [{'dx': 0, 'dy': 0}], 'pair': [{'dx': 0, 'dy': 0}, {'dx': 1, 'dy': 0}]}
SECTION = 'Fazenda'  # (the houses' kit's section: one farm shelf in the editor)


def main():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    models = json.loads(MODELS.read_text(encoding='utf-8'))
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    rules = json.loads(BATTLE_RULES.read_text(encoding='utf-8'))
    rules_changed = False
    editor = catalog['editor']
    for key, m in manifest.items():
        mid = f'ember-farmfields-{key}'
        entry = {'id': mid, 'name': m['name'], 'kit': 'farmfields', 'model': f'ember-farmfields-{key}',
                 'file': f"/game/ember/farmfields/{m['file']}", 'height': m['height'], 'width': m['width'], 'footprint': m['footprint'],
                 'section': SECTION, 'blocks': m['blocks'], 'triangles': m['triangles']}
        if m.get('light'):
            entry['light'] = m['light']
        index = next((i for i, x in enumerate(models['models']) if x['id'] == mid), len(models['models']))
        models['models'][index:index + 1] = [entry]
        catalog['decorations'][mid] = {
            'name': entry['name'], 'footprint': FOOTPRINTS[m['footprint']], 'blockingFootprint': None, 'architectureSpan': False,
            'architecture': False, 'model3d': 'prop', 'model': {'model': entry['model'], 'file': entry['file'], 'height': entry['height']},
            'mirrorAlternate': False, 'exitKind': None, 'size': {'w': entry['width'], 'h': entry['height']}, 'light': m.get('light'),
            'standOn': False, 'lockYaw': False, 'nudge': 0,
        }
        editor['decoMeta'][mid] = {
            'model3d': 'prop', 'exitKind': None, 'props3d': True, 'rockStyle': False, 'thickWall': False, 'doorStyle': None,
            'wallTexture': None, 'solidHouse': False, 'solidCart': False, 'solidRock': False, 'chest': False, 'manual': True, 'art': '',
        }
        editor['decorationInfo'][mid] = {'section': SECTION, 'tile': None, 'thumb': '', 'blocksByDefault': m['blocks']}
        if m['blocks']:
            rule = {'footprint': FOOTPRINTS[m['footprint']], 'blockingFootprint': None, 'architectureSpan': 0,
                    'model3d': 'prop', 'doorStyle': None, 'tile': None, 'exitKind': None, 'rockStyle': None}
            if rules['decorations'].get(mid) != rule:
                rules['decorations'][mid] = rule
                rules_changed = True
            barricades = rules['decorSets']['barricadeLike']
            if mid not in barricades:
                barricades.append(mid)
                rules_changed = True
        if mid not in editor['architectureOrder']:
            editor['architectureOrder'].append(mid)
        print('registered', mid, entry['height'], entry['width'], m['footprint'])
    MODELS.write_text(json.dumps(models, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    if rules_changed:
        BATTLE_RULES.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    raise SystemExit(
        'O catálogo de cartões Farmlands foi aposentado. '
        'Use tools/scripts/maps/publish_farmlands_solid_pack.py para publicar o kit volumétrico.'
    )
