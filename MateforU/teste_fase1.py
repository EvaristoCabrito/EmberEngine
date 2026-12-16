"""Teste sintetico pequeno (segundos): fundo com gradiente e ruido, corpo opaco que se move, fio fino translucido, brilho.
Confere: nada some, fundo limpo, contagem de quadros, determinismo (duas rodadas, mesmo hash).

    .venv-gpu\\Scripts\\python.exe -I teste_fase1.py [cpu|cuda]
"""
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def cena(pasta, T=6, H=96, W=128):
    rng = np.random.default_rng(7)
    yy, xx = np.mgrid[0:H, 0:W]
    fundo = np.stack([0.45 + 0.1 * xx / W, 0.47 + 0.08 * yy / H, 0.5 + 0.0 * xx], -1)
    alphas = []
    for t in range(T):
        a = np.zeros((H, W))
        cx = 40 + 4 * t
        a[30:70, cx:cx + 20] = 1.0  # corpo
        a[20:80, cx + 30] = 0.35  # fio fino translucido
        cor = np.zeros((H, W, 3))
        cor[...] = (0.15, 0.12, 0.10)
        cor[20:80, cx + 30] = (0.05, 0.05, 0.05)
        brilho = np.exp(-((yy - 25) ** 2 + (xx - 100) ** 2) / 30.0) * 0.6  # brilho aditivo
        img = a[..., None] * cor + (1 - a[..., None]) * fundo
        img = img + brilho[..., None] * np.array([0.6, 0.4, 1.0])
        img = np.clip(img + rng.normal(0, 1.2 / 255, img.shape), 0, 1)
        Image.fromarray((img * 255).round().astype(np.uint8)).save(os.path.join(pasta, f"src-{t:04d}.png"))
        alphas.append(a)
    return alphas


def main():
    disp = sys.argv[1] if len(sys.argv) > 1 else "cpu"
    from mateforu import pipeline
    base = tempfile.mkdtemp(prefix="mateforu-teste-")
    try:
        src = os.path.join(base, "src")
        os.makedirs(src)
        verdade = cena(src)
        r1 = pipeline.processar(src, os.path.join(base, "s1"), dispositivo=disp, fps=6)
        r2 = pipeline.processar(src, os.path.join(base, "s2"), dispositivo=disp, fps=6)
        assert r1["hash_sprites"] == r2["hash_sprites"], "nao deterministico"
        n = len(os.listdir(os.path.join(base, "s1", "sprites")))
        assert n == len(verdade), f"contagem {n} != {len(verdade)}"
        erros = []
        for t, a in enumerate(verdade):
            out = np.asarray(Image.open(os.path.join(base, "s1", "sprites", f"{t:04d}.png")))[..., 3] / 255
            corpo = out[a == 1].mean()
            fio = out[a == 0.35].mean()
            fundo_longe = out[:, :20].max()
            fantasma = out[30:70, 40 + 4 * t - 4:40 + 4 * t].max() if t > 0 else 0.0  # onde o corpo estava no quadro anterior
            erros.append((corpo, fio, fundo_longe))
            assert fantasma < 0.05, f"quadro {t}: fantasma/rastro {fantasma:.3f}"
            assert corpo > 0.97, f"quadro {t}: corpo {corpo:.3f}"
            assert fio > 0.15, f"quadro {t}: fio fino sumiu ({fio:.3f})"
            assert fundo_longe < 0.05, f"quadro {t}: resto de fundo {fundo_longe:.3f}"
        print("OK", disp, "hash", r1["hash_sprites"][:12], "corpo/fio/fundo", [tuple(round(v, 3) for v in e) for e in erros[:2]])
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
