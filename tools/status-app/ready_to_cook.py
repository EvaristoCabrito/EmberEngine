"""What waits for the cook (the user, 2026-12-07 9:50 PM: "deixa uma sessão de ready to cook com quais arquivos vão acumulando para não se
perder, como agora que o cara fez o cook sem ground e panorama"). The same list the app shows and the Cook button cooks
(build/video-cut/cook-button.py):

- ground and panoramas: every ground tile (content/assets/game/ground-*), map background, backdrop (content/backdrops) and
  content/data/board.json newer than the newest ground pack (build/ground/ground-v*.pak);
- sprites: every unit apply written down for the cook (build/video-cut/deferred-apply.jsonl), the manifest
  (build/sprites/battle.sprites.json) when it is newer than the newest sprite pack, and every frame folder of the manifest written
  after that pack (a set cut again).
"""
import glob
import mmap
import json
import os
import re
import time

ROOT = r"C:\EmberEngineB"
GAME = os.path.join(ROOT, "content", "assets", "game")
DEFERRED = os.path.join(ROOT, "build", "video-cut", "deferred-apply.jsonl")
MANIFEST = os.path.join(ROOT, "build", "sprites", "battle.sprites.json")
MESH_JOBS = os.path.join(ROOT, "build", "meshes", "status-mesh-cook.json")
MISTY_MAPS = os.path.join(ROOT, "build", "ground", "misty-caves-v01-maps", "publish.json")
FARMLANDS_FLOORS = os.path.join(ROOT, "build", "ground", "farmlands-oak-floor-v01-publish.json")
ROOT_SANCTUARY_MAPS = os.path.join(ROOT, "build", "ground", "root-sanctuary-v02-publish.json")
_cache = {"at": 0, "r": None}


