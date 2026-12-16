# Farmlands — placas das lojas e fileira de horta (handout para o artista, 2026-12-13)

O que falta na Farmlands (as duas partes, `farmlands` e `farmlands-north`), nas palavras do usuário:
- "todas as casas são iguais, não tem uma indicação de qual é loja": falta uma placa em cada loja.
- "isso não são hortaliças"; "não misturar coisa que não é de horta na horta"; "tudo flutuando e fora do local de plantação": a peça
  de fileira de horta de hoje (`ember-farmfields-vegetable-row-solid`) tem folhas compridas que não são hortaliça no meio dos repolhos,
  e as plantas flutuam fora da faixa de terra.

Regras de sempre: só os personagens são 2D; toda peça é malha 3D de verdade, com textura fotográfica (nunca foto em pé, nunca cartão).

## Como entregar

Um desenho por peça: o objeto inteiro, nítido, visto de três quartos, fundo transparente (opção de saída do gerador). Salvar em
`content/models/textures/` com o nome da tabela. Vira malha pelo TripoSR (`content/models/README.md`), como as outras peças da
Farmlands (`tools/scripts/models/build_farmlands_triposr.py`).

| Peça | Arquivo | Altura no jogo | Onde fica |
|---|---|---|---|
| Placa da Ferraria de Duarte | `farmfields-placa-ferraria-v01.png` | 2,6 m | ao lado da porta da ferraria (Farmlands Norte) |
| Placa da Botica de Lia | `farmfields-placa-botica-v01.png` | 2,6 m | ao lado da porta da botica (Farmlands Norte) |
| Placa do Armazém | `farmfields-placa-armazem-v01.png` | 2,6 m | ao lado da porta do armazém (Farmlands Norte) |
| Placa da Pousada | `farmfields-placa-pousada-v01.png` | 2,6 m | ao lado da porta da pousada (Farmlands) |
| Placa da Taverna | `farmfields-placa-taverna-v01.png` | 2,6 m | ao lado da porta da taverna (Farmlands) |
| Fileira de horta (troca a de hoje) | `farmfields-vegetable-row-v02.png` | 0,55 m | os canteiros das hortas, 3 hexágonos de comprido |
| Porteira aberta (troca a de 12-11) | `farmfields-porteira-v02.png` | 1,4 m | no vão de entrada de cada campo de trigo cercado, 3 hexágonos de largura |

A porteira de 12-11 (`farmfields-porteira-v01.png`) tem uma franja vermelha e amarela em volta de toda a madeira (um fundo mal
tirado), e a malha que o TripoSR fez dela ficou borrada e sem as dobradiças. E não tem o desenho da cerca. A nova é **o mesmo desenho
da cerca** (`content/models/textures/farmfields-fence-side-v01.png`): dois mourões quadrados serrados, madeira cinza gasta, e o
folhão feito das mesmas três tábuas retas da cerca, pregadas com os mesmos cravos de ferro, mais uma tábua em diagonal. Desenhada
**aberta**, girada para dentro do campo, para o vão continuar passável.

As cinco placas são do mesmo jeito: um poste de madeira com um braço de ferro, e a tábua pendurada nele por duas correntes curtas.
Cada loja se reconhece pelo símbolo entalhado e pintado na tábua (sem letras: letras saem tortas no gerador):
ferraria = bigorna e martelo; botica = almofariz com pilão e um frasco; armazém = saco de grãos e balança; pousada = uma cama; taverna
= uma caneca de cerveja. A casa dos moradores não é loja e fica sem placa.

A fileira de horta é uma faixa de terra lavrada com uma linha só de hortaliças (repolhos e alfaces), cada planta com a base enterrada
na terra da faixa, nada fora dela e nenhuma folha comprida de outra planta.

## Prompts

Cada bloco é completo: copiar um e colar no gerador. As placas vão sobre verde puro para recortar; a horta, que é verde, sobre magenta.

### Placa da Ferraria de Duarte

