# O que mudou na CPU desde a Isolde V1 (25/10) — só leitura de código, nada rodado

## O matte (video_matte.py)
A conta é a mesma desde 25/10: quadro → 1024 x 1024 bicúbico → BiRefNet general (o mesmo arquivo de 14/09) → sigmoide → volta ao
tamanho. Só uma mudança na imagem: **01/12, o recorte da figura (autocrop)** — o modelo passou a ver só a caixa da figura + margem,
em vez do quadro inteiro.

## O cortador (video_sprite.py): 474 linhas em 25/10, 2.085 hoje
### Ligado sempre, sem nada na ficha
1. **ensure_new_matte (10/12)** — o mais grave: todo clipe cuja pasta de matte não foi feita pelo MatAnyone 2 / VideoMaMa é
   **mateado de novo na placa antes do corte**; o alpha da CPU fica de lado como alpha-birefnet-NNNN.png e o corte usa o da placa.
   Só não acontece com MATTE_TEK=birefnet. Ou seja: desde 10/12, cortar um clipe da CPU joga fora o matte da CPU.
2. **soften_edges (28/11)** — em toda cena de magia cujo efeito encosta na borda do quadro, o efeito some aos poucos perto da borda.
3. **_wall_lock (11/12)** — trava: matte que cobre mais de 60 % do quadro ou três cantos não é cortado (proteção, não mexe na imagem).

### Só quando a ficha pede (cada clipe pode ter herdado da ficha antiga)
Borda: edgeKey, edgeDefringe, edgeFromFigure, edgeSoften, rimCut, wallCut, strandKey, hairMatte, hairMatch, flatHair, solidBody,
staffRows, wallLines. Cor/luz: light, lightKey, flatLight, postReduceLight, postOutputLight, preserveSourceColor, keepEffectColour,
normalMap. Movimento: cameraZoom, depthWalk, sizeAtSeams, seamlessProcedure, inPlace, frameZeroOut e outros de laço.

## Para a CPU voltar a ser a de 25/10
- matte: o de 25/10 (quadro inteiro) ou o de 07/12 (com recorte) — você escolhe;
- corte: MATTE_TEK=birefnet sempre (senão o ensure_new_matte troca o matte pelo da placa) e a ficha sem nenhuma das opções acima.
