"""Inteligencia temporal: os quadros vizinhos como evidencia, alinhados pelo movimento real dos pixels.

- Fluxo optico por casamento de blocos em piramide, com subpixel, na GPU (codigo proprio, sem pesos de terceiros), em resolucao
  cheia, na caixa do personagem no clipe todo; cada par de quadros e calculado uma vez e serve aos dois. (Horn-Schunck foi testado e borrava o movimento na borda de quem anda sobre o fundo parado.)
- Para cada vizinho s (ate +-15, janela adaptativa): fluxo t->s e s->t; um pixel so vale se a ida e volta fecham (sem oclusao)
  e a cor do vizinho alinhado bate com a do quadro atual (mesma coisa, nao outra coisa que passou por ali).
- Candidato "tempo": mediana dos alphas dos vizinhos validos. Ele so pode SUBIR o alpha onde o quadro atual tem evidencia
  propria (D >= 3) e so pode baixar onde os vizinhos concordam; onde o quadro atual parece fundo, nada entra (sem fantasma,
  sem rastro). Sem media de pixels de cor entre quadros: a cor sempre vem do quadro atual.
- A janela para de crescer de um lado quando menos de 40% do personagem ainda alinha com confianca (movimento rapido,
  virada, mudanca de silhueta).
"""
import torch
import torch.nn.functional as F

from . import gpu

JANELA = 15
MIN_VALIDOS = 3
TRUNCA = 6 / 255

def deformar(img, fluxo):
    """img (N,C,h,w) amostrada em x + fluxo (N,2,h,w): devolve img alinhada ao quadro de origem do fluxo."""
    n, c, h, w = img.shape
    ys = torch.arange(h, device=img.device, dtype=img.dtype)[:, None].expand(h, w)
    xs = torch.arange(w, device=img.device, dtype=img.dtype)[None, :].expand(h, w)
    gx = (xs + fluxo[:, 0]) / max(w - 1, 1) * 2 - 1
    gy = (ys + fluxo[:, 1]) / max(h - 1, 1) * 2 - 1
    return F.grid_sample(img, torch.stack([gx, gy], -1), mode="bilinear", padding_mode="border", align_corners=True)


def _custo(a, b, f, janela):
    """SSD em janela (2*janela+1)^2 de a contra b alinhado por f. a, b (N,h,w); f (N,2,h,w)."""
    d = ((a - deformar(b[:, None], f)[:, 0]) ** 2).clamp(max=TRUNCA ** 2)  # truncado: um pedaco que mudou nao arrasta o resto
    return F.avg_pool2d(F.pad(d[:, None], (janela,) * 4, mode="replicate"), 2 * janela + 1, 1)[:, 0]


def _busca(a, b, f, raio, janela=3):
    melhor = None
    fm = f
    for dy in range(-raio, raio + 1):
        for dx in range(-raio, raio + 1):
            cand = f + torch.tensor([dx, dy], device=f.device, dtype=f.dtype)[None, :, None, None]
            c = _custo(a, b, cand, janela) + 1e-6 * (dx * dx + dy * dy)  # empate: o menor deslocamento
            if melhor is None:
                melhor, fm = c, cand
            else:
                troca = c < melhor
                melhor = torch.where(troca, c, melhor)
                fm = torch.where(troca[:, None], cand, fm)
    return fm


def _subpixel(a, b, f, janela=3):
    """Ajuste de parabola no custo em x e em y (meio pixel no maximo)."""
    saida = []
    for eixo in (0, 1):
        e = torch.zeros_like(f)
        e[:, eixo] = 1
        c0, cm, cp = _custo(a, b, f, janela), _custo(a, b, f - e, janela), _custo(a, b, f + e, janela)
        den = cm - 2 * c0 + cp
        off = torch.where(den > 1e-12, 0.5 * (cm - cp) / den.clamp_min(1e-12), torch.zeros_like(den)).clamp(-0.5, 0.5)
        saida.append(off)
    return f + torch.stack(saida, 1)


