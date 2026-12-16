"""2026-12-05 11:40 AM, the user: "um corte e um matte sempre foi assim" — TWO lines: ONE matte (any model run) and ONE cut at a time,
each first come first served (kind_of). The text below was written for one-at-a-time and holds for each line.

ONE heavy job at a time on this PC, whoever started it (the user, 2026-12-05, after the PC shut itself down at 9:01 AM with a matte,
two cuts and more running together: "stop fucking doing all heavy processes at once", "nao e a placa de video pesando é o CPU a placa
queima de ficar desligando assim").

Every heavy run calls enter() before its work: video_matte.py, video_sprite.py (through cut_turn.py), hair_hr_matte.py, hr_matte.py,
vit_matte.py. It writes build/heavy-turn/<pid>.json when it arrives and goes only when no run that arrived before it is still alive:
first come, first served, one at a time, mattes and cuts in the same line. No heavy run starts while Cooker.exe runs either.

Nothing running is stopped: this only holds runs that have not started their work. A run started by a heavy run that holds the turn
(the matte's graphics-card copy, the cut's Cinemática copy) is inside its parent's turn and never waits (HEAVY_TURN_HELD).
While it waits it also writes build/video-cut/cut-turn/<pid>.json, which the status app shows as "waiting for the heavy turn".
"""
import atexit
import ctypes
import json
import os
import subprocess
import time
from ctypes import wintypes

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DIR = os.path.join(ROOT, "build", "heavy-turn")
SHOW = os.path.join(ROOT, "build", "video-cut", "cut-turn")

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.restype = wintypes.HANDLE


def _created(pid):
    """The process's creation time (FILETIME as an int), None when it is gone: a reused pid never counts as the old run."""
    h = _k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        code = wintypes.DWORD()
        if not _k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
            return None
        c, e, k, u = (wintypes.FILETIME() for _ in range(4))
        if not _k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
            return None
        return (c.dwHighDateTime << 32) | c.dwLowDateTime
    finally:
        _k32.CloseHandle(h)


def _cooking():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Cooker.exe", "/NH"], capture_output=True, text=True,
                         creationflags=0x08000000).stdout
    return "cooker.exe" in out.lower()


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260)]


def _ancestors(pid):
    """This process's parents, grandparents... (pids), read from one Windows process snapshot."""
    parent = {}
    _k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = _k32.CreateToolhelp32Snapshot(0x2, 0)
    try:
        e = _PE()
        e.dwSize = ctypes.sizeof(_PE)
        ok = _k32.Process32First(snap, ctypes.byref(e))
        while ok:
            parent[e.th32ProcessID] = e.th32ParentProcessID
            ok = _k32.Process32Next(snap, ctypes.byref(e))
    finally:
        _k32.CloseHandle(snap)
    out, p = [], parent.get(pid)
    while p and p not in out and len(out) < 20:
        out.append(p)
        p = parent.get(p)
    return out


def _inside_a_turn():
    """HEAVY_TURN_HELD is honoured only for a run really started inside a run that holds a ticket (build/heavy-turn/<pid>.json of a
    parent): an agent that set it by hand in a launch line ("set HEAVY_TURN_HELD=1&& python ...") jumped the user's whole line and
    ran unseen (the user, 12-13: "o APP NUNCA ME OBEDECE e nunca segue as minhas prioridades"); such a run now waits its turn."""
    try:
        return any(os.path.exists(os.path.join(DIR, f"{a}.json")) for a in _ancestors(os.getpid()))
    except Exception:  # noqa: BLE001
        return True


def _drop(path):
    try:
        os.remove(path)
    except OSError:
        pass


import re as _re

# THE LINE IS ONLY MATTE, CUT AND COOK (the user, 2026-12-15: "ele só controla MATTE CUT AND COOK, todo o resto funciona normalmente sem
# fila sem esperar sem travar"): a render, a 3D build, ForgeForU, a ground compile or any other run goes at once, never waits here
_LINE_WHAT = _re.compile(r"^\s*(run:\s*)?(matte|cut|cook|corte|cortar|recorte|teste)\b|matanyone|videomama|\bmama\b|sam2|rembg|birefnet|"
                         r"mateforu|video_matte|video_sprite|cpu_receita", _re.I)


def in_line(what):
    return bool(_LINE_WHAT.search(str(what or "")))


def kind_of(what):
    """Two lines, one run each at a time (the user, 2026-12-05 11:40 AM: "um corte e um matte sempre foi assim"): "cut" for
    video_sprite.py, "matte" for every model run (video_matte, hair_hr_matte, hr_matte, vit_matte)."""
    return "cut" if str(what).startswith("cut ") else "matte"


