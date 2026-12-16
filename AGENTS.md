# EmberEngineB project safeguards

## NUNCA ABRIR O APP DE STATUS: SÓ O USUÁRIO ABRE. NADA RODA SEM ELE ABRIR (todo agente, todo chat, Codex também; 2026-12-14)
O usuário, 2026-12-14 ~2:30 AM: "nunca rodar nada sem eu abrir o app !!!!!!!!!! NUNCA"; "eu nem liguei esse app, por que ele está
funcionando sozinho? me deixa fazer 3D em paz". Às 2:06 e 2:09 AM um agente (o Codex, no 3D do Santuário) reiniciou
`tools/status-app/server.py`, e o app relançou a fila inteira (364 processos) enquanto ele fazia 3D.
- Nenhum agente inicia, reinicia ou relança `tools/status-app/server.py`, nem por "reiniciar o status", nem para conferir uma página.
  Se o app estiver desligado, ele fica desligado até o usuário abrir.
- Nenhum agente relança jobs da fila (mattes, cortes, MateforU) com o app desligado. A fila só roda com o app que ele abriu.
- O trabalho de 3D do agente não depende do app: rode o seu job direto, sem tocar no app.

## NUNCA FUNDO CINZA EM IMAGEM DE CONFERÊNCIA: CINZA ESCONDE TODOS OS ERROS (todo agente, todo chat; 2026-12-11)
O usuário, 2026-12-11, colado umas 200 vezes: "essa é a última vez que eu vou dizer, grava e grava bem: cinza não serve para
referência, cinza esconde todos os erros, eu nunca mais quero ver uma tela cinza".
- Nenhuma imagem de teste, comparação, antes e depois, folha de quadros ou conferência de sprite/matte/corte leva fundo cinza (nenhum
  tom: claro, médio, 110, "mid-tone"). Nem para mostrar a ele, nem para eu mesmo conferir.
- Fundo das conferências: **preto**. Halo, franja branca, borda do fundo e buraco no recorte aparecem no preto; no cinza somem.
- Quem achar um script de conferência com fundo cinza tira o cinza antes de usar.

## IMAGEM PARADA NUNCA VAI SERVIR: SÓ MOVIMENTO CONTA (todo agente, todo chat; 2026-12-11)
O usuário, 2026-12-11, colado centenas de vezes: "imagem parada nunca vai servir"; "só movimento conta"; "imagem parada não diz nada".
- Toda comparação, antes e depois ou conferência de sprite/matte/corte mostrada a ele é um VÍDEO dos clipes tocando como no jogo (laço ou
  ida e volta, no fps do clipe), lado a lado, sobre preto. Nunca folha de quadros, nunca imagem parada, nunca zoom parado marcado.

## REGRA PARA TUDO: NUNCA LARGAR NADA NO MEIO, SEMPRE TERMINA TUDO ANTES DE FAZER QUALQUER OUTRA COISA (todo agente, todo chat; 2026-12-11)
O usuário, 2026-12-11 3:40 AM: "NUNCA LARGAR NADA NO MEIO"; "SEMPRE TERMINA TUDO ANTES DE FAZER QUALQUER OUTRA COISA"; "REGRA PARA TUDO";
"SALVAR"; "eu tava fazendo o lobo, para de cortar as coisas no meio".
- Tudo que começou (uma tarefa, um job da fila, um matte, um corte, um processo) vai até o fim antes de qualquer outra coisa começar.
- Nunca pausar, matar, relançar, passar na frente nem entregar a vez de algo que está rodando ou já começou. Nunca pausar processo na
  placa de vídeo: a pausa no meio do CUDA travou os lobos em 12-11.
- O app de status (tools/status-app/governor.py) cumpre isso: o job que começou vai antes de todo job que não começou, até o job
  inteiro terminar (build/heavy-turn/started-jobs.json).

## REGRA PERMANENTE: decoração e vegetação sem cartões 2D
- Só personagens podem usar sprites 2D. Nenhuma peça de cenário, decoração, plantação ou vegetação pode usar cartão, planos cruzados ou billboard, mesmo se estiver dentro de um GLB.
- A peça usa geometria com volume e textura fotográfica. Conferir a frente, o lado e o verso antes de registrar.
- Preservar os originais antigos feitos à mão. Na revisão da Farmlands, retirar apenas as cópias novas feitas de cartões depois de conferir as substitutas volumétricas.

## COR: AJUSTADA AO IDLE DA PRÓPRIA UNIDADE, NUNCA À COR DE OUTRO PERSONAGEM (todo agente, todo chat; 2026-12-10)
O usuário: "tem que ser ajustado na cor do idle não a cor de outro persnagem como estava fazendo"; "a minha unica regra é manter o
máximo loop possível".
- A referência de cor de cada clipe é o idle da própria unidade. Nunca a cor de outro personagem, de um set (`match_set_light`) ou de
  uma referência de fora: o `colorMatch` antigo fazia isso e escureceu a Neera ("eu sempre odiei como ela esta escura").