```
A photograph of a physical scale model of a village smithy's hanging sign, built at 1:35 in carved wood and forged iron: a squared oak post standing upright, a hand-forged iron bracket reaching out from its top, and a rectangular oak signboard hanging beneath the bracket on two short chains, the board carved in shallow relief with an anvil and a smith's hammer laid across it, the relief picked out in worn black and rust-red paint. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the post's vertical edges read almost parallel, aperture f/16 with the frame focus-stacked so the post, the bracket and the board all stay sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The sign has hung outside a working forge for years: soot darkening the board's upper edge, the paint flaked back to bare grain along the carved lines, the bracket's scrollwork bent slightly by a cart once, the post's foot greyed and split where rain sat against it. Every surface carries real material behaviour at close range: open oak grain with raised fibres, tool marks left in the relief, rust bloom with a visible crystalline texture on the chains and bracket, paint lifting in small curled flakes, a faint film of forge dust in the carving's hollows. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat chroma green #00FF00, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Placa da Botica de Lia

```
A photograph of a physical scale model of a village apothecary's hanging sign, built at 1:35 in carved wood and forged iron: a squared oak post standing upright, a hand-forged iron bracket reaching out from its top, and a rectangular oak signboard hanging beneath the bracket on two short chains, the board carved in shallow relief with a mortar and pestle beside a small stoppered bottle, the relief picked out in worn deep green and bone-white paint. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the post's vertical edges read almost parallel, aperture f/16 with the frame focus-stacked so the post, the bracket and the board all stay sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The sign has hung outside a herbalist's door for years: the paint faded paler on the side the sun reaches, a dried sprig of herbs tied to the bracket with twine, the chains worn bright where they rub the rings, the post's foot greyed and split where rain sat against it. Every surface carries real material behaviour at close range: open oak grain with raised fibres, tool marks left in the relief, rust bloom with a visible crystalline texture on the chains and bracket, paint lifting in small curled flakes, fine dust settled in the carving's hollows. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat magenta #FF00FF, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Placa do Armazém

```
A photograph of a physical scale model of a village general store's hanging sign, built at 1:35 in carved wood and forged iron: a squared oak post standing upright, a hand-forged iron bracket reaching out from its top, and a rectangular oak signboard hanging beneath the bracket on two short chains, the board carved in shallow relief with a tied sack of grain standing beside a pair of hanging balance scales, the relief picked out in worn ochre and dark brown paint. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the post's vertical edges read almost parallel, aperture f/16 with the frame focus-stacked so the post, the bracket and the board all stay sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The sign has hung outside a busy store for years: the board's lower corner chipped by passing loads, the paint rubbed thin where hands have steadied it, the chains worn bright where they rub the rings, the post's foot greyed and split where rain sat against it. Every surface carries real material behaviour at close range: open oak grain with raised fibres, tool marks left in the relief, rust bloom with a visible crystalline texture on the chains and bracket, paint lifting in small curled flakes, chaff and fine dust caught in the carving's hollows. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat chroma green #00FF00, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Placa da Pousada

```
A photograph of a physical scale model of a village inn's hanging sign, built at 1:35 in carved wood and forged iron: a squared oak post standing upright, a hand-forged iron bracket reaching out from its top with a small unlit iron lantern hooked at its tip, and a rectangular oak signboard hanging beneath the bracket on two short chains, the board carved in shallow relief with a simple wooden bed with a folded blanket, the relief picked out in worn deep blue and cream paint. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the post's vertical edges read almost parallel, aperture f/16 with the frame focus-stacked so the post, the bracket, the lantern and the board all stay sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The sign has welcomed travellers for years: the paint faded unevenly, wax and soot marks under the lantern, the chains worn bright where they rub the rings, the post's foot greyed and split where rain sat against it. Every surface carries real material behaviour at close range: open oak grain with raised fibres, tool marks left in the relief, rust bloom with a visible crystalline texture on the chains, bracket and lantern, paint lifting in small curled flakes, fine dust settled in the carving's hollows. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat chroma green #00FF00, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Placa da Taverna

