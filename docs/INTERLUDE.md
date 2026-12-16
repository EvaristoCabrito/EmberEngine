# The Interlude (step 2: the campaign side)

The historical chapter 25 years before the campaign, in the city the party later explores as the Ruins, entered at **Hablock** (the chapel beside the Cemetery on the world map), played by a party of
its own: **Isolde** (Conjurer, persistent: her levels carry into the campaign when she joins later), **Salazar Jovem** (Cruzado,
a separate character from the present-day Salazar), **Selene** (Conjurer, Interlude only). The user's design (2026-10-25); the
maps, the party's final builds, the scenes and Salazar's quests come from the user. This document is the mechanism.

Files: `engine/world/Interlude.h/.cpp` (the rules), `content/interlude.json` (the data), `apps/sandbox/OverworldStage.h` (the
Hablock pin and entry), `apps/sandbox/main.cpp` (the party of a fight, the chapter's bookkeeping after a mission),
`apps/sandbox/CampaignUi.h interludeMission` (a chapter map as a mission), `Cooker check-interlude`.

## The data: `content/interlude.json`

- `ruinsLocation`: the world-map location (overworld.json `locations`) whose first entry starts the chapter: `hablock` (2026-11-10;
  it was `ruins`).
- `requiredQuests`: Salazar's quest ids (overworld.json `quests`) that must all be done (`questCompleted`) before Hablock opens.
  **Empty = open** (2026-11-10: the chapter playable now). The same rule in every mode: Modo teste is gated exactly as a
  campaign (one path); the developer flag `"interlude:ruins-open"` in `save.flags` still opens it.
- `party`: exactly three heroes: name, classId, starting level, starter weapon, `persistent` (Isolde) / `temporary` (Selene).
- `leader`: who walks on free-roam maps (Isolde).
- `missions`: the chapter's maps in order; each id is a map id in `content/maps/ember` (the newest serial plays; the game
  makes its scene / battle files on first use like any mission). TEMPORARY: `interlude-placeholder` (= the Cruzado's test board
  with the three as its spawns and three foes) until the user's maps arrive.

## The states (`save.interlude.state`)

`NOT_STARTED` (no `interlude` object: every older save), `ACTIVE`, `COMPLETED`. Loading the first map never completes anything:
only `interludeAdvance` past the last mission does.

## The party-context switch

`interludeBegin`: the present party's fields (`interludePartyKeys()`: levels, xp, statPointAllocations, bags, promotions, weapons,
equipped, equipment, looseEquipment, spellUses, ember, unitHp, heroHunger, heroDiseases, heroPoisons, heroSkills, partyLeader,
partyFormation, hotbars, affinityScores, runes, unknown*, rations, hungerStreak, travelTrainingHours, pendingMission, battle)
are copied under `interlude.present` and replaced by the historical party's (its three heroes at their levels, XP 0, a starter
bag each, the starter weapon in hand, 20 rations, Isolde leading); the three get `recruited:<name>` flags while the chapter is
on (so the party rules count them); the first mission is pending. Campaign-wide fields (completed, flags, quests, the clock, the
world position) stay as they are.

