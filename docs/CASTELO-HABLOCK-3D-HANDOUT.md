# Handout para Artista 3D — Castelo de Hablock (2 Eras)

Este documento lista **tudo o que já existe** e **tudo o que falta criar** (paredes, tiles, arquitetura, props e decoração) para os dois mapas do Castelo de Hablock:
- **Passado (`interlude-castelo-hablock001.json`)** — 25 anos atrás, em toda a sua glória (dia).
- **Presente (`castelo-hablock001.json`)** — decadente, arruinado, com brechas, entulho e brasas (crepúsculo).

---

## Regras visuais e técnicas obrigatórias

1. **Estilo 100% fotorrealista:** pedra calcária/granito real com argamassa desgastada, carvalho envelhecido, ferro forjado oxidado, tecido pesado com trama real. **Nunca** usar estilo pintado, cartoon, estilizado ou cel-shaded.
2. **Zero cartões 2D / billboards / planos cruzados:** toda peça de cenário, bandeira, decoração, folhagem ou entulho deve ter **geometria 3D com volume real**. Conferir frente, laterais e verso (360°) antes de entregar.
3. **Preservação de originais:** cada peça nova entra com **novo ID e novo arquivo `.glb`**, sem sobrescrever assets antigos.
4. **Grade e escala do motor:** tabuleiro hexagonal *pointy-top (odd-r)*, `88×68`. Pivô na base (`Y = 0`), centralizado no hex âncora `(dx: 0, dy: 0)`.
5. **Duas eras sobre a mesma planta:** sempre que uma peça existir no Passado e no Presente, manter **a mesma silhueta base e o mesmo footprint**, variando dano, musgo, fuligem, quebra e desgaste.

---

## 1. Kit de castelo que JÁ existe no catálogo (não recriar)

| ID no catálogo | Papel atual nos mapas |
|---|---|
| `castle-3d-battlement` | Muralha externa com ameias |
| `castle-3d-thick` | Muralha espessa (cidadela, quartel, capela, menagem, arsenal, estábulos) |
| `castle-3d-thick-tower` | Torres de canto e torres da Casa do Portão |
| `wall-3d-castle` | Paredes internas da Torre de Menagem |
| `castle-3d-ruined` | Muralha externa/interna arruinada e entulho bloqueador (C2, C7) |
| `castle-3d-thick-ruined` | Muralha espessa/torre arruinada (C1, C8, bordas de brecha) |
| `castle-3d-gate` / `castle-3d-gate-open` | Portões principais (externo, casa do portão, interno, menagem) |
| `door-3d-frame` / `door-3d-reinforced` / `secret-door-3d-hidden` | Vãos de porta, portas trancadas (`HB-ARSENAL`, `HB-POTERNA`) e passagem secreta (`HB-S1`, `HB-S2`) |

---

## 2. Peças 3D novas prioritárias (substituem placeholders nos mapas)

Estas 8 famílias de assets já estão previstas no design dos dois mapas. Hoje os mapas usam substitutos provisórios do catálogo.

| # | ID sugerido | Footprint (hex) | Substitui hoje (Passado / Presente) | Versão Passado (Glória) | Versão Presente (Ruína) |
|---|---|---|---|---|---|
| 1 | `castle-3d-throne` / `castle-3d-throne-broken` | `1×1` (ou `2×1` no estrado) | `ember-polyhaven-woodenchair-01` (`44,9`) / `city-broken-chair` (`44,9`) | Trono de pedra esculpida com dossel de madeira escura e tecido pesado, encosto alto com brasão de Hablock | Mesmo trono partido ao meio, dossel desabado/queimado, pedra lascada, coroa quebrada ao lado |
| 2 | `castle-3d-portcullis` | `2×1` (horizontal) | `castle-3d-gate-open` nos portões (`43–44, 52`, `43–44, 46`, `43–44, 34`) | Grade levadiça **animada** (subir/descer) de ferro forjado espesso sob o arco de pedra, com correntes e engrenagem | Grade torta, meio travada/empenada e enferrujada (no portão externo, esmagada no lado oeste por C1) |
| 3 | `castle-3d-gatehouse-collapsed` | `4×7` (ou modular `2×2` + `1×1`) | Bloco de `castle-3d-thick-ruined` em `38–41, 47–53` e `42–43, 47–52` (C1) | *(Não usada no passado — usa torre intacta)* | Monte real de torre desabada: blocos gigantes de cantaria, vigas quebradas, pedras empilhadas invadindo metade da passagem do portão |
| 4 | `castle-3d-drawbridge` | `2×4` (vertical, `43–44, 53–56`) | Piso `nave` simples sobre `water` na Ponte do Fosso | Ponte levadiça de pranchões de carvalho reforçados com ferro, parapeitos baixos e correntes presas à Casa do Portão | Mesma ponte com pranchas podres/lascadas, correntes arrebentadas e musgo/lama |
| 5 | `training-dummy` | `1×1` | `ember-watchtower-arms-rack-v01` no Pátio de Treino (`12, 38–47`) | Boneco de treino em poste de madeira com palha/couro reforçado, braços cruzados e escudo de treino | Boneco rasgado, inclinado, palha espalhada e madeira apodrecida |
| 6 | `archery-target` | `1×1` | `ember-treasure-weapon-rack-v02` no Pátio de Treino (`30, 38`, `30, 47`) | Alvo circular de palha trançada em cavalete de madeira, pintura gasta natural (sem cores vibrantes) | Cavalete caído/quebrado, alvo furado e escurecido pela chuva |
| 7 | `banner-heraldry-hablock` | `1×1` (poste e parede) | `city-banner-post` e `city-gate-banner` (Estrada, Portão, Adarve Sul, Praça de Armas, Salão do Trono, Varanda Real) | Estandarte em tecido 3D espesso (com dobras e peso real, **sem plano fino 2D**) em haste de ferro/madeira com o brasão de Hablock | Variante rasgada, queimada nas pontas e desbotada para o presente |
| 8 | `castle-3d-wall-walk-stairs` | `1×2` ou `2×1` | *(Sem peça dedicada hoje — acesso ao Adarve Sul elevado `y = 51`)* | Escada de pedra maciça encostada na face interna da muralha sul ligando o Pátio de Treino/Jardim ao Adarve Sul (`elev = 1`) | Mesma escada com degraus lascados, rachaduras e musgo |

