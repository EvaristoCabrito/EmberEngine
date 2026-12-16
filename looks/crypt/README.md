# Luz da cripta: looks salvos

Regra do usuário (2026-10-14, a mesma de todo look): cada look fica salvo numa série numerada até ele apagar depois de ver
ao vivo. Uma mudança é um look novo, nunca a edição de um salvo.

Dungeons da superfície com teto furado (criptas, ruínas, catacumbas): a luz do céu da superfície entra pelos furos. Não cria céu
nem relógio: lê o relógio padrão do jogo (o da campanha), onde estão o sol e a lua, a parte iluminada da lua e o clima atual.
Os arquivos e shaders do céu da superfície não são tocados.

- Ver ao vivo: um mapa da lista "maps" de `content/crypt/crypt-NNN.json`; Choices > "Luz da cripta" (OFF = o mapa como era
  antes do look). Nesses mapas o Choices > "Hora" fica liberado para olhar qualquer hora ("do jogo" = o relógio do jogo).
- Cada look: `shaders/cryptNNN.hlsl`, seus valores em `content/crypt/crypt-NNN.json`, o código que junta hora, lua, clima e
  qualidade em `engine/render/CryptLight.h`.
- Os furos de cada mapa ficam em "maps" do JSON: hexágono sob o furo, raio e tipo (oculo, desabamento, rachadura, grade, fresta).

| Look | O que é | Veredito |
|---|---|---|
| 001 | 2026-12-09. Mapas: Mausoléu e Cripta do Cemitério dos Esquecidos. (1) Os pontos claros pintados no fundo e no teto do cenário (o óculo, o feixe pintado, a pedra que ele ilumina) recebem a cor e a força da hora: branca ao meio-dia (a pintura como foi pintada), rosada no amanhecer, dourada no entardecer, azul-prateada pela lua conforme a fase, quase escuro sem lua; velas pintadas ficam como são. (2) Cada furo do mapa: mancha de luz no chão por luzes que seguem o ângulo real do sol / da lua (andam e mudam de forma pelo dia), a luz difusa do céu reta pelo furo, feixe no ar com estrias, poeira só dentro do feixe, luz indireta fraca rebatida do chão. (3) Clima: nuvem que passa enfraquece o feixe e ele volta aos poucos, céu fechado = feixes fracos e cinzentos, relâmpago acende todos os furos, chuva e neve em colunas sob os furos, vento enche os feixes de poeira. Qualidade (Opções > Gráficos): Alta tudo; Média feixes simples, menos poeira, sem luz indireta nem chuva / neve; Leve só as manchas no chão e os pontos pintados. | não visto no jogo por ele |

Fora do 001 (ainda não existe): chão molhado que reflete sob os furos, pingos nas bordas, montes de neve acumulada, neblina
entrando e se espalhando pelo chão, folhas caindo com o vento, o céu (estrelas, lua, nuvens) visto de baixo pelos furos grandes,
barras da grade recortando a mancha do chão (hoje a grade são três frestas), sombra das peças dentro do feixe, o chão pintado
abaixo da linha do piso (só o cenário acima dela segue a hora), e velas / tochas próprias do look (o mapa já tem as dele).
"Escuridão das sombras" (`shadows.fill`) age na luz de preenchimento da sala; numa sala com as sondas de luz ligadas quem manda
são as chamas, e o valor não muda nada.

## 002 — luz de verdade pelo furo do teto (2026-12-10)

O usuário viu a 001 no jogo (print de 2026-12-10): feixe feito só de pontinhos em esteira, chão sem mancha, feixe nascendo no ar.
Especificação nova dele: primeiro a luz existe; o feixe e a poeira são consequência. Um registro por furo; nada posicionado à mão.

- Arquivo: `content/crypt/crypt-002.json` (bloco `roof` + `maps` = o perfil do teto). Código: `engine/render/CryptRoof.h`,
  `MapStage…v01.h` (`cryptRoofOn`, `cryptSlab`), `Renderer::CryptLight::roofSun`, `kLayerRoofSun` (scene.hlsli, terrain.hlsl).
- Como funciona: a luz direcional do quadro vira a luz real (sol enquanto está no céu, senão a lua; relógio padrão do jogo), na cor
  e no nível da hora e do clima, mostrada com força fixa (`roof.strength`). Uma laje só de sombra no teto (`roof.ceilingHeight`
  acima do piso), com os furos recortados, deixa essa luz passar só pelos furos: a mancha no chão tem o formato do furo e as
  unidades e objetos fazem a sombra normal dentro dela. Os lados do tabuleiro também recebem a sombra da laje.
- Da 001 a 002 mantém só os pontos claros pintados seguindo a hora (CSPaint). Não usa as luzes, o feixe nem a poeira da 001.
- A névoa do mapa (fog bank) continua sem luz, como era antes do visual.
- Escolhas > "Luz da cripta" > OFF / 001 / 002 (entra em 002). Linha de comando `--crypt-light 0|1|2`.

Etapas (cada uma mostrada a ele antes da próxima):
- (a) um furo por mapa, luz e mancha no chão, sem feixe e sem partículas — ESCRITA 2026-12-10, esperando compilar; não vista no jogo.
  Mausoléu: óculo no hex (26,16) raio 1,8. Cripta: desabamento no hex (28,17) raio 1,7. Posições escolhidas por mim.
- (b) o feixe (névoa volumétrica: `roof.shaft` > 0 liga o sol na Atmosfera v1) — não feito. Atenção: o ar ACIMA da laje fica
  iluminado; resolver antes de ligar.
- (c) poeira iluminada só dentro do feixe — não feito.
- (d) vários furos do perfil + ciclo dia/noite — o ciclo já vale desde a (a); faltam os outros furos.
- Acabamento (item 10 da especificação): tirar ou reduzir a faixa de névoa plana (fog look 009, é a névoa de guerra do mapa) — não feito.

