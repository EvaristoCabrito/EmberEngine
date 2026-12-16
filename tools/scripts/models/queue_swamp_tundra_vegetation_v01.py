"""Queue one offline Blender review run for the swamp and tundra vegetation."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
SCRIPT = ROOT / "tools/scripts/models/build_swamp_tundra_vegetation_v01.py"
DESTINATION = ROOT / "build/meshes/swamp-tundra-vegetation-v01-review"


def main():
    if DESTINATION.exists():
        raise FileExistsError(DESTINATION)
    if not BLENDER.is_file():
        raise FileNotFoundError(BLENDER)
    sys.path.insert(0, str(ROOT / "tools/scripts/sprites"))
    from heavy_turn import enter
    enter("Vegetação 3D Pântano e Tundra: taboa, junco, samambaia, salgueiros, algodão ártico, bétula-anã e líquen")
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2")
    subprocess.run([str(BLENDER), "-b", "-t", "2", "--python-exit-code", "1", "-P", str(SCRIPT),
                    "--", str(DESTINATION)], cwd=ROOT, env=env, check=True, creationflags=0x08000000)


if __name__ == "__main__":
    main()