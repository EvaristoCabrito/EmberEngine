"""Alpha Integrity Validator (versao da Fase 1: sem fluxo optico ainda).

Por quadro: partes que somem, resto de fundo, buracos no corpo, area do alpha e salto de area em relacao aos vizinhos.
Um quadro so e aprovado se nao tiver nenhum desses erros acima do limite. O clipe so e aprovado se todos os quadros forem.
"""
import torch
import torch.nn.functional as F

from . import gpu

LIMITES = {"sumico_px": 40, "resto_px": 300, "buraco_px": 60, "transparencia_px": 400, "salto_area": 0.06}


def _limpo(m):
    """Abertura 3x3: tira pixels soltos de ruido."""
    return gpu.dilatar(gpu.erodir(m, 1), 1)


def mapa_problemas(D, a, k_luz, solido=None):
    sumico = _limpo((D > 8) & (a < 0.05))
    resto = _limpo((D < 1.5) & (a > 0.2))
    miolo = gpu.erodir(D > 8, 3)
    buraco = _limpo(miolo & (k_luz < 0.5) & (a < 0.6))
    codigo = torch.zeros_like(a, dtype=torch.uint8)
    codigo[resto] = 2
    codigo[buraco] = 3
    codigo[sumico] = 1
    if solido is not None:
        transp = _limpo(solido & (k_luz < 0.5) & (a < 0.6) & ~buraco)
        codigo[transp & (codigo == 0)] = 4
    return codigo


def medir(codigo, a):
    return {"sumico_px": int((codigo == 1).sum()), "resto_px": int((codigo == 2).sum()),
            "buraco_px": int((codigo == 3).sum()), "transparencia_px": int((codigo == 4).sum()), "area": float(a.sum())}


def julgar(quadros):
    """quadros: lista de dicts de medir(); acrescenta salto de area e status."""
    areas = torch.tensor([q["area"] for q in quadros])
    n = len(quadros)
    for i, q in enumerate(quadros):
        viz = [areas[j] for j in range(max(0, i - 3), min(n, i + 4)) if j != i]
        med = torch.stack(viz).median() if viz else areas[i]
        q["salto_area"] = float((areas[i] - med).abs() / med.clamp_min(1))
        erros = [k for k, lim in LIMITES.items() if q[k] > lim]
        q["erros"] = erros
        q["status"] = "aprovado" if not erros else "revisar"
    return {"aprovados": sum(q["status"] == "aprovado" for q in quadros), "total": n,
            "clipe": "aprovado" if all(q["status"] == "aprovado" for q in quadros) else "revisar"}
