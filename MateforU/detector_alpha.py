"""MateforU: detector de quadros suspeitos no alpha de um clipe. Só lê; nunca grava por cima de um quadro.

O usuário, 12-12: "faz o detector" (só aponta onde está o erro grotesco, ele conserta na mão).
Erro = pedaço que some (SUMIU) ou fundo que aparece (SOBROU) num quadro, enquanto os vizinhos, alinhados pelo movimento
(fluxo óptico), concordam entre si e discordam dele. Quando há o vídeo original (src-NNNN.png), confere se ali existe mesmo
boneco (SUMIU) ou se é mesmo fundo (SOBROU).

Entrada (uma pasta):
  - pares do matte: src-NNNN.png + alpha-NNNN.png (video_matte_gpu.py, idle-v2-junto, cast-junto...), ou
  - PNG com transparência, um por quadro (qualquer-nome-NNNN.png, como idle-PNG-transparente).
Saída (MateforU/relatorios/<pasta-mãe>__<pasta>/):
  - relatorio.json  formato combinado (ver LEIA-ME.md), para outra ferramenta (o GPT) ler e consertar;
  - erros.txt       a lista para ele: quadro, o que foi, onde, arquivo a abrir;
  - conferencia.mp4 o clipe tocando na velocidade do jogo, no PRETO, com caixa vermelha onde sumiu e amarela onde sobrou.

Uso: python detector_alpha.py PASTA [--loop] [--fps 24] [--min-px 160] [--saida DIR]
"""
import argparse, json, os, re, subprocess, sys, time
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

cv2.setNumThreads(2)  # leve: a fila do app continua rodando ao lado
HERE = os.path.dirname(os.path.abspath(__file__))
FFMPEG = "ffmpeg"
SCALE = 0.5          # detecção em meia resolução (1080p -> 540p); caixas voltam ao tamanho cheio
NEIGH = (-2, -1, 1, 2)
FLOW_ERR = 20.0      # diferença de brilho (0-255) acima da qual o alinhamento daquele vizinho não vale naquele ponto
BG_DIFF = 30.0       # diferença de cor para dizer "isto não é fundo"


def frames_of(d):
    names = os.listdir(d)
    al = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"alpha-(\d+)\.png", n)))
    if al and all(f"src-{i:04d}.png" in names for i in al):
        return "src+alpha", [(i, os.path.join(d, f"src-{i:04d}.png"), os.path.join(d, f"alpha-{i:04d}.png")) for i in al]
    pngs = []
    for n in names:
        m = re.fullmatch(r"(.*?)(\d+)\.png", n, re.I)
        if m:
            pngs.append((int(m.group(2)), os.path.join(d, n)))
    pngs.sort()
    if not pngs:
        sys.exit(f"nenhum quadro em {d}")
    return "rgba", [(i, p, p) for i, p in pngs]


def load_full(fmt, src, alp):
    if fmt == "src+alpha":
        rgb = np.asarray(Image.open(src).convert("RGB"))
        a = np.asarray(Image.open(alp).convert("L"))
    else:
        im = np.asarray(Image.open(src).convert("RGBA"))
        rgb, a = im[..., :3], im[..., 3]
    return rgb, a


