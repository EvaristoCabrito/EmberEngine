"""Leitura dos quadros (todos, na ordem, sem reamostrar) e gravacao de PNG RGBA com alpha de verdade."""
import glob
import os
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import torch
from PIL import Image


def listar(pasta, prefixo):
    """[(numero, caminho)] de <prefixo>-NNNN.png, em ordem numerica."""
    itens = []
    for p in glob.glob(os.path.join(pasta, prefixo + "-*.png")):
        m = re.search(r"-(\d+)\.png$", p)
        if m:
            itens.append((int(m.group(1)), p))
    itens.sort()
    return itens


def _ler_rgb(p):
    return np.array(Image.open(p).convert("RGB"))


def _ler_alpha(p):
    im = Image.open(p)
    if im.mode in ("RGBA", "LA"):
        return np.asarray(im.getchannel("A"))
    return np.asarray(im.convert("L"))


def carregar_rgb(caminhos, dispositivo):
    """(T,H,W,3) uint8 residente na VRAM."""
    with ThreadPoolExecutor(8) as ex:
        arrs = list(ex.map(_ler_rgb, caminhos))
    h, w = arrs[0].shape[:2]
    pilha = torch.empty((len(arrs), h, w, 3), dtype=torch.uint8, device=dispositivo)
    for i, a in enumerate(arrs):
        if a.shape[:2] != (h, w):
            raise ValueError(f"quadro {caminhos[i]} tem outro tamanho")
        pilha[i] = torch.from_numpy(a).to(dispositivo)
    return pilha


def carregar_alpha(caminhos, tamanho, dispositivo):
    """(T,H,W) uint8; um alpha de outro tamanho e ampliado so para comparacao."""
    with ThreadPoolExecutor(8) as ex:
        arrs = list(ex.map(_ler_alpha, caminhos))
    h, w = tamanho
    pilha = torch.empty((len(arrs), h, w), dtype=torch.uint8, device=dispositivo)
    for i, a in enumerate(arrs):
        t = torch.from_numpy(np.ascontiguousarray(a)).to(dispositivo)
        if a.shape != (h, w):
            t = torch.nn.functional.interpolate(t.float()[None, None], size=(h, w), mode="bilinear",
                                                align_corners=False)[0, 0].round().clamp(0, 255).to(torch.uint8)
        pilha[i] = t
    return pilha


def para_uint8(x):
    return (x.clamp(0, 1) * 255).round().to(torch.uint8)


def rgba_cpu(rgb, a):
    """rgb (3,H,W), a (H,W) em [0,1] -> numpy (H,W,4) uint8, cor zerada onde o alpha e zero."""
    a8 = para_uint8(a)
    c8 = para_uint8(rgb) * (a8 > 0)
    return torch.cat([c8, a8[None]], 0).permute(1, 2, 0).contiguous().cpu().numpy()


class Gravador:
    """Grava PNGs numa linha de execucao separada, sem segurar a GPU."""

    def __init__(self):
        self.ex = ThreadPoolExecutor(4)
        self.futuros = []

    def png(self, caminho, arr):
        self.futuros.append(self.ex.submit(lambda: Image.fromarray(arr).save(caminho, compress_level=4)))

    def fechar(self):
        for f in self.futuros:
            f.result()
        self.ex.shutdown()
