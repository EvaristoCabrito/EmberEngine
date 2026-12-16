"""Evidencia por pixel e os candidatos de alpha.

Modelo: I = a*F + (1-a)*B, com B conhecido (fundo.py) e sigma = ruido medido do fundo.

Evidencia D = distancia de I a B em unidades de ruido: D < 1.5 parece fundo; D > 8 com certeza nao e fundo.

Candidatos (cada um bom em uma coisa, ruim em outra; o arbitro escolhe por regiao):
- projecao: a cor I projetada na reta entre o fundo B e a cor local do personagem F^ (corpo solido, bordas).
- luz: o menor alpha que explica o pixel com uma cor valida (brilhos, rastros de golpe, magia: translucidos por natureza).
- closed_form: Closed-Form Matting (Levin et al. 2008) resolvido na GPU sem montar a matriz (produto L*p por filtros de caixa,
  He et al. 2010), gradiente conjugado com numero fixo de iteracoes, de grosso para fino. Usa as certezas da evidencia como
  restricao e propaga o resto pela estrutura de cor local: preserva valores intermediarios (pelo, fios).
- cpu: o alpha da pipeline antiga (BiRefNet), quando existe; so mais um candidato, nunca a resposta.
"""
import torch
import torch.nn.functional as F

from . import gpu


def evidencia(I, B, sigma, textura=True):
    """I, B (3,H,W); sigma (H,W) -> D (H,W).
    Cor: distancia de I ao fundo em unidades de ruido. Textura: o fundo e liso; pelo, metal e tecido da MESMA cor do fundo
    ainda tem fios, brilhos e vincos (desvio local de I - B na janela 5x5 bem acima do ruido): isso tambem e evidencia."""
    d = (I - B) / sigma[None]
    D = (d ** 2).mean(0).sqrt()
    if not textura:
        return D
    m = F.avg_pool2d(F.pad(d[None], (2,) * 4, mode="replicate"), 5, 1)[0]
    m2 = F.avg_pool2d(F.pad((d * d)[None], (2,) * 4, mode="replicate"), 5, 1)[0]
    tex = (m2 - m * m).clamp_min(0).mean(0).sqrt()
    return torch.maximum(D, 0.8 * tex)


def luz_na_parede(I, B, sigma, a_cpu=None):
    """Luz de efeito que ilumina a parede (clarão): variacao suave e larga do fundo, nao o efeito. Estimada so fora do corpo,
    so clareamento, muito borrada (sigma 40): raios, fitas e faiscas finos quase nao entram; aplicada so onde passa de 4 ruidos."""
    R = (I - B)
    w = torch.ones_like(sigma)
    if a_cpu is not None:
        w = w * (a_cpu < 0.3).float()
    D = (((R / sigma[None]) ** 2).mean(0)).sqrt()
    w = w * (D < 40).float()  # o miolo do clarão nao ensina a parede
    S = gpu.preencher(R.clamp_min(0), w[None], sigmas=(40, 160), peso_min=0.05)
    forte = (S / sigma[None]).amax(0) > 4
    # o miolo do clarão (muito acima da parede, D >= 40, ou branco estourado) e efeito, nunca parede: ali o fundo fica o de antes
    miolo = (D >= 40) | (gpu.luminancia(I) > 0.9)
    miolo = gpu.dilatar(miolo, 3)
    return B + S * (forte & ~miolo)[None].float()


