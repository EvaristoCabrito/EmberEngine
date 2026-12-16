"""Queue and reconstruct the extended Inn furniture and bed variants. Registration is a separate step."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'build/meshes/inn-furniture-extras-triposr-v01-review'
TRIPO = ROOT / 'build/ext/TripoSR'
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
IMPORTER = ROOT / 'content/models/blender/import_triposr.py'
SPECS = {
    'mesa-longa': (1.17, 3, 'Mesa comprida do salão'),
    'mesa-lateral': (0.717, 1, 'Mesa lateral de carvalho'),
    'banco-curto': (1.307, 1, 'Banco curto com encosto'),
    'banqueta': (0.641, 1, 'Banqueta de três pernas'),
    'balcao': (1.45, 2, 'Balcão de serviço'),
    'estante': (2.2, 1, 'Estante de livros'),
    'despensa': (1.8, 1, 'Estante de mantimentos'),
    'prateleira-bebidas': (1.3, 1, 'Prateleira de bebidas'),
    'armario-cozinha': (1.56, 1, 'Armário de cozinha'),
    'biombo': (1.9, 2, 'Biombo de carvalho e linho'),
    'cortina': (2.584, 2, 'Cortina grossa de linho'),
    'bau': (1.0, 1, 'Baú de viagem'),
    'rack-barris': (1.146, 2, 'Suporte de barris'),
    'bancada': (1.45, 2, 'Bancada de trabalho'),
    'suporte-armas': (2.55, 1, 'Suporte de armas'),
    'suporte-escudo': (2.05, 2, 'Suporte de escudos'),
    'cama-dungeon': (0.8, 2, 'Cama úmida de masmorra'),
    'cama-palha': (0.34, 2, 'Enxerga de palha de cela'),
    'cama-guarda': (1.0, 2, 'Cama gasta do alojamento da guarda'),
    'cama-quarto': (1.35, 2, 'Cama de quarto privativo'),
}
MOVES = tuple(label for _, _, label in SPECS.values())


def run(args, log, *, cwd=ROOT):
    with log.open('xb') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, env=os.environ, check=True,
                       stdout=stream, stderr=subprocess.STDOUT, creationflags=0x08000000)


def main():
    sources = {key: ROOT / f'content/models/textures/inn-furniture-{key}-v01.png' for key in SPECS}
    for src in sources.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    STAGE.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    from heavy_turn import enter
    enter('Estalagem lote completo e camas TripoSR: ' + ', '.join(MOVES))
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
             mesh / '0/mesh.obj', mesh / '0/texture.png', 'inn-furniture', key, height,
             '--roughness', '0.82', '--metallic', '0', '--decimate', '0.85',
             '--output-root', STAGE / 'models', '--footprint-hexes', span, '--preview', work / 'preview'], log)
        report = json.loads(log.read_text(encoding='utf-8', errors='replace').split('JSON_BEGIN')[-1].split('JSON_END')[0])
        reports[key] = dict(report['assets'][0], footprint=span, label=label)
        print('Preview ready:', work, flush=True)
    with (STAGE / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(reports, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
