"""MateforU: Curset Treant CrossBow, a primeira unidade no MateforU (o usuário, 2026-12-12 ~5:30 PM: "C:\\Users\\evari\\Desktop\\Curset
Treant\\CrossBow first unit you will try with MateforU").

Dentro da vez do matte (heavy_turn), um vídeo por vez: extrai todos os quadros do vídeo (do 0 ao último, sem reamostrar, sem mudar o
tamanho) em build/video-cut/curset-treant-crossbow/<nome>/src-NNNN.png e roda o MateforU nele, sem matte CPU (unidade nova, não
existe). Saída: saidas/curset-treant-crossbow/<nome>/ (sprites/NNNN.png com alpha de verdade, conferencia.mp4 no preto,
relatorio.json). Nada é cortado, aplicado ou posto no jogo.

    .venv-gpu\\Scripts\\python.exe -I -u rodar_curset-treant-crossbow.py --saida <pasta>
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import time
import traceback

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
VIDEOS = r"C:\Users\evari\Desktop\Curset Treant\CrossBow"
QUADROS = os.path.join(RAIZ, "build", "video-cut", "curset-treant-crossbow")
FFMPEG = (r"C:\Users\evari\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
          r"\ffmpeg-9.0.1-full_build\bin\ffmpeg.exe")

CLIPES = [
    ("idle", "CursedTreanCrossBowIdle.mp4"),
    ("att", "CursedTreantATT.mp4"),
    ("wind-magic-casting", "Cursed Treant Wind Magic Casting.mp4"),
    ("def", "CursedTreantCrossbowDef.mp4"),
    ("pain", "CursedTreantCrossbowPain.mp4"),
    ("fall", "CursetTreantBowFall.mp4"),
    ("walk-right", "CursedTreantWalkRight.mp4"),
    ("walk-left", "CursedTreantWalkLeft.mp4"),
    ("walk-up", "CursedTreantWalkUp.mp4"),
    ("walk-down", "CursedTreantWalkDown.mp4"),
]


def extrair(video, pasta):
    """Todos os quadros do vídeo, na ordem, do 0 ao último, como saem (sem reamostrar nem mudar o tamanho)."""
    if os.path.isdir(pasta) and glob.glob(os.path.join(pasta, "src-*.png")) and os.path.exists(os.path.join(pasta, "extraido.txt")):
        return len(glob.glob(os.path.join(pasta, "src-*.png")))
    if os.path.isdir(pasta):
        shutil.rmtree(pasta)  # extração que não terminou: só quadros tirados do próprio vídeo
    os.makedirs(pasta)
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-i", video, "-fps_mode", "passthrough", "-start_number", "0",
                    os.path.join(pasta, "src-%04d.png")], check=True)
    n = len(glob.glob(os.path.join(pasta, "src-*.png")))
    with open(os.path.join(pasta, "extraido.txt"), "w", encoding="utf-8") as f:
        f.write(f"{video}\n{n} quadros\n")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=os.path.join(AQUI, "saidas", "curset-treant-crossbow"))
    args = ap.parse_args()
    os.makedirs(args.saida, exist_ok=True)
    caminho_log = os.path.join(args.saida, "log.txt")

    def log(msg):
        linha = time.strftime("%H:%M:%S ") + msg
        print(linha, flush=True)
        with open(caminho_log, "a", encoding="utf-8") as f:
            f.write(linha + "\n")

    sys.path.insert(0, os.path.join(RAIZ, "tools", "scripts", "sprites"))
    import heavy_turn
    log("esperando a vez do matte (heavy_turn)")
    heavy_turn.enter("matte MateforU Curset Treant CrossBow (10 vídeos)")
    log("vez do matte recebida")

    from mateforu import pipeline
    for nome, arq in CLIPES:
        destino = os.path.join(args.saida, nome)
        if os.path.exists(os.path.join(destino, "relatorio.json")):
            log(f"{nome}: ja feito")
            continue
        if os.path.exists(destino):
            shutil.rmtree(destino)  # pasta de uma tentativa que nao terminou: so saida do proprio MateforU
        log(f"{nome}: comeca")
        try:
            src = os.path.join(QUADROS, nome)
            n = extrair(os.path.join(VIDEOS, arq), src)
            log(f"{nome}: {n} quadros extraidos de {arq}")
            pipeline.processar(src, destino, cpu=None, log=lambda m, n_=nome: log(f"{n_}: {m}"))
        except Exception:
            log(f"{nome}: FALHOU\n{traceback.format_exc()}")
            raise
    log("FIM")


if __name__ == "__main__":
    main()