```
A photograph of a physical scale model of a village tavern's hanging sign, built at 1:35 in carved wood and forged iron: a squared oak post standing upright, a hand-forged iron bracket reaching out from its top, and a rectangular oak signboard hanging beneath the bracket on two short chains, the board carved in shallow relief with a tall wooden tankard brimming with foam, the relief picked out in worn amber and dark red paint. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the post's vertical edges read almost parallel, aperture f/16 with the frame focus-stacked so the post, the bracket and the board all stay sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The sign has hung outside a tavern door for years: dark rings and stains on the board's lower edge, the paint rubbed thin and repainted once in a slightly different shade, the chains worn bright where they rub the rings, the post's foot greyed and split where rain sat against it. Every surface carries real material behaviour at close range: open oak grain with raised fibres, tool marks left in the relief, rust bloom with a visible crystalline texture on the chains and bracket, paint lifting in small curled flakes, grime gathered in the carving's hollows. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat chroma green #00FF00, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Fileira de horta (troca a de hoje)

```
A photograph of a physical scale model of a single straight row of a kitchen garden, built at 1:35 in real soil and preserved plants: a long narrow raised strip of freshly hoed dark brown earth, three times as long as it is wide, and down its centre one even line of vegetables only, round green cabbages alternating with loose-leaf lettuces, every plant set firmly into the strip with its base buried in the soil and its outer leaves resting on the earth around it, the whole row sitting inside the strip from end to end. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, the long focal length compressing the perspective until the near and far ends of the row sit at nearly the same scale, aperture f/16 with the frame focus-stacked so every plant stays sharp, lit by a large diffused softbox from the upper left standing in for an overcast evening sky. The row is tended by hand every day: the soil freshly turned and crumbly along the plants, small clods and a few pebbles at the strip's edges, the outer cabbage leaves slightly ragged where insects have been at them, a little earth splashed onto the lowest leaves by rain. Every surface carries real material behaviour at close range: the soil's loose granular texture with individual crumbs readable at the edges, damp darker patches around each stem, the waxy bloom on the cabbage leaves with their pale veins, the lettuces' thin frilled edges catching the light, fine root hairs where the earth has fallen away. Natural sensor grain, faint chromatic aberration toward the frame edges, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of a real object standing in real light. The piece stands on a seamless evenly lit studio sweep of flat magenta #FF00FF, the sweep a single even tone across its entire area, the silhouette reading as a clean hard edge against it, all shadows falling inside the object's own form.
```

### Porteira aberta (mesmo desenho da cerca)

```
A photograph of a physical scale model of a farm field gate standing open, built at 1:35 in real weathered wood and iron, matching a plain three-rail field fence: two square sawn posts of grey weathered timber with flat-cut tops, and between them a gate leaf made of three flat straight grey boards running horizontally, evenly spaced, each board fixed to the leaf's two square uprights with two round-headed iron nails, one flat board running diagonally from the lower hinge corner to the upper latch corner. The leaf hangs on two plain flat iron strap hinges from the left post and is swung open ninety degrees toward the camera; a simple iron drop latch sits on the right post. Photographed with a 200mm telephoto lens on a full-frame sensor from an elevated three-quarter position, aperture f/16, focus-stacked, lit by a large diffused softbox from the upper left. The wood is silver-grey and dry, with open grain, long checking cracks down the posts, a few dark knots in the boards; the nails and hinges carry dull brown rust. Raw file neutral grade, natural sensor grain. The piece stands on a seamless evenly lit studio sweep of flat chroma green #00FF00, a single even tone, the silhouette a clean hard edge against it, all shadows falling inside the object's own form.
```

## Depois que chegarem (meu trabalho, não do artista)

- Cada placa entra no mapa ao lado da porta da loja dela, nas duas partes da Farmlands.
- A fileira de horta nova troca a de hoje em todos os canteiros.
- A porteira entra no vão de entrada de cada campo cercado (o vão já está aberto nas duas partes da Farmlands).
