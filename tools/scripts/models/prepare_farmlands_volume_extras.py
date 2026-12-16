"""Stage map-local 3D replacements for the alpha foliage and hearth."""

import argparse
import json
import shutil
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def hearth(source, destination):
    raw = source.read_bytes()
    size, = struct.unpack_from('<I', raw, 12)
    document = json.loads(raw[20:20 + size])
    binary = raw[20 + size:]
    visible = []
    for node in document['nodes']:
        mesh_id = node.get('mesh')
        if mesh_id is None:
            continue
        mesh = document['meshes'][mesh_id]
        primitives = [p for p in mesh['primitives']
                      if document['materials'][p['material']].get('alphaMode', 'OPAQUE') == 'OPAQUE']
        if not primitives:
            node.pop('mesh')
            continue
        node['mesh'] = len(visible)
        visible.append({**mesh, 'primitives': primitives})
    if len(visible) != 1:
        raise ValueError('Unexpected hearth layout')
    document['meshes'] = visible
    text = json.dumps(document, separators=(',', ':')).encode('utf-8')
    text += b' ' * (-len(text) % 4)
    with destination.open('xb') as stream:
        stream.write(struct.pack('<4sIII4s', b'glTF', 2, 20 + len(text) + len(binary), len(text), b'JSON'))
        stream.write(text)
        stream.write(binary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    stage = parser.parse_args().stage
    hearth(ROOT / 'content/models/meshy/stone-hearth-v01.glb', stage / 'stone-hearth-solid-v01.glb')
    source = ROOT / 'content/assets/game/models/trees/broadleaf-photo-v02.glb'
    with source.open('rb') as data, (stage / 'broadleaf-solid-v01.glb').open('xb') as copy:
        shutil.copyfileobj(data, copy)


if __name__ == '__main__':
    main()
