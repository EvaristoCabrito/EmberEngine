"""The Lurking Horror's own class (the user, 2026-12-12: "C:\\Users\\evari\\Desktop\\Horrors\\Lurking Horror",
"its a C- you can register as a new unit"). Idempotent.

Working numbers, the user's to set: rank C- (docs/ENEMY_RANKS.md: 1.875 per level, between D+ and C), stats halfway between
Embered Zombie (D) and Mid Horror (C), 1 hex, mov 4, a 1D8 claw, and Fagulha (emberSpit) twice a fight for its EmberCasting pose.

    python -I tools/scripts/data/add_lurking_horror_class.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
KEY, SPRITE = "lurkingHorror", "lurking-horror"
ABOUT = (
    'A new unit from the user\'s videos (Desktop\\Horrors\\Lurking Horror; the user, 2026-12-12: "its a C- you can register as a new unit"). '
    "Working numbers, the user's to set: rank C- (1.875 a level), stats between Embered Zombie (D) and Mid Horror (C), "
    "1 hex, mov 4, a 1D8 claw, and Fagulha (emberSpit) twice a fight (tier 3) for its EmberCasting animation."
)


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def save(rel, data):
    p = os.path.join(ROOT, rel)
    raw = open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    trail = raw.endswith(("\n", "\r\n"))
    out = json.dumps(data, indent=2, ensure_ascii=False).replace("\n", nl) + (nl if trail else "")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(out)


p = os.path.join(ROOT, "content", "ember-classes.json")
text = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in text else "\n"
ec = json.loads(text)
entry = {
    "name": "Horror à Espreita",
    "nameEn": "Lurking Horror",
    "role": "Abominação",
    "sprite": SPRITE,
    "size": 1,
    "mov": 4,
    "strikesWith": "atk",
    "weapon": {"dice": 1, "faces": 8, "bonus": 0, "minRange": 1, "maxRange": 1},
    "resistances": {},
    "spells": {"tier3": 2},
    "spellList": ["emberSpit"],
    "about": ABOUT,
}
if KEY not in ec["classes"]:
    at = text.index(nl + '  "midHorror": {')
    _, end = json.JSONDecoder().raw_decode(text, text.index("{", at))
    body = json.dumps(entry, indent=1, ensure_ascii=False).replace("\n", nl + "  ")
    text = text[:end] + f',{nl}  "{KEY}": ' + body + text[end:]
    assert json.loads(text)["classes"][KEY]["sprite"] == SPRITE
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)

cs = load("content/data/class-stats.json")
row_d = cs["classes"]["emberedZombie"]
row_c = cs["classes"]["emberMushroom"]
cs["classes"][KEY] = [[round((a + b) / 2) for a, b in zip(rd, rc)] for rd, rc in zip(row_d, row_c)]
save("content/data/class-stats.json", cs)

cl = load("content/data/classes.json")
cl["classes"][KEY] = {"mov": 4}
save("content/data/classes.json", cl)

er = load("content/enemy-ranks.json")
er["classes"][KEY] = "C-"
save("content/enemy-ranks.json", er)

print(f"class {KEY} written: rank C-, 1 hex, mov 4, 1D8, emberSpit x2, stats between D and C")
