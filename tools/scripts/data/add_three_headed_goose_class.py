"""The Three-headed Goose's own class (the user, 2026-12-09: "faz essa criatura poderosa Type C então", the videos in
Desktop\\Characters\\Monsters\\3 Headed Goose; every new unit gets its own class, memory new-units-own-class). Idempotent.

Working numbers, the user's to set: rank C (docs/ENEMY_RANKS.md: skills 2.0 per level), the stats row of the game's rank C creatures
(the Ember Mushroom's and the Fire Witch's, class-stats.json), a 2-hex body (12-09), mov 4, a 1D8 blow on every foe round it but behind (areaStrike) (his attack video is "AOEATT": the pose is cut
whole; the game has no class field for a blow on every hex round him, so the blow strikes one target until that is asked), no spells.
The editor catalog entry is written after his art is applied (it reads the roster's idle pose).

    python -I tools/scripts/data/add_three_headed_goose_class.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
KEY, SPRITE = "threeHeadedGoose", "three-headed-goose"
ABOUT = ("A new unit from the user's videos (Desktop\\Characters\\Monsters\\3 Headed Goose; the user, 2026-12-09: \"faz essa criatura "
         "poderosa Type C\"). Working numbers, the user's to set: rank C, the rank C creatures' stats row, a 2-hex body (12-09), mov 4, a 1D8 blow on every foe round it but behind (areaStrike), no spells.")


def load(rel):
    return json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))


def save(rel, data):
    p = os.path.join(ROOT, rel)
    nl = open(p, encoding="utf-8").read().endswith("\n")
    open(p, "w", encoding="utf-8").write(json.dumps(data, indent=2, ensure_ascii=False) + ("\n" if nl else ""))


# ember-classes.json does not read back the same through json: the entry goes in as text after the Skeleton Warrior's, in the same layout
p = os.path.join(ROOT, "content", "ember-classes.json")
text = open(p, encoding="utf-8").read()
ec = json.loads(text)
entry = {"name": "Ganso de Três Cabeças", "nameEn": "Three-headed Goose", "role": "Fera", "sprite": SPRITE, "size": 2, "footprintOffsets": [{"dx": 0, "dy": 0}, {"dx": 1, "dy": 0}], "mov": 4,
         "strikesWith": "atk", "weapon": {"dice": 1, "faces": 8, "bonus": 0, "minRange": 1, "maxRange": 1}, "resistances": {},
         "spells": {}, "spellList": [], "about": ABOUT}
if KEY not in ec["classes"]:
    at = text.index('\n  "skeletonWarrior": {')
    _, end = json.JSONDecoder().raw_decode(text, text.index("{", at))
    body = json.dumps(entry, indent=1, ensure_ascii=False).replace("\n", "\n  ")
    text = text[:end] + f',\n  "{KEY}": ' + body + text[end:]
    assert json.loads(text)["classes"][KEY]["sprite"] == SPRITE
    open(p, "w", encoding="utf-8").write(text)

cs = load("content/data/class-stats.json")
assert cs["classes"]["emberMushroom"] == cs["classes"]["witch"]
cs["classes"][KEY] = cs["classes"]["emberMushroom"]
save("content/data/class-stats.json", cs)

cl = load("content/data/classes.json")
cl["classes"][KEY] = {"mov": 4}
save("content/data/classes.json", cl)

er = load("content/enemy-ranks.json")
er["classes"][KEY] = "C"
save("content/enemy-ranks.json", er)
print("class", KEY, "written: rank C, mov 4, 1D8, the rank C creatures' stats")
