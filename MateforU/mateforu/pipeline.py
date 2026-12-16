"""Fase 1: um clipe do comeco ao fim.

Entrada: pasta com src-NNNN.png (todos os quadros do video, na ordem) e, opcional, a pasta do matte CPU antigo
(alpha-NNNN.png) como candidato e comparacao. Saida, numa pasta nova:
  sprites/NNNN.png   RGBA com alpha de verdade, mesma resolucao, mesma numeracao, um por quadro
  conferencia.mp4    em movimento, sobre preto
  fundo.png          a placa de fundo estimada
  relatorio.json     parametros, versao, por quadro: erros, status; hash dos PNGs (reproducao bit a bit)
"""
import hashlib
import json
import os
import time

import numpy as np
import torch
from PIL import Image

from . import VERSAO, arbitro, candidatos, conferencia, cor, fundo, gpu, quadros, tempo, validador


def _caixa(m, margem, H, W):
    ys, xs = torch.nonzero(m, as_tuple=True)
    if ys.numel() == 0:
        return None
    y0, y1 = max(0, int(ys.min()) - margem), min(H, int(ys.max()) + margem + 1)
    x0, x1 = max(0, int(xs.min()) - margem), min(W, int(xs.max()) + margem + 1)
    return y0, y1, x0, x1


