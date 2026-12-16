# The Sunken Ruins: handout for the artist / coder agent

Your job: give the Sunken Ruins' two dungeon maps their own look, with new ground textures and tiles, their own backdrop
paintings and the 3D pieces they are missing. Today both maps are built entirely from pieces borrowed from the cemetery and
other dungeons (2026-12-11).

Read `AGENTS.md` and `CLAUDE.md` first. Their rules bind you, and the ones that matter most here are repeated under "Rules" below.

## 1. The two maps

| | O Salão Afundado | A Cripta Submersa |
|---|---|---|
| Map id | `salao-afundado` (latest `content/maps/ember/salao-afundado003.json`) | `cripta-submersa` (latest `cripta-submersa002.json`) |
| Where | The Sunken Ruins (location `dungeon` in `content/data/locations.json`), the dungeon's entrance | the same location, `submaps` floor -1 |
| Generator | `tools/scripts/maps/make_sunken_hall.py` | `tools/scripts/maps/make_cripta_submersa.py` |
| Size | 46 x 38 hexes: 947 floor, 221 shallow water | 57 x 62 hexes: 940 floor, 455 shallow water, 40 deep water |
| Link | its apse (22,2) goes down to the Cripta, its vestibule (22,35) goes out to the world | its landing (31,60) goes back up to the hall |
| Enemies | none (the user's words: "no people, no monsters") | 16, boss "Guardião do Óculo" (`necromancer`) at the altar |
| Light | no fire anywhere; only cold pale shafts through cracks in the vault | the same. The Luz da cripta holes are in `content/crypt/crypt-003.json` > `cripta-submersa` |

The user's own brief for the hall is quoted at the top of `make_sunken_hall.py`: *vast sunken gothic dungeon hall, massive weathered
dark grey stone pillars with ribbed arches, cracked flagstone floor partially flooded with shallow black reflective water, rusted iron
chains and empty hanging cages, fallen masonry and damp moss along the walls, faint cold shafts of pale light through narrow ceiling
fractures, no torches or firelight*.

His brief for the crypt (from `crypt-003.json`): *only cold shafts of pale light coming down through cracks in the ceiling and the
broken oculus of the final chamber. No torches, no warm light.* The plan, south to north: Vestíbulo Quebrado (wide stairs down) ->
Nave Alagada (two rows of piers, dry walkway) -> Galeria Oeste (raised arcade) / Câmara das Jaulas (cages, gated reliquary) ->
Altar do Óculo (round, dry platform inside a ring of water).

## 2. What is borrowed today (all of it gets replaced)

- **Ground:** both maps use the ground set `cemiterio-ruins-makeover-v01` (`engine/world/GroundAssets.h`, line ~196). That is one
  cemetery photo, `content/ground/cemiterio-ruinas-alagadas-v01.png`, used for nave, ruins and water alike. The `groundImage` is the
  cemetery's `cemiterio-piso-usuario-pedra-juntas-umidas-v01.jpg`.
- **Shallow water:** `shallowWater` (walked at 2, added 2026-12-11: `engine/world/Board.cpp` ~250, `content/data/battle-rules.json`)
  has no texture of its own. It is drawn as a thin sheet of the set's water over a shallow bed.
- **Walls:** the hall uses `ember-arch-gothic-wall` / `ember-arch-gothic-pier` (`content/models/architecture.json`, gothic stone). The
  crypt uses the generic `wall-3d-crypt` (382 pieces), so the two floors of one dungeon don't match.
- **Backdrop:** both maps borrow the Cripta's painting `cemiterio-cripta2-v02.jpg` (`content/data/backdrop-fit.json`). The crypt's six
  light holes were measured on that painting.
- **Pieces:** cemetery, forgotten-crypt, dungeon and flooded-ruins kits (counts in each map's `decorations`).

## 3. Textures and tiles to make

One set shared by both maps (a new entry in `GroundAssets.h`, for example `sunken-ruins-v01`, with both maps' `emberTiles` pointing at it):

| Terrain | What it shows | Used where |
|---|---|---|
| `nave` | dark grey gothic flagstones, cracked, wet in the joints, silt in the low corners | the dry floor of both maps |
| `ruins` | the same flagstones strewn with fallen vault stone and grit | rough ground, under the falls |
| `shallowWater` | a few centimetres of still black water over the same flagstones, the joints readable under it, reflective | 221 + 455 hexes. **Needs code too:** a `shallowWater` row in the set, and the board drawing it as its own texture instead of the thin water sheet |
| `water` | deep black water, nothing visible under it | the crypt's drowned trench (40 hexes) |
| `side` | the gothic stone of the walls and cliff faces, damp, moss in the joints | the board's sides |

Also make a **wall texture** for both maps' walls, a new `wallTexture` in `content/models/architecture.json` (a new version, never
replacing `gothic-stone-v01`), so the hall and the crypt are one building.

How tiles are made: the user generates the square top-down photos from your prompts. Each photo becomes a tile through
`python -I tools/scripts/ground/make_tile.py <photo> content/ground/<name>-v01.png [--flatten]`. Prompt format: copy the ground prompts
in `docs/MISTY_MISSING_GROUNDS.md` (square, straight down, about four metres across, evenly lit, every feature in the same size range,
edges that tile) and use the `ember-ashes-prompts` skill. The photos go to `Attachments/SunkenRuins/`.

## 4. Backdrop paintings (one per map)

The format is in `docs/PANORAMA_GUIDE.md`. Take the four floor prompts in `docs/SALAZAR_CRYPT_ARTIST_NOTES.md` as the model: ultra-wide
3:1, photographic, a corridor with a complete arch at each end, the horizon level across the whole width. Save them to
`content/backdrops/` as `salao-afundado-panorama-v01.jpg` and `cripta-submersa-panorama-v01.jpg`, then fit each one in `backdrop-fit.json`.

- **Hall:** the user's own brief above, word for word: ribbed arches, pillars standing in black water, chains and cages hanging from
  the vault, light only through narrow fractures.
- **Crypt:** a flooded ossuary nave, the broken oculus over a round altar chamber, no fire anywhere.
- **After the crypt's painting arrives:** count and measure its openings, then move the holes in `crypt-003.json` > `cripta-submersa`
  to them (today they are the old painting's six). The look's colours never change.

## 5. 3D pieces missing (the stand-in is already in the map)

One drawing per piece: the whole object, sharp, three-quarter view, transparent background, with no glow and no flame. Each becomes a
mesh through TripoSR (`content/models/README.md`, "Image to 3D with TripoSR"). Kit: `content/models/sunken-ruins/`, ids
`ember-sunken-<name>`, a new version for every change.

| Missing | Stand-in today | Where |
|---|---|---|
| Chain hanging from the vault (long, swaying, its top out of reach) | `ember-dungeon-chains` standing on the floor | hall 6, crypt 3 |
| Empty iron cage hanging from a chain | `ember-dungeon-iron-cage` standing on the floor | hall 5, crypt 6 |
| Ribbed gothic arch between two pillars (spans 2 to 4 hexes) | nothing: the pillars stand bare | hall, between the 28 pillars |
| Gothic pillar standing in water, with a waterline stain and a broken base | `ember-dungeon-pillar` / `ember-flooded-ruins-waterline-pier` | hall 28 + 6, crypt piers |
| Moss curtain on a wall (real size, hanging from the wall's top) | mossy rocks (`ember-polyhaven-rock-moss-set-02-*`; the real moss pieces are 2 to 5 cm, invisible) | hall 8, crypt 16 |
| Collapsed vault: a heap of ribbed vault stones under a crack | `ember-city-rubble` + fallen masonry | hall 3 falls |
| Gothic doorway arch (no door) | `door-3d-frame` | crypt 6 |
| Iron bar gate / portcullis | `door-3d-steel` | the crypt's reliquary (50,24) |
| Altar of the Oculus: a round stone altar with a drain ring, wet | `ember-dungeon-altar` | crypt (31,12) |
| Wide flooded stair flight (3 hexes wide) | elevation steps only | crypt, the Vestíbulo Quebrado |

After each mesh goes in, change the generator (`make_sunken_hall.py` / `make_cripta_submersa.py`) to place it and run it: it writes
the next serial of the map, never an overwrite. Keep its checks passing (every hex reachable, the links reachable).

## 6. Rules (from the user, binding)

- **Only the characters are 2D.** Every object is a real 3D mesh, never a photo standing up as a card.
- **No fire in either map:** no torch, brazier, candle or lantern. The only light is the cold shafts.
- **No enemy in the hall.** Leave the crypt's enemies, levels and plan as they are; this work is art.
- **Check pictures on black, never grey,** of any shade. When showing the user, show it in the game at game speed whenever possible.
- **Never overwrite:** a new map serial, a new texture `-v02`, a new mesh version. Don't delete the stand-ins from the kits.
- **One plain line to the user before each change**, saying what will change in the game.
- **Don't add what isn't listed here.** A new idea goes to the user as a question first.
- **Builds:** only with the game closed and no other compile running; touch `apps/sandbox/main.cpp` before building. Never run the
  game yourself. Never commit unless the user asks.
- **One chat:** never open a side session, fork or new window.

## 7. Done when

Both maps use the new ground set (`shallowWater` with its own texture), the shared wall texture and their own backdrops. The crypt's
light holes sit on its new painting's openings. Every stand-in in section 5 has been replaced by its 3D piece, with the maps rewritten
as new serials. The user has seen both maps in the game and said yes.
