"""Queue and reconstruct the ten Hablock Castle references. Registration is a separate step."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'build/meshes/hablock-triposr-v01-review'
TRIPO = ROOT / 'build/ext/TripoSR'
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
IMPORTER = ROOT / 'content/models/blender/import_triposr.py'
SPECS = {
    'throne-past': (3.05, 1, 'Trono de Hablock com dossel'),
    'throne-present': (1.65, 1, 'Trono de Hablock partido'),
    'training-past': (1.83, 1, 'Boneco de treino intacto'),
    'training-present': (1.56, 1, 'Boneco de treino rasgado'),
    'target-past': (1.72, 1, 'Alvo de palha intacto'),
    'target-present': (0.75, 1, 'Alvo de palha caído'),
    'fountain-past': (1.43, 2, 'Fonte real intacta'),
    'fountain-present': (1.16, 2, 'Fonte real partida'),
    'column-past': (4.65, 1, 'Coluna gótica intacta'),
    'column-present': (0.88, 1, 'Coluna gótica tombada'),
}
MOVES = tuple(label for _, _, label in SPECS.values())


def run(args, log, *, cwd=ROOT):
    with log.open('xb') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, env=os.environ, check=True,
                       stdout=stream, stderr=subprocess.STDOUT, creationflags=0x08000000)


def main():
    sources = {key: ROOT / f'content/models/textures/hablock-{key}-v01.png' for key in SPECS}
    for src in sources.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    STAGE.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    from heavy_turn import enter
    enter('Hablock TripoSR: tronos, alvos, bonecos de treino, fontes e colunas: ' + ', '.join(MOVES))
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
             mesh / '0/mesh.obj', mesh / '0/texture.png', 'hablock', key, height,
             '--roughness', '0.82', '--metallic', '0', '--decimate', '0.85',
             '--output-root', STAGE / 'models', '--footprint-hexes', span, '--preview', work / 'preview'], log)
        report = json.loads(log.read_text(encoding='utf-8', errors='replace').split('JSON_BEGIN')[-1].split('JSON_END')[0])
        reports[key] = dict(report['assets'][0], footprint=span, label=label)
        print('Preview ready:', work, flush=True)
    with (STAGE / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(reports, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