def processar(src, saida, cpu=None, dispositivo="cuda", fps=24, janela=tempo.JANELA, log=print):
    t_ini = time.time()
    dev = gpu.preparar(dispositivo)
    itens = quadros.listar(src, "src")
    if not itens:
        raise FileNotFoundError(f"nenhum src-*.png em {src}")
    # parar no meio nao perde nada: cada quadro pronto fica guardado em _retomar e a proxima chamada continua dali
    ret = os.path.join(saida, "_retomar")
    retomando = os.path.isdir(ret)
    if os.path.isdir(os.path.join(saida, "sprites")) and not retomando:
        raise FileExistsError(f"{saida} ja tem sprites e nao tem _retomar")
    os.makedirs(os.path.join(saida, "sprites"), exist_ok=True)
    os.makedirs(ret, exist_ok=True)
    pilha = quadros.carregar_rgb([p for _, p in itens], dev)
    T, H, W, _ = pilha.shape
    log(f"{T} quadros {W}x{H} lidos")

    a_cpu_pilha = None
    if cpu:
        mapa = dict(quadros.listar(cpu, "alpha"))
        faltam = [n for n, _ in itens if n not in mapa]
        if faltam:
            log(f"matte CPU sem {len(faltam)} quadros: usado so onde existe")
        a_cpu_pilha = {}
        presentes = [(n, mapa[n]) for n, _ in itens if n in mapa]
        if presentes:
            carregado = quadros.carregar_alpha([p for _, p in presentes], (H, W), dev)
            a_cpu_pilha = {n: carregado[i] for i, (n, _) in enumerate(presentes)}

    info = fundo.estimar(pilha, log)
    Image.fromarray(quadros.para_uint8(info["placa"]).permute(1, 2, 0).cpu().numpy()).save(os.path.join(saida, "fundo.png"))
    sigma = info["sigma"]

    # ---------------- passada 1: cada quadro sozinho, candidatos + arbitro
    alphas = torch.zeros((T, H, W), dtype=torch.float16, device=dev)
    escolhas = torch.zeros((T, H, W), dtype=torch.uint8, device=dev)
    nomes1 = ["closed_form", "projecao", "luz", "cpu"]
    for t, (num, _) in enumerate(itens):
        guardado = os.path.join(ret, f"p1-{num:04d}.npz")
        if os.path.exists(guardado):
            try:
                with np.load(guardado) as g:  # fecha o arquivo (no Windows aberto nao apaga)
                    alphas[t] = torch.from_numpy(g["a"]).to(dev)
                    escolhas[t] = torch.from_numpy(g["e"]).to(dev)
                continue
            except Exception:
                pass  # arquivo cortado pela parada: refaz este quadro
        I = pilha[t].permute(2, 0, 1).float() / 255
        B = fundo.do_quadro(info, t)
        a_cpu = a_cpu_pilha[num].float() / 255 if a_cpu_pilha and num in a_cpu_pilha else None
        B = candidatos.luz_na_parede(I, B, sigma, a_cpu)  # clarão do efeito na parede = fundo iluminado
        sh = candidatos.sombra(I, B, a_cpu, sigma)
        D = candidatos.evidencia(I, B, sigma, textura=False)  # cor: decide quanto e solido
        D = torch.where(sh, torch.zeros_like(D), D)  # sombra no chao = fundo
        Dx = torch.where(sh, torch.zeros_like(D), candidatos.evidencia(I, B, sigma))  # cor ou textura: ha algo ali
        sol = candidatos.solido(a_cpu)
        regiao = D >= 1.5
        if a_cpu is not None:
            regiao = regiao | (a_cpu > 0.02)
        cx = _caixa(regiao, 24, H, W)
        if cx is not None:
            y0, y1, x0, x1 = cx
            Ic, Bc, Dc, sc = I[:, y0:y1, x0:x1], B[:, y0:y1, x0:x1], D[y0:y1, x0:x1], sigma[y0:y1, x0:x1]
            ac = a_cpu[y0:y1, x0:x1] if a_cpu is not None else None
            Fh = candidatos.cor_local(Ic, Dc)
            a_proj, ambiguo = candidatos.projecao(Ic, Bc, Fh, sc)
            a_luz = candidatos.luz(Ic, Bc)
            k_luz = candidatos.chance_de_luz(Ic, Bc, sc, ac)
            alvo, lam = candidatos.restricoes(Dc, a_proj, a_luz, k_luz, ambiguo, Dx[y0:y1, x0:x1])
            a_cf = candidatos.closed_form(Ic, alvo, lam)
            cands = {"closed_form": a_cf, "projecao": a_proj, "luz": a_luz}
            if ac is not None:
                cands["cpu"] = ac
            ar, esc, _, _ = arbitro.decidir(Ic, Bc, sc, Dc, cands, k_luz, a_luz, ambiguo,
                                           solido=sol[y0:y1, x0:x1] if sol is not None else None)
            ar = torch.where(candidatos.sem_evidencia(Dx[y0:y1, x0:x1]), torch.zeros_like(ar), ar)
            ar = torch.where(ar < 0.5 / 255, torch.zeros_like(ar), ar)
            alphas[t, y0:y1, x0:x1] = ar.half()
            escolhas[t, y0:y1, x0:x1] = esc.to(torch.uint8)
        np.savez_compressed(guardado + ".tmp.npz", a=alphas[t].cpu().numpy(), e=escolhas[t].cpu().numpy())
        os.replace(guardado + ".tmp.npz", guardado)
        if t % 10 == 0 or t == T - 1:
            log(f"passada 1: quadro {t + 1}/{T}")

    # ---------------- passada 2: vizinhos alinhados como evidencia, validacao, cor, gravacao
    conf = conferencia.Conferencia(os.path.join(saida, "conferencia.mp4"), W, H, fps, retomar=retomando)
    grav = quadros.Gravador()
    medidas = []
    escolhas_total = {}
    nomes = nomes1 + ["tempo"]
    # quadros da passada 2 ja prontos: o comeco em sequencia com medida, PNG e quadro da conferencia; os 2 ultimos refaz
    prontos = 0
    for num, _ in itens:
        if not (os.path.exists(os.path.join(ret, f"p2-{num:04d}.json"))
                and os.path.exists(os.path.join(saida, "sprites", f"{num:04d}.png"))):
            break
        prontos += 1
    prontos = max(0, min(prontos, conf.feitos) - 2)
    conf.cortar(prontos)
    if prontos:
        log(f"retomando: passada 2 continua do quadro {prontos + 1}/{T}")
    for t, (num, _) in enumerate(itens):
        if t < prontos:
            with open(os.path.join(ret, f"p2-{num:04d}.json"), encoding="utf-8") as f:
                m = json.load(f)
            medidas.append(m)
            for n, px in m.get("escolha_px", {}).items():
                escolhas_total[n] = escolhas_total.get(n, 0) + px
            continue
        I = pilha[t].permute(2, 0, 1).float() / 255
        B = fundo.do_quadro(info, t)
        a_cpu = a_cpu_pilha[num].float() / 255 if a_cpu_pilha and num in a_cpu_pilha else None
        B = candidatos.luz_na_parede(I, B, sigma, a_cpu)  # clarão do efeito na parede = fundo iluminado
        sh = candidatos.sombra(I, B, a_cpu, sigma)
        D = candidatos.evidencia(I, B, sigma, textura=False)  # cor: decide quanto e solido
        D = torch.where(sh, torch.zeros_like(D), D)  # sombra no chao = fundo
        Dx = torch.where(sh, torch.zeros_like(D), candidatos.evidencia(I, B, sigma))  # cor ou textura: ha algo ali
        sol = candidatos.solido(a_cpu)
        a1 = alphas[t].float()
        a = a1
        escolha = escolhas[t].long()
        k_luz_full = candidatos.chance_de_luz(I, B, sigma, a_cpu)  # quadro todo: tambem quando nenhum vizinho alinha
        viz = 0
        if janela > 0:
            a_tempo, conf_t, viz = tempo.candidato(t, pilha, alphas, sigma, janela)
            cx = _caixa((a1 > 0.02) | (torch.nan_to_num(a_tempo) > 0.02), 24, H, W)
            if cx is not None and viz:
                y0, y1, x0, x1 = cx
                Ic, Bc, Dc, sc = I[:, y0:y1, x0:x1], B[:, y0:y1, x0:x1], D[y0:y1, x0:x1], sigma[y0:y1, x0:x1]
                ac = a_cpu[y0:y1, x0:x1] if a_cpu is not None else None
                Fh = candidatos.cor_local(Ic, Dc)
                _, ambiguo = candidatos.projecao(Ic, Bc, Fh, sc)
                a_luz = candidatos.luz(Ic, Bc)
                k_luz = candidatos.chance_de_luz(Ic, Bc, sc, ac)
                at = tempo.restringir(a_tempo[y0:y1, x0:x1], a1[y0:y1, x0:x1], Dc)
                ct = conf_t[y0:y1, x0:x1]
                ar, esc2, _, _ = arbitro.decidir(Ic, Bc, sc, Dc, {"quadro": a1[y0:y1, x0:x1], "tempo": at},
                                                 k_luz, a_luz, ambiguo, tempo=(at, ct),
                                                 solido=sol[y0:y1, x0:x1] if sol is not None else None)
                ar = torch.where(candidatos.sem_evidencia(Dx[y0:y1, x0:x1]), torch.zeros_like(ar), ar)
                ar = torch.where(ar < 0.5 / 255, torch.zeros_like(ar), ar)
                a = a1.clone()
                a[y0:y1, x0:x1] = ar
                ganhou = torch.zeros((H, W), dtype=torch.bool, device=dev)
                ganhou[y0:y1, x0:x1] = (esc2 == 1) & ((ar - a1[y0:y1, x0:x1]).abs() > 0.02)
                escolha = torch.where(ganhou, torch.full_like(escolha, nomes.index("tempo")), escolha)

        if sol is not None:
            # miolo do corpo pelo matte antigo, sem luz: nunca fica mais transparente que ele (furinhos no meio do corpo)
            # e o mesmo onde o matte antigo tem certeza (>0.9) e o quadro mostra algo claramente diferente do fundo (D > 8):
            # metal cinza fino (ponta da espada) parece "preto meio transparente" e o calculo sozinho o afinava
            firme = sol | ((a_cpu > 0.9) & (D > 8))
            a = torch.where(firme & (k_luz_full < 0.5), torch.maximum(a, a_cpu), a)
        if a_cpu is not None:
            # nunca perder o que o matte antigo pegou: resto de fundo ele limpa a mao, coisa sumindo nao (12-13). So fica fora
            # o que e fundo com certeza: igual ao fundo dentro do ruido, ou sombra no chao
            a = torch.where((Dx >= 1.5) & ~sh, torch.maximum(a, a_cpu), a)
        # contorno liso e sem halo: mistura de verdade entre a cor do personagem ali dentro e o fundo conhecido (12-13)
        a_antes = a
        a = candidatos.borda_limpa(I, B, a, k_luz_full)
        tirado = (a_antes - a) > 0.5
        D = torch.where(tirado, torch.zeros_like(D), D)  # o validador nao acusa como "sumiu" o halo tirado de proposito
        Fm = cor.descontaminar(I, B, a)
        codigo = validador.mapa_problemas(D, a, k_luz_full, sol)
        m = validador.medir(codigo, a)
        m["quadro"] = num
        m["vizinhos"] = viz
        m["mudado_pelo_tempo_px"] = int(((a - a1).abs() > 0.02).sum())
        for i, n in enumerate(nomes):
            px = int(((escolha == i) & (a > 0.02)).sum())
            m.setdefault("escolha_px", {})[n] = px
            escolhas_total[n] = escolhas_total.get(n, 0) + px
        medidas.append(m)

        grav.png(os.path.join(saida, "sprites", f"{num:04d}.png"), quadros.rgba_cpu(Fm, a))
        Fc = cor.descontaminar(I, B, a_cpu) if a_cpu is not None else None
        conf.quadro(I, Fm, a, a_cpu, Fc, escolha, nomes, codigo)
        with open(os.path.join(ret, f"p2-{num:04d}.json"), "w", encoding="utf-8") as f:
            json.dump(m, f)
        if t % 10 == 0 or t == T - 1:
            log(f"passada 2: quadro {t + 1}/{T} ({num:04d}): vizinhos {viz}, tempo mudou {m['mudado_pelo_tempo_px']} px, "
                f"sumico {m['sumico_px']} resto {m['resto_px']} buraco {m['buraco_px']} transp {m['transparencia_px']}")
    grav.fechar()
    conf.fechar()
    resumo = validador.julgar(medidas)
    h = hashlib.sha256()
    for num, _ in itens:
        with open(os.path.join(saida, "sprites", f"{num:04d}.png"), "rb") as f:
            h.update(f.read())
    rel = {"versao": VERSAO, "src": src, "cpu": cpu, "quadros": T, "tamanho": [W, H], "fps_conferencia": fps, "janela_temporal": janela,
           "dispositivo": dispositivo, "gpu": torch.cuda.get_device_name(0) if dev.type == "cuda" else "cpu",
           "pesos_arbitro": arbitro.PESOS, "limites_validador": validador.LIMITES,
           "ruido_mediano_255": float(sigma.median() * 255), "escolha_px_total": escolhas_total,
           "resumo": resumo, "hash_sprites": h.hexdigest(), "segundos": round(time.time() - t_ini, 1),
           "por_quadro": medidas}
    with open(os.path.join(saida, "relatorio.json"), "w", encoding="utf-8") as f:
        json.dump(rel, f, ensure_ascii=False, indent=1)
    import shutil
    shutil.rmtree(ret, ignore_errors=True)
    log(f"fim: {resumo['aprovados']}/{resumo['total']} quadros aprovados, clipe {resumo['clipe']}, {rel['segundos']} s")
    return rel
