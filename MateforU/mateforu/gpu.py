"""Base de GPU: dispositivo deterministico, filtros (gaussiano, caixa) e preenchimento por convolucao normalizada."""
import math

import torch
import torch.nn.functional as F


def preparar(dispositivo="cuda"):
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    if dispositivo == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA pedida mas a placa nao esta disponivel")
    return torch.device(dispositivo)


def _4d(x):
    if x.dim() == 2:
        return x[None, None], 2
    if x.dim() == 3:
        return x[None], 3
    return x, 4


def _volta(x, d):
    return x[0, 0] if d == 2 else (x[0] if d == 3 else x)


def gauss(x, s):
    """Desfoque gaussiano separavel, borda replicada. x: (H,W), (C,H,W) ou (N,C,H,W)."""
    if s <= 0:
        return x
    x4, d = _4d(x)
    r = max(1, int(math.ceil(3 * s)))
    t = torch.arange(-r, r + 1, device=x.device, dtype=x4.dtype)
    k = torch.exp(-t * t / (2 * s * s))
    k = k / k.sum()
    c = x4.shape[1]
    y = F.conv2d(F.pad(x4, (r, r, 0, 0), mode="replicate"), k.view(1, 1, 1, -1).expand(c, 1, 1, -1).contiguous(), groups=c)
    y = F.conv2d(F.pad(y, (0, 0, r, r), mode="replicate"), k.view(1, 1, -1, 1).expand(c, 1, -1, 1).contiguous(), groups=c)
    return _volta(y, d)


def borrar(x, s):
    """Gaussiano grande: reduz por media de area, desfoca, volta por interpolacao bilinear."""
    if s <= 6:
        return gauss(x, s)
    x4, d = _4d(x)
    f = 2 ** int(math.floor(math.log2(s / 3)))
    h, w = x4.shape[-2:]
    hp, wp = (-h) % f, (-w) % f
    xp = F.pad(x4, (0, wp, 0, hp), mode="replicate")
    p = F.avg_pool2d(xp, f)
    p = gauss(p, s / f)
    y = F.interpolate(p, size=(h + hp, w + wp), mode="bilinear", align_corners=False)[..., :h, :w]
    return _volta(y, d)


def preencher(valor, peso, sigmas=(2, 8, 32, 128), peso_min=0.02):
    """Convolucao normalizada em varias escalas: em cada pixel vale a menor escala com peso suficiente."""
    saida = None
    for s in sorted(sigmas, reverse=True):
        num = borrar(valor * peso, s)
        den = borrar(peso, s)
        est = num / den.clamp_min(1e-8)
        saida = est if saida is None else torch.where(den > peso_min, est, saida)
    return saida


def dilatar(m, r):
    """Dilatacao de mascara booleana (H,W) por um quadrado de raio r."""
    if r <= 0:
        return m
    return F.max_pool2d(m.float()[None, None], 2 * r + 1, 1, r)[0, 0] > 0.5


def erodir(m, r):
    return ~dilatar(~m, r)


def luminancia(x):
    """x: (3,H,W) em [0,1]."""
    return 0.2126 * x[0] + 0.7152 * x[1] + 0.0722 * x[2]


def mediana(x, dim):
    """Mediana deterministica ao longo de dim (ignora NaN): ordena valores, pega o do meio dos validos."""
    validos = (~torch.isnan(x)).sum(dim, keepdim=True)
    ordenado = torch.sort(torch.nan_to_num(x, nan=float("inf")), dim=dim).values
    idx = ((validos - 1).clamp_min(0) // 2)
    med = torch.gather(ordenado, dim, idx)
    med = torch.where(validos > 0, med, torch.full_like(med, float("nan")))
    return med.squeeze(dim)