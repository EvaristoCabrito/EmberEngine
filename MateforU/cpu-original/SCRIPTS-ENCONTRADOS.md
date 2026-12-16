# Scripts com BiRefNet / rembg / pymatting nos discos C, D, E e F (do mais novo ao mais velho, só os que importam)

191 arquivos no total; a maioria são chamadas (run.py, matte-e-corte.py) do mesmo video_matte.py. As versões do matte da CPU:

| Data | Linhas | Arquivo | O que é |
|---|---|---|---|
| 13/12 19:04 | 260 | build/video-cut/three-headed-goose-cpu/tool/video_matte.py | cópia do git ceb273ff (07/12), o "matte do Familiar" |
| 11/12 19:43 | 397 | tools/scripts/sprites/video_matte.py | o de hoje: recorta a figura antes (autocrop), liga à placa |
| 11/12 14:26 | 194 | build/video-cut/kael-v4-idle12-presonnet/old/... | chamado de "antes do Sonnet" (git daee4b29, 18/11), mas NÃO é: o original é o Engine2 (C:\Engine2\tools) |
| 03/12 | 245 | _publish-except-isolde/tools/scripts/sprites/video_matte.py | versão de 02/12 |
| 26/11 | 193 | tools/scripts/sprites/_video_matte_now2.py | cópia de trabalho |
| 25/10 | 92 | git b0cf0beb → video_matte-2026-10-25-isolde-v1.py | **o da Isolde V1 (a régua de qualidade)** |
| 20/10 | 85 | build/wt-cemetery/tools/scripts/sprites/video_matte.py | o primeiro, mesma coisa sem o modo lite |
| 03/10 – 08/10 | — | F:/Unlimited Data Games/emberashes03D/work e scripts | testes com rembg (boi azul, planta, jacaré) |

Modelo em cache: ~/.rembg/models/birefnet-general/birefnet-general.onnx (972 MB, 14/09, nunca trocado) = BiRefNet **general completo**,
não o "matting". Também há o lite (224 MB, 03/10). O BiRefNet_HR-matting só aparece a partir de 17/11 (hr_matte.py).
**pymatting: nenhum script usa**; nunca houve limpeza de cor com pymatting.

O de 25/10 inteiro: cada quadro inteiro vai para 1024 x 1024 (bicúbico), normaliza (média/desvio do ImageNet), BiRefNet general na CPU
(12 threads), sigmoide, volta ao tamanho do quadro (bicúbico) e grava src + alpha. Nada mais: sem recorte, sem limpeza de cor, sem guia.