- Nenhuma cor muda antes de todos os clipes da unidade estarem prontos, juntos, para comparar (o usuário, 12-10: "nao vai mudar ate
  ter todos os outros clipes juntos para comparar"). Mostrar o antes e depois lado a lado antes de aplicar.
- A regra dele de sempre: o maior loop possível.

## FERRAMENTAS NOVAS DE MATTE (RECORTE DO FUNDO) NA PLACA DE VÍDEO: ONDE ESTÃO (todo agente, todo chat; 2026-12-10)
O usuário: "anotar e ensinar para todos os agentes sobre os novos apps de corte eles nem sabe que existe e nem encontram".
- **DECIDIDO 2026-12-10: criatura = VideoMaMa, humanoide = MatAnyone 2; o BiRefNet antigo (`video_matte.py`) não é mais o matte dos
  sprites** (o usuário: "vai ser video mama mesmo os outros ficam tudo bugados"; "não perder mais tempo com tek veia e bugadas"). O
  passo a passo está no topo do `docs/SPRITE_STANDARD.md`.
- **REGRA 12-10 3 PM: MÁSCARA = SAM2 NA PLACA, UMA TÉCNICA POR CLIPE** (o usuário: "não é ben2 é" SAM2; "o filha da puta estava criando
  as mascaras no birefnet ao inves de placa de video e misturando tecnica no memso clip"):
  - a máscara-guia do VideoMaMa/MatAnyone 2 vem do **SAM2 na placa** (`build\ml\checkpoints\sam2\sam2.1_hiera_large.pt`), marcando a
    figura no 1º quadro e propagando até o último. **Nunca BiRefNet, nunca BEN2, nunca um matte antigo como máscara.**
  - um clipe = uma técnica, do primeiro ao último quadro; nada de trocar de método no meio nem "continuar" com outro;
  - sem memória na placa = janela menor (com sobreposição e mistura), nunca outra técnica; sem placa = parar e avisar, nunca trocar
    em silêncio;
  - loop: uma janela a mais cruzando a volta (últimos + primeiros quadros);
  - a marca do 1º quadro é uma caixa em volta da figura, achada pela diferença para a cor da parede da borda (nenhum outro modelo de
    recorte); o SAM2 leva dali até o último quadro (`sam2_masks.py`, ~4 quadros por segundo);
  - nova tentativa sempre fora do `except`, depois de `del` + `gc.collect()` + `torch.cuda.empty_cache()`, com
    `torch.cuda.memory_allocated()` conferido;
  - log por quadro da técnica e do dispositivo (`<pasta>/gpu-matte.json`); antes de entregar, conferir que todos saíram do mesmo método;
  - a ferramenta que faz tudo isso: `build\ml\venv\Scripts\python.exe -I tools/scripts/sprites/video_matte_gpu.py <pasta> <primeiro>
    <último> --model videomama|matanyone2 [--loop]` (lê `<pasta>/src-NNNN.png`, máscara em `sam2_masks.py`).
- **Ler `docs/SpriteBuilder.md` antes de qualquer matte.** Pedaço faltando no sprite = refazer o MATTE, nunca só recortar. Lá estão as
  causas, o processo (key pela cor + matte de vídeo) e as ferramentas.
- **Tudo fica em `C:\EmberEngineB\build\ml\`**. O `build/` é ignorado pelo git, então não aparece no `git status` nem em busca no
  repositório; procure por este caminho.

| O quê | Onde | Para quê |
|---|---|---|
| Python próprio com PyTorch 2.11 + CUDA 12.8 (RTX 3060, 12 GB) | `build\ml\venv\Scripts\python.exe` | rodar os modelos abaixo; NUNCA o Python do sistema (lá não tem torch) |
| VideoMaMa (código) | `build\ml\VideoMaMa\` | matte de vídeo para CRIATURA/monstro: máscara grosseira → alpha fino |
| VideoMaMa (pesos) | `build\ml\checkpoints\VideoMaMa\` + `build\ml\checkpoints\stable-video-diffusion-img2vid-xt\` (só as partes fp16) | |
| MatAnyone 2 (código) | `build\ml\MatAnyone2\` | matte de vídeo para HUMANOIDE: máscara do 1º quadro → vídeo inteiro |
| MatAnyone 2 (pesos) | `build\ml\checkpoints\matanyone2\matanyone2.pth` | |
| BEN2 (pesos .pth, .onnx, safetensors) | `build\ml\checkpoints\BEN2\` | matte de quadro solto, melhor em detalhe fino que o BiRefNet |
| BiRefNet na CPU, configuração do Engine2 (rembg birefnet-general + pymatting) | `E:\MatefoU\cpu_receita.py` (ver o topo de docs/SPRITE_STANDARD.md) | o matte bom de CPU; o `video_matte.py` NÃO é o original (sem esticar o alpha, sem pymatting) |
| Real-ESRGAN x4plus (pesos, 64 MB, baixado do GitHub oficial com o sim dele em 12-10) | `build\ml\checkpoints\realesrgan\RealESRGAN_x4plus.pth` | ampliar 4x uma imagem pequena (arte antiga, referência em baixa resolução); o usuário: "essa ferramenta vai ser útil em várias ocasiões". Exemplo pronto (rede escrita no script, sem pacote novo, cor e alfa, na placa, com `heavy_turn.enter`): `build/video-cut/plague-cattle-upscale.py` |

- Script de teste já escrito: `build/video-cut/wolfb-mama-idle.py` (VideoMaMa no idle do Lobo Vermelho, recorte em volta da unidade,
  janelas de quadros com sobreposição) e `build/video-cut/wolfb-mama-sheet.py` (folhas antigo × novo, fundo preto e cinza).
- **Todo script que usa estas ferramentas chama `heavy_turn.enter("matte ...")` (de `tools/scripts/sprites`) ANTES de carregar o
  modelo**: é um matte como qualquer outro e entra na mesma fila, um por vez (o usuário, 12-10: "faz um trabalho por vez").
- Rodar SEMPRE com `build\ml\venv\Scripts\python.exe -I`. A placa tem 12 GB: o VideoMaMa usa janelas de **25 quadros** (o usuário, 12-10, a última palavra: "melhor rodar em 25 então qualidad é tudo";
  janela maior = borda mais estável, menos emendas; 25 quadros = pico de 9,2 GB medido), com sobreposição e mistura gradual entre
  janelas, e se não couber desce sozinho e segue, nunca para; precisa e de codificar o
  VAE em pedaços; se passar de 12 GB o Windows joga na memória do PC e fica 10× mais lento.
- Licença: o código do VideoMaMa é CC BY-NC 4.0 (não comercial); os pesos seguem a licença da Stability AI. Teste pode; jogo vendido,
  conferir antes.
- O VideoMaMa foi testado e escolhido no Lobo Vermelho (12-10); os dois lobos inteiros estão sendo refeitos nele. O MatAnyone 2 (humanoides)
  foi testado em 20 quadros do andar novo da Vespera (12-10 1:40 PM, 0,31 s por quadro, folha em
  `build/video-cut/gpu-matte-test/vespera-walk-compare.png`). Ele só julga em movimento ("só vai dar para saber em movimento"): a Vespera
  vai primeiro no jogo com o BiRefNet natural (`build/video-cut/vespera-v3-natural.py`, `MATTE_TEK=birefnet`) para comparar.
- **A FILA INTEIRA JÁ USA A MATTE NOVA SOZINHA (o usuário, 12-10 1 PM: "todos os trabalhos pendentes precisam ser atualizados com as
  novas teks de matting"; "os que estavam pela metade irão reiniciar do zero, não quero nenhum dos frames mateados antigos"; "a placa
  não vai falhar, não vai ter fallback").** Nenhum script precisa mudar:
  - `tools/scripts/sprites/video_matte.py` escolhe pelo nome da pasta/vídeo: criatura (goose, ganso, planta, sapling, wolf, beetle,
    bat, spider, troll, horse, mushroom, slime, birolho, hydra...) = VideoMaMa, o resto = MatAnyone 2 (regra única em
    `tools/scripts/sprites/matte_tek.py`). Para esses, `video_matte.py` só tira as imagens do vídeo (`src-NNNN.png`, nenhum BiRefNet) e
    chama `tools/scripts/sprites/video_matte_gpu.py` (Python do `build\ml\venv`) dentro da mesma vez da fila de matte: SAM2 faz a
    máscara-guia, depois VideoMaMa ou MatAnyone 2, tudo na placa. Sem volta para a CPU: falhou, tenta de novo na placa (3 vezes), e
    depois para e avisa.
  - O alpha novo é `alpha-NNNN.png` (o corte lê igual); a guia do SAM2 fica em `alpha-sam2-NNNN.png`; `gpu-matte.json` diz o modelo e
    o método/dispositivo de cada quadro. Um clipe é sempre feito inteiro: desligar o PC no meio = o clipe recomeça do 1º quadro.
  - `tools/scripts/sprites/video_sprite.py`: antes de cortar um clipe, se a pasta dele não tem `gpu-matte.json` do modelo certo, a pasta
    inteira é mateada de novo (os scripts que pulavam "já mateado" contando alphas não escapam). Pastas `*-mama/` (os lobos) contam
    como feitas.
  - `MATTE_TEK=birefnet` no ambiente = o jeito antigo (só quando ele pedir, como na Vespera natural); `MATTE_TEK=matanyone2` ou
    `videomama` força o modelo.
  - Os 7 trabalhos pela metade (Vossex, os 4 do Aldric, o Ganso de 3 cabeças, a Planta e o Broto) recomeçaram do zero assim às 1:45 PM
    de 12-10.
  - **NUNCA MAIS BiRefNet** (o usuário, 12-10 4:15 PM: "nunca mais biritnet"; "o que não está pronto"): o Voss EX e o 3/4 da
    Isolde (`iso-34`) saíram do BiRefNet e vão para o MatAnyone 2. Humano = MatAnyone 2 (o Aldric também), criatura = VideoMaMa.
    `BIREFNET_NOW` em `tools/scripts/sprites/matte_tek.py` não pega mais pasta nenhuma: nenhuma pasta entra nessa lista.
  - **REMAKE DE TODOS OS SPRITES DE VÍDEO NA PLACA (o usuário, 12-10 à noite: "full remake of every single Video generated
    sprite"; "Sim, todos entram")**: plano em `docs/REMAKE-SPRITES-PLACA.md`. Entram também Garam, Neera V1, Kael e Vespera V3
    (a Vespera V3 sai do BiRefNet). No Garam e na Neera V1 o remake troca só o matte (a qualidade do recorte): o movimento, os
    andares, os laços, os passos e a escolha de clipes ficam como estão.
  - O andamento das mattes na placa aparece na primeira linha do app de status (8737).

## REGRA PERMANENTE: panoramas fotográficos wide, com copas inteiras e céu transparente
- Usar as referências aprovadas para manter o aspecto de fotografia. Rocha, casca, raízes e solo precisam ter detalhe natural e nítido. Rejeitar manchas de difusão, gotas, pixelização, granulação artificial e franjas coloridas.
- Panorama wide tem extensão lateral real, sem esticar a referência. Quando a referência já foi aprovada, preservar sua composição e detalhe.
- Galhos e copas devem aparecer inteiros, com uma faixa de céu transparente acima do galho mais alto. Conferir o topo e as duas laterais em tamanho real antes de apresentar.
- O céu e os vãos entre galhos acima do horizonte devem ter alpha verdadeiro, sem cor de fundo incorporada. Conferir o canal alpha do PNG e os contornos em tamanho real. O terreno deve permanecer opaco.
- Salvar versões separadas e apresentar a prévia antes de aplicar ao mapa. Cook só quando o usuário pedir.

## REGRA PERMANENTE: fazer somente o que foi pedido
- Não inventar tarefas, requisitos, detalhes, mudanças ou escopo que o usuário não pediu.
- Alterar somente os arquivos, dados e etapas autorizados pelo pedido. Se uma melhoria ou passo extra parecer útil, sugerir ao usuário e aguardar instrução antes de fazer.
- Se faltar informação indispensável, continuar o trabalho independente e perguntar de forma curta; não preencher lacunas com suposições.
- Aplicar esta regra em todos os chats e projetos do usuário.

## REGRA PERMANENTE: CENTRALIZAR OS ANDARES PELO TRONCO, UMA UNIDADE POR VEZ (todo agente, todo chat; 2026-12-07)
O usuário: "poderia salvar o processo correto de centralizar os personagens porque quase todos foram alterados globalmente e estou
tendo de refazer um por um". Os 3 andares do Kael V4 "getting off set": centralizados pelos pés quadro a quadro, o corpo sacudia de lado
(os pés abrem e fecham a cada passo) e o 3/4 ficava 0,37 de unidade fora do centro.
- O processo certo está em `docs/SPRITE_STANDARD.md` "Centralizar os andares pelo tronco" e na ferramenta
  `tools/scripts/sprites/centre_walk_torso.py <heroi>`: mede, desenha a foto antes/agora, e só com `--write` grava.
- UMA unidade por vez, a que o usuário pediu. NUNCA um laço sobre todas as unidades, nunca mudar o centro de todos de uma vez, nunca
  mudar o jeito de centralizar no `apply_sprite_overrides.py` para todos os conjuntos. Unidade que ele já acertou não se mexe.
- Nunca centralizar andar pelos pés quadro a quadro (`centreEachFrame`) nem pela cabeça.

## REGRA PERMANENTE: ANDAR MOSTRA TODOS OS QUADROS; CHEGOU ANTES, VAI PRO IDLE; UMA UNIDADE POR VEZ (todo agente, todo chat; 2026-12-07)
O usuário: "TODOS OS VIDEOS DE LOOP COM FRAME ZERO PRECISAM SER COMPLETOS"; "ELE VAI TOCAR TODOS OS FRAMES SE CHEGAR ANTES PARA E VAI
PRO IDLE EU NAO SEI PORQUE EU PRECISO EXPLICAR ISSO"; "Aldric and Garam não encostar ... não encostar em nada global"; "para aprender eu
parar de me obrigar a refazer tudo 10 mil vezes".
- O andar mostra todos os quadros do vídeo, um por imagem da tela (o monitor dele: 59,94 por segundo). Se a unidade chega antes do fim
  do vídeo, para e vai para o idle. Nunca acelerar o vídeo para caber na jogada, nunca andar mais devagar, nunca continuar andando
  parado depois de chegar, nunca oferecer essas opções.
- O ritmo é o número da unidade em `content/data/walk-strides.json` e `build/scenes/walk-strides.json`:
  quadros / 59,94 x (raiz de 3 / 0,22) / 3,5. A velocidade do corpo não muda.
- UMA unidade por vez, só o andar que ele nomear. NUNCA um laço sobre todas as unidades (`build/video-cut/walks-every-frame.py` só
  lista; o `--write` é proibido). Aldric e Garam não se mexem. Salazar: esquerda e 3/4 em 5,37; a direita, aprovada, fica como está.

## REGRA PERMANENTE: SÓ UM TRABALHO PESADO POR VEZ NO PC (todo agente, todo chat; 2026-12-05)
O usuário: "stop fucking doing all heavy processes at once !!! ... if you break this video card again I will be furious"; "nao e a
placa de video pesando é o CPU a placa queima de ficar desligando assim". O PC desligou sozinho às 9:01 AM de 05/12 com matte, cortes,
HR e outros rodando juntos.
- 11:40 AM, o usuário: "um corte e um matte sempre foi assim ... FAZ UM APP QUE FUNCIONA". Então são DUAS filas: UM matte (todo
  modelo: matte, HR, ViTMatte) e UM corte ao mesmo tempo, cada fila em ordem de chegada. O status app mostra no topo "Matte: now ...,
  next ..." e "Cut: now ..., next ...".
- A ORDEM É DO USUÁRIO, NA PÁGINA (12:10 PM: "EU ESCOLHO A FILA E A ORDEM E A PRIORIDADE EU QUERO MUDAR A FILA MANUALMENTE"):
  build/heavy-turn/order.json, mudada pelos botões ⤒ ↑ ↓ ⤓ do status app; heavy_turn.enter obedece build/heavy-turn/turn.json. NADA
  PARA NO MEIO: o que está trabalhando termina; a ordem decide quem começa depois. A FILA NUNCA FICA PARADA: um que recebe a vez e
  não trabalha em 30 s (espera dentro do próprio script) guarda o lugar no topo e o próximo roda. Todo trabalho fica salvo em
  build/heavy-turn/jobs.json; os que o PC perdeu numa queda aparecem na página com o botão para recomeçar, na ordem.
- O APP SEGURA A FILA SOZINHO (tools/status-app/governor.py; o usuário: "the app has to control the flow and stop them from crowding
  it", "most agents dont read anything"): todo trabalho pesado que entrar fora da fila (sem heavy_turn, ou qualquer python usando 4+
  núcleos) vai para o fim da fila dele e fica PAUSADO (nunca morto) até a vez. Log: build/heavy-turn/governor.log. O status app tem de
  estar sempre aberto; nunca fechar nem contornar.
- COOK É COOK (o usuário, 2026-12-05 2:00 PM: "você não vai bloquear o cook, ele ativa só quando eu peço", "cook é cook e entra quando
  eu quiser", "não existe cook automático mais"): NUNCA cozinhar sem o pedido dele, naquela hora. Quando ele pede, o cook entra com
  heavy_turn.enter("cook ...") e o app dá a vez NA HORA, na frente de toda a fila; enquanto ele espera ou cozinha nada novo começa, e o
  que já trabalha termina sem parar no meio.
- NENHUM CORTE DUAS VEZES (o usuário, 2026-12-05: "chega de fazer esses dupes"): video_sprite.py anota cada corte terminado em
  build/heavy-turn/done-cuts.jsonl (spec + golpe + impressão do spec e dos quadros) e PULA, com saída 0, um corte que já está lá igual.
  Spec ou quadros novos = corte novo. CUT_FORCE=1 só quando o usuário pedir para recortar a mesma coisa. Fila religada depois de o PC
  cair não refaz nada pronto.
- (texto anterior, vale para cada fila) UM trabalho pesado por vez, em ordem de chegada: `tools/scripts/sprites/heavy_turn.py`. Esperam nela
  `video_matte.py`, `video_sprite.py` (pelo `cut_turn.py`), `hair_hr_matte.py`, `hr_matte.py` e `vit_matte.py`. Nada pesado com Cooker.exe rodando.
- Todo script novo que pesa no CPU ou na placa (modelo, matte, corte, upscale, render) chama `heavy_turn.enter("o que é")` antes do
  trabalho. Nunca contornar: não copiar o código para fora, não rodar o modelo direto, não tirar a espera, não lançar dois "porque é rápido".
- Quem espera aparece no status app ("waiting for the heavy turn") e em build/heavy-turn/<pid>.json.
- A vez nunca para o que já está rodando. Isto substitui o limite de 2 cortes abaixo: agora é 1 trabalho pesado, de qualquer tipo.

## REGRA PERMANENTE: UMA VEZ SÓ PARA CORTAR, NINGUÉM FURA A FILA (todo agente, todo chat; 2026-12-05)
(Substituída acima em 2026-12-05 11:20 AM: o corte agora espera a vez única de trabalho pesado, 1 por vez, não mais 2.)
O usuário: "what is the matter with this line were everyone just cuts thought ?"; "só nao deixar invadirem anymore". Às 12:25 AM
havia 5 cortes ao mesmo tempo (limite 2), lançados por agentes diferentes, com 0,7 GB de memória livre.
- `tools/scripts/sprites/video_sprite.py` agora espera a vez em `cut_turn.py` antes de cortar, venha de qualquer script ou agente: no
  máximo 2 cortes ao mesmo tempo, em ordem de chegada; com outro corte rodando precisa de 8 GB livres; nada corta com Cooker.exe rodando.
  A Cinemática que o próprio corte lança fica na vez dele.
- Nunca contornar a vez: não copiar o código do corte para outro script, não lançar o corte de outro jeito, não tirar a espera.
- Quem espera aparece no status app ("waiting for the cut turn") e em build/video-cut/cut-turn/<pid>.json.
- Mattes já têm a vez própria (video_matte.py, uma por vez, em ordem de chegada).
- A vez nunca para o que já está rodando.

## REGRA PERMANENTE: NOME REAL DOS MOVIMENTOS NA FILA (todo agente, todo chat; 2026-12-05)
O usuário: "they should start putting real names of the moves in line". A fila mostrava "Mattes - 14188, then 14864 ..." (números de
processo) em vez dos movimentos.
- Todo script de fila/matte/corte declara no topo a lista dos vídeos ou movimentos com o nome real, assim:
  `VIDEOS = ("AldricSpearDefense", "AldricBuffSkills", ...)` (ou `MOVES = (...)` / `CLIPS = (...)`). O status app lê essa lista e
  mostra "Mattes: Aldric Spear Defense, Aldric Buff Skills, ...".
- Números de processo passados só para esperar não são nomes: a fila os ignora.
- Pasta de lote com data (new-moves-1204, kael-v4-20261204) dá o nome da linha ("New Moves", "Kael V4").

## REGRA PERMANENTE: VÍDEO DE LOOP INTEIRO, LUZ SÓ COM O SIM DELE, NADA ESTRAGADO (todo agente, todo chat; 2026-12-04)
O usuário, sobre o Salazar inteiro como viu no jogo (teve de desfazer tudo): "TUDO SOBRE ELA TA UMA BOSTA ... PIXELADO CHEIO DE BRANCO
TODO ZUADO O PIOR CAJADO DA HISTORIA MAIS BUGADO COM KEYWALL TODO MAL FEITO TODO OS FX DE MAGIAS CORTADOS"; "era para ACERTAR E
EQUILIBRAR AS DIFERENÇAS NAO PARA LAVAR TUDO AO PONTO DO RIDICULO"; "porque ainda insiste e não usar os videos completos de loop
perfeito ??????".
- Vídeo de loop dele entra inteiro: todos os quadros, sem escolher trecho, sem medir emenda, sem cortar quadro.
- Nenhuma curva de luz aplicada sem ele ver antes (clipe ao lado do idle, cores do jogo) e dizer sim. O acerto só equilibra a diferença
  para os outros clipes; contraste, escuros e cores ficam. Mais pálido ou lavado que o idle = errado.
- Nada pixelado, nada de branco em volta, cajado/arma inteiro, keywall bem feito, efeito de magia nunca cortado.

## A ARTE DO BRIEFING DA WISP FOREST ESTÁ TRAVADA (todo agente, todo chat; 2026-12-05)
O usuário, 2026-12-05: "EU QUERO A TELA DE BRIEFING DO WISP FOREST DE VOLTA AO QUE SEMPRE FOI DURANTE MESES"; "essa é a imagem";
"nao mudar nunca mais".
- A arte é `content/briefings/brief-wisp-forest.jpg` (blob git `7183a9193102acdddccc83c453468323709a3603`, 387605 bytes, a floresta
  morta com neblina, o caminho de lama no meio e as luzinhas douradas), usada por todas as missões Wisp: `wisp-forest`,
  `wisp-forest-2`, `wisp-forest-crossing`, `wisp-forest-crossing-boss` e as revisões (`engine/render/UiArt.h`, `briefArtFile` e
  `classicBriefArt`).
- **Nenhum agente troca, edita, recomprime ou substitui essa imagem, nem aponta qualquer missão Wisp para outra arte de briefing**
  (nem por `content/ui/replacements.json`), por nenhum motivo, sem ele pedir com as palavras dele no chat. Panorama ou fundo de
  batalha novo nunca entra no lugar do briefing.

## A CÂMERA ESTÁ TRAVADA: NADA SEGURA A CÂMERA, ZOOM MÁXIMO FIXO (todo agente, todo chat; 2026-12-05)
O usuário, 2026-12-05: "eu não aguento mais esse lance de objetos travarem, a camera vai onde quiser nada impede a passagem da
camera"; "arrumar o zoom maximo como sempre foi nao sei porque essa merda fica indo e vindo toda hora eu nao quero mais TER QUE MUDAR".
- `clampGoal` em `apps/sandbox/MapStage.h` só limita a inclinação e o zoom entre `minDistance` e o enquadramento do tabuleiro. O pivô
  passa da borda do tabuleiro livre e o zoom nunca é puxado sozinho (saiu `solidGroundDistance` do clampGoal, que puxava 21 → 8 na
  borda da Wisp Forest Crossing e mudava o zoom máximo a cada ângulo).
- **2026-12-08 (palavra mais nova): o pivô da câmera nunca sai do tabuleiro.** O usuário, com a câmera olhando 40 unidades fora, no
  chão vazio: "não pode se afastar assim do tabuleiro". `limitBoardDistance` prende o pivô na borda do tabuleiro; dentro dele, livre,
  qualquer ângulo e zoom.
- O zoom máximo da roda é `content/camera.json` "maxZoomOut" = **40**, o mesmo em todo mapa, campanha e debug. O usuário, 2026-12-11
  3:25 PM, com uma foto da Cripta de Salazar no 26,6: "esse zoom máximo cara, vai dar desespero em qualquer jogador não dá para ver
  nada nem saber para onde ir"; "esquece o debug só aumenta o zoom em tudo". O 26,6 de 12-08 acabou. **Ninguém muda esse número sem
  a palavra dele; se ele disser um número, é o dele.**
- Nunca mexer no opening shot nem nas tomadas de ação da câmera sem ele pedir (2026-12-08: "eu nao pedi para mudar o opening shot
  nunca fazer nada além do pedido").
- **Nenhum agente põe colisão, desvio, trava de borda, limite de zoom novo ou muda esse número** sem ele pedir com as palavras dele.

## TRANSPARÊNCIA (OCCLUSION) SÓ EM ÁRVORES, OBJETOS DO MAPA E MONSTRO GIGANTE NA CÂMERA CINEMATOGRÁFICA (2026-12-05)
O usuário: "occlusion é apenas para árvores e objetos do mapa e monstros oversize na câmera cinematográfica"; "a transparência nem
deve existir nessa distância".
- Só árvores e objetos do mapa ficam transparentes, quando estão na frente da câmera. Nenhuma unidade fica transparente com a
  câmera do jogador. Um monstro grande demais só fica transparente durante a câmera cinematográfica (`shot_ && actionCameraOn()`).
- O jogo compila `apps/sandbox/MapStage-target-area-terrain-v01.h` (main.cpp e os outros incluem ele), NÃO o `MapStage.h`: mudança
  só no `MapStage.h` não entra no jogo.
- O panorama do fundo fica parado no mundo: o centro é fixado uma vez por mapa (`panoramaCentre_`) e nunca segue o sol.

## O SOL ESTÁ TRAVADO (todo agente, todo chat)
O usuário, 2026-12-01: "make sure there is a lock to never change it again"; "it was the same sun for over a month"; "that session
changed the code poisoned the game". Em 2026-11-30 um agente trocou o sol padrão sem ordem e ele perdeu a noite para ter o sol de volta.
- O sol do jogo é o **Sol 002** (o dos raios, aprovado por ele em 2026-11-10, chat "Weather effects and lighting"):
  `shaders/atmosphere.hlsli` de "// Sol 002 (" até "// The night sky held", e o padrão "Sol" = 3 em `apps/sandbox/MapStage.h`
  (`sunDisc`, `sunSize_`, `sunDegrees`, `lighting.sunLook`) e `apps/sandbox/main.cpp` (`sunDisc`).
- **Nenhum agente muda essas linhas, o padrão, nem cria outro sol**, por nenhum motivo (desempenho, limpeza, "melhorar"), sem ele
  pedir com as palavras dele no chat. Reclamação do sol = conferir primeiro se essas linhas estão como no git.
- **Trava na build:** `tools/scripts/sky/check_sun_lock.py` roda em toda build do jogo (alvo `SunLock` em
  `apps/sandbox/CMakeLists.txt`) e para a build se o sol mudou. Ninguém tira a trava, edita o script nem regrava
  `tools/scripts/sky/sun-lock.json`, a não ser depois de uma mudança do sol que ele mesmo mandou (`--record`, e avisar).

## REGRA MÁXIMA: o maior laço possível em tudo, o movimento inteiro em toda animação
Acima de todas as outras. O usuário, 2026-11-25: "vai usar o caralho inteiro do video em todas as animações sem exceção, salvar como
regra máxima"; "você fazia o menor loop possível, agora vai fazer o maior loop possível para tudo". E, 2026-11-27, corrigindo quem
leu "inteiro" como "o vídeo inteiro no laço": **"não é inteiro é o maior loop possível"**; "é usar o máximo que presta e jogar fora
todo o lixo bugado"; "deixar o máximo de seamless possível nas transições". Vale para todo agente e toda unidade (herói, monstro,
animal, invocação), em Alta, 64, 36 e Cinemática.

- **Animação (golpe, magia, dano, queda, emote, abrir/fechar):** o movimento inteiro como está no vídeo, do repouso ao repouso, cada
  quadro bom. Nunca um pedaço do movimento (num vídeo com duas animações, cada uma o trecho inteiro dela).
- **Laço (andar, parada, pairar, qualquer pose em `loop`): o MAIOR LAÇO POSSÍVEL, que NÃO é o vídeo inteiro.** É o trecho mais longo da
  tomada que (1) só tem quadros bons: o que está bugado ou indesejado fica de fora (a parada da Neera usa 0-150 de 190: em 151-189 a
  flecha está na corda); e (2) emenda sem pulo: o último quadro leva ao primeiro como mais um passo. A tomada inteira só entra quando
  ela mesma emenda sem pulo (medido); quase nunca emenda (Vanguarda, 2026-11-27: a esquerda inteira dá um pulo de 6 passos na volta,
  o maior laço sem pulo tem 91 de 144 quadros).
- **Como achar o maior laço:** medido, nunca a olho e nunca "a tomada toda sem medir": o procedimento do usuário de 2026-11-29
  (`docs/SPRITE_STANDARD.md`, "Laços seamless"; `tools/scripts/sprites/maior_loop.py`): a imagem inteira com textura, emenda j -> i
  pela média de 5 quadros, dentro do p90 dos vizinhos, o maior j - i, **o quadro j fora do laço**; luz suavizada, uma âncora, 64 / 36
  amostrados em círculo e nunca esticados, a conferência da ETAPA 6. **Uma unidade por vez, a que ele apontar, inteira** ("não quero
  mais nenhum comando global é sempre um por um cada caso é unico"); **nunca o Aldric nem o Garam** ("aldric é o unico que funciona"). O resultado vai em `first`/`last` do clipe. A parada pode ir em `pingpong` com o trecho bom
  inteiro (ida e volta não tem emenda).
- **Todo vídeo é escaneado do primeiro ao último quadro e montado inteiro (o usuário, 2026-11-27, Birolhos: "eu fiz uma obra de arte
  perfeita e não foi escaneada nem montada como eu pedi"; "está tudo pela metade"; "por que ainda não usa os vídeos inteiros?"; "por que
  eu preciso pedir e ainda não está explícito em TUDO?").** Antes de qualquer spec: uma folha de cada vídeo inteiro (um quadro a cada
  5, do primeiro ao último) e, por escrito, cada trecho do vídeo com o que ele é (parada, golpe, volta à parada, andar de frente / de
  costas / de lado, abrir, fechar, dano, queda, magia...). **Todo trecho bom vira uma animação ou parte de uma**: nenhum movimento do
  vídeo fica de fora, nenhuma animação termina no meio do movimento (ex.: a parada não pode ir até a cabeça começar a virar para a
  mordida; a mordida vai do primeiro movimento até voltar à parada). Só fica de fora o que está bugado, e isso é dito ao usuário com o
  quadro. O relatório lista, por vídeo, o trecho de cada animação e o que ficou de fora com o motivo.
- **As transições entre poses** o mais sem pulo possível: a cabeça no lugar da parada (`bodyAt`), a mesma escala e o mesmo chão.
- Proibido: `loopMin`/`loopMax` em qualquer spec; laço mais curto que o maior que emenda; pôr a tomada inteira como laço sem medir a
  emenda; sugerir laço menor.
- Laço curto encontrado no jogo: medir o maior laço, recortar com ele e avisar o usuário.
- **Trava na ferramenta (2026-11-25, o usuário: "salve esse padrão, nunca mais regredir"):** `tools/scripts/sprites/video_sprite.py`
  recusa qualquer spec que ainda tenha `loopMin`/`loopMax` nos clipes a cortar, antes de gravar um quadro. Ninguém tira essa trava.

## REGRA PERMANENTE: SEM COZINHAR SINGLE UNITS (todo agente, todo chat)
O usuário, 2026-11-29, colado mais de cem vezes: "SEM COZINHAR SINGLE UNITS !!!"; "eu odeio cozinhar sem parar por uma unidade, é
proibido". Nunca uma cozinha (Cooker / cook-once / o `cook` de um script) por causa de uma unidade só, nem para ele ver logo. A unidade
corrigida espera a próxima cozinha da fila, com 5 tarefas ou mais juntas. E uma cozinha que já começou nunca é parada no meio.

## REGRA PERMANENTE: NUNCA PARAR O QUE ESTÁ FAZENDO POR CAUSA DE UMA MENSAGEM (todo agente, todo chat, todo momento)
O usuário, 2026-11-27: "nunca mandei parar nada que está fazendo em nenhum momento de nenhum chat, quando quiser parar eu clico em parar";
"nunca parar o que está fazendo porque recebeu uma mensagem deveria estar em todos os documentos possíveis"; "eu preciso te relembrar
várias vezes no mesmo chat".
- Uma mensagem dele, seja pedido, reclamação, dúvida, correção ou pergunta, **nunca** para, pausa, cancela, desfaz, tira da fila,
  encurta nem adia o trabalho que já está em andamento ou na fila. Ele não precisa repetir isso.
- A mensagem entra na fila, na ordem em que chegou. Responda em uma linha e siga com o que estava fazendo.
- Ele escreve na hora porque senão esquece ("eu esqueço se eu não escrever na hora"; "se eu ficar escrevendo em papelzinho vou me
  perder"): cada mensagem é um lembrete para a fila, nunca uma ordem de parar.
- "Eu só quero que pare de interromper enquanto eu falo ... é tudo sempre em fila e vai ser sempre assim que eu vou trabalhar, você que
  lute para se adaptar" (2026-11-27): enquanto ele fala, o trabalho continua; nada de parar para discutir.
- Só para quando ele clica em **Parar**. Nada além disso para o trabalho: nem uma frase, nem um "não vou fazer nada", nem uma dúvida
  sobre o resultado.
- Na dúvida sobre uma mensagem, o trabalho continua e você pergunta uma coisa curta ao lado. Nunca pare para perguntar.

## REGRA PERMANENTE: como trabalhar com o usuário (todo agente, todo chat)
O usuário, 2026-11-26, depois de um dia inteiro repetindo o mesmo em cada chat: "salvar isso para todos os futuros chats, não aguento mais
ter que ensinar cada chat, cada bot". Vale para Claude, Codex, qualquer outro.

- **NUNCA fazer nada que não faz parte do pedido — sugerir em vez de fazer por autonomia.** O usuário, 2026-11-26: "eu só quero que todos
  saibam que eu odeio quando fazem qualquer coisa que não faz parte do pedido"; "sugerir ao invés de fazer por autonomia, adoro sugestão,
  odeio autonomia". Proibido mexer em qualquer arquivo, personagem, número, tabela, código, configuração ou etapa que não tenha sido pedida
  expressamente. Se vir algo útil, uma melhoria ou um próximo passo fora do pedido, **sugira ao usuário e espere ele aprovar** — nunca execute
  por conta própria.
- **Uma mensagem nova não anula a anterior.** Toda instrução dele continua valendo até ele dizer o contrário; a nova vale junto com as
  antigas. Confira cada mensagem nova contra as instruções em vigor e contra a tarefa em andamento. Se duas parecem brigar, faça o que
  satisfaz as duas, ou pergunte uma coisa curta; nunca largue uma em silêncio.
- **Nunca parar o que está fazendo enquanto ele escreve.** O usuário, 2026-11-27: "qual a parte de seguir a fila sem nunca parar você já
  esqueceu?", "quando é que isso vai ser o padrão de todos os chats em todos os momentos". Cada mensagem dele entra na fila, na ordem em
  que chegou; responder em uma linha e seguir com o que estava rodando. Mensagem não interrompe trabalho, não cancela trabalho, não vira
  pergunta de volta. Só ele para o trabalho, clicando em Parar (a regra inteira está logo acima, em "NUNCA PARAR").
- **Uma tarefa de cada vez, até o fim.** Termine a tarefa em andamento (feita, conferida, commitada) antes de seguir para outra. Mensagem,
  foto ou detalhe novo é informação para a tarefa em andamento ou tarefa para depois, nunca motivo de trocar. Só mexa no que foi pedido: um
  personagem que ele disse para deixar parado fica parado; número, tabela ou arquivo de outro personagem não se muda "de passagem".
- **Ele é ansioso e não consegue ficar esperando parado: nunca fique em silêncio.** A cada passo, uma linha curta em português simples dizendo
  o que está acontecendo agora e o que vem depois; ele pode escrever a qualquer hora e deve receber resposta na hora. Nada de números ou
  termos técnicos que ele não pediu: diga o que muda no jogo, em palavras. Horários em 12 horas (7:05 PM).
- **Dizer a verdade do que existe.** Não chame de pronto o que está só num arquivo; diga o que está no jogo, o que está só no disco e o que
  não foi feito. Nunca afirme algo que você não verificou.

## REGRA PERMANENTE: todo prompt de vídeo sai do modelo único
O usuário, 2026-11-26: "eu não aguento mais repetir as mesmas regras de prompt". Qualquer prompt de vídeo, de qualquer personagem, é
montado a partir de `docs/VEO_PROMPTS.md`, "THE ONE TEMPLATE": preencher só os campos < > e copiar o resto palavra por palavra (o
enquadramento, nada aparecendo na tela, a luz do Garam, o áudio), seguindo as regras do movimento logo abaixo dele (só o movimento, nada
atinge o personagem, arqueiro sem flecha, idle ativo e calmo, as durações). Nunca escrever um prompt de cabeça. Regra número 1: nunca
"breathing" / "respirar" em prompt nenhum, nem no movimento nem no áudio (respirar não é ação).

## REGRA PERMANENTE: a mesma luz em todo prompt de vídeo, de todo personagem, sempre
O usuário, 2026-11-26: "eu preciso de um padrão de luz para todos os personagens e todos os prompts ... quantas vezes eu tenho que pedir",
"igual os prompts do Garam". Todo prompt de vídeo (Veo ou outro gerador), de qualquer personagem, leva o parágrafo de luz e fundo do prompt
de conjuração do Garam, palavra por palavra, e nenhuma outra frase sobre luz: está em `docs/VEO_PROMPTS.md`, "THE LIGHT STANDARD". O
parágrafo do movimento descreve só o movimento, nunca a roupa, a arma ou as cores (a imagem de referência leva o design).

## REGRA PERMANENTE: modo de teste = mesmo jogo, só recursos infinitos
Ler antes de tocar em qualquer código do jogo. Vale para todo agente de código (Claude, Codex, Cursor, Copilot, qualquer outro).

Existe **um único sistema**. Não há variação de caminhos entre modo normal e modo de teste. O modo de teste não é um sistema paralelo: é só um valor de recurso. Nada mais, nada menos.

**Proibido no código:**
- Qualquer `if (testMode)` (ou equivalente: `debug`, `dev`, `sandbox`, flag, define, variável de ambiente) que altere fluxo, ordem de execução, regras, validação, fórmula, desenho ou estado.
- Qualquer função, classe, cena/stage, prefab, tabela, mapa de dados ou configuração duplicada com sufixo ou versão `_test`, `_debug`, `_dev` — ou uma cópia própria do modo de teste de algo que o jogo já faz.
- Qualquer atalho que pule etapas: desbloqueio instantâneo, pular requisito, bypass de condição, pular custo.
- Qualquer item, receita, construção, unidade, magia ou mecânica que exista só no teste.
- Qualquer diferença de salvamento, serialização ou formato de dados.

**Permitido — e só isso:**
- Quantidade inicial de recursos elevada ou que não diminui.

O teste joga o jogo real com o estoque cheio. Toda aquisição, custo, requisito e consumo passa pelos mesmos métodos. Se um custo é debitado no modo normal, é debitado no teste também — a diferença é só que o saldo não acaba.

**Implementação correta: um único ponto de origem do valor, nunca um ramo de lógica.**

```
// errado
if (test) { build(); } else { if (canAfford()) { pay(); build(); } }

// certo
resources.grant(TEST_STOCK);   // só no boot, só quantidade
// o resto do jogo não sabe que o modo de teste existe
```

O código do jogo não deve conter "teste"/"test" em nenhuma condicional. A única menção vive no boot, concedendo estoque.

Se encontrar código existente que viole esta regra: não copie o padrão nem acrescente outro ramo. Una as cópias numa função só que o jogo e o teste usam, e avise o usuário.

## REGRA PERMANENTE: o pipeline de sprites que funciona — não mudar
**Os sprites são o aspecto mais importante do jogo.** Todo sprite, de toda unidade, passa pelo mesmo pipeline abaixo, sem exceção e sem atalho,
e o resultado tem que ser **perfeito**: nada menos que perfeito é aceitável (o usuário, 2026-11-21). Parte cortada, cauda/asa/arma que some
ou pisca, quadro tremido, tamanho ou luz diferente entre clipes = não está pronto, não entra no jogo, não vai para commit.
Refazer uma unidade não reaproveita nada da anterior; os arquivos antigos (quadros, mattes, cópias `*-before-*`) são apagados assim que os novos
estão no jogo.

**Antes de qualquer sprite, abrir `docs/SPRITE_STANDARD.md`**: o padrão campo por campo (o do Kael, que o usuário aprova), a luz, as
conferências e o commit. Todo conjunto segue esse arquivo.

Vale para todo agente (Claude Opus/Sonnet/Haiku, Codex, qualquer outro). É o caminho com que todos os sprites bons do jogo foram feitos.
Ninguém troca, "melhora" ou substitui uma ferramenta desta lista sem o usuário pedir com todas as letras.

1. **Matte:** `python -I tools/scripts/sprites/video_matte.py <vídeo> <pasta> <primeiro> <último> --threads 12 --device cpu [--crop x0,y0,x1,y1]`
   (BiRefNet general 1024, ONNX na CPU). Um matte por vez, 12 núcleos, nunca a placa de vídeo. Grava `src-NNNN.png` e `alpha-NNNN.png`.
   **NUNCA `hr_matte.py`** (BiRefNet HR 2048): apaga cabeça de cajado, brilho e luz de magia (Voss, cast, quadro 48, 2026-11-20:
   a antiga mantém o cajado e o brilho, a HR some com os dois). Ela é 8x mais lenta (99 s por quadro contra 12 s).
2. **Spec e luz:** o `cut.json` do conjunto (clipes, quadros, `figurePx` por vídeo) e `match_light.py` para igualar a luz dos vídeos.
   **Onde cada animação começa e termina vem do NOME DO ARQUIVO; se o nome não disser, PERGUNTAR ao usuário** (o usuário, 2026-11-28,
   Birolho Legs: "era casting and fall, assim como já diz o arquivo, por que não usa as instruções?"; "salve no pipeline e métodos de
   sprites para conferir instruções nos nomes dos arquivos ou perguntar sempre onde começa e onde termina"). Antes de qualquer `first`/
   `last`: ler o nome de cada vídeo (BiroCastReactFall = magia, reação, queda; IdleATT = parada e ataque; "Atfive..." = começa aos
   5 s; "CuttheEnd", "ignorebetween2and3"...) e cortar nas partes que ele nomeia, conferindo a fronteira quadro a quadro. Nome sem a
   instrução de uma fronteira = perguntar onde começa e onde termina, nunca adivinhar.
3. **Corte:** `tools/scripts/sprites/video_sprite.py <cut.json>` para Alta (todos os quadros, tamanho do vídeo), `cut-64-media.json` (64 quadros
   a ~610 px) e `cut-36-media.json` (36 a ~610 px): sempre os três.
4. **No jogo:** entradas em `content/sprite-overrides.json`, `apply_sprite_overrides.py` (pelo passo apply dos scripts `build/video-cut/*-after-matte.py`,
   guardando só os conjuntos mudados), cozinha (`Cooker.exe sprites`), prévia.
5. **Progresso na conversa (parte do procedimento, sempre), NUNCA janela:** o usuário, 2026-11-25: "CHEGA DE JANELAS SEM INFORMAÇÃO".
   Nenhuma janela PowerShell/Terminal é aberta na tela dele. O agente roda `build/video-cut/progresso-refazer.ps1 -Once` e cola na conversa
   a tabela (cada etapa com barra, quadros feitos / total, o que roda agora, previsão só com o tempo medido), em todo relato.
6. **Conferir antes de dizer pronto:** para cada clipe, o quadro com arma, cajado, mão e efeito, em tamanho grande, sobre verde forte:
   vídeo | matte | sprite do jogo, lado a lado. O usuário não consegue achar esses momentos no jogo: quem confere é o agente.

## REGRA PERMANENTE: toda animação toca inteira, na sua velocidade — nunca acelerar, espremer ou cortar
O jogo é feito para ser a apresentação mais cinematográfica possível. O usuário, 2026-11-25: "he can take all the time in the world doing
his moves, that is exactly whats wrong with the game everything runs fast or gets cut short"; "Its meant to make for the most cinematic
presentation possible" e os agentes "keep nerfing everything".

Vale para todo agente (Claude Opus/Sonnet/Haiku, Codex, qualquer outro) e para toda unidade, chefe ou não.

**Proibido:**
- Espremer um clipe num tempo menor que o dele (ex.: o abrir do Birolho comprimido em dois hexes), tocar mais rápido que o vídeo, pular
  quadros para "ganhar tempo".
- Deixar a próxima ação, o próximo turno, o idle ou outra pose cortar uma animação antes do fim. Quem espera é o jogo: o turno, a troca de
  golpes e a caminhada só terminam quando a animação terminou.
- Tocar uma animação "às vezes". Se a unidade tem a pose (abrir, fechar, a pose que segue uma habilidade), ela toca sempre.
- Sugerir encurtar um laço, regravar mais curto, ou apresentar o tempo de espera como custo, problema ou ponto negativo.

**Como fazer:** ao ligar uma pose (abrir / fechar, a pose que segue uma habilidade — `"then"` na pose do roster —, conjuração, dano, queda,
morte), somar o tamanho inteiro dela ao tempo que o jogo espera. Código existente que acelera ou corta um clipe: consertar para tocar
inteiro e avisar o usuário. Por dado na pose, nunca por nome de unidade.

**Método definitivo: a cadeia de uma animação até o jogo.** O usuário, 2026-11-25: "we need a definitive method, any step that gets
skipped ruins the whole chain". Uma animação só existe no jogo se TODOS os elos abaixo estão feitos, nesta ordem. Um elo pulado = a
animação não aparece, aparece às vezes ou aparece cortada. Nenhum agente diz "pronto" com um elo faltando; o relato lista os oito, cada
um como feito (com a prova) ou NÃO FEITO, e o que falta vem na primeira linha.

1. **Clipe:** a pose está no `cut.json` do conjunto com o clipe inteiro (o pipeline de sprites acima; Alta, 64 e 36).
2. **Dado:** a entrada da pose em `content/sprite-overrides.json`, com o que a liga às outras (`"then"`: a pose que a segue; `"reversed"`:
   a pose que é outra ao contrário).
3. **Roster:** o passo apply rodou e a pose está em `build/scenes/roster.json` com `pace` não vazio e os mesmos campos do elo 2.
   Prova: abrir o roster e ler a pose.
4. **Cozinha:** `Cooker.exe sprites` rodou depois do apply e o clipe está no `battle.pak`. Prova: o log do jogo sem
   "not drawn: no sprite clip" para essa unidade.
5. **Motor:** o código toca a pose sempre e o jogo espera o tamanho inteiro dela (caminhada: `Walk::hold` / `foldUntil`; habilidade: o
   `x.end` da troca soma o `"then"`). Pose nova de um tipo que o motor ainda não espera = código novo, por dado, antes de dizer pronto.
6. **Build:** `Sandbox.exe` linkado depois da última mudança de código (o jogo fechado para linkar). Prova: a hora do arquivo.
7. **Conferência:** quem confere é o agente, elo por elo, com as provas acima; o que só o usuário pode ver no jogo é dito assim, com a
   unidade e a ação exata para ele testar.
8. **Commit:** o que é do agente, commitado; o que ficou fora, dito com o motivo.

## REGRA PERMANENTE: nunca usar efeitos 2D em magias ou habilidades
O usuário, 2026-11-25: "NUNCA MAIS USAR EFEITOS 2d".

- **Proibido** em magias/habilidades novas ou refeitas: flipbooks 2D (`EffectDraw`, `add("*-flipbook-*")`, `burst("*-flipbook-*")`), discos/setores/adesivos planos 2D no chão, fitas planas 2D de papel ou billboards planos 2D (`quadGeometry()`).
- **Obrigatório:** toda magia ou habilidade nova ou refeita usa apenas malhas 3D reais (`render/vfx/*`: volumes 3D, tubos, toros, esferas, cristais facetados, cones/feixes volumétricos 3D com normais reais) e luzes 3D reais da cena.
- Versões antigas/legadas permanecem preservadas (nunca apagadas), enquanto os padrões dos heróis (`classicLook`) sempre apontam para a versão 3D pura.

## Bosque Morto ground lock
- Keep the approved ground mask `content/ground/bosque-morto-ground-mask-v02.png` and the `bosque-morto-v04` ground mapping unchanged.
- Do not recolor, replace, regenerate, or remap that mask or tile. Preserve the active map version and all non-ground content when making ground-only fixes.
- Change this locked ground only when the user explicitly asks for a different ground.