### 002 refeita na mesma madrugada (2026-12-10, ele viu a etapa (a) e recusou)

Palavras dele: "pintar o fundo mais escuro ou mais claro não é luz", as luzes "precisavam reagir com o cenário e iluminar, não
apenas existir"; "pode escurecer, mas a LUZ PRECISA EXISTIR DE VERDADE"; "não ser um monte de partículas gordas toscas", "é para
ser LUZ, não gelatinas flutuantes"; "saírem do nada ao invés de analisar as janelas como prometeu".

O que a 002 é agora (ainda nunca vista por ele; a etapa (a) antiga não existe mais):
- A luz sai da JANELA PINTADA do cenário. `maps.<mapa>.sources` guarda, por pintura, onde a janela está na imagem (u, v medidos
  na própria imagem): Mausoléu, `cemiterio-cripta1-v02.jpg`, óculo em (0,505; 0,585) = 37° acima do horizonte; Cripta,
  `cemiterio-cripta2-v02.jpg`, desabamento em (0,51; 0,695) = 27°. A direção sai do encaixe da pintura (backdrop-fit.json: centro
  fixo no mundo, span, linhas), então o feixe aponta exatamente para a janela pintada. Pintura sem `sources`: sol / lua reais.
- Luz de verdade: é a luz direcional do jogo (com mapa de sombra) vindo dessa direção, passando pela laje só de sombra com o furo
  recortado; a laje é deslocada para a mancha cair no hexágono do furo. Chão, peças 3D e unidades dentro da mancha ficam
  iluminados e fazem sombra; fora dela continua o escuro do mapa. Um card dentro da mancha recebe a luz mesmo de costas para a
  janela (`sprites.hlsl`, 1 linha, só com `kLayerRoofSun`). O chão iluminado devolve um pouco de luz em volta (`bounce`).
- A camada de sombras fica ligada nesses mapas com a 002 mesmo se o jogador desligou "sombras": sem ela a laje não segura nada.
- Feixe: `crypt001.hlsl CSAir` com poeira 0, chuva / neve 0: um volume liso da mancha até `roof.beamHeight` na direção da janela,
  sumindo aos poucos no topo (`beam.topFade`). Nenhuma partícula.
- Hora: cor e força seguem o relógio padrão, mas nunca abaixo de `roof.keyFloor` (0,2 do meio-dia): escurece, não apaga. Os
  pontos claros pintados ainda acompanham a hora (ele: "pode escurecer") com o mesmo piso.
- Furos: Mausoléu óculo hex (26,16) raio 5; Cripta desabamento hex (28,17) raio 4 (posições e raios escolhidos por mim).
- Falta: ver no jogo e ajustar `roof.strength` 16, `roof.keyFloor` 0,2, `beam.air` 0,035, raios; o feixe ainda não leva a sombra das unidades; mais
  furos; a faixa de névoa plana (fog look 009).

## 003 (2026-12-10 à tarde): todos os furos pintados + a luz espalha em volta

Ele viu a 002 refeita no jogo (Cripta, 11:27 do relógio, céu fechado: luz no piso de 0,20 do meio-dia) e disse: "como assim o teto
é todo furado e só tem uma única luz ???" e "essa merda dessa luz não tem raio, é só onde bate e acabou ?". A 002 fica guardada
como ele viu; a 003 é a 002 mais duas coisas (`content/crypt/crypt-003.json`, Choices > Luz da cripta > 003, `--crypt-light 3`):

- UM REGISTRO POR FURO PINTADO. Medidos na imagem da Cripta (`cemiterio-cripta2-v02.jpg`, 1008x1792): desabamento (0,51; 0,695),
  óculo do centro (0,500; 0,621), óculos ao lado (0,350; 0,641) e (0,657; 0,641), óculos das pontas (0,175; 0,598) e
  (0,825; 0,598). O Mausoléu (`cemiterio-cripta1-v02.jpg`) só tem o óculo gradeado (0,505; 0,585): lá continua uma luz.
  O primeiro furo diz o hexágono onde a luz cai (Cripta 28,17); os outros caem onde a abóbada pintada os põe: hexágono do
  primeiro + `roof.vaultHeight` (36) x a diferença entre as direções dos dois furos (`MapStage cryptPlacement`). A luz de verdade
  continua uma só direcional (a do desabamento) passando pela laje, agora com 6 furos: 6 manchas com sombra. Cada feixe sobe da
  sua mancha para o SEU furo pintado (`crypt001.hlsl`: um raio por furo, `p[9].y`).
- A LUZ ESPALHA (`spill`): sobre cada mancha, uma luz alta virada para baixo em lóbulo largo ilumina o chão, as peças e as
  unidades EM VOLTA da mancha, sumindo com a distância. `share` 0,3 = a luz no chão na borda da mancha é 30% da luz da mancha;
  `height` 3 x o raio do furo; `reach` 2,2 x essa altura. Fica alta, onde o ar do mapa é ralo, para não virar bola de luz no ar.
- A laje agora é montada por desenho de furos (um por look / mapa / posição das manchas) quando a posição é conhecida; a luz só
  entra depois que a laje certa está no lugar (nunca um quadro com a sala inteira clara).
- Quem estava na 002 (a mais nova) entra na 003 sozinho (`cryptNewest` nas Choices); OFF, 001 e a 002 escolhida de novo ficam.
- Valores chutados até eu ver no jogo: `vaultHeight` 36, raios dos óculos 2,6 a 3,4, `spill` 0,3 / 3 / 2,2.
- Falta: as 6 manchas têm a mesma força (a laje não dosa por furo); o feixe não leva a sombra das unidades; a faixa de névoa plana.
