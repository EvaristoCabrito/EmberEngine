"""The Mid Horror's own class (the user, 2026-12-10: "C:\\Users\\evari\\Desktop\\Characters\\Monsters\\Mid Horror new monster type C to me
made with Mama crop tek"; every new unit gets its own class, memory new-units-own-class). Idempotent.

Working numbers, the user's to set: rank C (docs/ENEMY_RANKS.md), the rank C creatures' stats row (the Ember Mushroom's and the Fire
Witch's), 1 hex, mov 4, a 1D8 claw, the Embered Zombie's Fagulha twice a fight ("dá o ember basico do zumbi 2x"), its special emberAreaStrike.

    python -I tools/scripts/data/add_mid_horror_class.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
KEY, SPRITE = "midHorror", "mid-horror"
ABOUT = ("A new unit from the user's videos (Desktop\\Characters\\Monsters\\Mid Horror; the user, 2026-12-10: \"Mid Horror new monster type C "
         "to me made with Mama crop tek\"). Working numbers, the user's to set: rank C, the rank C creatures' stats row, 1 hex, mov 4, a 1D8 "
         "claw; the Embered Zombie's Fagulha twice a fight (the user, 2026-12-10: \"dá o ember basico do zumbi 2x para começar\"); its special = Golpe "
         "de Brasa em Área (emberAreaStrike): the goose's arc, then the arc burns with ember for 3 rounds.")


def load(rel):
    return json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))


def save(rel, data):
    p = os.path.join(ROOT, rel)
    nl = open(p, encoding="utf-8").read().endswith("\n")
    open(p, "w", encoding="utf-8").write(json.dumps(data, indent=2, ensure_ascii=False) + ("\n" if nl else ""))


# ember-classes.json does not read back the same through json: the entry goes in as text after the Three-headed Goose's, same layout
p = os.path.join(ROOT, "content", "ember-classes.json")
text = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in text else "\n"
ec = json.loads(text)
entry = {"name": "Horror Médio", "nameEn": "Mid Horror", "role": "Abominação", "sprite": SPRITE, "size": 1, "mov": 4, "strikesWith": "atk",
         "weapon": {"dice": 1, "faces": 8, "bonus": 0, "minRange": 1, "maxRange": 1}, "resistances": {}, "spells": {"tier3": 2}, "spellList": ["emberSpit"],
         "about": ABOUT}
if KEY not in ec["classes"]:
    at = text.index(nl + '  "threeHeadedGoose": {')
    _, end = json.JSONDecoder().raw_decode(text, text.index("{", at))
    body = json.dumps(entry, indent=1, ensure_ascii=False).replace("\n", nl + "  ")
    text = text[:end] + f',{nl}  "{KEY}": ' + body + text[end:]
    assert json.loads(text)["classes"][KEY]["sprite"] == SPRITE
    open(p, "w", encoding="utf-8", newline="").write(text)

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
print("class", KEY, "written: rank C, 1 hex, mov 4, 1D8, the rank C creatures' stats")
