"""Queue and reconstruct the Sporehaven props. Registration is a separate step."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / 'build/meshes/sporehaven-triposr-v01-review'
TRIPO = ROOT / 'build/ext/TripoSR'
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe')
IMPORTER = ROOT / 'content/models/blender/import_triposr.py'
# key: (height, footprint width, label, existing reference when available)
SPECS = {
    'trail-marker': (1.98, 1, 'Marco do Esporabrigo', 'cave3-trail-marker-v01'),
    'glow-cluster': (1.4, 1, 'Moita luminosa', 'cave3-glow-cluster-v01'),
    'cap-lantern': (2.4, 1, 'Lanterna de chapéu', 'cave3-cap-lantern-v01'),
    'spore-chimney': (2.4, 1, 'Chaminé de esporos', 'cave3-spore-chimney-v01'),
    'shelf-boulder': (1.98, 1, 'Rocha de orelhas-de-pau', 'cave3-shelf-boulder-v01'),
    'cocoon': (1.98, 1, 'Casulo de micélio', 'cave3-cocoon-v01'),
    'glowing-mushrooms': (1.98, 1, 'Cogumelos luminosos', 'cave-glowing-mushrooms'),
    'mushroom-cluster': (1.98, 1, 'Conjunto de cogumelos', 'wilds-mushroom-cluster'),
    'mushroom-stump': (1.98, 1, 'Toco de cogumelo', 'wilds-mushroom-stump'),
    'mossy-shrine': (1.98, 1, 'Santuário de musgo', 'wilds-mossy-shrine'),
    'shelf-mushrooms': (1.98, 1, 'Cogumelos de prateleira', 'wilds-shelf-mushrooms'),
    'root-shrine': (2.76, 2, 'Santuário de raízes', 'city-root-shrine'),
    'campfire-cauldron': (2.017, 1, 'Caldeirão da fogueira', 'wilds-campfire-cauldron'),
    'wishing-well': (1.98, 1, 'Poço dos desejos', 'wilds-wishing-well'),
    'cogumelo-colossal': (4.0, 2, 'Cogumelo colossal', None),
    'moradia': (2.76, 2, 'Moradia de cogumelo', None),
    'secador': (1.9, 2, 'Varal de secagem', None),
    'conselho': (0.85, 2, 'Pedra do conselho', None),
    'banca': (2.25, 2, 'Banca de feira', None),
    'barco': (0.9, 2, 'Barco de micélio', None),
    'poste': (1.2, 1, 'Poste de amarração', None),
    'rede': (1.7, 2, 'Suporte de rede', None),
    'armadilhas': (0.65, 1, 'Armadilhas de rio', None),
}
MOVES = tuple(label for _, _, label, _ in SPECS.values())


def run(args, log, *, cwd=ROOT):
    with log.open('xb') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, env=os.environ, check=True,
                       stdout=stream, stderr=subprocess.STDOUT, creationflags=0x08000000)


def main():
    sources = {
        key: ROOT / (f'decoracoes-2d/{reference}.png' if reference else f'content/models/textures/sporehaven-{key}-v01.png')
        for key, (_, _, _, reference) in SPECS.items()
    }
    for src in sources.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    STAGE.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    from heavy_turn import enter
    enter('Esporabrigo TripoSR: ' + ', '.join(MOVES))
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[key] = '2'
    os.environ['HF_HUB_OFFLINE'] = '1'
    python = TRIPO / '.venv/Scripts/python.exe'
    reports = {}
    for key, (height, span, label, _) in SPECS.items():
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
             mesh / '0/mesh.obj', mesh / '0/texture.png', 'sporehaven', key, height,
             '--roughness', '0.82', '--metallic', '0', '--decimate', '0.55',
             '--output-root', STAGE / 'models', '--footprint-hexes', span, '--preview', work / 'preview'], log)
        report = json.loads(log.read_text(encoding='utf-8', errors='replace').split('JSON_BEGIN')[-1].split('JSON_END')[0])
        reports[key] = dict(report['assets'][0], footprint=span, label=label)
        print('Preview ready:', work, flush=True)
    with (STAGE / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(reports, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