def fluxo(I0, I1):
    """Fluxo por casamento de blocos em piramide (robusto em bordas de movimento), em lote.
    I0, I1 (N,h,w) luminancia -> fluxo (N,2,h,w) de I0 para I1. Deterministico (empates pelo menor deslocamento)."""
    piramide = [(I0, I1)]
    while min(piramide[-1][0].shape[-2:]) >= 40:
        a, b = piramide[-1]
        piramide.append((F.avg_pool2d(a[:, None], 2)[:, 0], F.avg_pool2d(b[:, None], 2)[:, 0]))
    f = torch.zeros((I0.shape[0], 2) + piramide[-1][0].shape[-2:], device=I0.device, dtype=I0.dtype)
    for nivel, (a, b) in enumerate(reversed(piramide)):
        if nivel > 0:
            f = (F.interpolate(f, size=a.shape[-2:], mode="nearest") * 2).round()
        f = _busca(a, b, f, 6 if nivel == 0 else 2, janela=4 if nivel == 0 else 3)
        f = _mediana_5x5(f)  # regulariza: areas lisas (sem textura) herdam o movimento das bordas em volta
    a, b = piramide[0]
    return _subpixel(a, b, f)


def _mediana_5x5(f):
    n, c, h, w = f.shape
    blocos = F.unfold(F.pad(f.reshape(n * c, 1, h, w), (2, 2, 2, 2), mode="replicate"), 5)  # (n*c, 25, h*w)
    return gpu.mediana(blocos, 1).reshape(n, c, h, w)

def _caixa(m, margem):
    ys, xs = torch.nonzero(m, as_tuple=True)
    if ys.numel() == 0:
        return None
    h, w = m.shape
    return (max(0, int(ys.min()) - margem), min(h, int(ys.max()) + margem + 1),
            max(0, int(xs.min()) - margem), min(w, int(xs.max()) + margem + 1))


ALVO = 6  # vizinhos validos por pixel que bastam: com isso em quase todo o personagem, nao busca mais longe
_cache = {}


def _lum(x):
    return 0.2126 * x[:, 0] + 0.7152 * x[:, 1] + 0.0722 * x[:, 2]


def _pares(t, ss, quadro, pares):
    """Fluxos t->s e s->t de cada s; cada par de quadros e calculado uma vez so e serve aos dois quadros."""
    faltam = [s for s in ss if (min(t, s), max(t, s)) not in pares]
    if faltam:
        lt = _lum(quadro(t)[None])[0]
        ls = _lum(torch.stack([quadro(s) for s in faltam]))
        n = len(faltam)
        f = fluxo(torch.cat([lt[None].expand(n, -1, -1), ls]), torch.cat([ls, lt[None].expand(n, -1, -1)]))
        for j, s in enumerate(faltam):
            ida, volta = f[j], f[n + j]
            pares[(min(t, s), max(t, s))] = (ida, volta) if t < s else (volta, ida)
    saida = {}
    for s in ss:
        ida, volta = pares[(min(t, s), max(t, s))]
        saida[s] = (ida, volta) if t < s else (volta, ida)
    return saida


