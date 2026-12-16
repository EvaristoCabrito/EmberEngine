# Sporehaven's three maps: handout for the artist / coder agent

Your job: finish the three mushroom maps of **Sporehaven**, the Underworld location placed on 2026-12-11 (`content/data/underworld.json`,
pin on the mushroom village of the Atlas do Submundo). That means new textures and tiles where they are missing, and the decoration
pieces they still lack. Most important: the pieces that are still 2D pictures become real 3D.

Read `AGENTS.md` and `CLAUDE.md` first. Their rules bind you, and the ones that matter most here are repeated under "Rules" below.

## 1. The three maps and how they are reached

The last floor of the Misty Cave (Underdark of Mordávia, `mordavia-underdark`, floor -7) has a connector at (37,21) into Spore Basin.
Spore Basin branches to the other two, which both lead back to it. These connectors already exist; don't change them.

| | A Bacia dos Esporos | Esporabrigo (Sporehaven) | Micélio Profundo |
|---|---|---|---|
| Map id, latest | `misty-spore-basin010` | `misty-sporehaven007` | `misty-deep-mycelium006` |
| What it is | the wild fungal basin, a fight map (17 enemies) | the fungus-folk's village (6 villagers, no enemies) | the fungus-folk's colony by the black river (6 villagers, no enemies) |
| Size | 54 x 51 | 46 x 45 | 46 x 44 |
| Ground set | `misty-spore-basin-palette-v01` | `misty-sporehaven-palette-v01` | `misty-deep-mycelium-palette-v01` |
| Backdrop | `misty-spore-basin-bg-v01.png#diorama` | the user's `Sporatrigo.png` + his ground and ceiling | the user's `Mush.jpg` + his ground |
| Its look | ivory and bone-white fungi, cold cyan-blue glow, black loam, white mycelium | the same ivory and cyan, tamed: tilled beds, felted lanes, cut stalk rounds, woven fibre | black shale under dark lilac mycelium, violet glows, grey cords |

The look of each map is written in `docs/MISTY_DEPTH3_PROMPTS.md` (the Basin) and `docs/MISTY_MISSING_GROUNDS.md` (the village and
the colony). Keep to it.

**Never touch the backdrops:** `Sporatrigo.png`, `Mush.jpg` and their grounds and ceilings are the user's own paintings, and their
fits in `content/data/backdrop-fit.json` were set on his word.

## 2. Textures and tiles

The ground sets are in `engine/world/GroundAssets.h` (lines ~124-147). Each has plains, nave, hill, ruins, snow and side, with files in
`content/assets/game/ground-misty-caves-v01/`. The user's delivered tiles are in `content/ground/`: `cave3-*` (Basin), `sporehaven-*`
(village) and `micelio-*` (colony).

1. **Check first:** were the palette files (2026-12-09) made from the user's delivered tiles? If they were, they stay. If a palette
   file is not his tile, show him both side by side, in the game, on black, and ask which one stays. Never swap one on your own.
2. **Water has no texture of its own** in any of the three sets (Basin 113 hexes, village 6, colony 144). Make one water tile per map:
   - Basin: still black water with floating spores and a faint cyan glow below.
   - Village: the milky spore-washing water.
   - Colony: the black river with violet reflections.
   Add a `water` row to each set.
3. **Wall texture:** the 3D walls and cliffs should carry the map's own wall photo. The photos already exist: `cave3-parede-v01`,
   `sporehaven-palicada-v01` and `micelio-parede-v01`, plus `content/models/textures/mushroom-mycelium-wall-user-v01.jpg`. Wherever a
   map still shows plain cave stone, use them.

How tiles are made: the user generates the square top-down photos from your prompts, and each one becomes a tile through
`python -I tools/scripts/ground/make_tile.py <photo> content/ground/<name>-v01.png [--flatten]`. Prompt format: copy
`docs/MISTY_MISSING_GROUNDS.md` and use the `ember-ashes-prompts` skill. The photos go to `Attachments/MistyCave/3rdfloor/`,
`Attachments/MistyCave/Esporabrigo/` and `Attachments/MistyCave/MicelioProfundo/`.

## 3. Pieces that are 2D today: each becomes 3D (required)

These are flat pictures standing up as cards. Only the characters may be 2D, so each one needs a real mesh: one drawing per piece
(the whole object, sharp, three-quarter view, transparent background), then TripoSR (`content/models/README.md`, "Image to 3D with
TripoSR"). Kit `content/models/sporehaven/`, ids `ember-sporehaven-<name>`. **Keep each piece's light** (colour, intensity, radius,
flicker) exactly as its 2D entry has it.

