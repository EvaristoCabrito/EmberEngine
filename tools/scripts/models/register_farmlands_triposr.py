"""Register reviewed Farmlands TripoSR models and queue one additive pack revision."""
import argparse
import json
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_farmlands_triposr import ROOT, SPECS, STAGE

LABELS = {
    'poco': 'Po\u00e7o de pedra com sarilho', 'carroca': 'Carro\u00e7a de duas rodas',
    'arado': 'Arado de madeira e ferro', 'cocho': 'Cocho com \u00e1gua',
    'lenha': 'Pilha de lenha', 'colmeias': 'Colmeias de palha',
    'carrinho': 'Carrinho de m\u00e3o', 'cestos': 'Cestos da colheita',
    'porteira': 'Porteira de madeira', 'varal': 'Varal de roupa',
    'espantalho-b': 'Espantalho encapuzado', 'fardos': 'Pilha de fardos de feno',
}
FOOTPRINTS = {
    1: ('one', (0,)), 2: ('pair', (0, 1)), 3: ('triple', (-1, 0, 1)),
}


def read(path):
    return json.loads(path.read_bytes())


def save(path, data, compact=False):
    opts = {'separators': (',', ':')} if compact else {'indent': 2}
    path.write_text(json.dumps(data, ensure_ascii=False, **opts) + '\n', encoding='utf-8')


def verified_glb(path):
    with path.open('rb') as stream:
        magic, version, _, size, kind = struct.unpack('<4sIII4s', stream.read(20))
        if (magic, version, kind) != (b'glTF', 2, b'JSON'):
            raise ValueError(f'Invalid GLB: {path}')
        doc = json.loads(stream.read(size))
    for mesh in doc['meshes']:
        for primitive in mesh['primitives']:
            bounds = doc['accessors'][primitive['attributes']['POSITION']]
            if min(hi - lo for lo, hi in zip(bounds['min'], bounds['max'])) < 0.005:
                raise ValueError(f'Flat mesh: {path}')
            if doc['materials'][primitive['material']].get('alphaMode', 'OPAQUE') != 'OPAQUE':
                raise ValueError(f'Nonopaque material: {path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--renders-shown', action='store_true', required=True)
    parser.parse_args()
    report = read(STAGE / 'review.json')
    if set(report) != set(SPECS):
        raise ValueError('Incomplete render batch')
    content = ROOT / 'content'
    library = content / 'models/farmfields'
    models_path = content / 'models/models.json'
    catalog_path = content / 'data/editor-catalog.json'
    models, catalog = read(models_path), read(catalog_path)
    editor = catalog['editor']
    queue_path = ROOT / 'build/meshes/status-mesh-cook.json'
    queue = read(queue_path)
    base = ROOT / 'build/meshes/status-farmlands-solid-v01-source'
    pending = ROOT / 'build/meshes/status-farmlands-solid-v02-source'
    pack = 'build/meshes/status-farmlands-solid-v02.pak'
    launcher = ROOT / 'JOGAR.bat'
    launcher_bytes = launcher.read_bytes()
    line = next(line for line in launcher_bytes.splitlines(keepends=True)
                if b'status-farmlands-solid-v01.pak' in line)
    if pending.exists() or (ROOT / pack).exists() or b'status-farmlands-solid-v02.pak' in launcher_bytes:
        raise FileExistsError('Pack revision already exists')
    if not base.is_dir():
        raise FileNotFoundError(base)
    copies, pack_names = {}, []
    for key, result in report.items():
        ident = f'ember-farmfields-{key}-solid'
        if ident in catalog['decorations'] or any(m['id'] == ident for m in models['models']):
            raise FileExistsError(ident)
        for angle in range(4):
            if not (STAGE / key / f'preview_{angle}.png').is_file():
                raise FileNotFoundError(f'Preview for {key}, angle {angle}')
        glb = STAGE / 'models' / result['glb']
        verified_glb(glb)
        stem = glb.stem
        for asset in (glb, glb.with_suffix('.blend'), glb.with_name(stem + '-color.png')):
            if (library / asset.name).exists() or not asset.is_file():
                raise ValueError(f'Missing or conflicting asset: {asset}')
            copies[asset.name] = asset
        pack_names.append(f'meshes/ember/farmfields/{stem}.mesh')
        footprint, offsets = FOOTPRINTS[result['footprint']]
        name = LABELS[key]
        width, _, height = result['size']
        model = {'model': ident, 'file': '/game/ember/farmfields/' + glb.name, 'height': height}
        models['models'].append({'id': ident, 'name': name, 'kit': 'farmfields', **model, 'width': width,
                                 'footprint': footprint, 'section': 'Fazenda', 'blocks': False,
                                 'triangles': result['triangles']})
        catalog['decorations'][ident] = {
            'name': name, 'footprint': [{'dx': x, 'dy': 0} for x in offsets], 'blockingFootprint': None,
            'architectureSpan': False, 'architecture': False, 'model3d': 'prop', 'model': model,
            'mirrorAlternate': False, 'exitKind': None, 'size': {'w': width, 'h': height},
            'light': None, 'standOn': False, 'lockYaw': False, 'nudge': 0,
        }
        editor['decoMeta'][ident] = {
            'model3d': 'prop', 'exitKind': None, 'props3d': True, 'rockStyle': False, 'thickWall': False,
            'doorStyle': None, 'wallTexture': None, 'solidHouse': False, 'solidCart': False,
            'solidRock': False, 'chest': False, 'manual': True, 'art': '',
        }
        editor['decorationInfo'][ident] = {'section': 'Fazenda', 'tile': None, 'thumb': '', 'blocksByDefault': False}
        editor['architectureOrder'].append(ident)
    queue.append({'label': 'Farmlands 3D - 12 pecas TripoSR', 'model': '12 modelos novos', 'pack': pack,
                  'source': pending.relative_to(ROOT).as_posix(), 'mesh': pack_names[0], 'meshes': pack_names})
    shutil.copytree(base, pending)
    for filename, asset in copies.items():
        with asset.open('rb') as source, (library / filename).open('xb') as dest:
            shutil.copyfileobj(source, dest)
        if filename.endswith('.glb'):
            with asset.open('rb') as source, (pending / 'ember/farmfields' / filename).open('xb') as dest:
                shutil.copyfileobj(source, dest)
    save(models_path, models)
    save(catalog_path, catalog, compact=True)
    save(queue_path, queue)
    launcher.write_bytes(launcher_bytes.replace(line, line + line.replace(b'status-farmlands-solid-v01.pak', b'status-farmlands-solid-v02.pak'), 1))
    sys.path.insert(0, str(ROOT / 'tools/status-app'))
    import ready_to_cook
    ready_to_cook.sync_mesh_panel()
    print(f'Registered {len(pack_names)} models; queued {pack}')


if __name__ == '__main__':
    main()
