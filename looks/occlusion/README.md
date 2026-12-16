# Oclusão da câmera (looks/occlusion)

O que acontece quando uma parede, coluna, árvore ou objeto alto do mapa fica entre a câmera e uma unidade.
Pedido do usuário de 2026-12-10 (especificação colada no chat), entregue em etapas, cada uma mostrada a ele.

| Look | Onde | O que é |
|---|---|---|
| Antiga | código (updateCutaway, updateOccluders) | parede da frente cai de uma vez para um toco de 0,9; árvore / objeto alto na linha da mira some inteiro (fica só a sombra); tudo pela mira da câmera, nunca pela unidade |
| 001 | content/occlusion/occlusion-001.json, engine/render/OcclusionHoles.h, shaders/scene.hlsli `holeCut` | a peça continua opaca e ganha um furo redondo em dither (Bayer 4x4, sem alpha); só corta o que está mais perto da câmera que o ponto vigiado; a passada de sombra não vê o furo |

Escolhas > "Oclusão da câmera" > "Antiga" devolve o comportamento antigo. Linha de comando: `--occlusion 0|1`.

## Etapas do 001

- (a) dither com um furo fixo no centro da tela — ESCRITO 2026-12-10, esperando compilar; não visto no jogo.
- (b) furo seguindo a unidade selecionada — não feito.
- (c) transição suave (0,25 s) + histerese (fecha só depois de 0,5 s sem cobrir) — não feito.
- (d) várias unidades (selecionada, as do jogador, hex sob o cursor) — não feito. A lista já aceita 16 furos por quadro.
- (e) contorno da unidade coberta, na cor da facção — não feito.

## Quem leva furo

- Peças de arquitetura (paredes, portas, portais) e objetos do mapa com pelo menos `occluder.minHeight` de altura (árvores, colunas, objetos altos).
- Nunca: chão, unidades, efeitos, telhados (são só sombra).
- Com o 001 ligado nenhuma parede cai e nenhuma árvore some por estar na linha da mira. Continua saindo da imagem só a árvore
  em cuja copa a lente está dentro (isso é a câmera dentro do objeto, não uma unidade coberta).

## Fora do 001 por enquanto

- Cartões 2D de decoração (sprites.hlsl) não levam furo.
- O cone antigo de `ditherOccluded` (scene.hlsli, setCameraFocus) continua no código, desligado como já estava.