def clip_gate(kind="matte", what=""):
    """THE HOUR at a clip's door (the user, 2026-12-10 4:40 PM: "quando eu pedir mudar para cut, a placa de video libera"): before a new
    clip starts on the graphics card, waits while it is the other hour (build/heavy-turn/mode.json, the status app's button). A job
    that took its turn once for many clips (wolves-mama.py) and a matte inside a cut (video_sprite.py's new matte) call it per clip,
    so the running clip always ends and the next waits. Missing file = matte hour.
    NO MORE WAITING HERE (the user, 12-11 ~noon: "regra antiga regra nova sempre foi nunca parar"; 2:35 PM: "acabou o uso da placa de
    vídeo, roda tudo logo"): the hour stops nothing; the status app's line (pause/resume of the whole job) is the only order. This wait
    held a matte's child process from 1:41 PM on (the turn was its parent's pid, never its own) and the card sat idle."""
    return
    p = os.path.join(DIR, "mode.json")
    said = False
    while True:
        try:
            m = json.load(open(p, encoding="utf-8")).get("mode")
        except (OSError, ValueError):
            m = "matte"
        if m not in ("matte", "cut") or m == kind:
            break
        # HIS PLAY WINS OVER THE HOUR (the user, 12-11 9:30 AM: "eu clico UMA VEZ e tem que funcionar"; "inicia esse merda desse lobos
        # de uma vez por todas"): the job he played goes in any hour
        try:
            if json.load(open(os.path.join(DIR, "played.json"), encoding="utf-8")).get(kind) == os.getpid():
                break
        except (OSError, ValueError, AttributeError):
            pass
        # the line never stands still (the user, 12-11 noon: "travou de novo e não fez nada"): when the hour's line is empty the
        # status app gives this line the turn (build/heavy-turn/turn.json), and the clip goes
        try:
            if json.load(open(os.path.join(DIR, "turn.json"), encoding="utf-8")).get(kind) == os.getpid():
                break
        except (OSError, ValueError, AttributeError):
            pass
        if not said:
            print(f"{time.strftime('%I:%M %p')} waiting for the {kind} hour (it is the {m} hour now, the status app's button): {what}",
                  flush=True)
            said = True
        time.sleep(10)
    if said:
        print(f"{time.strftime('%I:%M %p')} {kind} hour: going ({what})", flush=True)


def enter(what=""):
    if os.environ.get("HEAVY_TURN_HELD") and _inside_a_turn():
        return
    if not in_line(what):
        return      # not a matte, a cut or a cook: runs at once, never in the line (the user, 2026-12-15)
    kind = kind_of(what)
    me = os.getpid()
    os.makedirs(DIR, exist_ok=True)
    os.makedirs(SHOW, exist_ok=True)
    mine = os.path.join(DIR, f"{me}.json")
    show = os.path.join(SHOW, f"{me}.json")
    arrived = time.time()
    with open(mine, "w", encoding="utf-8") as f:
        json.dump({"pid": me, "created": _created(me), "arrived": arrived, "what": what, "kind": kind}, f)
    atexit.register(_drop, mine)
    said, since = None, time.time()
    turnfile = os.path.join(DIR, "turn.json")
    try:
        while True:
            # the status app owns the line (tools/status-app/governor.py: the user's own order, set with the page's buttons): while it
            # runs, go exactly when it says it is this run's turn; only with the app closed does the arrival order below decide
            try:
                t = json.load(open(turnfile, encoding="utf-8"))
            except (OSError, ValueError):
                t = None
            if t and time.time() - (t.get("at") or 0) < 15:
                if t.get(kind) == me or me in (t.get(kind + "Also") or []) or \
                        (str(what).lower().startswith("cook") and t.get("cook") == me):
                    break       # its turn; a cook goes on its own go from the app (never behind a matte he played)
                why = "the status app's line: " + ("a cook (Cooker.exe) is running" if t.get("cooking") else
                                                   f"not its turn yet ({kind} line, the order set on the page)")
                if why != said:
                    print(f"{time.strftime('%I:%M %p')} waiting for the heavy turn: {why}", flush=True)
                    said = why
                with open(show, "w", encoding="utf-8") as f:
                    json.dump({"pid": me, "what": what, "why": why, "turn": "heavy", "since": since, "at": time.time()}, f)
                time.sleep(3)
                continue
            ahead = []
            for n in os.listdir(DIR):
                p = os.path.join(DIR, n)
                try:
                    r = json.load(open(p, encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(r, dict) or "pid" not in r:
                    continue                    # not a run's ticket (the app's files: started-jobs.json is a list and every matte broke
                                                # on it, 12-11; jobs.json / order.json have no pid and would have counted as runs ahead)
                if r.get("pid") == me:
                    continue
                if _created(r.get("pid") or 0) != r.get("created"):
                    _drop(p)                    # its run is gone
                    continue
                if (r.get("kind") or kind_of(r.get("what") or "")) != kind:
                    continue                    # the other line: one matte and one cut may run together
                if (r.get("arrived") or 0, r.get("pid")) < (arrived, me):
                    ahead.append(r)
            cooking = _cooking()
            if not ahead and not cooking:
                break
            why = ("a cook (Cooker.exe) is running" if cooking else
                   f"one {kind} at a time: {len(ahead)} arrived before it ({', '.join(str(r.get('what') or r.get('pid'))[:60] for r in ahead[:3])})")
            if why != said:
                print(f"{time.strftime('%I:%M %p')} waiting for the heavy turn: {why}", flush=True)
                said = why
            with open(show, "w", encoding="utf-8") as f:
                json.dump({"pid": me, "what": what, "why": why, "turn": "heavy", "since": since, "at": time.time()}, f)
            time.sleep(15)
    finally:
        _drop(show)
    if said:
        print(f"{time.strftime('%I:%M %p')} heavy turn: going", flush=True)
    os.environ["HEAVY_TURN_HELD"] = "1"       # its own children run inside this turn
    os.environ["CUT_TURN_HELD"] = "1"
