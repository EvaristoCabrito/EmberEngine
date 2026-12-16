"""MateforU: motor proprietario de video matting da Unlimited Data Games, para sprites de video com fundo controlado.

Fase 1: fundo conhecido, evidencia por pixel, varios candidatos de alpha, arbitro que escolhe o mais confiavel por regiao,
cor sem halo, PNG RGBA de verdade, validador basico e conferencia em movimento sobre preto.
Deterministico: mesmas entradas e mesmos parametros dao os mesmos arquivos.
"""
import os

# antes de qualquer uso do cuBLAS / Triton: resultados iguais bit a bit
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
os.environ.setdefault("TRITON_DEFAULT_FP_FUSION", "0")

VERSAO = "0.5.0-textura-armas-halo"