`interludeComplete`: Isolde's level, XP, trained skills, attribute points and promotion are kept under `interlude.isolde`; every
moved field is restored exactly as it was (the ones the present did not have are removed again); the three flags are removed;
`pendingMission` / `battle` cleared; state COMPLETED. Young Salazar's and Selene's historical numbers live only in the chapter's
fields and are gone with them (their names never touch `Salazar`'s keys). The whole switch is computed on a copy and assigned at
once: a failed step leaves the save as it was.

`recruitIsolde` (her later story event, not wired to any event yet): her kept progression into `levels / xp / heroSkills /
statPointAllocations / promotions` + the `recruited:Isolde` flag, once (`interlude.isoldeRecruited`). Equipment, consumables,
Ember and statuses do not transfer (the recruitment design decides those).

## In the game

- World map: Hablock's pin shows in every mode; locked while the gate is shut (`OverworldStage::locationStatus`); a click says why
  ("As Ruínas estão fechadas: termine antes as missões de Salazar."). Open + NOT_STARTED: `interludeBegin`, the save written,
  the first chapter map's briefing opens. ACTIVE: the chapter's pending map opens (a chapter left half-way, or a save loaded
  mid-chapter, resumes at its map: the pending mission is the checkpoint). COMPLETED: the Ruins are an
  ordinary location (their four missions) whatever the chapter's state.
- A fight: `setUpParty` makes the party exactly the chapter's three while ACTIVE (every present hero on the map leaves);
  `setUpExplore` makes Isolde the leader. Levels, XP, bags, gear come from the save's (historical) fields as for any fight.
- After a chapter mission is won (`finishCampaignFight`) or its free-roam map left by the waypoint (`markVisited`):
  `interludeAdvance`: the next map pending, or the chapter complete; then the world map opens on Hablock and the
  note "Interlúdio concluído: o grupo voltou ao presente."

## Step 3: the vertical slice (placeholders, 2026-10-25: "cria qualquer placeholder depois crio em cima")

The whole chapter as one playable path. The maps are mine to make (the user, 2026-10-25: "eu não tenho mapas de cidade nenhuma, você
vai criar"); the panorama / ground photos of the city are theirs, later.
1. `interlude-city` (`content/maps/ember/interlude-city006.json`, `tools/scripts/maps/make_interlude_city.py`; 001 - 005 were the
   first cuts, 60 x 45 on the base tile with photographs for houses, and stay unused). The user, 2026-12-11: "add proper tiles and
   expand the city with actuall walls and not 2D houses". The walled city, 104 x 78: the muralha (the Monastery kit's rampart, open
   air) with a four-hex gate at each end of the N-S avenue (south: the party's entry; north: the passage out), the ring road, the
   two avenues crossing at the plaza (the saint's statue, benches, lamps, four trees), the side streets; NW the market (the forge,
   the tavern, shops and storehouses in the Inn's wall kit, the market square with nine stalls); NE the noble quarter in the
   Watchtower's stone kit (the Salazar family's house, two rooms, facing its hedged garden; the fine houses on grass; the north
   gate's guardhouse); SW the poor quarter in the Farmlands' plaster kit (small houses packed close, the south gate's guardhouse);
   SE the temple in the Monastery kit (nave with pillars, pews, altar, sacristy, a four-hex gate onto a paved forecourt) and the
   priests' houses. 46 houses, every one built (walls, windows, a door that opens, a wall torch, furniture) and roofed by the game
   (`roofedRooms`); only 3D pieces (the script stops on a piece the catalogue does not mark 3D). Ground: the set `hablock-city-v01`
   (`engine/world/GroundAssets.h`): cobbles on the streets, flagstones on the squares and in the stone houses, packed earth in the
   yards; planks (nave 91) in the timber houses, grass (plains 73) in the gardens and outside the wall. Fifteen townsfolk, each with
   a look of its own, nobody of the party. `content/interlude/city-plan.json` holds the geography (walls, gates, streets, plaza,
   districts, landmarks) the present-day Ruins must follow. Opens with `interlude-city-opening` (Isolde walks up the avenue, the two
   turn to her, three lines). The passage inside the north gate (floor connector at (52, 3)) marks the map done for the chapter
   (main.cpp connector branch -> markVisited -> interludeAdvance) and opens the fight with the party inside the north gate.
   Still missing as 3D pieces (none exists; the old map had them as 2D cards, left out): a fountain, a well, carts and a covered
   wagon, a notice board, the temple's spires, knight statues, troughs, firewood.
2. `interlude-placeholder` (`interlude-placeholder005.json`, the same generator): the same city as a rout mission, the party inside
   the north gate, seven foes on the avenue, the plaza and the temple's forecourt; opens with `interlude-placeholder-opening` (young
   Salazar turns, two lines); the turn loop holds until the scene ends; winning completes the chapter (finishCampaignFight ->
   interludeAdvance -> interludeComplete) and the world map opens on Hablock.
Blocking on these maps follows the rule of 2026-10-25: only barricades and architecture walls block; houses and props never.
A defeat keeps the fight pending ("Tentar de novo" / the briefing again); a save loaded mid-chapter resumes at its pending map.

## Checks

```
Cooker check-interlude content/interlude.json content/data/overworld.json content/data/campaign.json
```
runs the cycle on synthetic saves: an old save is NOT_STARTED; no quest listed = open, Modo teste follows the same gate, the flag opens it,
a required quest not done keeps it shut and done opens it; begin puts exactly the three in (the present's numbers gone, `completed`
untouched, the flags set); a second begin is refused; a fight's gains; advance through the missions; complete restores every
party field byte for byte, keeps Isolde's level 4 / 120 XP / skill / points, leaves Salazar untouched and Selene out; begin is
refused for ever after; recruitment once, at her kept level; a save left ACTIVE resumes at its pending mission.

Captures: `--title --title-screen map --save-bank <copy> --map-ui enter:hablock` (the gate and the start on a copy of a bank),
`--title --title-screen mission:interlude-placeholder --save-bank <that copy>` (the chapter's fight with the three).
