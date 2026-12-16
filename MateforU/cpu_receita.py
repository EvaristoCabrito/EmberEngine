"""Matte da CPU com a configuração ORIGINAL, a do Engine2 (out/2026), a que dava os sprites bons (o usuário, 12-14: "existe uma
configuração, não é simplesmente a ferramenta"; achada pela busca dele: C:\\Engine2\\tools\\build-stag-wolf.py e decontaminate.py).
É também a receita do Gemini à risca:

 1. rembg, sessão "birefnet-general" (o arquivo ~/.rembg/models/birefnet-general/birefnet-general.onnx, 972 666 916 bytes, md5 do
    rembg), float32 na CPU. A conta é a do rembg, não a do video_matte.py: LANCZOS para 1024 x 1024, pixels divididos pelo maior,
    média/desvio do ImageNet, sigmoide ESTICADA do menor ao maior valor do quadro, LANCZOS de volta.
 2. remove() com os padrões: quadro inteiro, sem alpha_matting, sem post_process_mask, recorte simples (naive_cutout).
 3. Descontaminação: decontaminate.py do Engine2, linha por linha (pymatting estimate_foreground_ml; alpha exatamente como veio;
    pixel sólido com a cor original exata).
 4. PNG RGBA sem pré-multiplicar.

Saída em <saida>: png/NNNN.png (RGBA limpo, um por quadro), src-NNNN.png, alpha-NNNN.png (o do rembg, por último),
matte-cpu.txt, sobre-preto.mp4 (24 quadros por segundo, sobre PRETO).

    python -I MateforU\\cpu_receita.py <video.mp4> <saida> <primeiro> <ultimo> [--threads 12]
"""
import argparse
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

