"""Junta quadro + alpha de um candidato: PNG com transparencia de verdade (cor sem o fundo conhecido) e mp4 sobre preto."""
import os, subprocess, sys
import numpy as np
from PIL import Image

frames, pha, fundo, saida = sys.argv[1:5]
os.makedirs(os.path.join(saida, "png"), exist_ok=True)
B = np.asarray(Image.open(fundo).convert("RGB")).astype(np.float32) / 255
nomes = sorted(f for f in os.listdir(pha) if f.endswith(".png"))
caixa = None
for n in nomes:
    a = np.asarray(Image.open(os.path.join(pha, n))).astype(np.float32) / 255
    ys, xs = np.nonzero(a > 0.02)
    c = (xs.min(), ys.min(), xs.max(), ys.max())
    caixa = c if caixa is None else (min(caixa[0], c[0]), min(caixa[1], c[1]), max(caixa[2], c[2]), max(caixa[3], c[3]))
x0, y0 = max(0, caixa[0] - 16) // 2 * 2, max(0, caixa[1] - 16) // 2 * 2
x1, y1 = min(B.shape[1], caixa[2] + 17), min(B.shape[0], caixa[3] + 17)
x1, y1 = x0 + (x1 - x0) // 2 * 2, y0 + (y1 - y0) // 2 * 2
for i, n in enumerate(nomes):
    I = np.asarray(Image.open(os.path.join(frames, n)).convert("RGB")).astype(np.float32) / 255
    a = np.asarray(Image.open(os.path.join(pha, n))).astype(np.float32) / 255
    F = np.clip((I - (1 - a[..., None]) * B) / np.maximum(a[..., None], 1e-3), 0, 1)
    F = np.where(a[..., None] > 0.004, F, 0)
    rgba = np.dstack([F, a])[y0:y1, x0:x1]
    Image.fromarray((rgba * 255).round().astype(np.uint8), "RGBA").save(os.path.join(saida, "png", f"{i:04d}.png"))
    Image.fromarray(((F * a[..., None])[y0:y1, x0:x1] * 255).round().astype(np.uint8)).save(os.path.join(saida, "png", f"_preto-{i:04d}.png"))
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "24", "-i", os.path.join(saida, "png", "_preto-%04d.png"),
                "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", os.path.join(saida, "sobre-preto.mp4")], check=True)
for n in os.listdir(os.path.join(saida, "png")):
    if n.startswith("_preto-"):
        os.remove(os.path.join(saida, "png", n))
print("ok", len(nomes), (x0, y0, x1, y1))
