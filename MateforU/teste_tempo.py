"""Teste sintetico da analise temporal: corpo com textura que anda; no quadro 4 um pedaco do corpo fica com cor proxima do
fundo (camuflado, mas ainda visivel no video). Os vizinhos alinhados devem segurar o alpha ali, sem fantasma atras do corpo.

    .venv-gpu\\Scripts\\python.exe -I teste_tempo.py
"""
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

T, H, W = 9, 112, 160
CAMUFLADO = 4


def cena(pasta):
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:H, 0:W]
    fundo = np.stack([0.48 + 0.06 * xx / W, 0.50 + 0.05 * yy / H, 0.52 + 0 * xx], -1)
    from scipy.ndimage import gaussian_filter
    ruido = gaussian_filter(rng.random((48, 40)), 2.0)
    ruido = (ruido - ruido.min()) / (ruido.max() - ruido.min())
    textura = (0.10 + 0.18 * ruido)[..., None] * np.array([1.0, 0.9, 0.8])
    verdade = []
    for t in range(T):
        cx = 50 + 3 * t
        a = np.zeros((H, W))
        a[32:80, cx:cx + 40] = 1
        cor = np.zeros((H, W, 3))
        cor[32:80, cx:cx + 40] = textura
        if t == CAMUFLADO:  # pedaco 12x12 com cor perto do fundo (D ~ 5-6 sigma)
            cor[50:62, cx + 14:cx + 26] = fundo[50:62, cx + 14:cx + 26] - 16 / 255
        img = a[..., None] * cor + (1 - a[..., None]) * fundo
        img = np.clip(img + rng.normal(0, 1.2 / 255, img.shape), 0, 1)
        Image.fromarray((img * 255).round().astype(np.uint8)).save(os.path.join(pasta, f"src-{t:04d}.png"))
        verdade.append((a, cx))
    return verdade


def main():
    from mateforu import pipeline
    base = tempfile.mkdtemp(prefix="mateforu-tempo-")
    try:
        src = os.path.join(base, "src")
        os.makedirs(src)
        verdade = cena(src)
        resultados = {}
        for nome, janela in (("sem", 0), ("com", 15)):
            pipeline.processar(src, os.path.join(base, nome), dispositivo="cuda", fps=6, janela=janela, log=lambda m: None)
            a, cx = verdade[CAMUFLADO]
            out = np.asarray(Image.open(os.path.join(base, nome, "sprites", f"{CAMUFLADO:04d}.png")))[..., 3] / 255
            pedaco = out[50:62, cx + 14:cx + 26].mean()
            fant = max(np.asarray(Image.open(os.path.join(base, nome, "sprites", f"{t:04d}.png")))[..., 3][32:80, 50 + 3 * t - 3:50 + 3 * t].max()
                       for t in range(1, T)) / 255
            resultados[nome] = (round(float(pedaco), 3), round(float(fant), 3))
        print("pedaco camuflado / fantasma maximo:", resultados)
        assert resultados["com"][1] < 0.05, "fantasma"
        assert resultados["com"][0] >= resultados["sem"][0] - 1e-3, "o tempo piorou o pedaco"
        print("OK")
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
