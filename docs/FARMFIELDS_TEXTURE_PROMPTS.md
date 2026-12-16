# Farmlands — texturas da plantação de trigo em 3D

O usuário, 2026-12-10: "CRIAR PLANTAÇÃO DE TRIGO EM 3D, GERAR OS PROMPTS DAS TEXTURAS COMO VOCÊ PRECISA".

## Como o trigo 3D é feito

O campo de trigo é um bloco 3D de 7 hexes de largura por 5 fileiras de hex (um retângulo de plantação, uma peça só). Dentro dele,
o trigo fica em pé em linhas de plantio: cada linha é a FOTO de uma fileira de trigo vista de lado, recortada (o fundo some), em pé e
cruzada com outras, e no chão do bloco vai a foto do trigal visto de cima que já existe
(`content/models/textures/farmlands-wheat-v01.jpg`). Nada é modelado à mão: tudo o que se vê é fotografia. O pasto é feito do mesmo
jeito, em tufos, com a faixa de capim.

O mapa novo (`tools/scripts/maps/make_farmlands_farm.py`, 144 x 104, casas espalhadas) usa 100 blocos de trigo em sete campos e o
pasto no resto da terra; ele só é gravado quando esses blocos existirem.

Então o que falta é só a fileira vista de lado. Duas imagens diferentes dela (para o campo não repetir a mesma fileira o tempo todo)
e, para o pasto não ficar com o chão pelado, uma faixa de capim vista de lado.

## Onde salvar

O usuário, 2026-12-10, das duas primeiras imagens sobre fundo magenta (o recorte deixou franja rosa nas espigas e entre os caules):
"esse magenta não dá, esquece, eu vou fazer no GPT, só ele manja do true alpha". Então as imagens vêm já em PNG com fundo
transparente de verdade (saída do gerador), e nenhum recorte por cor é feito aqui.

| Imagem | Arquivo (PNG com alfa) | Formato |
|---|---|---|
| Fileira de trigo, lado, 1 | `content/models/textures/farmfields-wheat-side-v01.png` | deitado, a maior resolução que o gerador der |
| Fileira de trigo, lado, 2 (opcional) | `content/models/textures/farmfields-wheat-side-v02.png` | o mesmo prompt, outra geração |
| Faixa de capim de pasto, lado | `content/models/textures/farmfields-grass-side-v01.png` | deitado |
| Faixa de capim alto, lado | `content/models/textures/farmfields-tallgrass-side-v01.png` | deitado |

Também serve deixar em `C:\EmberFiles` com qualquer nome: eu copio para lá com o nome certo.

Depois das imagens: eu monto os blocos (`tools/scripts/models/create_farmfields_kit_v01.py`), mostro um render, registro no catálogo
(`register_farmfields_kit_v01.py`), gravo o mapa (`tools/scripts/maps/make_farmlands_farm.py`), e tudo aparece no jogo depois do seu
Cook.

## Prompt 1 — fileira de trigo maduro, vista de lado (gerar duas vezes: v01 e v02)

```
A photograph of one single dense planting row of ripe bread wheat, cut from a field and stood upright in a photo studio, seen exactly square-on from the side at the height of the middle of the stalks. The row runs across the entire width of the frame as one continuous hedge of wheat and carries on past both the left edge and the right edge, with the same density of stalks at the far left as at the far right, so the picture can repeat side by side. The base of every stalk rests exactly on the bottom edge of the frame, the stalks rise straight and nearly parallel, and the ears end at about four fifths of the frame height, leaving a clear band of backdrop above the tallest awns. Photographed with a 200mm telephoto lens on a full-frame sensor from far back, the long focal length flattening the row until every stalk stands at the same scale from left to right, aperture f/16 with the frame focus-stacked so each stalk, leaf and awn stays sharp from the soil line to the tip. Lit by two very large diffused softboxes, one on each side of the camera, giving a flat even daylight-balanced light with the same brightness from the left end of the row to the right end and from the base to the ears, each stalk carrying only its own soft form shading. The wheat is fully ripe and dry at harvest time: straw-gold stalks a little paler toward the base, long flat leaves dried to pale tan and hanging folded along the stalks, heavy bearded ears nodding slightly under their own weight, each ear built of rows of plump golden grains with long fine awns fanning out, a few ears bent lower than their neighbours, a few broken stalks leaning across the others, stalks standing at slightly different heights so the top line of the row is uneven and natural. At close range every surface shows real material: the fine lengthwise ribbing of each straw, the dull waxy bloom on the stems, the papery translucent edges of the dried leaves, the knuckled nodes along the stalks, individual grains with their crease, hair-thin awns with tiny barbs, a light film of pale field dust on the lower leaves. Natural sensor grain, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of real cut wheat standing in real light. The row stands against a seamless evenly lit studio sweep of flat mid-grey, the sweep a single even tone across its entire area and visible as clean even grey through every gap between the stalks and between the awns, every stalk and every awn reading as a crisp hard edge against it, all shadows falling inside the wheat's own form.
```

## Prompt 2 — faixa de capim de pasto, vista de lado

