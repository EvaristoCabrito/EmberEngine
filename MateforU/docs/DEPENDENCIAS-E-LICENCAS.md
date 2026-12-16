# MateforU: registro de dependências e licenças

Regra: o núcleo do MateforU é código próprio da Unlimited Data Games. Bibliotecas externas só com licença permissiva compatível
com uso comercial proprietário. Toda dependência nova entra aqui antes de entrar no código.

## Permitidas (em uso ou previstas)

| Componente | Versão vista | Licença | Uso no MateforU | Situação |
|---|---|---|---|---|
| Python | 3.12.10 | PSF | linguagem | em uso |
| PyTorch | 2.11.0+cu128 | BSD-3-Clause | motor de GPU (tensores na VRAM, CG, filtros) | em uso |
| NVIDIA CUDA runtime / cuDNN (vêm no wheel do PyTorch) | 12.8 | NVIDIA EULA (redistribuição permitida dos runtimes) | execução na GPU | em uso; guardar os avisos se distribuir |
| torchvision | 0.26.0 | BSD-3-Clause | leitura/operadores; RAFT opcional | previsto; pesos pré-treinados do RAFT: conferir os termos antes de usar |
| NumPy | 2.5.4 | BSD-3-Clause | apoio na CPU | em uso |
| SciPy | 1.18.1 | BSD-3-Clause | apoio na CPU, testes | previsto |
| OpenCV (opencv-python) | 5.1.0 | Apache 2.0 | utilidades na CPU (sem CUDA neste pacote) | previsto |
| Pillow | 13.0.0 | MIT-CMU (HPND) | gravar PNG RGBA | em uso |
| kornia | 0.9.2 | Apache 2.0 | filtros/geometria na GPU, se útil | previsto |
| Triton | a instalar | MIT | kernels próprios, só se necessário | opcional |
| CuPy | a instalar | MIT | kernels próprios, alternativa ao Triton | opcional |
| ffmpeg | 9.0.1 (full build, gyan.dev) | LGPL/GPL conforme o build | chamado como programa externo para ler vídeo | em uso como ferramenta separada, nunca ligado ao código; o build "full" é GPL: não redistribuir junto do MateforU sem trocar por um build LGPL |
| BiRefNet (pesos ONNX do rembg) | birefnet-general | MIT (BiRefNet e rembg) | só como pista opcional no trimap e como referência da bancada | previsto; conferir a licença dos pesos no repositório antes de distribuir |
| SAM2 | instalado em build\ml | Apache 2.0 | não previsto no núcleo | fora por ora |

## Instalado em `MateforU\.venv-gpu` (2026-12-12, testado na RTX 3060)

Ambiente próprio, separado do `build\ml\venv` da fila. Instalação: `instalar.cmd` (lista em `requirements-gpu.txt`, versões
exatas em `instalado.txt`). Testes feitos: PyTorch vê a placa, um kernel CuPy e um kernel Triton compilaram e deram o resultado certo.

| Componente | Versão | Licença |
|---|---|---|
| torch / torchvision | 2.11.0+cu128 / 0.26.0+cu128 | BSD-3-Clause |
| cupy-cuda12x | 14.2.0 | MIT |
| triton-windows | 3.9.0.post30 | MIT |
| cuda-toolkit + nvidia-*-cu12 (cuBLAS, cuSPARSE, cuSOLVER, cuFFT, cuRAND, NVRTC, nvJitLink) | 12.9 | NVIDIA CUDA EULA (uso comercial permitido; redistribuição só dos componentes listados pela NVIDIA, com os avisos) |
| kornia / kornia-rs | 0.9.2 / 0.2.0 | Apache 2.0 |
| scikit-image | 0.26.0 | BSD-3-Clause |
| pymatting | 1.1.16 | MIT (só para comparação e testes; o núcleo é código próprio) |
| numba / llvmlite | 0.68.1 / 0.50.0 | BSD-2-Clause |
| scipy / numpy | 1.18.1 / 2.5.4 | BSD-3-Clause |
| opencv-python | 5.1.0.95 | Apache 2.0 |
| pillow | 13.0.0 | MIT-CMU |
| imageio / tifffile | 2.38.2 / 2026.11.26 | BSD-2 / BSD-3 |

Para resultados idênticos bit a bit, os kernels Triton rodam com `TRITON_DEFAULT_FP_FUSION=0`.

## Proibidas no MateforU (licença não comercial)

| Componente | Licença (lida em `build\ml`) | Uso permitido |
|---|---|---|
| MatAnyone 2 | S-Lab License 1.0, só não comercial | só como comparação na bancada; nenhum código, peso ou saída dele entra no MateforU |
| VideoMaMa | Creative Commons BY-NC 4.0 | idem |

Observação: os sprites hoje feitos com MatAnyone 2 e VideoMaMa estão sob essas licenças não comerciais.

## Algoritmos implementados do zero (código próprio)

Closed-Form Matting (Levin, Lischinski, Weiss 2008), KNN Matting (Chen, Li, Tang 2013), Guided Filter (He, Sun, Tang 2010),
estimativa multinível de cor do primeiro plano (Germer et al. 2020), fluxo óptico em pirâmide, transformada de distância. São
métodos publicados implementados pela equipe; nenhum código de terceiros copiado. Antes de distribuir comercialmente, fazer uma
busca de patentes sobre esses métodos (não feita aqui).

## Motor híbrido (12-13): candidatos novos

| Peça | Código | Pesos | Observação |
|---|---|---|---|
| Matting Anything 2 (ICLR 2026, vídeo) | Apache 2.0 (github.com/ChenyiZhang007/Matting-Anything-2) | **sem licença declarada** no Hugging Face (Chenyi007/Matting-Anything-2: mam2_main.pt 1,04 GB, mam2_matter.pth 117 MB = MEMatte) | perguntar aos autores antes de uso comercial; treino desconhecido |
| Background Matting V2 | MIT (PeterL1n, desde 12/2020) | MIT | feito para fundo conhecido |
| ViTMatte | MIT (hustvl) | MIT segundo os autores; dataset de treino pode ser não comercial | conferir o checkpoint usado |
| SAM2 | Apache 2.0 | Apache 2.0 | já registrado |
| MatAnyone 2 / VideoMaMa | não comercial | não comercial | o usuário vai pedir licença comercial por email (12-13) |
