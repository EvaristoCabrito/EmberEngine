"""Cor do personagem sem halo: tira o fundo conhecido das bordas (F = B + (I - B)/a).

Onde o alpha e muito pequeno a divisao amplifica ruido; ali a cor vem da cor vizinha do proprio personagem, pesada por a^2.
Nenhum outro ajuste de cor: o resultado tem as cores do video, so sem o fundo misturado.
"""
import torch

from . import gpu


def descontaminar(I, B, a):
    Fu = (B + (I - B) / a.clamp_min(1 / 255)[None]).clamp(0, 1)
    w = (a * a)[None]
    viz = gpu.preencher(Fu, w, sigmas=(1, 4, 16), peso_min=1e-3)
    k = (a / 0.25).clamp(0, 1)[None]
    return k * Fu + (1 - k) * viz
