"""Teste de parar e retomar: um clipe processado inteiro e o mesmo clipe parado no meio da passada 1 e no meio da passada 2
e retomado tem que dar os mesmos sprites (mesmo hash) e um relatorio completo.

    .venv-gpu\\Scripts\\python.exe -I teste_retomar.py
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class Parada(Exception):
    pass


def main():
    import teste_tempo
    from mateforu import pipeline, validador
    base = tempfile.mkdtemp(prefix="mateforu-retomar-")
    try:
        src = os.path.join(base, "src")
        os.makedirs(src)
        teste_tempo.cena(src)
        inteiro = pipeline.processar(src, os.path.join(base, "inteiro"), dispositivo="cuda", fps=6, log=lambda m: None)

        saida = os.path.join(base, "parado")

        def para_na_passada1(m):
            if m.startswith("passada 1: quadro 1/"):
                raise Parada()
        try:
            pipeline.processar(src, saida, dispositivo="cuda", fps=6, log=para_na_passada1)
        except Parada:
            pass
        original = validador.medir
        conta = {"n": 0}

        def medir_e_parar(codigo, a):
            conta["n"] += 1
            if conta["n"] == 7:
                raise Parada()
            return original(codigo, a)
        validador.medir = medir_e_parar
        try:
            pipeline.processar(src, saida, dispositivo="cuda", fps=6, log=lambda m: None)
        except Parada:
            pass
        finally:
            validador.medir = original
        avisos = []
        retomado = pipeline.processar(src, saida, dispositivo="cuda", fps=6, log=avisos.append)
        print("retomada:", [a for a in avisos if a.startswith("retomando")])
        print("hash inteiro", inteiro["hash_sprites"][:12], "retomado", retomado["hash_sprites"][:12])
        assert retomado["hash_sprites"] == inteiro["hash_sprites"], "retomar mudou os sprites"
        assert len(retomado["por_quadro"]) == inteiro["quadros"]
        assert not os.path.exists(os.path.join(saida, "_retomar"))
        assert os.path.getsize(os.path.join(saida, "conferencia.mp4")) > 0
        print("OK")
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
