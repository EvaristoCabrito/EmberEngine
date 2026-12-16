"""MateforU: um comando so, as receitas que funcionaram (o usuario, 2026-12-14 3 AM: "eu quero essa porra desse programa
funcionando, eu nao quero fazer matting").

  (o usuario, 12-14 ~3:50 AM: "tudo que a GPU fez ficou pior": humanoide, criatura e cpu vao TODOS para a receita da CPU abaixo;
   a placa so com --tipo placa, pedida pelo nome)
  placa      corpo no MatAnyone 2 + so o que falta das armas no VideoMaMa, so dentro da mascara das armas (a receita do idle-v2 do
             Garam): a ferramenta de producao tools/scripts/sprites/video_matte.py com MATTE_TEK=junto (precisa de <saida>/armas.json,
             as armas marcadas olhando os quadros); sem armas.json, o corpo do MatAnyone 2 sozinho.
  criatura   (e cpu: unidade sem muita importancia, em massa) a configuracao ORIGINAL do Engine2 (out/2026), cpu_receita.py:
             rembg birefnet-general com os padroes (quadro inteiro) + decontaminate.py do Engine2 (pymatting).
             VideoMaMa nunca em criatura (12-13).

Cada um espera a vez na fila pesada (heavy_turn: um matte por vez). No fim: <saida>/png/NNNN.png com transparencia de verdade (a cor
do proprio quadro, nenhum ajuste) e <saida>/sobre-preto.mp4 a 24 quadros por segundo.

    python -I MateforU/fabrica.py <video.mp4> <saida> <primeiro> <ultimo> --tipo humanoide|criatura|cpu
"""
import argparse
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

ROOT = r"C:\EmberEngineB"
PROD = os.path.join(ROOT, "tools", "scripts", "sprites", "video_matte.py")
RECEITA = os.path.join(ROOT, "MateforU", "cpu_receita.py")
PY_SISTEMA = r"C:\Users\evari\AppData\Local\Programs\Python\Python312\python.exe"
PY_RECEITA = PY_SISTEMA  # onnxruntime + pymatting, o Python de sempre
FF = (r"C:\Users\evari\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
      r"\ffmpeg-9.0.1-full_build\bin\ffmpeg.exe")


def log(saida, s):
    linha = f"{time.strftime('%I:%M:%S %p')} {s}"
    print(linha, flush=True)
    with open(os.path.join(saida, "mateforu.log"), "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def exportar(saida, primeiro, ultimo):
    """PNG com transparencia de verdade (cor = o quadro, sem mexer) e o video sobre preto."""
    png = os.path.join(saida, "png")
    os.makedirs(png, exist_ok=True)
    for k, i in enumerate(range(primeiro, ultimo + 1)):
        rgb = np.asarray(Image.open(os.path.join(saida, f"src-{i:04d}.png")).convert("RGB"))
        a = np.asarray(Image.open(os.path.join(saida, f"alpha-{i:04d}.png")).convert("L"))
        Image.fromarray(np.dstack([rgb, a]), "RGBA").save(os.path.join(png, f"{k:04d}.png"))
    mp4 = os.path.join(saida, "sobre-preto.mp4")
    subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "24", "-start_number", str(primeiro), "-i",
                    os.path.join(saida, "src-%04d.png"), "-framerate", "24", "-start_number", str(primeiro), "-i",
                    os.path.join(saida, "alpha-%04d.png"), "-filter_complex",
                    "[1:v]format=gray[a];[0:v][a]alphamerge[f];color=black:s=1920x1080:r=24[bg];[bg][f]overlay=shortest=1,format=yuv420p",
                    "-c:v", "libx264", "-crf", "14", mp4], check=True)
    return mp4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("saida")
    ap.add_argument("primeiro", type=int)
    ap.add_argument("ultimo", type=int)
    ap.add_argument("--tipo", choices=["humanoide", "criatura", "cpu", "placa"], required=True)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    env = dict(os.environ)
    if a.tipo == "placa":
        env["MATTE_TEK"] = "junto" if os.path.exists(os.path.join(a.saida, "armas.json")) else "matanyone2"
        cmd = [PY_SISTEMA, "-I", PROD, a.video, a.saida, str(a.primeiro), str(a.ultimo)]
        log(a.saida, f"humanoide: {env['MATTE_TEK']} (corpo MatAnyone 2" + (" + so o que falta das armas no VideoMaMa)" if
                                                                          env["MATTE_TEK"] == "junto" else ")"))
    else:
        # a pasta fica marcada: o corte (video_sprite.py) mantem este matte da CPU e nunca o refaz na placa (matte_tek.py)
        sys.path.insert(0, os.path.join(ROOT, "tools", "scripts", "sprites"))
        import heavy_turn
        log(a.saida, f"{a.tipo}: esperando a vez na fila pesada")
        heavy_turn.enter(f"matte MateforU {a.tipo} (receita da CPU) {os.path.basename(os.path.normpath(a.saida))}")
        env["HEAVY_TURN_HELD"] = "1"
        cmd = [PY_RECEITA, "-I", RECEITA, a.video, a.saida, str(a.primeiro), str(a.ultimo), "--threads", "12"]
        log(a.saida, f"{a.tipo}: configuracao original do Engine2 (rembg birefnet-general + decontaminate.py)")
    t0 = time.time()
    r = subprocess.run(cmd, cwd=ROOT, env=env)
    falta = [i for i in range(a.primeiro, a.ultimo + 1) if not os.path.exists(os.path.join(a.saida, f"alpha-{i:04d}.png"))]
    if r.returncode != 0 or falta:
        log(a.saida, f"FALHOU: saida {r.returncode}, faltam {len(falta)} quadros")
        sys.exit(1)
    log(a.saida, f"matte pronto em {(time.time() - t0) / 60:.1f} min")
    if a.tipo == "placa":
        log(a.saida, f"fim: {exportar(a.saida, a.primeiro, a.ultimo)}")
    else:
        log(a.saida, f"fim: {os.path.join(a.saida, 'sobre-preto.mp4')} (PNGs da receita em {os.path.join(a.saida, 'png')})")


if __name__ == "__main__":
    main()
