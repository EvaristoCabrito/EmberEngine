"""Queue one offline Blender review run for the Hablock Castle prop corrections and PBR revisions."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
SCRIPT = ROOT / "tools/scripts/models/revise_hablock_props_v02.py"
DESTINATION = ROOT / "build/meshes/hablock-props-v02-review"


def main():
    if DESTINATION.exists():
        raise FileExistsError(DESTINATION)
    if not BLENDER.is_file():
        raise FileNotFoundError(BLENDER)
    sys.path.insert(0, str(ROOT / "tools/scripts/sprites"))
    from heavy_turn import enter
    enter("Hablock revisão v02: fonte nivelada, coluna em segmentos, alvo caído, trono partido e PBR")
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2")
    subprocess.run([str(BLENDER), "-b", "-t", "2", "--python-exit-code", "1", "-P", str(SCRIPT),
                    "--", str(DESTINATION)], cwd=ROOT, env=env, check=True, creationflags=0x08000000)


if __name__ == "__main__":
    main()