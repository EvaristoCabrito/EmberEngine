"""Arbitro: para cada regiao, o candidato de alpha que melhor explica os pixels originais.

Custo de cada candidato em cada pixel (todos medidos contra o quadro original e o fundo conhecido):
- reconstrucao: com esse alpha, alguma cor valida do personagem reproduz o pixel? (alpha pequeno demais nao consegue)
- sumico: o pixel claramente nao e fundo (D > 8) e o candidato deu alpha ~0: parte que desaparece. Custo alto.
- resto de fundo: o pixel e igual ao fundo e o candidato pos alpha (salvo onde a cor do personagem ~ cor do fundo).
- excesso em luz: num brilho, alpha acima do minimo deixa o fundo cinza "pintado" dentro do efeito.
- buraco no corpo: no miolo de um corpo solido (nao luz), alpha abaixo de 1.
O custo e suavizado (regiao, nao pixel isolado) e os candidatos sao combinados com pesos exp(-custo/T): onde um ganha com
folga ele manda sozinho; transicoes suaves, sem costura. Nada de media entre quadros: so o quadro atual.
"""
import torch

from . import gpu

PESOS = {"reconstrucao": 4.0, "sumico": 20.0, "resto": 3.0, "excesso": 3.0, "buraco": 6.0, "tempo": 2.0, "halo": 3.0}
RAIO_REGIAO = 4.0
TEMPERATURA = 0.15


def custos(I, B, sigma, D, a, k_luz, a_luz, ambiguo, miolo, perto):
    Fc = (B + (I - B) / a.clamp_min(0.02)[None]).clamp(0, 1)
    rec = ((I - (a[None] * Fc + (1 - a[None]) * B)).abs().mean(0) / sigma / 4).clamp(0, 1)
    sumico = ((D > 8) & (a < 0.05)).float()
    resto = ((2 - D) / 1).clamp(0, 1) * a * (1 - ambiguo) + ((D < 3) & ~perto).float() * a
    excesso = k_luz * (a - a_luz).clamp_min(0)
    buraco = miolo * (1 - k_luz) * (1 - a)
    # halo: na borda (alpha parcial) a cor que sobra para o personagem ainda e a do fundo = alpha alto demais ali
    parcial = ((a > 0.05) & (a < 0.95)).float()
    halo = parcial * torch.exp(-(((Fc - B) / sigma[None]) ** 2).mean(0) / (2 * 6 ** 2))
    return (PESOS["reconstrucao"] * rec + PESOS["sumico"] * sumico + PESOS["resto"] * resto
            + PESOS["excesso"] * excesso + PESOS["buraco"] * buraco + PESOS["halo"] * halo)


def decidir(I, B, sigma, D, candidatos, k_luz, a_luz, ambiguo, tempo=None, solido=None):
    """candidatos: dict nome -> alpha (H,W). tempo: (alpha dos vizinhos alinhados, confianca) ou None: discordar de vizinhos
    que concordam entre si custa, para todos os candidatos. Devolve alpha, indice do escolhido (H,W), custo minimo, nomes."""
    miolo = gpu.erodir(D > 8, 3)
    if solido is not None:
        miolo = miolo | solido  # o miolo do corpo pelo matte antigo: cor do corpo igual a do fundo nao vira transparencia
    miolo = miolo.float()
    perto = gpu.dilatar(D > 6, 12)
    nomes = list(candidatos)
    ruins = {n: ~torch.isfinite(candidatos[n]) for n in nomes}  # um candidato que falhou num pixel perde ali
    limpos = {n: torch.nan_to_num(candidatos[n], nan=0.0, posinf=1.0, neginf=0.0).clamp(0, 1) for n in nomes}
    extra = None
    if tempo is not None:
        a_t, conf_t = tempo
        valido = torch.isfinite(a_t)
        extra = lambda a: PESOS["tempo"] * torch.where(valido, conf_t * (a - torch.nan_to_num(a_t)).abs(),
                                                       torch.zeros_like(a))
    cs = torch.stack([gpu.gauss(custos(I, B, sigma, D, limpos[n], k_luz, a_luz, ambiguo, miolo, perto) + 1e3 * ruins[n].float()
                                + (extra(limpos[n]) if extra else 0), RAIO_REGIAO) for n in nomes])
    alphas = torch.stack([limpos[n] for n in nomes])
    cmin = cs.min(0).values
    w = torch.exp(-(cs - cmin[None]) / TEMPERATURA)
    a = (w * alphas).sum(0) / w.sum(0)
    return a.clamp(0, 1), cs.argmin(0), cmin, nomes
