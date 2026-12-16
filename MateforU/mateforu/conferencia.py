"""Video de conferencia em movimento, na velocidade do clipe, sempre sobre PRETO (nunca cinza).

Linha de cima: original | MateforU sobre preto | pipeline CPU antiga sobre preto.
Linha de baixo: alpha MateforU | alpha CPU | escolha do arbitro e problemas (vermelho = parte sumindo, amarelo = resto de
fundo, ciano = buraco no corpo, branco = corpo translucido; azul = Closed-Form, verde = projecao, roxo = luz, laranja = CPU, rosa = corrigido pelos vizinhos).
"""
import os
import subprocess

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw

CORES_CAND = {"closed_form": (40, 90, 255), "projecao": (40, 200, 70), "luz": (170, 60, 255), "cpu": (255, 140, 0), "tempo": (255, 80, 180)}
CORES_PROB = {1: (255, 0, 0), 2: (255, 230, 0), 3: (0, 230, 230), 4: (255, 255, 255)}
TITULOS = ["original", "MateforU sobre preto", "CPU antiga sobre preto", "alpha MateforU", "alpha CPU",
           "arbitro + problemas"]


class Conferencia:
    def __init__(self, caminho, largura, altura, fps=24, retomar=False):
        self.f = 3 if largura >= 1500 else 2
        self.tw, self.th = largura // self.f, altura // self.f
        # quadros num arquivo bruto e o ffmpeg uma vez no fim: sem cano aberto entre os dois (um cano travou no Windows)
        self.caminho, self.fps = caminho, fps
        self.bruto = caminho + ".rgb"
        self.tam = self.tw * 3 * self.th * 2 * 3
        self.feitos = 0
        if retomar and os.path.exists(self.bruto):
            # continua de onde parou: so os quadros inteiros ficam
            self.feitos = os.path.getsize(self.bruto) // self.tam
            self.arq = open(self.bruto, "r+b")
            self.arq.truncate(self.feitos * self.tam)
            self.arq.seek(0, 2)
        else:
            self.arq = open(self.bruto, "wb")

    def cortar(self, n):
        """Fica so com os n primeiros quadros (para retomar num ponto anterior)."""
        self.feitos = min(self.feitos, n)
        self.arq.truncate(self.feitos * self.tam)
        self.arq.seek(0, 2)

    def _red(self, x):
        return F.interpolate(x[None].float(), size=(self.th, self.tw), mode="area")[0]

    def quadro(self, I, Fm, am, a_cpu, Fc, escolha, nomes, codigo):
        tiles = [I, Fm * am[None], (Fc * a_cpu[None]) if a_cpu is not None else torch.zeros_like(I),
                 am[None].expand(3, -1, -1), (a_cpu[None].expand(3, -1, -1) if a_cpu is not None else torch.zeros_like(I))]
        mapa = torch.zeros_like(I)
        for i, n in enumerate(nomes):
            c = torch.tensor(CORES_CAND.get(n, (128, 128, 128)), device=I.device, dtype=I.dtype)[:, None] / 255 * 0.55
            m = (escolha == i) & (am > 0.02)
            mapa[:, m] = c.expand(3, int(m.sum()))
        for k, c in CORES_PROB.items():
            m = codigo == k
            if m.any():
                mapa[:, m] = (torch.tensor(c, device=I.device, dtype=I.dtype)[:, None] / 255).expand(3, int(m.sum()))
        tiles.append(mapa)
        peq = [self._red(t).clamp(0, 1) for t in tiles]
        linha1 = torch.cat(peq[:3], 2)
        linha2 = torch.cat(peq[3:], 2)
        img = (torch.cat([linha1, linha2], 1) * 255).round().to(torch.uint8).permute(1, 2, 0).cpu().numpy()
        im = Image.fromarray(img)
        d = ImageDraw.Draw(im)
        for i, t in enumerate(TITULOS):
            x, y = (i % 3) * self.tw + 6, (i // 3) * self.th + 4
            d.text((x, y), t, fill=(255, 255, 255))
        self.arq.write(np.asarray(im).tobytes())

    def fechar(self):
        self.arq.close()
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                        "-s", f"{self.tw * 3}x{self.th * 2}", "-r", str(self.fps), "-i", self.bruto, "-c:v", "libx264",
                        "-crf", "16", "-pix_fmt", "yuv420p", self.caminho],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
        os.remove(self.bruto)