def candidato(t, pilha, alphas, sigma, janela=JANELA, lote=4, diag=None):
    """alpha temporal do quadro t (H,W), NaN onde os vizinhos nao dao evidencia; confianca 0..1 (H,W); vizinhos usados.
    pilha (T,H,W,3) uint8; alphas (T,H,W) float16 da primeira passada. Chamar em ordem de t (os pares ficam guardados).
    Busca de perto para longe (+-1, +-2, ...): um lado para quando o personagem ja nao alinha; tudo para quando quase todo
    o personagem ja tem ALVO vizinhos validos."""
    T, H, W = alphas.shape
    dev = alphas.device
    nada = (torch.full((H, W), float("nan"), device=dev), torch.zeros((H, W), device=dev), 0)
    chave = (id(pilha), tuple(pilha.shape), id(alphas))
    if _cache.get("chave") != chave:
        _cache.clear()
        _cache.update(chave=chave, caixa=_caixa((alphas > 0.02).any(0), 32), pares={})
    cx, pares = _cache["caixa"], _cache["pares"]
    for p in [p for p in pares if p[1] < t]:
        del pares[p]
    if cx is None or T < 2:
        return nada
    y0, y1, x0, x1 = cx
    quadro = lambda s: pilha[s, y0:y1, x0:x1].permute(2, 0, 1).float() / 255
    a_t = quadro(t)
    sig = sigma[y0:y1, x0:x1]
    corpo = alphas[t, y0:y1, x0:x1].float() > 0.5
    alvo = alphas[t, y0:y1, x0:x1].float() > 0.02
    pegos = []
    n = torch.zeros(corpo.shape, device=dev, dtype=torch.int32)
    ativo = {-1: True, 1: True}
    k = 1
    while k <= janela and any(ativo.values()):
        passo = max(1, lote // 2)
        ordem = [(lado, d) for d in range(k, min(janela, k + passo - 1) + 1) for lado in (-1, 1)]
        ss = [t + lado * d for lado, d in ordem if ativo[lado] and 0 <= t + lado * d < T]
        k += passo
        if not ss:
            break
        fl = _pares(t, ss, quadro, pares)
        for lado, d in ordem:
            s = t + lado * d
            if not ativo[lado] or not (0 <= s < T):
                ativo[lado] = ativo[lado] and 0 <= s < T
                continue
            f_ts, f_st = fl[s]
            f_ts, f_st = f_ts[None], f_st[None]
            a_s = quadro(s)[None]
            erro = (f_ts + deformar(f_st, f_ts)).norm(dim=1)
            ok = erro < 0.5 + 0.05 * f_ts.norm(dim=1)
            ok = ok & ((deformar(a_s, f_ts) - a_t[None]).abs().amax(1) < 8 * sig[None])
            # um pedaco pequeno que mudou so neste quadro nao casa com o vizinho: ali o movimento vem do entorno que casou,
            # e a checagem vale pela vizinhanca (31x31, mais da metade casando)
            f_ts = gpu.preencher(f_ts, ok.float()[:, None], sigmas=(2, 6, 18), peso_min=0.05)
            ok = (F.avg_pool2d(F.pad(ok.float()[:, None], (15,) * 4, mode="replicate"), 31, 1)[:, 0] > 0.5)[0]
            alf = deformar(alphas[s, y0:y1, x0:x1].float()[None, None], f_ts)[0, 0]
            frac = float((ok & corpo).sum() / corpo.sum().clamp_min(1))
            if diag is not None:
                diag.append((s, round(frac, 3)))
            if corpo.sum() > 100 and frac < 0.4:
                ativo[lado] = False
                continue
            pegos.append(torch.where(ok, alf, torch.full_like(alf, float("nan"))))
            n += ok.int()
        if len(pegos) >= ALVO and float(((n >= ALVO) & alvo).sum() / alvo.sum().clamp_min(1)) >= 0.95:
            break
    if not pegos:
        return nada
    pv = torch.stack(pegos)
    nv = (~torch.isnan(pv)).sum(0)
    med = gpu.mediana(pv, 0)
    med = torch.where(nv >= MIN_VALIDOS, med, torch.full_like(med, float("nan")))
    a_full = torch.full((H, W), float("nan"), device=dev)
    c_full = torch.zeros((H, W), device=dev)
    a_full[y0:y1, x0:x1] = med
    c_full[y0:y1, x0:x1] = ((nv.float() - (MIN_VALIDOS - 1)) / 6).clamp(0, 1)
    return a_full, c_full, len(pegos)

def restringir(a_tempo, a_quadro, D):
    """O tempo so sobe o alpha onde o quadro atual tem evidencia propria; onde o quadro parece fundo, so pode baixar."""
    base = torch.nan_to_num(a_tempo, nan=float("nan"))
    sobe = torch.where(D >= 3, base, torch.minimum(base, a_quadro))
    return torch.where(torch.isnan(a_tempo), a_tempo, sobe)