def sombra(I, B, a_cpu=None, sigma=None):
    """Sombra no chao = luz do fundo, nao personagem: o pixel e o fundo escurecido por igual nos tres canais (mesma cor,
    menos luz), liso (sem textura propria) e, quando ha o matte antigo, fora do corpo que ele ve."""
    r = I / B.clamp_min(1e-3)
    rm = r.mean(0)
    neutro = (r.amax(0) - r.amin(0)) < 0.06
    escuro = (rm > 0.3) & (rm < 0.985)
    media = F.avg_pool2d(F.pad(rm[None, None], (3,) * 4, mode="replicate"), 7, 1)[0, 0]
    media2 = F.avg_pool2d(F.pad((rm * rm)[None, None], (3,) * 4, mode="replicate"), 7, 1)[0, 0]
    # com o matte antigo dizendo "aqui nao tem corpo", a sombra pode ter meia-sombra (variacao maior) e ficar entre os pes
    liso = (media2 - media * media).clamp_min(0).sqrt() < (0.04 if a_cpu is not None else 0.025)
    m = neutro & escuro & liso
    if sigma is not None and a_cpu is None:
        # um pedaco escuro cercado de corpo (mais de metade da vizinhanca 31x31 e estrutura forte) e corpo, nao sombra
        forte = (evidencia(I, B, sigma) > 8).float()
        cercado = F.avg_pool2d(F.pad(forte[None, None], (15,) * 4, mode="replicate"), 31, 1)[0, 0] > 0.5
        m = m & ~cercado
    if a_cpu is not None:
        m = m & (a_cpu < 0.3)
        m = gpu.dilatar(gpu.erodir(m, 1), 1)
        # a sombra cresce para os vizinhos que tambem sao fundo escurecido por igual, mesmo sem ser lisos (junto da bota)
        return m | (neutro & escuro & (a_cpu < 0.3) & gpu.dilatar(m, 8))
    return gpu.dilatar(gpu.erodir(m, 1), 1)


def solido(a_cpu):
    """Miolo do corpo segundo o matte antigo (bem dentro da silhueta): ali alpha abaixo de 1 e buraco, salvo luz."""
    if a_cpu is None:
        return None
    return gpu.erodir(a_cpu > 0.95, 6)


def cor_local(I, D, limiar=8.0):
    """F^: cor do personagem perto de cada pixel, vinda so dos pixels com certeza de primeiro plano."""
    m = gpu.erodir(D > limiar, 1).float()[None]
    if m.sum() < 16:
        m = (D > limiar).float()[None]
    return gpu.preencher(I, m, sigmas=(2, 6, 24, 96))


def projecao(I, B, Fh, sigma):
    d = Fh - B
    dd = (d * d).sum(0)
    tau = 3 * (4 * sigma) ** 2
    a = ((I - B) * d).sum(0) / dd.clamp_min(tau)
    ambiguo = (1 - dd.sqrt() / (8 * sigma * 3 ** 0.5)).clamp(0, 1)  # cor do personagem ~ cor do fundo
    return a.clamp(0, 1), ambiguo


def luz(I, B):
    """Menor alpha com F dentro de [0,1] em todos os canais."""
    mais = (I - B).clamp_min(0) / (1 - B).clamp_min(1e-3)
    menos = (B - I).clamp_min(0) / B.clamp_min(1e-3)
    return torch.maximum(mais, menos).amax(0).clamp(0, 1)


def chance_de_luz(I, B, sigma, a_cpu=None):
    """0..1: o pixel e mais claro que o fundo como um brilho (e nao um corpo que a pipeline antiga ja via como solido)."""
    dl = (gpu.luminancia(I) - gpu.luminancia(B)) / sigma
    k = ((dl - 6) / 6).clamp(0, 1)
    if a_cpu is not None:
        # dente, lamina, metal e osso presos ao corpo sao solidos mesmo quando claros; so o branco estourado (clarao) e luz
        preso = gpu.dilatar(a_cpu > 0.5, 4).float()
        estourado = (gpu.luminancia(I) > 0.95).float()
        k = k * (1 - preso * (1 - estourado))
    return gpu.gauss(k, 2).clamp(0, 1)


# ---------------------------------------------------------------- Closed-Form Matting na GPU

PARES = ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2))


def _inv_sim3(c):
    a00, a01, a02, a11, a12, a22 = c
    c00 = a11 * a22 - a12 * a12
    c01 = a02 * a12 - a01 * a22
    c02 = a01 * a12 - a02 * a11
    c11 = a00 * a22 - a02 * a02
    c12 = a01 * a02 - a00 * a12
    c22 = a00 * a11 - a01 * a01
    det = a00 * c00 + a01 * c01 + a02 * c02
    det = torch.where(det.abs() < 1e-30, torch.full_like(det, 1e-30), det)
    return torch.stack([c00, c01, c02, c11, c12, c22]) / det


