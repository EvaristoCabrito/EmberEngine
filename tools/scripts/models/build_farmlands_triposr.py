"""Queue and reconstruct the twelve Farmlands props. Registration is a separate step."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'build/meshes/farmlands-triposr-v01-review'
TRIPO = ROOT / 'build/ext/TripoSR'
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
IMPORTER = ROOT / 'content/models/blender/import_triposr.py'
SPECS = {
    'poco': (1.78, 1, 'Poco de pedra com sarilho'),
    'carroca': (1.15, 2, 'Carroca de duas rodas'),
    'arado': (0.82, 1, 'Arado de madeira e ferro'),
    'cocho': (0.59, 2, 'Cocho com agua'),
    'lenha': (0.97, 1, 'Pilha de lenha'),
    'colmeias': (1.12, 1, 'Colmeias de palha'),
    'carrinho': (0.84, 1, 'Carrinho de mao'),
    'cestos': (0.64, 1, 'Cestos da colheita'),
    'porteira': (1.42, 1, 'Porteira de madeira'),
    'varal': (1.94, 3, 'Varal de roupa'),
    'espantalho-b': (2.78, 1, 'Espantalho encapuzado'),
    'fardos': (0.94, 1, 'Pilha de fardos de feno'),
}
MOVES = tuple(label for _, _, label in SPECS.values())


def run(args, log, *, cwd=ROOT):
    with log.open('xb') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, env=os.environ, check=True,
                       stdout=stream, stderr=subprocess.STDOUT, creationflags=0x08000000)


def main():
    sources = {key: ROOT / f'content/models/textures/farmfields-{key}-v01.png' for key in SPECS}
    for src in sources.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    STAGE.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    from heavy_turn import enter
    enter('Farmlands TripoSR: ' + ', '.join(MOVES))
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
             mesh / '0/mesh.obj', mesh / '0/texture.png', 'farmfields', key + '-solid', height,
             '--roughness', '0.82', '--metallic', '0', '--decimate', '0.55',
             '--output-root', STAGE / 'models', '--footprint-hexes', span, '--preview', work / 'preview'], log)
        report = json.loads(log.read_text(encoding='utf-8', errors='replace').split('JSON_BEGIN')[-1].split('JSON_END')[0])
        reports[key] = dict(report['assets'][0], footprint=span, label=label)
        print('Preview ready:', work, flush=True)
    with (STAGE / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(reports, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
