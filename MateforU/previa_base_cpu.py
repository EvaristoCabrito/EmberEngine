"""Previa rapida (sem fila, sem rodar o clipe de novo): a base e o matte antigo (CPU), que ele achou melhor; o MateforU so
ACRESCENTA o que falta (onde ele ve algo forte que a CPU perdeu: efeito, fio de pelo, ponta de arma) e a cor da borda sai sem o
fundo misturado (descontaminacao com o fundo conhecido). Nada do alpha da CPU e tirado.
    python previa_base_cpu.py <pasta src+alpha CPU> <pasta saida MateforU> <saida mp4> [x0 largura]"""
import os, subprocess, sys
import numpy as np, torch
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mateforu import candidatos, cor, gpu

src, mf, mp4 = sys.argv[1:4]
crop = sys.argv[4:6]
n = len([f for f in os.listdir(os.path.join(mf, "sprites")) if f.endswith(".png")])
# so a area do personagem no clipe todo (pelo matte antigo e pelo MateforU), na placa
uniao = None
for f in range(n):
    u = (np.asarray(Image.open(os.path.join(src, f"alpha-{f:04d}.png")).convert("L")) > 5) | \
        (np.asarray(Image.open(os.path.join(mf, "sprites", f"{f:04d}.png")))[..., 3] > 5)
    uniao = u if uniao is None else uniao | u
ys, xs = np.nonzero(uniao)
H0, W0 = uniao.shape
y0, y1, x0, x1 = max(0, ys.min() - 40), min(H0, ys.max() + 41), max(0, xs.min() - 40), min(W0, xs.max() + 41)
dev = "cuda"
ld = lambda f, m="RGB": torch.tensor(np.asarray(Image.open(f).convert(m)).astype(np.float32)[y0:y1, x0:x1] / 255, device=dev)
B = ld(os.path.join(mf, "fundo.png")).permute(2, 0, 1)
sig = torch.full(B.shape[1:], 1.5 / 255, device=dev)
pasta = mp4[:-4]
os.makedirs(pasta, exist_ok=True)
for f in range(n):
    I = ld(os.path.join(src, f"src-{f:04d}.png")).permute(2, 0, 1)
    C = ld(os.path.join(src, f"alpha-{f:04d}.png"), "L")
    M = ld(os.path.join(mf, "sprites", f"{f:04d}.png"), "RGBA")[..., 3]
    D = candidatos.evidencia(I, B, sig, textura=False)
    falta = (M > C + 0.3) & (D > 8)  # o MateforU ve algo forte que a CPU perdeu
    a = torch.where(falta, M, C)
    a = candidatos.borda_limpa(I, B, a, raio=4)  # contorno pela mistura de verdade: o aro claro do video vira 0
    F = cor.descontaminar(I, B, a)
    # na borda a cor nunca fica mais clara que o personagem logo ali dentro (era o fundo/aro que sobrava): vira a cor de dentro
    corpo = a > 0.5
    faixa = gpu.dilatar(corpo, 4) & ~gpu.erodir(corpo, 4)
    miolo = gpu.erodir(a > 0.97, 2).float()
    Fin = gpu.preencher(I * miolo[None], miolo[None], sigmas=(2, 6, 18), peso_min=0.05)
    claro = faixa & (gpu.luminancia(F) > gpu.luminancia(Fin) + 0.08) & (miolo.sum() > 0)
    F = torch.where(claro[None], Fin, F)
    o = np.zeros((H0, W0, 3), np.uint8)
    o[y0:y1, x0:x1] = ((F * a[None]).permute(1, 2, 0).cpu().numpy().clip(0, 1) * 255).round().astype(np.uint8)
    Image.fromarray(o).save(os.path.join(pasta, f"{f:04d}.png"))
vf = f"crop={crop[1]}:1080:{crop[0]}:0" if crop else "null"
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "24", "-i", os.path.join(pasta, "%04d.png"), "-vf", vf,
                "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", mp4], check=True, stdin=subprocess.DEVNULL)
print("ok", n)