ROOT = r"C:\EmberEngineB"
PESO = os.path.expanduser("~/.rembg/models/birefnet-general/birefnet-general.onnx")
PESO_BYTES = 972666916
FF = (r"C:\Users\evari\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
      r"\ffmpeg-9.0.1-full_build\bin")
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def log(saida, s):
    linha = f"{time.strftime('%I:%M:%S %p')} {s}"
    print(linha, flush=True)
    with open(os.path.join(saida, "receita.log"), "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def tamanho(video):
    out = subprocess.run([os.path.join(FF, "ffprobe.exe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", video], capture_output=True, text=True, check=True).stdout
    w, h = out.strip().split(",")[:2]
    return int(w), int(h)


def quadros(video, primeiro, ultimo):
    """Cada quadro primeiro..ultimo, na ordem do decodificador (sem pular)."""
    w, h = tamanho(video)
    p = subprocess.Popen([os.path.join(FF, "ffmpeg.exe"), "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n, i = w * h * 3, 0
    try:
        while i <= ultimo:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            if i >= primeiro:
                yield i, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


def carregar(threads):
    """A sessão do rembg, como C:\\Engine2\\tools\\build-stag-wolf.py (13–14/10): new_session("birefnet-general"). O arquivo é o de
    sempre (~/.rembg/models/birefnet-general, md5 7a35a0141cbbc80de11d9c9a28f52697, o do rembg), conferido pelo tamanho."""
    if os.path.getsize(PESO) != PESO_BYTES:
        raise SystemExit(f"{PESO}: não é o arquivo de antes do Sonnet ({os.path.getsize(PESO)} bytes, esperado {PESO_BYTES})")
    os.environ.setdefault("OMP_NUM_THREADS", str(threads))
    from rembg import new_session
    return new_session("birefnet-general")


def recorte(sessao, rgb):
    """remove() do rembg com os padrões, como no Engine2: quadro inteiro, LANCZOS para 1024, sigmoide esticada do mínimo ao máximo,
    LANCZOS de volta, recorte simples (naive_cutout). Devolve o RGBA do rembg."""
    from rembg import remove
    return np.asarray(remove(Image.fromarray(rgb).convert("RGB"), session=sessao).convert("RGBA"))


def recorte_quadrado(sessao, rgb, caixa):
    """`--caixa x0,y0,lado` (o usuário, 2026-12-15, Voss EX: "essa área aqui ainda está meio bugada", "as mangas e o manto do outro
    lado", "o cajado também tem umas partes sumindo"; e o Gemini: personagem pequeno no quadro = recortar perto dele): o rembg espreme o
    quadro inteiro num quadrado de 1024, e num vídeo deitado (1920 x 1080) a largura perde quase metade, o cajado fino e os vãos entre as
    tiras do manto somem. Aqui o modelo vê só um quadrado em volta da figura (o mesmo em todos os quadros do clipe, nada pula), sem
    espremer; o que sai do quadro é a borda repetida (a parede). O alpha volta para o lugar dele no quadro inteiro; o resto é igual."""
    x0, y0, lado = caixa
    h, w = rgb.shape[:2]
    pad = max(0, -x0, -y0, x0 + lado - w, y0 + lado - h)
    big = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), mode="edge") if pad else rgb
    a = recorte(sessao, big[y0 + pad:y0 + pad + lado, x0 + pad:x0 + pad + lado])[..., 3]
    full = np.zeros((h + 2 * pad, w + 2 * pad), np.uint8)
    full[y0 + pad:y0 + pad + lado, x0 + pad:x0 + pad + lado] = a
    return np.dstack([rgb, full[pad:pad + h, pad:pad + w]])


def descontaminar(rgba8):
    """C:\\Engine2\\tools\\decontaminate.py (08/10), linha por linha: pymatting estimate_foreground_ml no RGBA recortado; o alpha
    fica exatamente como veio; os pixels sólidos (alpha >= 254,5) ficam com a cor original exata."""
    from pymatting import estimate_foreground_ml
    rgba = rgba8.astype(np.float64) / 255.0
    rgb, alpha = rgba[..., :3], rgba[..., 3]
    fg = np.clip(estimate_foreground_ml(rgb, alpha), 0, 1)
    solid = (alpha >= 254.5 / 255)[..., None]
    clean = np.dstack([np.where(solid, rgb, fg), alpha])
    return (clean * 255).round().astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("saida")
    ap.add_argument("primeiro", type=int)
    ap.add_argument("ultimo", type=int)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--caixa", default="", help="x0,y0,lado: o quadrado em volta da figura que o modelo vê (recorte_quadrado)")
    ap.add_argument("--quadros", default="", help="só estes quadros (teste), separados por vírgula")
    a = ap.parse_args()
    caixa = tuple(int(v) for v in a.caixa.split(",")) if a.caixa else None
    so = {int(v) for v in a.quadros.split(",")} if a.quadros else None
    os.makedirs(os.path.join(a.saida, "png"), exist_ok=True)
    open(os.path.join(a.saida, "matte-cpu.txt"), "w", encoding="utf-8").write("configuração original do Engine2: rembg birefnet-general + decontaminate.py (pymatting)\n")
    if os.environ.get("HEAVY_TURN_HELD") != "1":
        sys.path.insert(0, os.path.join(ROOT, "tools", "scripts", "sprites"))
        import heavy_turn
        log(a.saida, "esperando a vez na fila pesada")
        heavy_turn.enter(f"matte receita CPU {os.path.basename(os.path.normpath(a.saida))}")
    log(a.saida, f"rembg birefnet-general (configuração do Engine2), quadros {a.primeiro}-{a.ultimo}")
    modelo = carregar(a.threads)
    t0, feitos = time.time(), 0
    for i, rgb in quadros(a.video, a.primeiro, a.ultimo):
        src = os.path.join(a.saida, f"src-{i:04d}.png")
        alpha = os.path.join(a.saida, f"alpha-{i:04d}.png")
        png = os.path.join(a.saida, "png", f"{i - a.primeiro:04d}.png")
        if so is not None and i not in so:
            continue
        if os.path.exists(src) and os.path.exists(alpha) and os.path.exists(png):
            continue
        cut = recorte_quadrado(modelo, rgb, caixa) if caixa else recorte(modelo, rgb)
        a8 = cut[..., 3]
        Image.fromarray(rgb).save(src)
        Image.fromarray(descontaminar(cut), "RGBA").save(png)
        Image.fromarray(a8).save(alpha + ".tmp.png")
        os.replace(alpha + ".tmp.png", alpha)
        feitos += 1
        log(a.saida, f"quadro {i} ({feitos} feitos, {(time.time() - t0) / feitos:.1f} s por quadro)")
    if so is not None:
        log(a.saida, f"teste pronto: quadros {sorted(so)}")
        return
    falta = [i for i in range(a.primeiro, a.ultimo + 1) if not os.path.exists(os.path.join(a.saida, f"alpha-{i:04d}.png"))]
    if falta:
        log(a.saida, f"FALHOU: faltam {len(falta)} quadros")
        sys.exit(1)
    mp4 = os.path.join(a.saida, "sobre-preto.mp4")
    w, h = tamanho(a.video)
    subprocess.run([os.path.join(FF, "ffmpeg.exe"), "-y", "-loglevel", "error", "-framerate", "24", "-i",
                    os.path.join(a.saida, "png", "%04d.png"), "-filter_complex",
                    f"color=black:s={w}x{h}:r=24[bg];[bg][0:v]overlay=shortest=1,format=yuv420p", "-c:v", "libx264", "-crf", "14", mp4],
                   check=True)
    log(a.saida, f"fim: {mp4}")


if __name__ == "__main__":
    main()
