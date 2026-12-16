"""Reconstrucao do fundo de um clipe com camera parada.

1. Para cada quadro, um polinomio suave (grau 4 em x, y) ajustado de forma robusta ao quadro reduzido: o personagem fica como
   outlier. Os pixels longe dele (residuo pequeno, com margem) sao "fundo livre" naquele quadro.
2. Placa estatica: mediana temporal de cada pixel nos quadros em que ele esta livre; onde nunca esta livre (personagem parado),
   preenchimento por convolucao normalizada a partir dos vizinhos.
3. Duas voltas: a segunda refaz as mascaras com a placa da primeira, que e mais exata que o polinomio.
4. Ganho por quadro e por canal (cintilacao), medido so na faixa da borda do quadro.
5. Mapa de ruido (sigma por pixel) medido nos pixels livres, com piso.

O fundo NAO absorve luz dos efeitos: o brilho de uma magia no fundo continua sendo primeiro plano translucido.
"""
import torch
import torch.nn.functional as F

from . import gpu

GRAU = 4
REDUCAO = 8


def _monomios(h, w, dispositivo):
    y = torch.linspace(-1, 1, h, device=dispositivo)[:, None].expand(h, w)
    x = torch.linspace(-1, 1, w, device=dispositivo)[None, :].expand(h, w)
    termos = [x ** i * y ** j for i in range(GRAU + 1) for j in range(GRAU + 1 - i)]
    return torch.stack(termos)  # (K,h,w)


def _ajuste_robusto(peq, mono, iters=10):
    """peq (3,h,w), mono (K,h,w) -> coeficientes (K,3) por IRLS com peso de Tukey."""
    k = mono.shape[0]
    A = mono.reshape(k, -1).T  # (N,K)
    b = peq.reshape(3, -1).T  # (N,3)
    wgt = torch.ones(A.shape[0], device=A.device)
    coef = None
    for _ in range(iters):
        Aw = A * wgt[:, None]
        coef = torch.linalg.solve(Aw.T @ A + 1e-6 * torch.eye(k, device=A.device), Aw.T @ b)
        r = (A @ coef - b).abs().amax(1)
        escala = 1.4826 * r.median().clamp_min(1e-4)
        c = 4.685 * escala
        u = (r / c).clamp(max=1)
        wgt = (1 - u * u) ** 2
    return coef


def _livres(quadro, fundo, sigma_global, margem):
    """quadro, fundo (3,H,W) -> bool (H,W) dos pixels que sao fundo com folga."""
    r = (quadro - fundo).abs().amax(0)
    sujo = r > (5 * sigma_global).clamp_min(4 / 255)
    return gpu.erodir(~sujo, margem)


def _mediana_mascarada(pilha, livres, linhas=24):
    """pilha (T,H,W,3) uint8, livres (T,H,W) -> placa (3,H,W) e cobertura (H,W) (quantos quadros livres)."""
    T, H, W, _ = pilha.shape
    placa = torch.zeros((3, H, W), device=pilha.device)
    cobertura = livres.sum(0).float()
    for y0 in range(0, H, linhas):
        y1 = min(H, y0 + linhas)
        bloco = pilha[:, y0:y1].float() / 255  # (T,h,W,3)
        m = livres[:, y0:y1, :, None].expand_as(bloco)
        bloco = torch.where(m, bloco, torch.full_like(bloco, float("nan")))
        med = gpu.mediana(bloco, 0)  # (h,W,3)
        placa[:, y0:y1] = torch.nan_to_num(med, nan=0.0).permute(2, 0, 1)
    return placa, cobertura


def estimar(pilha, log=print):
    """pilha (T,H,W,3) uint8 na GPU -> dict com placa (3,H,W), ganhos (T,3), sigma (H,W), livres (T,H,W)."""
    T, H, W, _ = pilha.shape
    dev = pilha.device
    h, w = H // REDUCAO, W // REDUCAO
    mono_peq = _monomios(h, w, dev)
    mono = _monomios(H, W, dev)
    livres = torch.zeros((T, H, W), dtype=torch.bool, device=dev)

    # volta 1: polinomio por quadro
    for t in range(T):
        q = pilha[t].permute(2, 0, 1).float() / 255
        peq = F.adaptive_avg_pool2d(q[None], (h, w))[0]
        coef = _ajuste_robusto(peq, mono_peq)
        fundo = torch.einsum("khw,kc->chw", mono, coef)
        res = (q - fundo).abs().amax(0)
        sig = 1.4826 * res[::4, ::4].median()
        livres[t] = _livres(q, fundo, sig, margem=6)
    log(f"fundo: volta 1 ok, livres medios {livres.float().mean().item():.3f}")

    placa = None
    ganhos = torch.ones((T, 3), device=dev)
    for volta in (2, 3):
        placa_med, cob = _mediana_mascarada(pilha, livres)
        peso = (cob > 0).float()
        cheia = gpu.preencher(placa_med, peso[None], sigmas=(4, 16, 64, 256), peso_min=0.05)
        placa = torch.where(cob[None] > 0, placa_med, cheia)
        # ganho por quadro medido na faixa da borda (12%) livre
        borda = torch.zeros((H, W), dtype=torch.bool, device=dev)
        bh, bw = int(H * 0.12), int(W * 0.12)
        borda[:bh] = True
        borda[-bh:] = True
        borda[:, :bw] = True
        borda[:, -bw:] = True
        for t in range(T):
            q = pilha[t].permute(2, 0, 1).float() / 255
            m = livres[t] & borda
            if m.sum() > 1000:
                ganhos[t] = gpu.mediana(q[:, m] / placa[:, m].clamp_min(1e-3), 1)
            fundo = placa * ganhos[t][:, None, None]
            res = (q - fundo).abs().amax(0)
            sig = 1.4826 * res[livres[t]][::7].median() if livres[t].any() else torch.tensor(2 / 255, device=dev)
            livres[t] = _livres(q, fundo, sig, margem=4)
        log(f"fundo: volta {volta} ok, livres medios {livres.float().mean().item():.3f}, "
            f"ganho min {ganhos.min().item():.3f} max {ganhos.max().item():.3f}")

    # ruido por pixel
    soma = torch.zeros((H, W), device=dev)
    for t in range(T):
        q = pilha[t].permute(2, 0, 1).float() / 255
        d = (q - placa * ganhos[t][:, None, None]) ** 2
        soma += d.mean(0) * livres[t]
    cob = livres.sum(0).float()
    var = gpu.preencher((soma / cob.clamp_min(1))[None], (cob > 0).float()[None], sigmas=(8, 32, 128))[0]
    sigma = var.clamp_min(0).sqrt().clamp(min=1.5 / 255, max=12 / 255)
    log(f"fundo: ruido mediano {sigma.median().item() * 255:.2f}/255")
    return {"placa": placa, "ganhos": ganhos, "sigma": sigma, "livres": livres}


def do_quadro(info, t):
    return info["placa"] * info["ganhos"][t][:, None, None]
