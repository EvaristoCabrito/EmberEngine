"""Queue one offline Blender review run for the the old and ruined Hablock Castle architecture."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
SCRIPT = ROOT / "tools/scripts/models/build_hablock_architecture_v01.py"
DESTINATION = ROOT / "build/meshes/hablock-architecture-v01-review"


def main():
    if DESTINATION.exists():
        raise FileExistsError(DESTINATION)
    if not BLENDER.is_file():
        raise FileNotFoundError(BLENDER)
    sys.path.insert(0, str(ROOT / "tools/scripts/sprites"))
    from heavy_turn import enter
    enter("Castelo de Hablock: arquitetura 3D das duas eras, entulho, grades, ponte, adarve, cripta, estábulos e lustres")
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2")
    subprocess.run([str(BLENDER), "-b", "-t", "2", "--python-exit-code", "1", "-P", str(SCRIPT),
                    "--", str(DESTINATION)], cwd=ROOT, env=env, check=True, creationflags=0x08000000)


if __name__ == "__main__":
    main()