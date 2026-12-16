"""Put the Deep Ashen kit v01 (create_deep_ashen_kit_v01.py) in the game's tables and on the Cook list.

  python -I tools/scripts/models/register_deep_ashen_kit_v01.py

1. content/models/models.json and the editor catalogue gain `ember-deepashen-<name>` (section Madeira Morta), with the measures
   the build wrote in build/models-tmp/deepashen/manifest.json; the two pieces with live coals carry their fire and a light.
2. The GLBs are copied into the source folder of the 3D pack that still waits for the Cook
   (build/meshes/status-cemetery-props-v02-source, pack status-cemetery-props-v02.pak: JOGAR.bat already opens that pack), under
   ember/deepashen. If that pack was cooked meanwhile, nothing is copied and the script stops: the kit then needs a pack of its own.
3. build/meshes/status-mesh-cook.json gains one job per map (the Cook publishes the map's revision that places the kit once the
   pack holds the kit's mesh): deep-ashen-forest 15 -> 16, deep-ashen-ravine 4 -> 5, deep-ashen-root-sanctuary 4 -> 5.
Nothing else in any file is touched. Idempotent. The Cook itself is the user's button.
"""
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / 'content/models/models.json'
CATALOG = ROOT / 'content/data/editor-catalog.json'
MANIFEST = ROOT / 'build/models-tmp/deepashen/manifest.json'
GLBS = ROOT / 'content/models/deepashen'
SOURCE = 'build/meshes/status-cemetery-props-v02-source'
PACK = 'build/meshes/status-cemetery-props-v02.pak'
JOBS = ROOT / 'build/meshes/status-mesh-cook.json'
SECTION = 'Madeira Morta'
FLAME = [1, 0.7, 0.36]  # the one colour of every fire (MapStage kFlameLightColor)
MAPS = [('deep-ashen-forest', 15, 16, 'Deep Ashen Forest'), ('deep-ashen-ravine', 4, 5, 'Deep Ashen Ravine'),
        ('deep-ashen-root-sanctuary', 4, 5, 'Deep Ashen Root Sanctuary')]
CHECK = 'rock-outcrop'  # a piece every one of the three maps places: the Cook looks for its mesh in the pack


def register(models, catalog, manifest):
    """Adds the kit to the two tables (dicts, changed in place); returns the ids."""
    editor, decorations = catalog['editor'], catalog['decorations']
    ids = []
    for key, m in manifest.items():
        mid = f'ember-deepashen-{key}'
        entry = {'id': mid, 'name': m['name'], 'kit': 'deepashen', 'model': mid, 'file': f"/game/ember/deepashen/{m['file']}", 'height': m['height'],
                 'width': m['width'], 'footprint': 'one', 'section': SECTION, 'blocks': m['blocks'], 'triangles': m['triangles']}
        models['models'] = [x for x in models['models'] if x['id'] != mid] + [entry]
        # Blender's (x, y, z up) -> the model's space in the game (x, z up -> y, -y -> z), from the model's own floor
        fire = [{'at': [round(f['at'][0], 4), round(f['at'][2] - m['base'], 4), round(-f['at'][1], 4)], 'height': f['height'],
                 'radius': f['radius'], 'turbulence': f['turbulence']} for f in m['fire']]
        light = None
        if fire:
            first = fire[0]
            light = {'color': FLAME, 'intensity': 5, 'radius': 3.5, 'flicker': 1, 'minHeight': round(first['at'][1] + first['height'] * 0.35, 3),
                     'offset': [round(first['at'][0] - m['centre'][0], 3), round(first['at'][2] + m['centre'][1], 3)]}
        decorations[mid] = {
            'name': m['name'], 'footprint': [{'dx': 0, 'dy': 0}], 'blockingFootprint': None, 'architectureSpan': False, 'architecture': False,
            'model3d': 'prop', 'model': {'model': mid, 'file': entry['file'], 'height': m['height']}, 'mirrorAlternate': False, 'exitKind': None,
            'size': {'w': m['width'], 'h': m['height']}, 'light': light, 'standOn': False, 'lockYaw': False, 'nudge': 0,
        }
        if fire:
            decorations[mid]['fire'] = fire
        editor['decoMeta'][mid] = {
            'model3d': 'prop', 'exitKind': None, 'props3d': True, 'rockStyle': False, 'thickWall': False, 'doorStyle': None, 'wallTexture': None,
            'solidHouse': False, 'solidCart': False, 'solidRock': False, 'chest': False, 'manual': True, 'art': '',
        }
        editor['decorationInfo'][mid] = {'section': SECTION, 'tile': None, 'thumb': '', 'blocksByDefault': bool(m['blocks'])}
        if mid not in editor['architectureOrder']:
            editor['architectureOrder'].append(mid)
        ids.append(mid)
    return ids


def save(path, text):
    """Writes over the file in place. Another program reading it at that moment makes Windows refuse to empty it first
    (Errno 22), so the new text goes over the old and the file is cut to length after; tried again for a few seconds."""
    data = text.encode('utf-8')
    for _ in range(40):
        try:
            with open(path, 'r+b') as f:
                f.write(data)
                f.truncate(len(data))
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f'could not write {path}')


def main():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if (ROOT / PACK).exists():
        raise SystemExit(f'{PACK} was cooked already: the kit needs a pack of its own (nothing changed)')
    for name, _, revision, _ in MAPS:
        f = ROOT / f'content/maps/ember/{name}{revision:03}.json'
        ids = {p['id'] for p in json.loads(f.read_text(encoding='utf-8'))['draft']['decorations']}
        if f'ember-deepashen-{CHECK}' not in ids:
            raise SystemExit(f'{f.name} does not place the kit: run its generator with --cook first')
    models = json.loads(MODELS.read_text(encoding='utf-8'))
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    ids = register(models, catalog, manifest)
    save(MODELS, (json.dumps(models, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n'))  # this file's own line ends
    save(CATALOG, json.dumps(catalog, ensure_ascii=False, separators=(',', ':')))
    print('registered:', ', '.join(ids))

    target = ROOT / SOURCE / 'ember' / 'deepashen'
    target.mkdir(parents=True, exist_ok=True)
    for m in manifest.values():
        shutil.copy2(GLBS / m['file'], target / m['file'])
    print('copied to the Cook source:', len(manifest), 'models ->', target.relative_to(ROOT))

    jobs = json.loads(JOBS.read_text(encoding='utf-8'))
    mesh = f"meshes/ember/deepashen/{manifest[CHECK]['file'][:-4]}.mesh"
    for name, previous, revision, title in MAPS:
        job = {'label': f'{title} · kit Deep Ashen v01 (8 peças 3D)', 'model': manifest[CHECK]['file'], 'source': SOURCE, 'pack': PACK, 'mesh': mesh,
               'map': name, 'previousRevision': previous, 'revision': revision, 'mapFile': f'content/maps/ember/{name}{revision:03}.json'}
        jobs = [j for j in jobs if not (j['map'] == name and j['revision'] == revision)] + [job]
    save(JOBS, json.dumps(jobs, ensure_ascii=False, indent=2) + '\n')
    sys.path.insert(0, str(ROOT / 'tools' / 'status-app'))
    import ready_to_cook
    ready_to_cook.sync_mesh_panel()
    print('Cook list:', [(j['label'], j['revision']) for j in ready_to_cook.mesh_jobs()])


if __name__ == '__main__':
    main()