def _mt(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


def _newest(paths):
    paths = [p for p in paths if _mt(p)]
    return max(paths, key=_mt) if paths else None


def mesh_jobs():
    if not os.path.isfile(MESH_JOBS):
        return []
    with open(MESH_JOBS, encoding="utf-8") as f:
        jobs = json.load(f)
    with open(os.path.join(ROOT, "content", "maps", "active.json"), encoding="utf-8-sig") as f:
        active = json.load(f)
    return [job for job in jobs if not job.get("awaitingPreview", False)
            and (not os.path.isfile(os.path.join(ROOT, job["pack"]))
                 or (job.get("map") and active.get(job["map"], 0) < job["revision"]))]


def sync_mesh_panel():
    """Publish current mesh jobs to the page served by an already-running STATUS."""
    page = os.path.join(os.path.dirname(__file__), "index.html")
    jobs = [{key: job[key] for key in ("label", "model", "pack")} for job in mesh_jobs()]
    payload = json.dumps(jobs).replace("<", "\\u003c").encode("ascii")
    with open(page, "rb") as f:
        original = f.read()
    pattern = rb'(<script type="application/json" id="pendingMeshJobs">)[^\r\n]*(</script>)'
    updated, count = re.subn(pattern, lambda m: m[1] + payload + m[2], original)
    if count != 1:
        raise ValueError("STATUS mesh list placeholder missing")
    if updated != original:
        temp = page + "." + str(os.getpid()) + ".tmp"
        with open(temp, "xb") as f:
            f.write(updated)
        os.replace(temp, page)


def scan():
    gpak = _newest(glob.glob(os.path.join(ROOT, "build", "ground", "ground-v*.pak")))
    g_at = _mt(gpak) if gpak else 0
    roots = glob.glob(os.path.join(GAME, "ground-*")) + [os.path.join(GAME, "map-backgrounds"), os.path.join(ROOT, "content", "backdrops")]
    gfiles = []
    for d in roots:
        for r, _, fs in os.walk(d):
            for f in fs:
                p = os.path.join(r, f)
                if _mt(p) > g_at:
                    gfiles.append((_mt(p), os.path.relpath(p, ROOT)))
    # Misty Caves' pending map revisions no longer list their tiles as new (the user, 2026-12-09 11:18 AM: "the cook is being a bit
    # weird its like he stopped on its own and now it started over when i clicked cook"): with the revision waiting for tiles not yet
    # built, every Cook re-packed the same 1.4 GB ground pack (v112-v115 the same bytes) and the list showed 39 files waiting forever.
    # Their tiles count like any ground file (newer than the newest pack); the Cook tries the revision on the newest pack every time.
    def pending_maps(manifest):
        if not os.path.isfile(manifest):
            return []
        with open(manifest, encoding="utf-8") as f:
            maps = json.load(f)
        with open(os.path.join(ROOT, "content", "maps", "active.json"), encoding="utf-8-sig") as f:
            active = json.load(f)
        pending = [job["file"] for job in maps if active.get(job["map"], 0) < job["revision"]]
        # A revision selected before cooking can still lack both of its packs.
        selected = [j for j in maps if j.get("meshPack") and active.get(j["map"]) == j["revision"]]
        if not selected:
            return pending

        def contains(path, keys):
            try:
                with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
                    return all(data.rfind(key.encode()) >= 0 for key in keys)
            except (OSError, ValueError, TypeError):
                return False

        assets = sorted({key for j in selected for key in j["assets"]})
        layers = [key.split("/")[-2] for key in assets if key.startswith("ground/layer/")]
        missing = not contains(gpak, assets)
        for exe in ("Cooker.exe", "Sandbox.exe"):
            binary = os.path.join(ROOT, "build", "release", "bin", exe)
            if not contains(binary, layers):
                pending.append("Santuário · recompilar " + exe + " para as camadas de chão")
            elif exe == "Cooker.exe" and missing and not gfiles:
                gfiles.append((_mt(binary), "Santuário · camadas de chão ausentes no pacote"))
        pending.extend(j["file"] for j in selected if missing or not os.path.isfile(os.path.join(ROOT, j["meshPack"])))
        return pending
    misty_maps = pending_maps(MISTY_MAPS)
    farmlands_maps = pending_maps(FARMLANDS_FLOORS)
    sanctuary_maps = pending_maps(ROOT_SANCTUARY_MAPS)
    board = os.path.join(ROOT, "content", "data", "board.json")
    if _mt(board) > g_at:
        gfiles.append((_mt(board), os.path.relpath(board, ROOT)))
    gfiles.sort(reverse=True)

    spak = _newest([os.path.join(ROOT, "build", "sprites", n) for n in ("battle.pak", "battle-new.pak")])
    s_at = _mt(spak) if spak else 0
    units = []
    if os.path.exists(DEFERRED):
        for ln in open(DEFERRED, encoding="utf-8"):
            try:
                row = json.loads(ln)
            except ValueError:
                continue
            units.append({"heroes": row.get("heroes", []), "sets": row.get("sets", []), "since": _mt(DEFERRED)})
    recut = []
    try:
        m = json.load(open(MANIFEST, encoding="utf-8"))
        seen = set()
        for st in m.get("sets", []):
            for c in st.get("clips", []):
                pat = ((c.get("frames") or {}).get("pattern") or "")
                d = os.path.dirname(pat)
                if d and d not in seen:
                    seen.add(d)
                    t = _mt(os.path.join(GAME, d))
                    if t > s_at:
                        recut.append((t, st.get("name"), c.get("name")))
    except (OSError, ValueError):
        pass
    recut.sort(reverse=True)
    return {
        "meshes": mesh_jobs(),
        "ground": {"pack": os.path.basename(gpak) if gpak else None, "packAt": g_at, "files": [f for _, f in gfiles],
                   "mistyPending": bool(misty_maps), "mistyMaps": misty_maps, "farmlandsMaps": farmlands_maps,
                   "sanctuaryMaps": sanctuary_maps, "packPath": gpak},
        "sprites": {"pack": os.path.basename(spak) if spak else None, "packAt": s_at, "units": units,
                    "manifestNewer": _mt(MANIFEST) > s_at, "recut": [{"set": s, "clip": c, "at": t} for t, s, c in recut]},
    }


def cached(ttl=60):
    """For the page (every 10 s): the folders are read once a minute."""
    if _cache["r"] is None or time.time() - _cache["at"] > ttl:
        _cache["r"], _cache["at"] = scan(), time.time()
    result = _cache["r"]
    ground = result["ground"]
    # Show pending map publication in STATUS without asking Cooker to repack unchanged textures.
    return {**result, "ground": {**ground, "files": ground["mistyMaps"] + ground["farmlandsMaps"] + ground["sanctuaryMaps"] + ground["files"]}}


def anything(r):
    return bool(r["meshes"] or r["ground"]["files"] or r["ground"]["mistyPending"] or r["ground"]["farmlandsMaps"] or r["ground"]["sanctuaryMaps"]
                or r["sprites"]["units"] or r["sprites"]["manifestNewer"] or r["sprites"]["recut"])