def _mul_sim3(m, v):
    i00, i01, i02, i11, i12, i22 = m
    return torch.stack([i00 * v[0] + i01 * v[1] + i02 * v[2],
                        i01 * v[0] + i11 * v[1] + i12 * v[2],
                        i02 * v[0] + i12 * v[1] + i22 * v[2]])


class Laplaciano:
    """Laplaciano de matting de janelas (2r+1)^2, aplicado sem montar a matriz."""

    def __init__(self, I, eps=1e-5, r=1):
        self.r, self.n = r, (2 * r + 1) ** 2
        self.I = I
        self.mu = self._media(I)
        prod = torch.stack([I[a] * I[b] for a, b in PARES])
        m2 = self._media(prod)
        cov = torch.stack([m2[k] - self.mu[a] * self.mu[b] for k, (a, b) in enumerate(PARES)])
        reg = torch.tensor([1, 0, 0, 1, 0, 1], device=I.device, dtype=I.dtype)[:, None, None] * (eps / self.n)
        self.inv = _inv_sim3(cov + reg)
        h, w = I.shape[-2:]
        self.cont = self._soma_volta(torch.ones((1,) + self.mu.shape[-2:], device=I.device))[0]
        self.diag = self.cont * (1 - 1 / self.n) * 0.8

    def _media(self, x):
        return F.avg_pool2d(x[None], 2 * self.r + 1, 1)[0]

    def _soma_volta(self, x):
        r = self.r
        xp = F.pad(x[None], (r, r, r, r))
        return F.avg_pool2d(xp, 2 * r + 1, 1, r, count_include_pad=True)[0] * self.n

    def aplicar(self, p):
        pb = self._media(p[None])[0]
        Ip = self._media(self.I * p[None])
        a = _mul_sim3(self.inv, Ip - self.mu * pb[None])
        b = pb - (a * self.mu).sum(0)
        A = self._soma_volta(a)
        Bs = self._soma_volta(b[None])[0]
        return self.cont * p - ((A * self.I).sum(0) + Bs)


def _gc(op, lam, alvo, x, iters):
    """Gradiente conjugado com pre-condicionador diagonal, iteracoes fixas (deterministico)."""
    def A(v):
        return op.aplicar(v) + lam * v
    minv = 1 / (lam + op.diag + 1e-6)
    r = lam * alvo - A(x)
    z = minv * r
    p = z.clone()
    rz = (r * z).sum()
    for _ in range(iters):
        Ap = A(p)
        pAp = (p * Ap).sum()
        ok = torch.isfinite(pAp) & (pAp > 0) & torch.isfinite(rz) & (rz > 0)
        passo = torch.where(ok, rz / torch.where(ok, pAp, torch.ones_like(pAp)), torch.zeros_like(pAp))
        x = x + passo * p
        r = r - passo * Ap
        z = minv * r
        rz2 = (r * z).sum()
        beta = torch.where(ok & (rz > 0), rz2 / torch.where(rz > 0, rz, torch.ones_like(rz)), torch.zeros_like(rz))
        p = z + beta * p
        rz = torch.where(ok, rz2, rz)
    return x


def closed_form(I, alvo, lam, eps=1e-5, niveis=((4, 300), (2, 150), (1, 100))):
    """I (3,h,w); alvo, lam (h,w) -> alpha (h,w). De grosso para fino.
    Tudo em float64: as estatisticas das janelas (covariancia e sua inversa, ate 1e7) perdem a positividade em float32."""
    tipo = I.dtype
    I, alvo, lam = I.double(), alvo.double(), lam.double()
    x = None
    for f, it in niveis:
        if f > 1:
            Ii = F.avg_pool2d(I[None], f, ceil_mode=True)[0]
            al = F.avg_pool2d(alvo[None, None], f, ceil_mode=True)[0, 0]
            la = F.avg_pool2d(lam[None, None], f, ceil_mode=True)[0, 0]
        else:
            Ii, al, la = I, alvo, lam
        if x is None:
            x0 = al.clone()
        else:
            x0 = F.interpolate(x[None, None], size=al.shape, mode="bilinear", align_corners=False)[0, 0]
        if min(Ii.shape[-2:]) < 8:
            x = x0
            continue
        op = Laplaciano(Ii, eps=eps)
        x = _gc(op, la, al, x0, it)
    x = torch.nan_to_num(x, nan=0.0)
    return x.clamp(0, 1).to(tipo)


