"""Queue and reconstruct the ten Sunken Ruins props. Registration is a separate step."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'build/meshes/sunken-ruins-triposr-v01-review'
TRIPO = ROOT / 'build/ext/TripoSR'
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
IMPORTER = ROOT / 'content/models/blender/import_triposr.py'
SPECS = {
    'chain': (5.0, 1, 'Corrente suspensa'),
    'cage': (2.6, 1, 'Jaula suspensa vazia'),
    'arch': (2.5, 3, 'Arco gótico nervurado'),
    'pillar': (5.0, 1, 'Pilar gótico alagado'),
    'moss': (2.7, 1, 'Cortina de musgo'),
    'vault': (1.4, 2, 'Abóbada desabada'),
    'doorway': (3.3, 1, 'Portal gótico'),
    'portcullis': (3.0, 1, 'Grade de ferro'),
    'altar': (1.3, 2, 'Altar do Óculo'),
    'stairs': (1.7, 3, 'Escadaria alagada'),
}
MOVES = tuple(label for _, _, label in SPECS.values())


def run(args, log, *, cwd=ROOT):
    with log.open('xb') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, env=os.environ, check=True,
                       stdout=stream, stderr=subprocess.STDOUT, creationflags=0x08000000)


def main():
    sources = {key: ROOT / f'content/models/textures/sunken-ruins-{key}-v01.png' for key in SPECS}
    for src in sources.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    STAGE.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    from heavy_turn import enter
    enter('Ruínas Submersas TripoSR: ' + ', '.join(MOVES))
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[key] = '2'
    os.environ['HF_HUB_OFFLINE'] = '1'
    python = TRIPO / '.venv/Scripts/python.exe'
    reports = {}
    for key, (height, span, label) in SPECS.items():
        print('TripoSR:', label, flush=True)
        work = STAGE / key
        work.mkdir()
        image = work / 'input.png'
        run([sys.executable, '-I', ROOT / 'tools/scripts/models/triposr_prep.py', sources[key], image], work / 'prep.log')
        mesh = work / 'reconstruction'
        (mesh / '0').mkdir(parents=True)
        run([python, 'run.py', image, '--device', 'cpu', '--no-remove-bg', '--bake-texture', '--texture-resolution', '2048',
             '--mc-resolution', '256', '--output-dir', mesh], work / 'triposr.log', cwd=TRIPO)
        log = work / 'blender.log'
        run([BLENDER, '-b', '-t', '2', '--python-exit-code', '1', '--python', IMPORTER, '--',
             mesh / '0/mesh.obj', mesh / '0/texture.png', 'sunken-ruins', key, height,
             '--roughness', '0.82', '--metallic', '0', '--decimate', '0.55',
             '--output-root', STAGE / 'models', '--footprint-hexes', span, '--preview', work / 'preview'], log)
        report = json.loads(log.read_text(encoding='utf-8', errors='replace').split('JSON_BEGIN')[-1].split('JSON_END')[0])
        reports[key] = dict(report['assets'][0], footprint=span, label=label)
        print('Preview ready:', work, flush=True)
    with (STAGE / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(reports, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
