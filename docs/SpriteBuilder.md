# SpriteBuilder: o matte, por que falta pedaço e as ferramentas novas

O usuário, 2026-12-10: "anota tudo isso nos spritebuilder", "faz um novo doc", "SpriteBuilder.md". Este doc é lido junto com
`docs/SPRITE_STANDARD.md` (o padrão de todo conjunto de sprites) antes de qualquer matte.

## DECIDIDO 2026-12-10 (o usuário: "vai ser video mama mesmo os outros ficam tudo bugados")
- Criatura/monstro/animal = **VideoMaMa**; humano/humanoide = **MatAnyone 2** (instalado, ainda não testado); o BiRefNet antigo não é
  mais o matte dos sprites nem a máscara. **Máscara = SAM2 na placa (1º quadro → último), um clipe = uma técnica** (12-10 3 PM). Corte simples (OG TEK), cada qualidade na sua pasta. Tudo detalhado no topo do
  `docs/SPRITE_STANDARD.md`.

## A regra: pedaço faltando = refazer o matte, nunca só o corte
O usuário: "remate não tem recortar sem refazer o mate o erro vem do mate". Recortar não põe de volta um pixel que o matte apagou: o
corte só muda a área da imagem. Quando um sprite perde pedaços, o que se refaz é o **matte**.

## Por que faltam pedaços (as causas mais comuns, nesta ordem)
1. **Cinza contra cinza.** Fundo cinza e armadura, lâmina ou chifre cinza: o modelo toma essas partes por fundo e apaga.
2. **Matte quadro a quadro.** O `video_matte.py` usa o BiRefNet (o modelo do rembg, o mais antigo da lista) e decide cada quadro do zero,
   sem lembrar do anterior: num quadro acerta, no seguinte erra, e o sprite fica "comido" de forma intermitente.
3. **Partes finas ou borradas.** Lâmina em movimento, dedos, correntes, borda de capa, pelo solto: as primeiras a sumir.
4. **Efeitos semitransparentes.** Fogo, brasa, névoa, brilho ficam meio fundo, meio personagem, e o modelo corta.

**Diagnóstico rápido:** abrir o quadro com problema e ver onde está o buraco.
- No metal, na lâmina ou numa parte da cor do fundo = a cor do fundo (causa 1).
- Em lugares que mudam de um quadro para outro = o matte quadro a quadro (causa 2).

## As ferramentas (todas gratuitas e locais, segundo as notas do usuário de 2026-12-10)
**Para vídeo** (o nosso caso: usam os quadros vizinhos como memória, o personagem não "pisca"):
1. **MatAnyone 2**: primeira escolha para personagem humanoide. Marca-se o alvo no primeiro quadro e o modelo acompanha o vídeo,
   preservando detalhe fino. Treinado em humanos: cavaleiro de armadura vai bem, criatura fora do formato humano nem sempre.
2. **VideoMaMa** (Adobe Research com Korea University e KAIST, CVPR 2026): a escolha para **criatura, monstro e objeto**. Transforma uma
   máscara grosseira em alpha fino usando um modelo generativo (Stable Video Diffusion XT); não depende de o alvo ser humano.
3. **Matting Anything 2** ou **SAM2Matting**: para "qualquer coisa", com cliques, caixa, máscara (e texto, no SAM2Matting).

**Para quadros soltos** (ainda sem memória entre quadros): **BiRefNet-HR** ou **BEN2** no lugar do BiRefNet comum, melhores em detalhe fino.

## O processo (o pipeline do usuário)
1. **Key pela cor contra o fundo conhecido.** O fundo é liso e de cor constante: a parede do estúdio, um degradê suave, com o mesmo
   ajuste de grau 4 do `wallKey`. A distância de cada pixel até essa parede decide o miolo do personagem, sem buracos.