def sem_evidencia(D):
    """Pixels sem nenhuma evidencia de primeiro plano: iguais ao fundo dentro do ruido (D < 1.5), ou so um pouco
    diferentes (D < 3, nivel de ruido de compressao) e longe de qualquer coisa que claramente nao e fundo. Alpha 0 ali."""
    perto = gpu.dilatar(D > 6, 12)
    forte = gpu.dilatar(D > 12, 24)
    # D < 5 longe de qualquer estrutura forte = luz do efeito espalhada na parede e blocos de compressao do video
    return (D < 1.5) | ((D < 3) & ~perto) | ((D < 5) & ~forte)


def restricoes(D, a_proj, a_luz, k_luz, ambiguo, Dx=None):
    """Alvo e peso do Closed-Form: certezas presas, o resto guiado de leve pelos candidatos simples."""
    fundo_certo = sem_evidencia(D if Dx is None else Dx).float()
    corpo_certo = ((D > 10) & (a_proj > 0.98)).float() * (1 - k_luz)
    alvo = k_luz * a_luz + (1 - k_luz) * a_proj
    alvo = torch.where(fundo_certo > 0, torch.zeros_like(alvo), alvo)
    alvo = torch.where(corpo_certo > 0, torch.ones_like(alvo), alvo)
    lam = 0.05 * (1 - ambiguo) + 1e-3
    lam = torch.where(k_luz > 0.5, torch.full_like(lam, 0.5), lam)
    lam = torch.maximum(lam, 100 * torch.maximum(fundo_certo, corpo_certo))
    return alvo, lam


def aro_claro(I, B, sigma, a, a_cpu=None):
    """Aro claro do video: uma linha quase branca, mais clara que o fundo, colada no contorno do personagem (entre o corpo
    escuro e o transparente). Nao e arte, e o halo da separacao do fundo no video: sai (alpha 0).
    Efeito colorido nao entra (precisa ser neutro) e o miolo de efeito longe de corpo escuro tambem nao."""
    lI, lB = gpu.luminancia(I), gpu.luminancia(B)
    neutro = (I.amax(0) - I.amin(0)) < 0.05
    claro = (lI - lB) > 3 * sigma
    escuro_perto = gpu.dilatar(lI < lB - 0.25, 3)
    transp_perto = gpu.dilatar(a < 0.1, 4)
    m = neutro & claro & escuro_perto & transp_perto
    if a_cpu is not None:
        m = m & (a_cpu < 0.9)  # metal claro que o matte antigo tem certeza que e objeto (ponta da espada) fica
    return m


def borda_limpa(I, B, a, k_luz=None, raio=3):
    """Contorno consistente: numa faixa de +-raio px em volta da silhueta, o alpha vem da mistura de verdade entre a cor
    do proprio personagem logo ali dentro (propagada do miolo) e o fundo conhecido: alpha = projecao de I - B sobre F - B.
    Sai liso (sem pontilhado), sem halo (pixel cor de fundo -> 0, aro mais claro que o fundo -> 0) e sem comer borda solida.
    Onde F e B sao parecidos demais a conta nao decide: fica o alpha que ja estava. Efeito de luz fica como estava."""
    corpo = a > 0.5
    faixa = gpu.dilatar(corpo, raio) & ~gpu.erodir(corpo, raio)
    miolo = gpu.erodir(a > 0.97, 2).float()
    Fin = gpu.preencher(I * miolo[None], miolo[None], sigmas=(2, 6, 18), peso_min=0.05)
    dFB = Fin - B
    n2 = (dFB * dFB).sum(0)
    ae = (((I - B) * dFB).sum(0) / n2.clamp_min(1e-6)).clamp(0, 1)
    decide = faixa & (n2.sqrt() > 0.08)
    if k_luz is not None:
        decide = decide & (k_luz < 0.5)
    return torch.where(decide, ae, a)
