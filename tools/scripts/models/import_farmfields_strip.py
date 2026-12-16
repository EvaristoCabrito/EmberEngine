"""Bring a fields-kit strip into the textures (2026-12-10; docs/FARMFIELDS_TEXTURE_PROMPTS.md: the wheat row and the grass fringes are
PNGs with the generator's own alpha; the user: "esse magenta não dá, esquece, eu vou fazer no GPT, só ele manja do true alpha").

  python -I tools/scripts/models/import_farmfields_strip.py <photograph.png> <name>
  e.g.  ... C:/Users/.../Downloads/Trigolimpo2.png farmfields-wheat-side-v01

Writes content/models/textures/<name>.png (refuses to overwrite). Two things only, neither touches a pixel that is seen: the empty
band above the tallest ear is cut away (the card's top is the crop's top), and under the fully transparent pixels the colour of the
nearest stalks is written (a texture's small sizes average the hidden colour into the edges: black there is a dark rim on every ear).
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[3]
TEXTURES = ROOT / 'content' / 'models' / 'textures'


def bring(source, name):
    out = TEXTURES / f'{name}.png'
    if out.exists():
        raise SystemExit(f'refusing to overwrite {out}')
    im = Image.open(source)
    if im.mode != 'RGBA':
        raise SystemExit(f'{source}: no alpha ({im.mode})')
    px = np.asarray(im, dtype=np.float32) / 255.0
    rgb, alpha = px[..., :3], px[..., 3]
    if (alpha < 0.02).mean() < 0.05:
        raise SystemExit(f'{source}: its alpha is solid: not a cut-out')
    rows = np.where((alpha > 0.5).mean(axis=1) > 0.004)[0]
    top = max(0, int(rows[0]) - 2)
    solid = (alpha > 0.5).astype(np.float32)
    spread_a = np.asarray(Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(16)), dtype=np.float32) / 255.0
    spread = np.dstack([np.asarray(Image.fromarray((rgb[..., c] * solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(16)),
                                   dtype=np.float32) / 255.0 for c in range(3)]) / np.maximum(spread_a, 1e-3)[..., None]
    mean = (rgb * solid[..., None]).sum(axis=(0, 1)) / max(1.0, solid.sum())
    spread = np.where(spread_a[..., None] > 0.02, np.clip(spread, 0.0, 1.0), mean)
    rgb = np.where(alpha[..., None] < 0.02, spread, rgb)
    Image.fromarray((np.dstack([rgb, alpha])[top:] * 255.0 + 0.5).astype(np.uint8), 'RGBA').save(out)
    h, w = alpha[top:].shape
    print(f'{out.name}: {w} x {h} from {Path(source).name} (the top {top} rows empty), {100.0 * (alpha[top:] > 0.4).mean():.0f} % crop')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    bring(sys.argv[1], sys.argv[2])