---

## 3. Paredes, arquitetura e tiles de castelo faltantes (para elevar o conjunto)

Além das 8 peças da seção 2, estas peças completam os pontos de destaque dos dois mapas onde hoje há reutilização genérica:

### 3.1 Arquitetura e paredes
| Asset sugerido | Onde entra nos mapas | Necessidade (Passado × Presente) |
|---|---|---|
| `castle-3d-column` / `castle-3d-column-fallen` | Salão do Trono (`41/48, 11/14/17`) — C6 | Hoje usa terreno `column` + `wilds-broken-column`. Criar coluna gótica/medieval de pedra de castelo intacta e versão tombada no chão em 2–3 segmentos. |
| `castle-3d-balcony-railing` / `castle-3d-balcony-broken` | Varanda Real (`51–57, 4–8`) — C10 | Parapeito/balaustrada de pedra voltada para o penhasco norte; no presente, extremidade leste quebrada sobre o abismo (`void`). |
| `castle-3d-roof-rubble` | Salão do Trono (`45–46, 14`, C7) e Viela Oeste (`9, 20–22`, C2) | Pilhas de vigas de teto + blocos de abóbada caídos que servem de cobertura tática (substituindo `castle-3d-ruined` genérico no meio do salão). |
| `castle-3d-breach-edge` | Brecha Leste (`79, 27–31`, C3), Muralha Interna (`68, 26–30`, C4), Cozinha (`32, 21–25`, C5) | Extremidades de muralha rasgada com tijolos/pedras expostos em degrau, para emendar o muro intacto com o chão aberto da brecha. |
| `castle-3d-crypt-hatch` / `castle-3d-crypt-stairs` | Passagem Secreta (`20, 9`) | Hoje usa `dungeon-tomb-relief` (Passado) e `wilds-stone-steps` (Presente). Laje pesada selada no passado e escada de pedra descendo para a cripta no presente. |

### 3.2 Props de destaque (set pieces)
| Asset sugerido | Onde entra nos mapas | Necessidade (Passado × Presente) |
|---|---|---|
| `castle-3d-fountain-royal` / `castle-3d-fountain-broken` | Jardim da Fonte (`64, 43`) | Hoje usa `wilds-fountain` (Passado) e `wilds-broken-column` (Presente). Fonte de pedra esculpida com água no passado; bacia rachada, seca e tomada por raízes no presente. |
| `castle-3d-stable-burnt-frame` | Estábulos (`70–76, 9–23`) | Hoje usa só terreno `ember` + `wilds-burnt-branch-pile`. Estrutura carbonizada de baias/vigas de madeira ainda fumegando para o presente (e baias de madeira intactas no passado). |
| `castle-3d-chandelier-iron` | Salão do Trono (`43/46, 12/17`) e Capela (`26, 15`) | Hoje usa `ember-fire-chandelier`. Lustre medieval de ferro forjado com velas reais (Passado) e versão caída/torta (Presente). |

### 3.3 Tiles de piso de castelo
| Tile / variante sugerida | Onde entra nos mapas | Detalhe visual |
|---|---|---|
| `tile-castle-courtyard-cobble` (intacto × arruinado) | Praça de Armas, Pátio de Honra, Estrada de Hablock | Lajeado real de pedra cortada; no presente, pedras soltas, rachaduras, terra escura e cinza entre as juntas. |
| `tile-castle-throne-floor` + `tile-castle-dais` | Salão do Trono e estrado elevado (`44–45, 9–10`, `elev = 1`) | Lajes polidas escuras com degrau de pedra bem definido no estrado do trono. |
| `tile-castle-wall-walk` | Adarve Sul elevado (`10–37, 51` e `50–77, 51`, `elev = 1`) | Laje estreita de passarela de muralha com borda de drenagem/pedra. |
| `tile-castle-ember-stable` | Estábulos no presente (`71–75, 11–18`, terreno `ember`) | Palha carbonizada, tábuas queimadas e brasas vivas sob cinza. |

---

## 4. Checklist de entrega por asset

- [ ] Formato `.glb` com materiais PBR (Albedo, Roughness, Normal, AO; Metalness quando houver ferro/bronze).
- [ ] Texturas fotorrealistas em resolução coerente com o kit `castle-3d-*` existente.
- [ ] Malha 100% volumétrica (sem planos 2D, sem billboards, sem backfaces abertas visíveis na câmera isométrica/livre).
- [ ] Pivô na base (`Y = 0`) e alinhado ao hex `pointy-top`.
- [ ] Conferência visual em 4 ângulos (frente, direita, esquerda, verso) antes do registro em `content/data/editor-catalog.json`.