def flow_gray(fmt, rgb, a):
    # para o fluxo: o vídeo original quando existe; sem ele, o boneco no preto
    img = rgb if fmt == "src+alpha" else (rgb.astype(np.float32) * (a[..., None] / 255.0)).astype(np.uint8)
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    g = cv2.resize(g, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(g, (5, 5), 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--loop", action="store_true", help="o clipe é loop: o último quadro é vizinho do primeiro")
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--min-px", type=int, default=160, help="menor erro apontado, em pixels do quadro cheio")
    ap.add_argument("--saida", default="")
    ap.add_argument("--sem-video", action="store_true")
    a = ap.parse_args()

    d = os.path.abspath(a.pasta)
    fmt, fr = frames_of(d)
    n = len(fr)
    out = a.saida or os.path.join(HERE, "relatorios", f"{os.path.basename(os.path.dirname(d))}__{os.path.basename(d)}")
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    print(f"{d}\n  {n} quadros ({fmt}), loop={a.loop}", flush=True)

    grays, alphas, bgs = [], [], []
    for k, (i, s, al) in enumerate(fr):
        rgb, al8 = load_full(fmt, s, al)
        grays.append(flow_gray(fmt, rgb, al8))
        alphas.append(cv2.resize(al8, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)
        if fmt == "src+alpha":
            bgs.append(np.median(rgb[::8, ::8][al8[::8, ::8] < 10].reshape(-1, 3), axis=0) if (al8[::8, ::8] < 10).any() else None)
    h, w = grays[0].shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    print(f"  carregado em {time.time() - t0:.0f} s", flush=True)

    def warped(k, j):
        f = cv2.calcOpticalFlowFarneback(grays[k], grays[j], None, 0.5, 4, 21, 3, 7, 1.5, 0)
        r = cv2.calcOpticalFlowFarneback(grays[j], grays[k], None, 0.5, 4, 21, 3, 7, 1.5, 0)
        mx, my = gx + f[..., 0], gy + f[..., 1]
        aj = cv2.remap(alphas[j], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        gj = cv2.remap(grays[j], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        back = cv2.remap(r, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # ida e volta (ideia do ember_matte.py do GPT): onde o movimento não fecha, aquele vizinho não vota
        fb = np.linalg.norm(f + back, axis=2) <= 1.5
        ok = fb & (np.abs(grays[k].astype(np.float32) - gj.astype(np.float32)) < FLOW_ERR)
        return aj > 0.5, ok

    min_half = max(8, int(a.min_px * SCALE * SCALE))
    erros = []
    for k in range(n):
        idx = [k + o for o in NEIGH]
        if a.loop:
            idx = [j % n for j in idx]
        elif k == 0 or k == n - 1:
            continue  # sem vizinho dos dois lados não dá para dizer que é erro
        idx = [j for j in idx if 0 <= j < n and j != k]
        votes, valid, near = [], [], {}
        for o, j in zip(NEIGH, idx) if a.loop else [(j - k, j) for j in idx]:
            m, ok = warped(k, j)
            votes.append(m & ok)
            valid.append(ok)
            if abs(o) == 1:
                near[o] = (m, ok)
        if len(near) < 2:
            continue
        cnt = np.sum(valid, axis=0)
        yes = np.sum(votes, axis=0)
        cur = alphas[k] > 0.5
        (m1, ok1), (m2, ok2) = near[-1], near[1]
        both = ok1 & ok2 & (cnt >= 2)
        sumiu = both & m1 & m2 & (yes >= 0.75 * cnt) & ~cur
        sobrou = both & ~m1 & ~m2 & (yes <= 0.25 * cnt) & cur
        for kind, mask in (("SUMIU", sumiu), ("SOBROU", sobrou)):
            mask = ndimage.binary_opening(mask, iterations=1)  # tira o tremor de 1-2 px da borda; ponta fina (6 px+) fica
            lab, _ = ndimage.label(ndimage.binary_dilation(mask, iterations=2))
            for c, sl in enumerate(ndimage.find_objects(lab), 1):
                reg = mask[sl] & (lab[sl] == c)
                px = int(reg.sum())
                if px < min_half:
                    continue
                y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
                conf = None
                if fmt == "src+alpha" and bgs[k] is not None:
                    i, s, _ = fr[k]
                    rgb = np.asarray(Image.open(s).convert("RGB"))
                    big = cv2.resize(reg.astype(np.uint8), (int((x1 - x0) / SCALE), int((y1 - y0) / SCALE)), interpolation=cv2.INTER_NEAREST) > 0
                    patch = rgb[int(y0 / SCALE):int(y0 / SCALE) + big.shape[0], int(x0 / SCALE):int(x0 / SCALE) + big.shape[1]]
                    big = big[:patch.shape[0], :patch.shape[1]]
                    diff = np.abs(patch[big].astype(np.float32) - bgs[k]).max(axis=1)
                    is_fig = float((diff > BG_DIFF).mean()) if diff.size else 0.0
                    conf = is_fig > 0.5 if kind == "SUMIU" else is_fig < 0.5
                erros.append({
                    "quadro": fr[k][0], "tipo": kind, "px": int(px / (SCALE * SCALE)),
                    "caixa": [int(x0 / SCALE), int(y0 / SCALE), int(x1 / SCALE), int(y1 / SCALE)],
                    "confirmado_no_video": conf, "arquivo_alpha": fr[k][2],
                })
        if (k + 1) % 20 == 0:
            print(f"  {k + 1}/{n} quadros, {time.time() - t0:.0f} s", flush=True)

    erros.sort(key=lambda e: (e["quadro"], -e["px"]))
    quadros = sorted({e["quadro"] for e in erros})
    rel = {"ferramenta": "MateforU/detector_alpha.py", "pasta": d, "formato": fmt, "loop": a.loop, "fps": a.fps,
           "quadros": [fr[0][0], fr[-1][0]], "total_quadros": n, "quadros_com_erro": quadros, "erros": erros}
    with open(os.path.join(out, "relatorio.json"), "w", encoding="utf-8") as f:
        json.dump(rel, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "erros.txt"), "w", encoding="utf-8") as f:
        f.write(f"{d}\n{len(quadros)} quadros suspeitos de {n} ({len(erros)} erros)\n\n")
        for e in erros:
            c = e["caixa"]
            cf = {True: "confirmado no vídeo", False: "duvidoso (o vídeo não confirma)", None: "sem vídeo original"}[e["confirmado_no_video"]]
            f.write(f"quadro {e['quadro']}: {e['tipo']} {e['px']} px em x {c[0]}-{c[2]}, y {c[1]}-{c[3]}, {cf}  ->  {e['arquivo_alpha']}\n")
    print(f"  {len(quadros)} quadros suspeitos, {len(erros)} erros ({time.time() - t0:.0f} s)", flush=True)

    if not a.sem_video:
        fh, fw = load_full(fmt, fr[0][1], fr[0][2])[1].shape
        mp4 = os.path.join(out, "conferencia.mp4")
        p = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fw}x{fh}",
                              "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", mp4],
                             stdin=subprocess.PIPE)
        font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 44)
        by = {}
        for e in erros:
            by.setdefault(e["quadro"], []).append(e)
        for i, s, al in fr:
            rgb, al8 = load_full(fmt, s, al)
            im = Image.fromarray((rgb.astype(np.float32) * (al8[..., None] / 255.0) + 0.5).astype(np.uint8))  # no preto
            dr = ImageDraw.Draw(im)
            for e in by.get(i, []):
                x0, y0, x1, y1 = e["caixa"]
                cor = (255, 0, 0) if e["tipo"] == "SUMIU" else (255, 220, 0)
                dr.rectangle((x0 - 10, y0 - 10, x1 + 10, y1 + 10), outline=cor, width=5)
            dr.text((20, 15), f"quadro {i}", fill=(255, 0, 0) if i in by else (255, 255, 255), font=font)
            p.stdin.write(np.asarray(im, np.uint8).tobytes())
        p.stdin.close()
        p.wait()
        print(f"  vídeo: {mp4}", flush=True)
    print(f"  pronto em {time.time() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