| 2D piece today | Defined in | Basin | Village | Colony |
|---|---|---|---|---|
| `ember-cave3-trail-marker` (Marco do Esporabrigo, cyan light) | `content/decor-own-cave3.json` | 25 | 12 | 6 |
| `ember-cave3-glow-cluster` (Moita luminosa) | same | 17 | | |
| `ember-cave3-cap-lantern` (Lanterna de chapéu, cyan light) | same | 12 | 7 | 5 |
| `ember-cave3-spore-chimney` (Chaminé de esporos) | same | 10 | | |
| `ember-cave3-shelf-boulder` (Rocha de orelhas-de-pau) | same | 8 | 4 | 3 |
| `ember-cave3-cocoon` (Casulo de micélio) | same | 8 | | |
| `cave-glowing-mushrooms` | `content/decor.sprites.json` | | 8 | 13 |
| `wilds-mushroom-cluster` | same | | 9 | 5 |
| `wilds-camp` (stands in for the villagers' homes) | same | | 6 | 6 |
| `wilds-mushroom-stump` | same | | 2 | 1 |
| `wilds-mossy-shrine` | same | | 2 | 1 |
| `wilds-shelf-mushrooms` | same | | 1 | 1 |
| `city-root-shrine` | same | | 1 | 1 |
| `wilds-campfire-cauldron` | same | | 1 | 1 |
| `wilds-wishing-well` | same | | 1 | |

The drawings already exist for the six `ember-cave3-*` pieces (`decoracoes-2d/cave3-*-v01.png`, listed in
`content/decor.sprites.json`; prompts in `docs/MISTY_DEPTH3_PROMPTS.md`). The `wilds-*` drawings are in the same folder. Use them as TripoSR's input first; ask for a new drawing only where TripoSR can't read one.
For `wilds-camp` the 3D piece should be a fungus-folk dwelling (section 4), not a tent.

## 4. Pieces never drawn yet (the maps need them)

Write a prompt per piece (format: `docs/MISTY_MISSING_ART.md`, but with a transparent background), the user generates it, then TripoSR.

| Piece | For | Notes |
|---|---|---|
| Colossal mushroom with its whole cap (C4) | Basin | the prompt is already written: `docs/MISTY_MISSING_ART.md` > C4; never drawn |
| Fungus-folk dwelling: a hollowed giant mushroom stalk with a door and a cap roof | village, colony | replaces the 6 + 6 `wilds-camp` tents |
| Drying rack of mushroom caps on fibre cords | village | the harvest |
| Council stone of the plaza (a ring of stalk-round seats) | village | the council square named in the briefing |
| Felted-fibre awning / market stall | village | |
| Mycelium-bound river boat, mooring stake, fibre net rack | colony | today it uses the lighthouse's sea props (`ember-lighthouse-rowboat`, `-mooring-post`, `-net-rack`, `-lobster-pots`): **ask the user** before replacing them |

## 5. Putting them in the maps

These three maps have no generator script of their own. Change the placements in the map file and save it as the **next serial**
(`misty-spore-basin011`, `misty-sporehaven008`, `misty-deep-mycelium007`), never an overwrite. A 3D piece goes on the same hex and
footprint as the 2D piece it replaces. Keep the villagers, their dialogues, the enemies, the chests and the three connectors exactly
where they are.

## 6. Rules (from the user, binding)

- **Only the characters are 2D.** Every object is a real 3D mesh, never a photo card.
- **Underworld light starts at the mushrooms:** the glow pieces are the maps' light. Never remove one, and never tone an effect or a
  light down.
- **Few trees, none on step edges; dress every ground (no bare floor); no allies placed as NPCs; no map floats.** See the maps
  memories in `MEMORY.md`.
- **Check pictures on black, never grey,** of any shade. Show the user moving pictures in the game whenever possible.
- **Never overwrite:** a new serial, a new `-v02`, a new mesh version. Never delete the 2D pieces from their files.
- **Colours stay as given.** No colour correction on his paintings or tiles.
- **One plain line to the user before each change**, saying what will change in the game.
- **Don't add what isn't listed here.** A new idea goes to the user as a question first.
- **Builds:** only with the game closed and no other compile running; touch `apps/sandbox/main.cpp` before building. Never run the
  game yourself. Never commit unless the user asks.
- **One chat:** never open a side session, fork or new window.

## 7. Done when

No 2D object is left in the three maps. Each set has its own water and wall texture. The section 4 pieces are in, and the user has said
yes to the lighthouse props. The maps are saved as new serials, and the user has seen them in the game and said yes.
