# Remake de todos os sprites feitos de vídeo na placa de vídeo (organizado em 2026-12-10)

O usuário, 2026-12-10: "full remake of every single Video generated sprite with the new Video Card Teks for maximum sprite quality";
"we can crop with CUDA cores now".

## O que é o remake de cada clipe
1. **Matte na placa:** SAM2 marca a figura no 1º quadro e leva até o último; depois VideoMaMa (criatura) ou MatAnyone 2 (humano).
   Uma técnica por clipe, do primeiro ao último quadro (`video_matte_gpu.py`, regras no topo do `AGENTS.md`). Nada dos mattes antigos.
2. **Corte simples (OG TEK):** spec numa versão nova, sem `colorMatch` e sem `edgeKey`; cada qualidade na sua pasta (Alta, 64, 36,
   Cinemática). Vídeo inteiro, maior loop, as regras de sempre do `docs/SPRITE_STANDARD.md`.
3. **Conferência minha:** folha antigo × novo, fundo preto e cinza médio, quadros com arma, cajado, mão e efeito.
4. **Cor:** só depois de todos os clipes da unidade prontos, ajustada ao idle da própria unidade, mostrada antes e depois. Nada aplicado
   sem o sim dele.
5. **Entrar no jogo:** apply só com o sim dele; cook só pelo botão dele, com 5 tarefas ou mais juntas.

Uma unidade por vez, na ordem que ele escolher no app de status. Um matte e um corte ao mesmo tempo, nunca mais.

## Na fila (12-11, "Sim, todos")
- 57 unidades, cada uma uma linha própria na fila de matte do app de status, com nome completo, clipes, quadros, modelo e horas
  ("eu quero cada indivudual com nomes completos e informação"). Ele arrasta e dá play lá. Script: `build/video-cut/remake-gpu.py`.
- Cada unidade: a matte de todos os clipes numa vez de matte (as alphas antigas guardadas como `alpha-birefnet-NNNN.png`, nada
  apagado), depois o corte simples em `content/sprites/<unidade>/gpu/` (versão gpu-r01, sem colorMatch/edgeKey), cada corte na fila de
  corte; a folha antes × depois em `build/video-cut/remake-gpu/<unidade>-antes-depois.png`; o registro em `<unidade>.log`.
- "eu quero ver um por um": uma unidade pronta cuja folha ele não viu segura a próxima; depois de ele ver, eu escrevo `"seen"` no
  `build/video-cut/remake-gpu/<unidade>.json` e a próxima anda. Nada entra no jogo sem o sim dele.
- O Cão Zumbi é o teste ("ele é um dos piores vai servir de teste se vale a pena mesmo"). A ampliação do Plague Bearing Cattle espera
  todas as unidades acabarem ("deixa essa porra por último").

## O que já está rodando com a técnica nova (não entra de novo)
Lobo A e Lobo Vermelho, Voss EX, Aldric (ataque, especiais, queda, item), Sapling OG, Planta OG, Ganso de 3 cabeças, Mid Horror.

## Tempo de placa medido (12-10)
- VideoMaMa: ~5 s por quadro (Sapling OG: 240 quadros em ~19 min).
- MatAnyone 2: ~2 s por quadro (Aldric: 94 quadros em ~3 min).
- Tudo: 375 clipes, 60.999 quadros, **~57 h de matte**; tirando o que já roda, **~47 h**. O tempo de corte por unidade ainda não
  foi medido com o corte simples: medir na primeira unidade.