2. **O modelo de vídeo para as bordas e os efeitos semitransparentes**: MatAnyone 2 para humanoide, VideoMaMa para criatura.
3. **Juntar os dois.** Onde o key diz que é personagem, alpha 1; nas bordas, o alpha do modelo de vídeo.
4. **Consertar só os quadros que sobrarem.** Dois ou três quadros com falha = copiar o alpha do quadro vizinho naquela área, ou à mão. É o
   OG TEK: conserto local, nunca uma força maior no clipe inteiro. Não se refaz tudo por causa deles.

Os passos 1 e 3 resolvem o cinza contra cinza: o modelo deixa de decidir sozinho o que é armadura e o que é fundo.

## Para vídeos novos: a cor do fundo pelo personagem
- Muito metal cinza = fundo cinza é o pior para o matte.
- Uma cor que não existe no personagem (verde ou magenta puro) facilita o key.
- O porém: fogo e brilho sobre verde pegam reflexo verde (spill), que depois precisa sair.
- Testar os dois fundos com o mesmo personagem.

Isto ainda **não** muda a regra de fundo dos prompts (memórias `background-contrast` / `never-name-the-background`): só com a palavra
do usuário.

## O teste em andamento: só o Lobo Vermelho (`garam-wolf-b`)
O usuário, 2026-12-10: "quero testar esse processo apenas no lobo vermelho", depois "now try the wolf with the new tool for creatures"
(o VideoMaMa). Nada é aplicado no jogo antes de ele ver as fotos lado a lado.

- **Por que o Lobo Vermelho:** o idle dele "está uma piada". Os mattes dele são de 11-30 a 12-03, feitos antes das mudanças do
  `video_matte.py` de 12-02, 12-05 e 12-07. Os cortes levaram edgeKey e colorMatch; só a esquiva (12-09) está no OG TEK.
- **Onde estão as ferramentas novas (instaladas 2026-12-10, tudo em `C:\EmberEngineB\build\ml\`, fora do git):**
  - Python com PyTorch 2.11 + CUDA: `build\ml\venv\Scripts\python.exe` (rodar com `-I`);
  - VideoMaMa: código `build\ml\VideoMaMa\`, pesos `build\ml\checkpoints\VideoMaMa\` e
    `build\ml\checkpoints\stable-video-diffusion-img2vid-xt\` (só codificador de imagem + VAE em fp16);
  - MatAnyone 2: código `build\ml\MatAnyone2\`, pesos `build\ml\checkpoints\matanyone2\matanyone2.pth`;
  - BEN2: `build\ml\checkpoints\BEN2\`;
  - scripts do teste: `build/video-cut/wolfb-mama-idle.py`, `build/video-cut/wolfb-mama-sheet.py`.
  - A tabela completa está no topo do `AGENTS.md`.
- **O que existia no PC antes (2026-12-10):**
  - BiRefNet geral e lite (ONNX, rembg 2.0.85);
  - BiRefNet_HR-matting, ViTMatte e DINO ViT-B/16 no cache do Hugging Face;
  - placa RTX 3060 de 12 GB.
- **O que ainda não existe no PC:** SAM2, RobustVideoMatting.
- **O que o VideoMaMa pede:**
  - o código `cvlab-kaist/VideoMaMa` (GitHub);
  - a base Stable Video Diffusion XT (`stabilityai/stable-video-diffusion-img2vid-xt`, Hugging Face: pede aceitar a licença na conta);
  - o UNet do VideoMaMa (`SammyLim/VideoMaMa`, Hugging Face);
  - o SAM2, para a máscara grosseira;
  - o PyTorch com CUDA.
  Baixar qualquer um precisa do OK do usuário, com nome, origem e tamanho.
- **Memória de vídeo:** um relato da comunidade (DGX Spark) diz que o vídeo inteiro de uma vez estoura a memória e que funciona em
  janelas de 25 quadros. Em 12 GB: fp16, VAE fatiado e parte do modelo na memória do PC (mais lento).
- **Licença:** um guia de terceiros diz que o código é CC BY-NC 4.0 (não comercial); outro diz que código e pesos seguem a Stability AI
  Community License. Conferir na página oficial antes de usar no jogo final.
