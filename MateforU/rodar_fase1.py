"""MateforU Fase 1: roda os clipes de teste em ordem, dentro da vez do matte (heavy_turn), e grava em saidas/fase1/<nome>.

    .venv-gpu\\Scripts\\python.exe -I rodar_fase1.py [--sem-fila] [--so nome,nome]
"""
import argparse
import os
import sys
import time
import traceback

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
VC = os.path.join(RAIZ, "build", "video-cut")

CLIPES = [
    ("kael-idle", os.path.join(VC, "kael-v4-idle12-presonnet", "matte"), os.path.join(VC, "kael-v4-idle12-presonnet", "matte")),
    ("lobo-garam-a-garras", os.path.join(VC, "garam-wolf-a", "claws"), os.path.join(VC, "garam-wolf-a", "claws")),
    ("voss-magia-v3", os.path.join(VC, "voss-castv3", "matte"), os.path.join(VC, "voss-castv3", "matte")),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-fila", action="store_true", help="nao espera a vez do matte (so para teste sintetico)")
    ap.add_argument("--so", default="")
    ap.add_argument("--saida", default=os.path.join(AQUI, "saidas", "fase1"))
    args = ap.parse_args()
    os.makedirs(args.saida, exist_ok=True)
    caminho_log = os.path.join(args.saida, "log.txt")

    def log(msg):
        linha = time.strftime("%H:%M:%S ") + msg
        print(linha, flush=True)
        with open(caminho_log, "a", encoding="utf-8") as f:
            f.write(linha + "\n")

    if not args.sem_fila:
        sys.path.insert(0, os.path.join(RAIZ, "tools", "scripts", "sprites"))
        import heavy_turn
        log("esperando a vez do matte (heavy_turn)")
        heavy_turn.enter("matte MateforU fase 1")
        log("vez do matte recebida")

    from mateforu import pipeline
    so = set(filter(None, args.so.split(",")))
    for nome, src, cpu in CLIPES:
        if so and nome not in so:
            continue
        destino = os.path.join(args.saida, nome)
        if os.path.exists(os.path.join(destino, "relatorio.json")):
            log(f"{nome}: ja feito")
            continue
        if os.path.exists(destino) and not os.path.isdir(os.path.join(destino, "_retomar")):
            import shutil
            shutil.rmtree(destino)  # pasta de uma tentativa antiga sem ponto de retomada: so saida do proprio MateforU
        log(f"{nome}: {'continua de onde parou' if os.path.exists(destino) else 'comeca'}")
        try:
            pipeline.processar(src, destino, cpu=cpu, log=lambda m, n=nome: log(f"{n}: {m}"))
        except Exception:
            log(f"{nome}: FALHOU\n{traceback.format_exc()}")
            raise
    log("FIM")


if __name__ == "__main__":
    main()
