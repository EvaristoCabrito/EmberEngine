# MateforU: levantamento, arquitetura e plano de fases

Unlimited Data Games. Documento de 2026-12-12. Todo o desenvolvimento fica em `C:\EmberEngineB\MateforU\`; nada de produção é
alterado e nada vai para repositório remoto.

## 1. O que existe hoje (levantado, só leitura)

**Máquina**
- GPU: NVIDIA GeForce RTX 3060, 12 GB, driver 610.88 (CUDA 13.3 no driver). Python 3.12.10.
- Ambiente `build\ml\venv`: PyTorch 2.11 + CUDA 12.8 funcionando na placa, torchvision 0.26, kornia 0.9.2, OpenCV 5.1 (sem CUDA:
  `cv2.cuda` tem 0 dispositivos), NumPy 2.5, SciPy 1.18, Pillow. Sem CuPy, sem nvcc (nenhum toolkit CUDA instalado), sem
  scikit-image, sem PyMatting. ffmpeg 9.0.1 no PATH.
- A placa e o processador estão ocupados pela fila do app de status (mattes MatAnyone 2 / VideoMaMa, mattes CPU do Goose e do Mid
  Horror, cortes, TripoSR). Qualquer teste do MateforU entra na fila do matte por `tools/scripts/sprites/heavy_turn.py`, no fim
  da fila, lançado por WMI; nunca roda ao lado.

**A pipeline "CPU" das 40 unidades** (git `daee4b29`, 18/11, cópia em `build\video-cut\kael-v4-idle12-presonnet\old`). CORRIGIDO 12-14: ela NÃO é a original de antes do Sonnet; a original é a do Engine2 (rembg + pymatting), ver o topo de `docs/SPRITE_STANDARD.md` e `MateforU\cpu_receita.py`.
- `tools/scripts/sprites/video_matte.py`: **não é algoritmo tradicional**: é o BiRefNet general (rede neural, 1024x1024, ONNX do
  rembg) rodando na CPU, quadro a quadro, sem nada temporal. Saída: `src-NNNN.png` + `alpha-NNNN.png`.
- `tools/scripts/sprites/video_sprite.py`: o corte. Já faz a descontaminação do fundo (placa do fundo = mediana dos quadros onde o
  matte está limpo, 1/8 do tamanho; `frame = a*F + (1-a)*fundo`), tira ruído do matte abaixo de 3%, `despeck`, sem reamostragem.
- Base de regressão disponível: 638 pastas de matte com `alpha-0000.png` em `build\video-cut`, 101 fichas `cut.json` em
  `content\sprites`.

**Já existe um protótipo v0.1 nesta pasta** (`ember_matte.py`, `detector_alpha.py`, `test_smoke.py`, `relatorios\`), escrito hoje
por volta de 2:40 AM em outra conversa; o `detector_alpha.py` está rodando agora em `--loop` no Kael. Não mexo nesses arquivos; o
código novo fica em `mateforu\` (pacote próprio) e aproveita as ideias do detector.

**Licenças das ferramentas usadas hoje** (lidas nos arquivos de licença em `build\ml`)
- MatAnyone 2: S-Lab License 1.0, **só uso não comercial**.
- VideoMaMa: Creative Commons BY-NC 4.0, **só uso não comercial**.
- Ou seja: as duas ferramentas da regra atual de matte não servem para exploração comercial. Isso reforça o objetivo 1 da
  especificação.
- BiRefNet (pipeline CPU) e rembg: MIT, permitem uso comercial. SAM2: Apache 2.0.

## 2. A ideia central

Os vídeos do jogo têm fundo controlado. Com o fundo conhecido, o matting deixa de ser "adivinhar o que é personagem" e vira
"separar o quadro em personagem + fundo que já sabemos qual é": `I = a*F + (1-a)*B`, com `B` estimado e medido. Isso dá ao
MateforU uma coisa que MatAnyone e VideoMaMa não têm: **um erro mensurável em cada pixel** (quanto o resultado não reproduz o
quadro original). É essa medida que torna o resultado previsível, permite o validador e o reparo local, e acaba com a loteria.

O ponto difícil é onde a cor do personagem é igual à do fundo (manto cinza-escuro em parede cinza-escura). Ali a evidência do
próprio quadro é ambígua, e entram o tempo (quadros vizinhos alinhados pelo movimento) e, opcionalmente, o BiRefNet (MIT) como
pista, nunca como resposta.

## 3. Arquitetura

Motor de GPU: **PyTorch CUDA** (BSD-3), que já roda na placa. Todos os dados de um clipe ficam na VRAM como tensores (145 quadros
1080p RGB em uint8 ≈ 0,9 GB; o trabalho em float16 é feito por blocos). Kernels próprios em Triton (MIT) só onde uma operação do
PyTorch não bastar. OpenCV CUDA fica fora (o pacote instalado não tem CUDA). CuPy (MIT) é opcional.

Cada módulo é independente, com entrada e saída fixas, e pode ser trocado ou combinado:

| Módulo | O que faz |
|---|---|
| `io` | Lê o vídeo pelo ffmpeg, todo quadro do 0 ao último, sem reamostrar; grava PNG RGBA (alpha real), um por quadro, mesma resolução e contagem. |
| `fundo` | Estima o fundo de cada quadro: mediana temporal robusta dos pixels livres, gradiente suave ajustado, ganho/brilho por quadro (cintilação), mapa de ruído de compressão, sombras como camada à parte. |
| `trimap` | Distância de cor ao fundo normalizada pelo ruído medido: certo fundo / certo personagem / faixa incerta. Faixa incerta larga onde há pelo, pena, efeito. |
| `alpha` | Alpha com fundo conhecido (projeção da cor entre F local e B), refinado por Closed-Form Matting (Laplaciano de matting resolvido por gradiente conjugado direto na GPU, sem montar a matriz) e KNN Matting para estruturas finas, em várias escalas. |
| `cor` | Cor do personagem nas bordas: `F = (I - (1-a)*B)/a` com o fundo conhecido, mais estimativa multinível de F onde `a` é pequeno. Sem halo cinza, branco ou preto. |
| `tempo` | Fluxo óptico bidirecional entre o quadro e até 15 vizinhos de cada lado (janela adaptativa), checagem ida-volta para achar oclusões. Os vizinhos só servem de evidência: um pixel só muda se o próprio quadro concordar. Nada de média de quadros, logo nada de fantasma ou rastro. |
| `validador` | Alpha Integrity Validator: erro de reconstrução por pixel, área do alpha comparada aos vizinhos alinhados, partes que somem e voltam, buracos onde o quadro difere do fundo, resto de fundo, halo, oscilação de contorno, perda de fios. Gera mapa de confiança por pixel e nota por quadro. Clipe só é aprovado se passar. |
| `reparo` | Reparo local: recorta a região marcada, tenta outros métodos e parâmetros, aceita só se o erro medido cair; os pixels fora da região ficam idênticos. Se nada melhorar, mantém e marca para revisão manual. |
| `pelo` | Perfil de pelo, cabelo, pena: sem erosão, sem feather, sem limiar duro; preserva os valores intermediários do alpha. |
| `conferencia` | Vídeo mp4 em movimento, na velocidade do jogo, lado a lado, sempre em fundo preto (nunca cinza), mais versões sobre outras cores. |
| `bancada` | Testes de regressão com quadros de referência validados por você; compara CPU (BiRefNet), MatAnyone 2, VideoMaMa e versões do MateforU. |
| `interface` | Página local (servidor Python na máquina) para ver original, alpha, composto, confiança, regiões com problema, antes e depois; corrigir uma região, um quadro ou um intervalo. |

**Árbitro por região (o diferencial, decidido em 2026-12-12)**: o MateforU não escolhe um algoritmo para a animação inteira.
Vários candidatos rodam em cada quadro (Closed-Form, projeção sobre a cor local, "luz" para brilhos e efeitos, o alpha da
pipeline CPU antiga e, nas fases seguintes, KNN, perfil de pelo e evidência temporal). Cada candidato recebe um custo em cada
pixel, medido contra o quadro original e o fundo conhecido: se reproduz o pixel, se deixa sumir algo que claramente não é fundo,
se deixa resto de fundo, se abre buraco num corpo sólido, se pinta fundo dentro de um efeito. O custo é avaliado por região e o
candidato mais confiável manda ali, com transição suave. Se um algoritmo acerta a armadura e destrói o pelo, o pelo vem de outro;
se um preserva o corpo e corta a espada, só a espada muda. O sistema não precisa de um algoritmo perfeito: precisa saber quando
cada um falha.

**Determinismo**: `torch.use_deterministic_algorithms(True)`, número fixo de iterações, sem sorteio, mesma ordem de soma. O
relatório de cada clipe grava os parâmetros, a versão e um hash dos quadros: rodar de novo dá o mesmo arquivo, bit a bit.

**Fila**: todo processamento pesado chama `heavy_turn.enter()` (linha do matte) e é lançado por WMI, como os outros jobs.

## 4. Plano de fases

Cada fase termina com uma conferência em movimento, em fundo preto, comparada à pipeline CPU, antes da próxima.

| Fase | Entrega | Critério para passar |
|---|---|---|
| 0 | Este levantamento, arquitetura e registro de licenças. | Feito. |
| 1 | Núcleo: `io`, `fundo`, `trimap`, alpha com fundo conhecido, `cor`, exportação PNG RGBA, conferência. 3 clipes: um humanoide (Kael idle), um lobo, uma magia. | Nenhum pedaço some; sem halo; contagem e resolução idênticas ao vídeo. |
| 2 | Refinamento Closed-Form + KNN na GPU, multiescala; perfil de pelo. | Pelo do lobo melhor que a CPU, medido e visto. |
| 3 | Tempo: fluxo bidirecional, oclusões, evidência dos vizinhos; validador com mapa de confiança. | Validador acha os erros conhecidos (Red Wolf invertido, armas cortadas) sem alarme falso nos clipes bons. |
| 4 | Reparo local com aceitação só por melhora medida. | Reparos não mexem em pixel bom; menos quadros para limpar na mão. |
| 5 | Bancada de regressão: ~12 clipes representativos (humanoide, lobo, asas, armas finas, magia, slime translúcido, aranha), referências validadas por você. | Números e vídeos comparando as quatro ferramentas. |
| 6 | Interface de controle e correção. | Corrigir região / quadro / intervalo sem refazer o clipe. |
| 7 | Entrada na produção, só depois de validado e com sua palavra. | A pipeline CPU continua como referência e reserva. |

## 5. Riscos conhecidos

- Personagem com a mesma cor do fundo: ambíguo por natureza; tempo e pista do BiRefNet ajudam, mas alguns pixels vão para revisão.
- Fundo que muda de luz ou câmera que se mexe no vídeo gerado: o módulo `fundo` mede isso por quadro; se o fundo não for
  estimável, o clipe é marcado, não exportado como aprovado.
- Sombras no chão: o módulo separa a sombra; manter ou tirar é decisão sua por unidade.
- Tempo de máquina: a placa já trabalha a fila inteira; o MateforU entra na mesma fila, então os testes andam na ordem dela.
