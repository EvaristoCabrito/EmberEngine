# Cripta de Salazar (Hablock) — o que falta pintar e modelar

Os quatro andares já estão no jogo, montados com peças que já existiam (2026-12-11). Planta: `build/salazar-tomb-ref/` (os
desenhos do usuário) e `build/salazar-tomb-ref/gerado-cripta-salazar-N.png` (o que foi montado, visto de cima). Gerador:
`tools/scripts/maps/make_salazar_crypt.py`.

Regras do usuário para esta cripta (2026-12-11):
- Só os personagens são 2D. Todo objeto é malha 3D de verdade (nunca foto em pé).
- Só o andar -1 tem luz da superfície (a "Luz da cripta", pelos furos pintados no teto). Do -2 para baixo, zero luz de fora:
  só tochas e velas, e cada andar mais escuro que o de cima.
- As pinturas de fundo são feitas pelo usuário em outro modelo, com os prompts abaixo.

## 1. Pinturas de fundo (uma por andar)

Hoje cada andar usa uma pintura de cripta que já existia (`cemiterio-cripta2-v02.jpg` no -1, `cemiterio-cripta2-fechada-v01.jpg`
nos outros). Formato das novas: bem larga (3:1), fotográfica, um corredor com arco completo em cada ponta (é por esses corredores
que a imagem emenda: `docs/PANORAMA_GUIDE.md`), horizonte e escala das pedras iguais de ponta a ponta. Salvar em
`content/backdrops/` como `cripta-salazar-N-panorama-v01.jpg`.

### Andar -1 — O Ossuário dos Salazar (o único com luz do dia)

```
An ultra-wide 3:1 photograph of the interior of a vast family ossuary crypt cut from blackened basalt, the camera standing at head height in the middle of the central nave and looking straight down its length, a barrel-vaulted corridor with a complete round arch opening at the far left edge of the frame and a matching one at the far right edge, each corridor running straight away from the camera with its floor joints converging on a clear vanishing point. Photographed on a full-frame sensor with a 24mm lens at f/11 from a locked tripod, long exposure, the horizon line held level at one third of the frame height from the bottom across the whole width. The vault overhead is pierced by exactly six openings to the surface: one ragged collapse in the centre where the keystones have fallen, and five round stone-rimmed oculi set in a single row across the vault, three to one side of the collapse and two to the other, each one a hard-edged patch of pale overcast daylight with a soft column of lit dust hanging beneath it and a bright pool on the flagstones below. The walls are stacked floor to springing line with long bones and skulls set in courses between squat piers, burial niches closed with cracked slabs, iron sconces holding spent candles, wax run down the stone in old layers. Every surface carries real material behaviour at close range: micro-pitting across the basalt, mineral grain catching the daylight, chipped arrises showing paler stone beneath the blackened skin, mortar crumbled to powder deep in the joints, fine grey ash drifted in under each opening as a loose granular layer with individual particles readable at its edge, the flagstone floor worn into shallow troughs along the walking line. Natural sensor grain, faint chromatic aberration toward the frame edges, gentle highlight rolloff inside the openings, raw file neutral grade, deep shadow between the pools of daylight, the frame reading as a photograph of a real place standing in real light.
```

### Andar -2 — As Galerias dos Sarcófagos (primeiro andar sem luz de fora)

```
An ultra-wide 3:1 photograph of a long underground gallery of stone sarcophagi cut from blackened basalt, the camera standing at head height in the middle of the hall and looking straight down its length, a barrel-vaulted corridor with a complete round arch opening at the far left edge of the frame and a matching one at the far right edge, each corridor running straight away from the camera with its floor joints converging on a clear vanishing point. Photographed on a full-frame sensor with a 24mm lens at f/8 from a locked tripod, long exposure, the horizon line held level at one third of the frame height from the bottom across the whole width. The vault closes whole and unbroken overhead, its ribs disappearing into darkness, and all the light in the frame comes from fire: iron torch brackets burning at wide intervals along the walls and clusters of tallow candles standing on the sarcophagus lids, each flame throwing a small warm pool that fades to black within a few paces. Two rows of lidded sarcophagi run down the hall between cracked round piers, carved family crests worn almost flat, rusted chains hanging from rings in the piers, a wall of barred burial niches behind them. Every surface carries real material behaviour at close range: micro-pitting across the basalt, soot fanned black above every bracket, wax pooled and layered on the lids, chipped arrises showing paler stone beneath the blackened skin, rust weeping from the chains in stains of different ages, a thin undisturbed layer of grey dust on every horizontal face. Natural sensor grain lifting in the shadows, faint chromatic aberration toward the frame edges, warm highlights rolling off gently around each flame, raw file neutral grade, most of the frame resting in deep shadow, the frame reading as a photograph of a real place lit only by its own torches and candles.
```

