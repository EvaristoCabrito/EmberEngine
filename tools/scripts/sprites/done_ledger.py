"""No cut is ever done twice (the user, 2026-12-05 1:02 PM: "eu já falei que esse app era para corrigir isso", "chega de fazer esses
dupes"). Salazar's colour job, started again after the PC went down, cut base, atk and hit a second time with the same settings.

Every finished cut (video_sprite.py, each clip of its --only list, or "*" for a whole set) is written to build/heavy-turn/done-cuts.jsonl
with a fingerprint of its spec (the spec file's bytes, its frames folder's newest file). A cut whose every clip is already there with the
same fingerprint is skipped before it takes the cut turn: it prints why and ends with 0, so the script that started it goes on to its next
step. A changed spec or new frames give a new fingerprint and cut again. CUT_FORCE=1 cuts anyway.
"""
import hashlib
import json
import os
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
LEDGER = os.path.join(ROOT, "build", "heavy-turn", "done-cuts.jsonl")


def _parse(argv):
    """(spec path, [clips] or ["*"], other flags) of a video_sprite.py command line."""
    spec, clips, flags, i = None, None, [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--only" and i + 1 < len(argv):
            clips = [c for c in argv[i + 1].split(",") if c]
            i += 2
            continue
        if a.startswith("-"):
            flags.append(a)
        elif spec is None:
            spec = a
        i += 1
    if spec and not os.path.isabs(spec):
        spec = os.path.join(ROOT, spec)
    return (os.path.normcase(os.path.normpath(spec)) if spec else None), (clips or ["*"]), sorted(flags)


def _fingerprint(spec, clip):
    """The spec's bytes + the newest frame of the clip's own frames folder ("src"; every clip's for "*"): a new matte is new work."""
    try:
        raw = open(spec, "rb").read()
    except OSError:
        return None
    h = hashlib.sha1(raw)
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
        for c in d.get("clips") or []:
            if clip != "*" and c.get("clip") != clip:
                continue
            src = c.get("src") or (os.path.dirname(c["pngPattern"]) if isinstance(c.get("pngPattern"), str) else None)
            if isinstance(src, str) and src:
                p = src if os.path.isabs(src) else os.path.join(ROOT, src)
                if os.path.isdir(p):
                    h.update(f"{c.get('clip')}:{max((e.stat().st_mtime for e in os.scandir(p)), default=0)}".encode())
    except (ValueError, OSError, AttributeError):
        pass
    return h.hexdigest()


def _fingerprint2(spec, clip):
    """Only what this clip's cut reads (the user, 2026-12-07: Vespera's idle cut three times; her scripts rewrite cut.json, the other
    clips' ranges and its notes, so the whole file's bytes changed and the same cut looked new): the spec's settings without its notes,
    this clip's own entry, and the newest frame of its frames folder."""
    try:
        d = json.load(open(spec, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    top = {k: v for k, v in d.items() if k != "clips" and k != "about" and not k.lower().endswith("note")}
    mine = [c for c in d.get("clips") or [] if isinstance(c, dict) and (clip == "*" or c.get("clip") == clip)]
    h = hashlib.sha1(json.dumps([top, mine], sort_keys=True, ensure_ascii=False).encode("utf-8"))
    for c in mine:
        src = c.get("src") or (os.path.dirname(c["pngPattern"]) if isinstance(c.get("pngPattern"), str) else None)
        if isinstance(src, str) and src:
            p = src if os.path.isabs(src) else os.path.join(ROOT, src)
            try:
                if os.path.isdir(p):
                    h.update(f"{c.get('clip')}:{max((e.stat().st_mtime for e in os.scandir(p)), default=0)}".encode())
            except OSError:
                pass
    return "2:" + h.hexdigest()


_SEEN = {}      # spec, clip -> the fingerprints read when the cut began (recorded as they were then, not as the file is at the end)


def _rows():
    try:
        with open(LEDGER, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []


def _alive(pid):
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return code.value == 259


def _parent_start():
    """When the script that started this cut started (epoch seconds), or None."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, os.getppid())
    if not h:
        return None
    t = [wintypes.FILETIME() for _ in range(4)]
    ok = k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
    k.CloseHandle(h)
    if not ok:
        return None
    return ((t[0].dwHighDateTime << 32) | t[0].dwLowDateTime) / 1e7 - 11644473600


def lock_path(spec):
    """A cut started beside the line to save time (the user, 12-11 3:45 PM: "não tem jeito de acelerar esse corte dos lobos?", "bota
    tudo") holds this file while it cuts: build/heavy-turn/cutting/<spec's hash>.pid."""
    return os.path.join(os.path.dirname(LEDGER), "cutting", hashlib.sha1(os.path.normcase(os.path.abspath(spec)).encode()).hexdigest() + ".pid")


def already(argv):
    """True when every clip this command cuts is in the ledger with the same fingerprint. CUT_FORCE=1 ("cut it again") still skips what
    was cut during this very run (written down after the script that started this cut began): a tier cut beside the line counts, and
    one being cut beside the line right now is waited for first."""
    spec, clips, flags = _parse(argv)
    if not spec:
        return False
    since = None
    if os.environ.get("CUT_FORCE"):
        lp = lock_path(spec)
        while True:
            try:
                pid = int(open(lp, encoding="utf-8").read().strip() or 0)
            except (OSError, ValueError):
                break
            if not pid or pid == os.getppid() or not _alive(pid):
                break
            time.sleep(15)
        since = _parent_start()
        if since is None:
            return False
    fl = " ".join(flags)
    have = set()
    for r in _rows():
        if since is not None and (r.get("at") or 0) < since:
            continue
        for k in ("fp", "fp2"):
            if r.get(k):
                have.add((r.get("spec"), r.get("clip"), r.get("flags", ""), r[k]))
    out = True
    for c in clips:
        fp, fp2 = _fingerprint(spec, c), _fingerprint2(spec, c)
        _SEEN[(spec, c)] = (fp, fp2)
        if not ((fp and (spec, c, fl, fp) in have) or (fp2 and (spec, c, fl, fp2) in have)):
            out = False
    return out


def record(argv, note=""):
    spec, clips, flags = _parse(argv)
    if not spec:
        return
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as f:
        for c in clips:
            fp, fp2 = _SEEN.get((spec, c)) or (_fingerprint(spec, c), _fingerprint2(spec, c))
            if fp or fp2:
                f.write(json.dumps({"spec": spec, "clip": c, "flags": " ".join(flags), "fp": fp, "fp2": fp2, "at": time.time(),
                                    "when": time.strftime("%m-%d %I:%M %p"), "note": note}) + "\n")