## Unidades no jogo (clipes | quadros | modelo | horas de matte)
| Unidade (pasta) | Clipes | Quadros | Modelo | Horas |
|---|---|---|---|---|
| apostasis + update + updown | 15 | 1114 | MatAnyone 2 | 0,6 |
| armored-lancer | 7 | 1248 | MatAnyone 2 | 0,7 |
| ashes-crawler | 4 | 705 | VideoMaMa | 1,0 |
| bandit-horseman | 4 | 833 | VideoMaMa | 1,2 |
| big-blue-ox | 5 | 1103 | VideoMaMa (*) | 1,5 |
| birolho-1 | 4 | 571 | VideoMaMa | 0,8 |
| birolho-legs | 6 | 1004 | VideoMaMa | 1,4 |
| cave-troll | 4 | 599 | VideoMaMa | 0,8 |
| classic-boar | 3 | 720 | VideoMaMa (*) | 1,0 |
| classic-stag | 3 | 720 | VideoMaMa | 1,0 |
| corrosive-slime | 3 | 606 | VideoMaMa | 0,8 |
| deepground-beetle | 3 | 720 | VideoMaMa | 1,0 |
| ember-mushroom | 4 | 768 | VideoMaMa | 1,1 |
| embered-vanguard | 6 | 1103 | MatAnyone 2 | 0,6 |
| familiar-base | 9 | 1675 | VideoMaMa | 2,3 |
| garam-werewolf | 11 | 2033 | VideoMaMa | 2,8 |
| giant-beetle | 4 | 768 | VideoMaMa | 1,1 |
| giant-spider | 4 | 864 | VideoMaMa | 1,2 |
| greater-familiar | 4 | 506 | VideoMaMa | 0,7 |
| horse | 4 | 711 | VideoMaMa | 1,0 |
| hypostasis | 7 | 1060 | MatAnyone 2 | 0,6 |
| isolde-v2 | 10 | 1524 | MatAnyone 2 | 0,8 |
| isolde-v3 + sidewalks | 4 | 523 | MatAnyone 2 | 0,3 |
| isolde-veo (Isolde V1) | 2 | 349 | MatAnyone 2 | 0,2 |
| kael-v3 (+ potion r07) | 20 | 2823 | MatAnyone 2 | 1,6 |
| kael-v4 (idle12, fringe) | 2 | 286 | MatAnyone 2 | 0,2 |
| mush | 3 | 524 | VideoMaMa / MatAnyone 2 | 0,6 |
| neera-v1 | 13 | 1990 | MatAnyone 2 | 1,1 |
| neera-veo (Neera V2) | 4 | 619 | MatAnyone 2 | 0,3 |
| nekomata | 5 | 928 | MatAnyone 2 (?) | 0,5 |
| omnieye | 4 | 760 | MatAnyone 2 (?) | 0,4 |
| radiant-familiar | 5 | 1139 | VideoMaMa (*) | 1,6 |
| rocco | 4 | 620 | VideoMaMa | 0,9 |
| sahagin | 5 | 810 | MatAnyone 2 | 0,5 |
| salazar-v2 (r09 + walks r04) | 13 | 2246 | MatAnyone 2 | 1,3 |
| screeching-bat | 5 | 1104 | VideoMaMa | 1,5 |
| sick-rat | 3 | 720 | VideoMaMa | 1,0 |
| skeleton-warrior | 6 | 1200 | MatAnyone 2 | 0,7 |
| stagwolf-v2 | 1 | 240 | VideoMaMa | 0,3 |
| swamp-blue-deer | 5 | 751 | VideoMaMa (*) | 1,0 |
| telesm | 5 | 1188 | MatAnyone 2 | 0,7 |
| vampire-mosquito | 4 | 864 | VideoMaMa (*) | 1,2 |
| vespera | 10 | 1648 | MatAnyone 2 | 0,9 |
| vespera-v3 | 10 | 1416 | MatAnyone 2 | 0,8 |
| voss-veo | 12 | 1839 | MatAnyone 2 | 1,0 |
| vossfinal | 8 | 1143 | MatAnyone 2 | 0,6 |
| witch | 6 | 1080 | MatAnyone 2 | 0,6 |
| zombie-dog | 3 | 720 | VideoMaMa | 1,0 |
| garam (forma humana) | 20 | 3011 | MatAnyone 2 | 1,7 |

Fora: as folhas da Hydra (Black Cultist, Penitente, Cultist V2, Embered Zombie, Selene, OldNeera, Neera Hydra): não são vídeo.
Fora: as pastas de revisão que não estão no jogo (r02–r08 dos lobos, Salazar, Isolde, Kael): versões velhas.

## Achados (para o usuário decidir)
- **(*) Decidido 12-10 ("Sim, VideoMaMa"):** o boi, o javali, o cervo do pântano, o mosquito e o Radiant Familiar vão no VideoMaMa.
  A regra de `matte_tek.py` já foi mudada; conferido clipe por clipe: só os 22 clipes dessas cinco unidades mudaram de modelo.
  Depois, 12-10 ("todos não humanos vão de mama"): Apostasis, Hypostasis, Telesm, Mush, Skeleton Warrior, Sahagin, Nekomata e
  Omnieye também vão no VideoMaMa (49 clipes, conferido: só eles mudaram). No MatAnyone 2 ficam só os humanos: Aldric, Garam humano,
  Isolde, Kael, Neera, Salazar, Vespera, Voss, Witch, Armored Lancer e Embered Vanguard.
- **Decidido 12-10 ("Sim, todos entram"):** Garam, Neera V1, Kael e Vespera V3 entram no remake. A Vespera V3 sai do BiRefNet
  (`matte_tek.py` já não manda pasta nenhuma para ele). No Garam e na Neera V1 muda só o matte: o movimento, os andares, os laços,
  os passos e a escolha de clipes ficam como estão.
- **Os vídeos estão em `D:\EmberBackUp\Attachments`** (o usuário, 12-10). Dos 291 clipes cujo vídeo não está mais em
  `C:\EmberEngineB\Attachments`: 278 estão no mesmo caminho dentro do backup, 4 são achados pelo nome do arquivo, 9 não estão lá:
  `Garan/Human Form/GaramShieldBash.mp4`, `IleAtck.mp4` (Hypostasis), `Isolde/V2/IsoldeV2idle.mp4`, `Isolde/V2/IsoldeV2Casting.mp4`,
  `Isolde/IsoldeStaffCounter.mp4`, `VeoVoss/Idle/VossV2Idle.mp4`, `VeoVoss/Walk Left/Character_walking_left_with_staff_20261017230240.mp4`,
  `VeoVoss/Casting/Voss_casting_purple_arcane_spell_20261017231306.mp4`, `VeoVoss/CounterDistance/CounterDistanceat420sec.mp4`.
  Para esses 9, os quadros do vídeo (`src-NNNN.png`, tamanho cheio) estão no disco e o matte na placa lê esses quadros.