### Andar -3 — A Cisterna dos Ossos (mais escuro, água parada)

```
An ultra-wide 3:1 photograph of a flooded underground cistern hall cut from blackened basalt, the camera standing at head height on the stone walkway at the edge of the water and looking straight across it, a barrel-vaulted corridor with a complete round arch opening at the far left edge of the frame and a matching one at the far right edge, each corridor running straight away from the camera with its floor joints converging on a clear vanishing point. Photographed on a full-frame sensor with a 24mm lens at f/8 from a locked tripod, long exposure, the horizon line held level at one third of the frame height from the bottom across the whole width. The vault closes whole and unbroken overhead and is lost in darkness above the first course of stone, and all the light in the frame comes from a few torches burning far apart on the walkway and a handful of candles set on the cistern's rim, each one a small warm point with its reflection lying long and still on the black water. A wide rectangular basin of standing water fills the centre of the hall, bones and a skull resting on its submerged steps just under the surface, four cracked piers rising at its corners, the far wall almost invisible beyond the reach of the flames. Every surface carries real material behaviour at close range: wet stone with a dull sheen along the joints, a pale mineral tide line on the basin wall, micro-pitting across the basalt, green-black slime at the waterline, drips caught as bright points where they fall, mortar washed out of the lower courses, fine dust lying dry on the walkway away from the water. Natural sensor grain strong in the shadows, faint chromatic aberration toward the frame edges, warm highlights rolling off gently around each flame, raw file neutral grade, nearly the whole frame resting in black, the frame reading as a photograph of a real place lit only by its own torches and candles.
```

### Andar -4 — O Túmulo dos Salazar (o mais escuro)

```
An ultra-wide 3:1 photograph of a great burial hall at the bottom of a family crypt cut from blackened basalt, the camera standing at head height in the middle of the hall and looking straight at the patriarch's tomb, a barrel-vaulted corridor with a complete round arch opening at the far left edge of the frame and a matching one at the far right edge, each corridor running straight away from the camera with its floor joints converging on a clear vanishing point. Photographed on a full-frame sensor with a 24mm lens at f/5.6 from a locked tripod, long exposure, the horizon line held level at one third of the frame height from the bottom across the whole width. The vault closes whole and unbroken overhead and stands entirely in darkness, and all the light in the frame comes from a ring of low candles burning around the central tomb and two guttering torches on the piers beside it, their glow reaching only the nearest stone and leaving the rest of the hall black. A massive lidded tomb stands on a three-step dais in the centre, its carved effigy worn smooth, flanked by two smaller family tombs, tall ancestor statues standing in wall niches half lost in shadow, four cracked piers marking the corners of the hall. Every surface carries real material behaviour at close range: micro-pitting across the basalt, wax run down the dais steps in thick old layers, soot fanned above the torches, chipped arrises showing paler stone beneath the blackened skin, a thick undisturbed layer of grey dust on the lids and the statues' shoulders, hairline cracks across the effigy. Natural sensor grain heavy in the shadows, faint chromatic aberration toward the frame edges, warm highlights rolling off gently around each flame, raw file neutral grade, the frame almost entirely black around the small lit centre, the frame reading as a photograph of a real place lit only by its own candles and torches.
```

