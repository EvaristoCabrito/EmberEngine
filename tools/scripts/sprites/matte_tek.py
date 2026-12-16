"""Which matte a folder gets (the user, 2026-12-10): one rule for video_matte.py, video_sprite.py and the status app's cards.

  creatures, monsters, animals            BiRefNet on the CPU (the Familiar's matte; 12-13: VideoMaMa never on creatures)
  any folder with matte-cpu.txt           BiRefNet on the CPU (12-14: the lesser units in bulk on the CPU)
  weapons/effects part of a human clip    VideoMaMa (graphics card), only inside the weapons mask
  every human, Aldric and Vespera V3 too  MatAnyone 2 (graphics card) "depois só matanyone2"; "aldric vai no matanyone2";
                                                                      12-10 remake of every video sprite: "Sim, todos entram"

MATTE_TEK=birefnet|matanyone2|videomama in the environment forces one. No new folder goes into BIREFNET_NOW without his word.
"""
import os
import re

CREATURE = re.compile(r"goose|ganso|planta|plant|sapling|wolf|lobo|beetle|besouro|bat\b|morcego|spider|aranha|troll|horse|cavalo|"
                      r"mushroom|cogumelo|slime|birolho|hydra|hidra|stag|cervo|dog|cao|crawler|rat\b|rato|serpent|snake|cobra|"
                      r"firebird|rocco|familiar|golem|elemental|bird|ave|worm|verme|scorpion|escorpi|"
                      r"horror|"  # the Mid Horror (the user, 2026-12-10: "new monster type C ... made with Mama crop tek")
                      # the user, 12-10 evening ("Sim, VideoMaMa"): the ox, the boar, the swamp deer, the mosquito and the
                      # Radiant Familiar are creatures too; the name rule had sent them to MatAnyone 2
                      r"blue-ox|\box\b|boar|javali|deer|veado|mosquito|radiant|"
                      # the user, 12-10 evening: "todos não humanos vão de mama": the summons, the shell, the mushroom man, the
                      # skeleton, the sahagin, the nekomata, the omnieye
                      r"apostasis|hypostasis|telesm|mush|skeleton|sahagin|nekomata|omnieye|"
                      # the user, 12-11 5:38 PM: "VideoMaMa for ... monsters": the Groks Aparition (and the old Apparition) are monsters
                      r"aparition|apparition|ghost|fantasma", re.I)
# the user, 12-10 4:15 PM: "nunca mais biritnet"; "o que não está pronto" = off BiRefNet too: Voss EX and Isolde's 3/4 go to
# MatAnyone 2; only Vespera v3's natural cut, already done, keeps its BiRefNet matte (nothing new is matted there)
# the user, 12-10 evening: the full GPU remake of every video sprite, "Sim, todos entram" (Garam, Neera V1, Kael, Vespera V3
# too): Vespera V3 leaves BiRefNet as well; nothing is matted on BiRefNet any more (MATTE_TEK=birefnet only on his word)
BIREFNET_NOW = re.compile(r"(?!)")
NAMES = {"birefnet": "BiRefNet (CPU)", "matanyone2": "MatAnyone 2 (graphics card)", "videomama": "VideoMaMa (graphics card)",
         "junto": "MatAnyone 2 body + VideoMaMa weapons/effects, joined (graphics card)"}


def matte_tek(out, video=""):
    """Creatures/monsters -> VideoMaMa; every human -> the clean MatAnyone 2 body, and "junto" where its weapons were marked (the user,
    2026-12-11 5:38 PM + 7:25 PM: the body on MatAnyone 2; from VideoMaMa only what is missing, only inside the weapons;
    video_matte.run_junto). The parts of a junto clip (its _corpo-matanyone2 / _armas-so-videomama subfolders) keep their own model."""
    forced = os.environ.get("MATTE_TEK", "").strip().lower()
    if forced in NAMES:
        return forced
    where = f"{out} {os.path.basename(str(video))}".replace("\\", "/")
    if re.search(r"_corpo-matanyone2/?\s", where + " "):
        return "matanyone2"
    if re.search(r"_armas-(efeitos|so)-videomama/?\s", where + " "):
        return "videomama"
    # CPU (the user, 2026-12-13 ~7:20 PM: "Video Mama não funciona para criatura, isso é lenda, todas ficaram péssimas"; "ele só faz
    # máscara para efeitos e armas"; 12-14 3 AM: "o que ficou bom na CPU vai continuar", the lesser units in bulk on the CPU): every
    # creature, and any folder marked with matte-cpu.txt, gets the Familiar's matte, BiRefNet general on the processor. The cut then
    # keeps that matte (video_sprite.ensure_new_matte returns on "birefnet"), never mattes it again on the card.
    d0 = out if os.path.isabs(str(out)) else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), str(out))
    if CREATURE.search(where) or os.path.exists(os.path.join(d0, "matte-cpu.txt")):
        return "birefnet"
    if BIREFNET_NOW.search(where):
        return "birefnet"
    # the join only where the clip's weapons were marked (12-11 ~7:25 PM: "só a parte que está faltando"): SAM2 weapons-only guide +
    # VideoMaMa in <clip>/_armas-so-videomama (made by marking the weapons, build/video-cut/neera-ver-aqui/armas-so.py); without it
    # the clean MatAnyone 2 body alone
    d = out if os.path.isabs(str(out)) else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), str(out))
    if os.path.exists(os.path.join(d, "armas.json")) or os.path.isdir(os.path.join(d, "_armas-so-videomama")):
        return "junto"
    return "matanyone2"