```
A photograph of one long strip of living pasture turf, cut from a meadow and stood in a photo studio, seen exactly square-on from the side at the height of the middle of the grass blades. The strip of grass runs across the entire width of the frame as one continuous ragged fringe and carries on past both the left edge and the right edge, with the same density of blades at the far left as at the far right, so the picture can repeat side by side. The base of every tuft rests exactly on the bottom edge of the frame and the tallest blades and seed heads end at about three quarters of the frame height, leaving a clear band of backdrop above them. Photographed with a 200mm telephoto lens on a full-frame sensor from far back, the long focal length flattening the strip until every tuft stands at the same scale from left to right, aperture f/16 with the frame focus-stacked so each blade stays sharp from the base to the tip. Lit by two very large diffused softboxes, one on each side of the camera, giving a flat even daylight-balanced light with the same brightness from the left end of the strip to the right end, each blade carrying only its own soft form shading. The grass is ungrazed late-summer pasture: dense clumps of meadow fescue and ryegrass in a deep natural green fading to straw-yellow at the tips, blades of many lengths arching outward from each clump, a scatter of taller thin stems carrying feathery pale seed heads, a few broad plantain leaves and clover leaves low in the fringe, some dry tan blades from last season caught among the green ones, the top line of the strip uneven and natural with tufts of different heights. At close range every surface shows real material: the lengthwise veins of each blade, the fold along its midrib, blade tips frayed and dried, the fine hairs of the seed heads, a little pale dust on the lowest leaves. Natural sensor grain, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of real cut turf standing in real light. The strip stands against a seamless evenly lit studio sweep of flat mid-grey, the sweep a single even tone across its entire area and visible as clean even grey through every gap between the blades, every blade and every seed head reading as a crisp hard edge against it, all shadows falling inside the grass's own form.
```

## Prompt 3 — faixa de capim alto, vista de lado

O usuário, 2026-12-10: "want to make some tall grass too with textures?". O capim alto (até a cintura) vai nos dois morros e na
faixa da borda do tabuleiro, em tufos, do mesmo jeito que o pasto.

```
A photograph of one long strip of wild tall meadow grass, cut from the uncut margin of a hay field and stood upright in a photo studio, seen exactly square-on from the side at the height of the middle of the stems. The strip of grass runs across the entire width of the frame as one continuous dense stand and carries on past both the left edge and the right edge, with the same density of stems at the far left as at the far right, so the picture can repeat side by side. The base of every clump rests exactly on the bottom edge of the frame and the tallest seed heads end at about four fifths of the frame height, leaving a clear band of backdrop above them. Photographed with a 200mm telephoto lens on a full-frame sensor from far back, the long focal length flattening the strip until every stem stands at the same scale from left to right, aperture f/16 with the frame focus-stacked so each blade, stem and seed head stays sharp from the base to the tip. Lit by two very large diffused softboxes, one on each side of the camera, giving a flat even daylight-balanced light with the same brightness from the left end of the strip to the right end and from the base to the seed heads, each stem carrying only its own soft form shading. The grass is waist-high late-summer hay grass gone to seed: thick clumps of long narrow blades at the base in a deep green drying to straw-gold toward their tips, tall thin wiry stems rising well above the blades, each stem ending in a feathery plume or a slender spike of pale tan seed, the plumes nodding in different directions, some stems bent and leaning across their neighbours, a few broken ones hanging, a scatter of fully dry bleached stems from last season standing among the living ones, the top line of the strip ragged and natural with stems of many heights. At close range every surface shows real material: the lengthwise veins and the folded midrib of each blade, blade edges frayed and dried to a papery tan, the jointed nodes along the stems, the individual husks and fine hairs of the seed heads, a light film of pale field dust on the lower blades. Natural sensor grain, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of real cut grass standing in real light. The strip stands against a seamless evenly lit studio sweep of flat mid-grey, the sweep a single even tone across its entire area and visible as clean even grey through every gap between the blades and between the seed heads, every blade, stem and plume reading as a crisp hard edge against it, all shadows falling inside the grass's own form.
```

## Prompt 4 — fileira de horta, vista de lado

A planta v5 do artista (2026-12-10) tem 17 canteiros de horta junto às casas. Não existe peça de hortaliça: por enquanto os
canteiros são terra lavrada com fileiras verdes da foto do capim. Com esta foto (`farmfields-vegetable-side-v01.png`) eles passam
a ter hortaliça de verdade.

```
A photograph of one single planting row of mature leafy vegetables, lifted from a kitchen garden with their soil and stood in a photo studio, seen exactly square-on from the side at the height of the middle of the plants. The row runs across the entire width of the frame as one continuous line of plants, continuing past the left edge and past the right edge at the same density, so the picture repeats side by side as one endless row. The plants are a farmhouse mix grown close together: round green cabbages with broad veined outer leaves folded open, tall dark kale with crinkled leaves, feathery carrot tops, and the upright blue-green blades of leeks and onions, each plant a little different in height, the tallest reaching two thirds of the way up the frame, the space above them empty. The base of every plant sits on the bottom edge of the frame, the lowest leaves touching it. Photographed with a 200mm telephoto lens on a full-frame sensor, the long focal length flattening the row until every plant sits at the same scale, aperture f/16 with the frame focus-stacked so every leaf edge and vein stays sharp, lit by a large diffused softbox from the front and above standing in for flat overcast daylight, the light even from the left edge to the right edge, all shadows falling inside the plants' own leaves. Every surface carries real material behaviour at close range: the waxy bloom on the cabbage leaves, insect-nibbled holes and torn leaf edges, a few yellowed outer leaves lying low, pale midribs catching the light, fine soil dust on the lowest leaves, clear open air visible between the separate plants and between the leek blades. Natural sensor grain, true-to-life colour response, gentle highlight rolloff, raw file neutral grade, the frame reading as a photograph of real plants standing in real light. The row stands against a seamless evenly lit studio sweep of flat mid-grey, the sweep a single even tone across its entire area, every leaf edge reading as a clean hard edge against it.
```

## Ajustes do gerador

- Imagem deitada, a maior resolução disponível, fundo transparente (alfa de verdade) na saída do gerador.
- Modo fotográfico (no Midjourney: estilo raw com estilização baixa; no Flux ou Stable Diffusion: um modelo fotorrealista).
- As duas fileiras de trigo (v01 e v02) saem do mesmo prompt, em duas gerações diferentes.