Depois de pintar o -1: contar os furos na imagem e medir o lugar de cada um; a Luz da cripta desse andar está em
`content/crypt/crypt-003.json` > `maps` > `cripta-salazar-1` (hoje com os seis furos da pintura antiga).

## 2. Peças 3D que faltam (hoje há um substituto no lugar)

Um desenho por peça: o objeto inteiro, nítido, visto de três quartos, fundo transparente, sem brilho nem chama. Salvar em
`content/models/textures/` como `salazar-crypt-<nome>-v01.png`. Vira malha pelo TripoSR (`content/models/README.md`).

| Falta | Nome do arquivo | Hoje no lugar | Onde |
|---|---|---|---|
| Escada de pedra que desce (2 hexágonos) | `stairs-down` | só a marca de passagem no chão | todos os andares |
| Escada de pedra que sobe (2 hexágonos) | `stairs-up` | só a marca de passagem no chão | todos os andares |
| Saída para a superfície (escada com luz no alto) | `surface-exit` | a marca 2D de saída de masmorra | -1, Vestíbulo |
| Boca de poço do ossuário, com corrente | `ossuary-well` | só a marca de passagem no chão | -1 e -2 |
| Grade de barras de ferro (portão levadiço) | `bar-gate` | porta de aço 3D | -2, entre o Salão e a Cripta dos Guardas |
| Alavanca: argola de corrente na parede | `chain-ring-lever` | correntes de ferro 3D | -2, Câmara da Corrente |
| Lápide de cripta em pé | `crypt-headstone` | nicho funerário de pedra | -1, -2, -3, -4 |
| Túmulo do Patriarca Salazar (3 hexágonos, com efígie) | `patriarch-tomb` | três túmulos de tampa inclinada | -4 |
| Estátua de ancestral Salazar | `ancestor-statue` | estátua da Santa da Cinza (Mosteiro) | -3, -4 |
| Estante / mesa de relicário | `reliquary-shelf` | altar antigo 3D | -3, Câmara do Relicário |
| Pedestal da chave | `key-pedestal` | a chave 3D solta no chão | -3, Câmara do Relicário |
| Abóbada desabada (monte de pedras do teto) | `vault-collapse` | entulho de alvenaria da cidade | -3 |

## 3. Regras que o jogo ainda não tem (código, não arte)

- **Alavanca que levanta a grade** (CS2-L1 → CS2-G1): não existe. Hoje a grade é uma porta trancada que abre com Gazua.
- **Chave que abre a porta de ferro** (CS-K1 → CS3-K1D): não existe. Hoje a porta de ferro abre com Gazua e a chave é só um objeto.
- **Porta secreta**: aparece como parede e abre com Gazua (regra que já existia).
- **Duas passagens entre os mesmos andares** (poço e escada do -1 para o -2): o jogo chega sempre ao lado da primeira passagem
  de volta, então descer pelo poço ou pela escada deixa o grupo no mesmo lugar do -2.
- **Entrada pela superfície**: a planta liga o Vestíbulo às ruínas do Cemitério dos Esquecidos (hex 27,8). O usuário pôs a cripta
  em Hablock, que não tem mapa de superfície; a saída do Vestíbulo leva ao mapa-múndi.

## 4. Escolhas feitas na montagem (trocar se o usuário quiser)

- Inimigos pela letra da planta: M Morto da Família (`zombie2`), S Sombra dos Salazar (`apparition`), E Espectro Sepulcral
  (`emberedWraith`), H Horror Menor da Cripta (`minorHorror`), B Birolho das Galerias (`birolhoLegs2`), C Cultista do Profanador
  (`blackCultist`), G Guarda Sepulcral (`skeletonWarrior`), O O Profanador (`necromancer`). Níveis 12, 12, 13, 14 (chefes +1).
- Luz de preenchimento por andar (`ambientIntensity`): 0.34, 0.16, 0.11, 0.07. Sol do mapa: 0.12, 0.04, 0.02, 0.
- Pontos laranja da planta: tocha de pé nos cantos das salas; vela ou braseiro no meio.
- Vitória: "escape" nos andares -1 a -3 (como as outras criptas de vários andares), "rout" no -4.
